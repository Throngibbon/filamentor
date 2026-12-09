// Filamentor – ESP32 Filament-Waage mit NFC
// Hardware: ESP32 (WROOM), HX711 + Wägezelle, PN532 (I2C), optional SSD1306-OLED
// Die Weboberfläche läuft auf dem Gerät: http://filamentor.local oder IP-Adresse.

#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <LittleFS.h>
#include <Preferences.h>
#include <Wire.h>
#include <time.h>
#include <ArduinoJson.h>
#include <HX711.h>
#include <Adafruit_PN532.h>
#include "config.h"
#include "web_index.h"

#if USE_OLED
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
bool oledOk = false;
#endif

WebServer server(80);
HX711 scale;
// I2C-Betrieb ohne IRQ/RESET-Leitung (255 = nicht angeschlossen)
Adafruit_PN532 nfc(255, 255, &Wire);
Preferences prefs;

// ---------- Zustand ----------
JsonDocument db;              // Array aller Spulen
uint32_t rev = 1;             // steigt bei jeder Datenänderung
const char *DB_FILE = "/spools.json";

bool nfcOk = false;
bool calibrated = false;
float calFactor = 1.0f;
long calOffset = 0;

struct Settings { bool autoBook = true; int minDelta = 2; } settings;

float wBuf[10]; int wN = 0, wI = 0;
float weight = 0; bool stable = false; uint32_t stableSince = 0;

String curUid, curSpoolId, tagPayloadId;
bool tagLoaded = false;          // Spule mit gemerktem Tag liegt/lag auf der Waage
uint32_t lastSeen = 0, lastNfcPoll = 0;
bool booked = false;

String pendingWriteId; uint32_t pendingUntil = 0;
String lastMsg; uint32_t lastMsgAt = 0;
bool apMode = false;

// ---------- Hilfen ----------
double nowMs() {
  time_t t = time(nullptr);
  return t > 1700000000 ? (double)t * 1000.0 : 0;
}
void say(const String &m) { lastMsg = m; lastMsgAt = millis(); Serial.println(m); }

String newId() {
  char b[16];
  snprintf(b, sizeof b, "%08lx%04x", (unsigned long)esp_random(), (unsigned)(esp_random() & 0xffff));
  return String(b);
}
String hexUid(const uint8_t *u, uint8_t len) {
  String s;
  for (uint8_t i = 0; i < len; i++) { char b[4]; snprintf(b, sizeof b, i ? ":%02X" : "%02X", u[i]); s += b; }
  return s;
}
bool validId(const String &id) {
  if (id.isEmpty() || id.length() > 60) return false;
  for (unsigned i = 0; i < id.length(); i++) {
    char c = id[i];
    if (!isalnum((unsigned char)c) && !strchr("_-.~:@+", c)) return false;
  }
  return true;
}

// ---------- Datenbank ----------
JsonArray spools() { return db.as<JsonArray>(); }

void loadDb() {
  db.clear();
  File f = LittleFS.open(DB_FILE, "r");
  if (f) { DeserializationError e = deserializeJson(db, f); f.close(); if (e) Serial.printf("DB-Fehler: %s\n", e.c_str()); }
  if (!db.is<JsonArray>()) db.to<JsonArray>();
}
void saveDb() {
  File f = LittleFS.open("/spools.tmp", "w");
  if (!f) { say("Speichern fehlgeschlagen"); return; }
  serializeJson(db, f); f.close();
  LittleFS.remove(DB_FILE);
  LittleFS.rename("/spools.tmp", DB_FILE);
  loadDb();               // neu einlesen = Speicher kompaktieren
  rev++;
}
int findById(const String &id) {
  if (id.isEmpty()) return -1;
  int i = 0;
  for (JsonObject s : spools()) { if (id == (s["id"] | "")) return i; i++; }
  return -1;
}
int findByUid(const String &uid) {
  if (uid.isEmpty()) return -1;
  int i = 0;
  for (JsonObject s : spools()) { String n = s["nfc"] | ""; if (n.equalsIgnoreCase(uid)) return i; i++; }
  return -1;
}
void addLog(JsonObject s, int d, const char *kind) {
  JsonArray log = s["log"].is<JsonArray>() ? s["log"].as<JsonArray>() : s["log"].to<JsonArray>();
  JsonObject e = log.add<JsonObject>();
  e["t"] = nowMs(); e["d"] = d; e["k"] = kind;
  while (log.size() > MAX_LOG) log.remove(0);
}
void sanitize(JsonObject s) {
  if (s["log"].is<JsonArray>()) { JsonArray l = s["log"]; while (l.size() > MAX_LOG) l.remove(0); }
  else s["log"].to<JsonArray>();
  if (!s["net"].is<float>()) s["net"] = 1000;
  if (!s["tare"].is<float>()) s["tare"] = 0;
  if (!s["remaining"].is<float>()) s["remaining"] = s["net"];
}

// ---------- Waage ----------
void readScale() {
  if (!scale.is_ready()) return;
  float g = scale.get_units(1);
  wBuf[wI] = g; wI = (wI + 1) % 10; if (wN < 10) wN++;
  float mn = 1e9, mx = -1e9, sum = 0;
  for (int i = 0; i < wN; i++) { mn = min(mn, wBuf[i]); mx = max(mx, wBuf[i]); sum += wBuf[i]; }
  weight = sum / wN;
  bool st = wN == 10 && (mx - mn) < STABLE_RANGE_G;
  if (st && !stable) stableSince = millis();
  stable = st;
}
void resetWindow() { wN = 0; wI = 0; stable = false; }

// Bucht das aktuelle Gewicht auf eine Spule. Gibt Meldung zurück.
bool bookSpool(const String &id, bool automatic, String &msg) {
  int i = findById(id);
  if (i < 0) { msg = "Spule nicht gefunden"; return false; }
  if (weight < MIN_SPOOL_WEIGHT_G) { msg = "Waage ist leer"; return false; }
  JsonObject s = spools()[i];
  float tare = s["tare"] | 0.0f;
  int rem = max(0, (int)lroundf(weight - tare));
  int old = s["remaining"] | 0;
  int d = rem - old;
  String name = String(s["brand"] | "") + " " + String(s["colorName"] | "");
  booked = true;
  if (automatic && abs(d) < settings.minDelta) { msg = name + ": unverändert " + rem + " g"; return true; }
  s["remaining"] = rem; s["updated"] = nowMs();
  if (d != 0) addLog(s, d, "waage");
  saveDb();
  msg = name + ": " + rem + " g gebucht (" + (d > 0 ? "+" : "") + d + " g)";
  return true;
}

void autoBook() {
  if (!settings.autoBook || booked || !stable || curSpoolId.isEmpty() || !calibrated) return;
  if (millis() - stableSince < STABLE_HOLD_MS) return;   // Tag darf schon weg sein (Lese-Feld vorne)
  String m; if (bookSpool(curSpoolId, true, m)) say(m);
}

// ---------- NFC ----------
// Liest NDEF (Text- oder JSON-Record) von NTAG21x und gibt die Spulen-ID zurück.
String readNdefSpoolId() {
  uint8_t buf[176]; int n = 0;
  for (uint8_t p = 4; p < 44 && n + 4 <= (int)sizeof buf; p++) {
    uint8_t d[4];
    if (!nfc.ntag2xx_ReadPage(p, d)) break;
    memcpy(buf + n, d, 4); n += 4;
    int i = 0; while (i < n && buf[i] == 0x00) i++;
    if (i + 1 < n && buf[i] == 0x03 && n >= i + 2 + buf[i + 1]) break;
  }
  int i = 0; while (i < n && buf[i] == 0x00) i++;
  if (i + 2 >= n || buf[i] != 0x03 || buf[i + 1] == 0xFF) return "";
  int r = i + 2; if (r + buf[i + 1] > n) return "";
  uint8_t hdr = buf[r]; uint8_t tl = buf[r + 1];
  int q, pl;
  if (hdr & 0x10) { pl = buf[r + 2]; q = r + 3; }
  else { pl = (buf[r + 2] << 24) | (buf[r + 3] << 16) | (buf[r + 4] << 8) | buf[r + 5]; q = r + 6; }
  int idl = 0; if (hdr & 0x08) { idl = buf[q]; q++; }
  bool isText = (tl == 1 && buf[q] == 'T');
  int ps = q + tl + idl;
  if (isText) { int lang = buf[ps] & 0x3F; ps += 1 + lang; pl -= 1 + lang; }
  if (pl <= 0 || ps + pl > n) return "";
  JsonDocument d;
  if (deserializeJson(d, (const char *)buf + ps, pl)) return "";
  for (const char *k : {"sm_id", "spool_id", "id"}) {
    if (d[k].is<const char *>()) return String(d[k].as<const char *>());
    if (d[k].is<long>()) return String(d[k].as<long>());
  }
  return "";
}

// Schreibt einen NDEF-Text-Record mit JSON auf NTAG213/215/216.
bool writeNdef(const String &json) {
  int pl = 3 + json.length();                    // Status + "en" + Text
  if (pl > 250) return false;
  uint8_t buf[180] = {0}; int n = 0;
  buf[n++] = 0x03; buf[n++] = 4 + pl;            // NDEF-TLV
  buf[n++] = 0xD1; buf[n++] = 1; buf[n++] = pl; buf[n++] = 'T';
  buf[n++] = 0x02; buf[n++] = 'e'; buf[n++] = 'n';
  memcpy(buf + n, json.c_str(), json.length()); n += json.length();
  buf[n++] = 0xFE;                               // Terminator
  if (n > 144) return false;                     // Kapazität NTAG213
  int pages = (n + 3) / 4;
  for (int p = 0; p < pages; p++) if (!nfc.ntag2xx_WritePage(4 + p, buf + p * 4)) return false;
  return true;
}

String tagJson(JsonObject s, bool withBrand) {
  JsonDocument d;
  d["sm_id"] = s["id"];
  String hex = s["hex"] | "#888888"; hex.replace("#", ""); hex.toUpperCase();
  d["color_hexcode"] = hex;
  d["type"] = s["material"] | "PLA";
  if (withBrand) d["brand"] = s["brand"] | "";
  String out; serializeJson(d, out); return out;
}

void resolveSpool() {
  int i = findById(tagPayloadId);
  if (i < 0) i = findByUid(curUid);
  curSpoolId = i >= 0 ? String(spools()[i]["id"] | "") : "";
}

void doPendingWrite(uint8_t uidLen) {
  if (pendingWriteId.isEmpty()) return;
  if (millis() > pendingUntil) { pendingWriteId = ""; say("Schreiben abgebrochen: kein Tag"); return; }
  int i = findById(pendingWriteId);
  if (i < 0) { pendingWriteId = ""; return; }
  if (uidLen != 7) { say("Nur NTAG213/215/216 werden unterstützt"); pendingWriteId = ""; return; }
  JsonObject s = spools()[i];
  String j = tagJson(s, true);
  if (j.length() > 120) j = tagJson(s, false);
  if (writeNdef(j)) {
    s["nfc"] = curUid; s["updated"] = nowMs(); saveDb();
    tagPayloadId = pendingWriteId; resolveSpool(); booked = false;
    say("Tag beschrieben und zugewiesen");
  } else say("Schreiben fehlgeschlagen – Tag ruhig auflegen");
  pendingWriteId = "";
}

void pollNfc() {
  // Nach einem Gewichtssprung (Spule aufgelegt/abgenommen) den Leser 4 s lang schnell abfragen
  static float lastW = 0; static uint32_t fastUntil = 0; static uint8_t ndefRetry = 0;
  if (fabsf(weight - lastW) > 15.0f) { fastUntil = millis() + 4000; lastW = weight; }
  if (!nfcOk || millis() - lastNfcPoll < (millis() < fastUntil ? 100u : 300u)) return;
  lastNfcPoll = millis();
  uint8_t uid[7]; uint8_t len = 0;
  bool ok = nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &len, 50);
  if (ok) {
    String u = hexUid(uid, len);
    lastSeen = millis();
    if (u != curUid) {
      curUid = u; booked = false; resetWindow();
      tagPayloadId = len == 7 ? readNdefSpoolId() : "";
      Serial.printf("Tag %s, Spulen-ID '%s'\n", u.c_str(), tagPayloadId.c_str());
      ndefRetry = (len == 7 && tagPayloadId.isEmpty()) ? 3 : 0;
      tagLoaded = false;
    } else if (ndefRetry && tagPayloadId.isEmpty()) {
      ndefRetry--;                         // Tag lag beim ersten Lesen noch nicht ruhig
      tagPayloadId = readNdefSpoolId();
    }
    resolveSpool();
    doPendingWrite(len);
  } else if (!curUid.isEmpty() && millis() - lastSeen > 1500) {
    // Lese-Feld vorne: Der Tag bleibt gemerkt, bis die Spule aufgelegt und wieder
    // abgenommen wurde – oder TAG_HOLD_MS lang nichts aufgelegt wird.
    bool empty = weight < MIN_SPOOL_WEIGHT_G;
    if ((tagLoaded && empty) || (!tagLoaded && millis() - lastSeen > TAG_HOLD_MS)) {
      curUid = ""; curSpoolId = ""; tagPayloadId = ""; booked = false;
      tagLoaded = false;
    }
  }
  if (!curUid.isEmpty() && stable && weight >= MIN_SPOOL_WEIGHT_G) tagLoaded = true;
  if (!pendingWriteId.isEmpty() && millis() > pendingUntil) { pendingWriteId = ""; say("Schreiben abgebrochen: kein Tag"); }
}

// ---------- OLED ----------
void drawOled() {
#if USE_OLED
  static uint32_t last = 0;
  if (!oledOk || millis() - last < 250) return;
  last = millis();
  oled.clearDisplay(); oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(2); oled.setCursor(0, 0);
  if (calibrated) oled.printf("%6.1f g", weight); else oled.print("Kalibr.!");
  if (stable) oled.fillCircle(124, 4, 3, SSD1306_WHITE);
  oled.setTextSize(1); oled.setCursor(0, 22);
  int i = findById(curSpoolId);
  if (i >= 0) {
    JsonObject s = spools()[i];
    oled.println(String(s["brand"] | "").substring(0, 21));
    oled.println((String(s["material"] | "") + " " + String(s["colorName"] | "")).substring(0, 21));
    oled.printf("Rest %d g%s\n", (int)(s["remaining"] | 0), booked ? " *" : "");
  } else if (!curUid.isEmpty()) { oled.println("Unbekannter Tag"); oled.println(curUid.substring(0, 21)); }
  else oled.println(nfcOk ? "Kein Tag" : "NFC-Leser fehlt");
  oled.setCursor(0, 56);
  oled.print(apMode ? WiFi.softAPIP().toString() : WiFi.localIP().toString());
  oled.display();
#endif
}

// ---------- Firmware-Update ----------
// Kennung in der Firmware-Datei: daran erkennen Update-Prüfungen Variante und Version
const char FW_ID[] = "FILAMENTOR-FW:komplett:" FW_VERSION;
#include "ota.h"
void otaShow(int pct, const String &line) {
#if USE_OLED
  if (!oledOk || pct < 0) return;
  oled.clearDisplay(); oled.setTextColor(SSD1306_WHITE); oled.setTextSize(2); oled.setCursor(0, 0);
  oled.print("UPDATE"); oled.setTextSize(1); oled.setCursor(0, 30); oled.print(line.substring(0, 21));
  oled.display();
#else
  (void)pct; (void)line;
#endif
}
ota::Upload otaUp("FILAMENTOR-FW:komplett:");

// ---------- Web ----------
void sendJson(int code, JsonDocument &d) { String o; serializeJson(d, o); server.send(code, "application/json", o); }
void sendErr(int code, const char *m) { JsonDocument d; d["error"] = m; sendJson(code, d); }
bool body(JsonDocument &d) {
  if (!server.hasArg("plain")) { sendErr(400, "Kein Inhalt"); return false; }
  if (deserializeJson(d, server.arg("plain"))) { sendErr(400, "Ungültiges JSON"); return false; }
  return true;
}
void sendSpools() { String o; serializeJson(db, o); server.send(200, "application/json", o); }

void setupRoutes() {
  server.on("/", HTTP_GET, [] { server.send_P(200, "text/html; charset=utf-8", INDEX_HTML); });

  server.on("/api/spools", HTTP_GET, sendSpools);

  server.on("/api/spools", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    if (!d.is<JsonObject>()) return sendErr(400, "Objekt erwartet");
    JsonObject o = d.as<JsonObject>();
    String id = o["id"] | "";
    if (!validId(id)) { id = newId(); o["id"] = id; }
    o["updated"] = nowMs();
    sanitize(o);
    int i = findById(id);
    if (i >= 0) spools()[i].set(o); else spools().add(o);
    saveDb(); resolveSpool();
    sendJson(200, d);
  });

  server.on("/api/spools/delete", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    int i = findById(d["id"] | "");
    if (i < 0) return sendErr(404, "Nicht gefunden");
    spools().remove(i); saveDb(); resolveSpool();
    server.send(200, "application/json", "{}");
  });

  server.on("/api/import", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    if (!d.is<JsonArray>()) return sendErr(400, "Liste erwartet");
    int n = 0;
    for (JsonObject o : d.as<JsonArray>()) {
      String id = o["id"] | ""; if (!validId(id)) { id = newId(); o["id"] = id; }
      sanitize(o);
      int i = findById(id);
      if (i >= 0) spools()[i].set(o); else spools().add(o);
      n++;
    }
    saveDb(); resolveSpool();
    JsonDocument r; r["imported"] = n; sendJson(200, r);
  });

  server.on("/api/export", HTTP_GET, [] {
    server.sendHeader("Content-Disposition", "attachment; filename=filamentor.json");
    sendSpools();
  });

  server.on("/api/scale", HTTP_GET, [] {
    JsonDocument d;
    d["w"] = roundf(weight * 10) / 10; d["stable"] = stable; d["cal"] = calibrated;
    d["uid"] = curUid; d["spool"] = curSpoolId; d["payload"] = tagPayloadId;
    d["booked"] = booked; d["rev"] = rev; d["auto"] = settings.autoBook;
    d["nfc"] = nfcOk; d["pending"] = pendingWriteId;
    if (millis() - lastMsgAt < 8000) d["msg"] = lastMsg;
    sendJson(200, d);
  });

  server.on("/api/tare", HTTP_POST, [] {
    scale.tare(15); calOffset = scale.get_offset();
    prefs.putLong("offset", calOffset); resetWindow();
    say("Tara gesetzt");
    server.send(200, "application/json", "{}");
  });

  server.on("/api/calibrate", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    float g = d["grams"] | 0.0f;
    if (g < 10) return sendErr(400, "Referenzgewicht mind. 10 g");
    long raw = scale.read_average(15);
    float f = (raw - scale.get_offset()) / g;
    if (fabsf(f) < 0.01f) return sendErr(400, "Kein Gewicht erkannt – Verkabelung prüfen");
    scale.set_scale(f); calFactor = f; calibrated = true;
    prefs.putFloat("factor", f); prefs.putBool("cal", true); resetWindow();
    say("Kalibriert");
    JsonDocument r; r["factor"] = f; sendJson(200, r);
  });

  server.on("/api/book", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    String id = d["id"] | ""; if (id.isEmpty()) id = curSpoolId;
    String m; bool ok = bookSpool(id, false, m); say(m);
    JsonDocument r; r["msg"] = m; sendJson(ok ? 200 : 400, r);
  });

  server.on("/api/nfc/assign", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    if (curUid.isEmpty()) return sendErr(400, "Kein Tag auf dem Leser");
    int i = findById(d["id"] | "");
    if (i < 0) return sendErr(404, "Spule nicht gefunden");
    for (JsonObject s : spools()) { String n = s["nfc"] | ""; if (n.equalsIgnoreCase(curUid)) s["nfc"] = ""; }
    spools()[i]["nfc"] = curUid; spools()[i]["updated"] = nowMs();
    saveDb(); tagPayloadId = ""; resolveSpool(); booked = false;
    say("Tag zugewiesen");
    server.send(200, "application/json", "{}");
  });

  server.on("/api/nfc/write", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    String id = d["id"] | "";
    if (findById(id) < 0) return sendErr(404, "Spule nicht gefunden");
    if (!nfcOk) return sendErr(503, "NFC-Leser nicht gefunden");
    pendingWriteId = id; pendingUntil = millis() + 15000;
    curUid = "";   // erzwingt erneutes Erkennen
    say("Tag jetzt auflegen …");
    server.send(200, "application/json", "{}");
  });

  server.on("/api/nfc/cancel", HTTP_POST, [] { pendingWriteId = ""; server.send(200, "application/json", "{}"); });

  server.on("/api/settings", HTTP_GET, [] {
    JsonDocument d;
    d["autoBook"] = settings.autoBook; d["minDelta"] = settings.minDelta;
    d["ssid"] = prefs.getString("ssid", WIFI_SSID); d["ap"] = apMode;
    d["ip"] = apMode ? WiFi.softAPIP().toString() : WiFi.localIP().toString();
    d["cal"] = calibrated; d["factor"] = calFactor; d["nfc"] = nfcOk;
    d["spools"] = spools().size(); d["heap"] = ESP.getFreeHeap();
    d["fsUsed"] = LittleFS.usedBytes(); d["fsTotal"] = LittleFS.totalBytes();
    d["version"] = FW_VERSION;
    sendJson(200, d);
  });

  server.on("/api/settings", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    if (d["autoBook"].is<bool>()) settings.autoBook = d["autoBook"].as<bool>();
    if (d["minDelta"].is<int>()) settings.minDelta = constrain(d["minDelta"].as<int>(), 0, 100);
    prefs.putBool("auto", settings.autoBook); prefs.putInt("minDelta", settings.minDelta);
    server.send(200, "application/json", "{}");
  });

  server.on("/api/wifi", HTTP_POST, [] {
    JsonDocument d; if (!body(d)) return;
    prefs.putString("ssid", d["ssid"] | ""); prefs.putString("pass", d["pass"] | "");
    server.send(200, "application/json", "{\"restart\":true}");
    delay(500); ESP.restart();
  });

  // Firmware-Update: .bin hochladen (firmware.bin oder Datei aus dem Webinstaller). Die Spulen bleiben erhalten.
  server.on("/api/update", HTTP_POST, [] {
    if (otaUp.ok) {
      server.send(200, "application/json", "{\"restart\":true}");
      delay(800); ESP.restart();
    } else {
      sendErr(400, otaUp.err.c_str());
    }
  }, [] {
    HTTPUpload &u = server.upload();
    if (u.status == UPLOAD_FILE_START) otaUp.start();
    else if (u.status == UPLOAD_FILE_WRITE) otaUp.write(u.buf, u.currentSize);
    else if (u.status == UPLOAD_FILE_END) otaUp.end();
    else if (u.status == UPLOAD_FILE_ABORTED) otaUp.aborted();
  });

  server.onNotFound([] { sendErr(404, "Nicht gefunden"); });
}

#include "improv.h"
// Webinstaller (Improv): WLAN testen, speichern, Access Point beenden
bool improvConnect(const String &ssid, const String &pass) {
  WiFi.mode(apMode ? WIFI_AP_STA : WIFI_STA);
  WiFi.begin(ssid.c_str(), pass.c_str());
  uint32_t t = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t < 20000) delay(100);
  if (WiFi.status() != WL_CONNECTED) return false;
  prefs.putString("ssid", ssid); prefs.putString("pass", pass);
  if (apMode) { WiFi.softAPdisconnect(true); WiFi.mode(WIFI_STA); apMode = false; }
  configTzTime("CET-1CEST,M3.5.0,M10.5.0/3", "pool.ntp.org", "time.cloudflare.com");
  return true;
}
String improvUrl() { return "http://" + WiFi.localIP().toString() + "/"; }
String improvDeviceName() { return String("Filamentor ") + HOSTNAME; }

void setupWifi() {
  String ssid = prefs.getString("ssid", WIFI_SSID), pass = prefs.getString("pass", WIFI_PASS);
  WiFi.setHostname(HOSTNAME);
  if (ssid.length()) {
    WiFi.mode(WIFI_STA); WiFi.begin(ssid.c_str(), pass.c_str());
    Serial.printf("Verbinde mit %s", ssid.c_str());
    uint32_t t = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t < 15000) { delay(300); Serial.print("."); }
    Serial.println();
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("WLAN ok: http://%s  (http://%s.local)\n", WiFi.localIP().toString().c_str(), HOSTNAME);
    configTzTime("CET-1CEST,M3.5.0,M10.5.0/3", "pool.ntp.org", "time.cloudflare.com");
  } else {
    apMode = true; WiFi.mode(WIFI_AP); WiFi.softAP(AP_SSID, AP_PASS);
    Serial.printf("Access Point '%s' – http://%s\n", AP_SSID, WiFi.softAPIP().toString().c_str());
  }
  if (MDNS.begin(HOSTNAME)) MDNS.addService("http", "tcp", 80);
}

void setup() {
  Serial.begin(115200); delay(200);
  Serial.println(FW_ID);
  Serial.println("\nFilamentor startet");
  prefs.begin("spulenlager", false);
  settings.autoBook = prefs.getBool("auto", true);
  settings.minDelta = prefs.getInt("minDelta", 2);

  if (!LittleFS.begin(true)) Serial.println("LittleFS-Fehler");
  loadDb();

  Wire.begin(PIN_SDA, PIN_SCL);
#if USE_OLED
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  if (oledOk) {   // Startbild: Spulen-Emblem + Schriftzug
    oled.clearDisplay();
    oled.fillCircle(64, 21, 20, SSD1306_WHITE);
    oled.fillCircle(64, 21, 13, SSD1306_BLACK);
    oled.fillRect(64, 1, 21, 20, SSD1306_BLACK);          // Ring zu drei Vierteln gefüllt
    oled.drawCircle(64, 21, 20, SSD1306_WHITE);
    oled.fillCircle(64, 21, 6, SSD1306_WHITE);
    oled.fillCircle(64, 21, 2, SSD1306_BLACK);
    oled.fillRect(84, 19, 8, 4, SSD1306_WHITE);           // Filamentfaden
    oled.setTextColor(SSD1306_WHITE); oled.setTextSize(2); oled.setCursor(4, 47);
    oled.print("FILAMENTOR");
    oled.display(); delay(1500);
  }
#endif

  scale.begin(PIN_HX_DOUT, PIN_HX_SCK);
  calibrated = prefs.getBool("cal", false);
  calFactor = prefs.getFloat("factor", 1.0f);
  calOffset = prefs.getLong("offset", 0);
  scale.set_scale(calFactor);
  if (calOffset) scale.set_offset(calOffset); else { scale.tare(15); calOffset = scale.get_offset(); }

  nfc.begin();
  uint32_t ver = nfc.getFirmwareVersion();
  if (ver) { nfcOk = true; nfc.SAMConfig(); Serial.printf("PN532 Firmware %d.%d\n", (ver >> 16) & 0xFF, (ver >> 8) & 0xFF); }
  else Serial.println("PN532 nicht gefunden – I2C-Modus (DIP-Schalter) und Verkabelung prüfen");

  setupWifi();
  setupRoutes();
  server.begin();
}

void loop() {
  server.handleClient();
  improv::poll();
  readScale();
  pollNfc();
  autoBook();
  drawOled();
  delay(2);
}
