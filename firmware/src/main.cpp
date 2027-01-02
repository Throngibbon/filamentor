// Filamentor-Waage – Sensor für den Filamentor-Server auf dem NAS
// Hardware: ESP32 (WROOM), HX711 + Wägezelle, PN532 (I2C), optional SSD1306-OLED
// Die Waage misst, liest NFC-Tags und meldet alles alle REPORT_MS an den Server.
// Datenbank, Weboberfläche und das automatische Buchen laufen auf dem NAS.

#include <Arduino.h>
#include <esp_system.h>
#include <WiFi.h>
#include <esp_wps.h>
#include <esp_idf_version.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <Wire.h>
#include <ArduinoJson.h>
#include <HX711.h>
#include <Adafruit_PN532.h>
#include <WebServer.h>
#include "config.h"

#if USE_OLED
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
bool oledOk = false;
#endif

HX711 scale;
Adafruit_PN532 nfc(255, 255, &Wire);   // I2C ohne IRQ/RESET-Leitung
Preferences prefs;

bool nfcOk = false, calibrated = false;
float calFactor = 1.0f;

float wBuf[10]; int wN = 0, wI = 0;
float weight = 0; bool stable = false;

String curUid, tagPayloadId;
uint8_t curUidLen = 0;
bool tagLoaded = false;          // Spule mit gemerktem Tag liegt/lag auf der Waage
uint32_t lastSeen = 0, lastNfcPoll = 0, lastReport = 0;

// Tag-Schreibauftrag vom Server
String writeCmdId, writeSpool, writeJson; uint32_t writeUntil = 0;

// Ergebnisse ausgeführter Befehle, werden beim nächsten Bericht mitgeschickt
JsonDocument doneDoc;

// Anzeige-Infos vom Server
bool online = false, srvBooked = false, haveSpool = false;
int srvCode = 0;
uint8_t wifiReason = 0;         // letzter Trenn-Grund vom WLAN (z. B. 201 = Netz nicht gefunden, 15/202/204 = Passwort falsch)
String wifiReasonText() {
  switch (wifiReason) {
    case 0: return "";
    case 201: return "Netz nicht gefunden (nur 2,4 GHz)";
    case 2: case 15: case 202: case 204: return "Passwort falsch";
    case 203: return "Verbindung abgelehnt";
    default: return "Fehler " + String(wifiReason);
  }
}                // letzter HTTP-Code vom Server (401 = Token falsch, < 0 = nicht erreichbar)
String srvBrand, srvName, srvMsg, srvHex; int srvRemaining = 0, srvPct = 0;
// Touch / Meldungen auf dem Display
bool taraBusy = false, touchCalReq = false;
String localMsg; uint32_t localMsgUntil = 0;
void touchTare();

// ---------- Hilfen ----------
String hexUid(const uint8_t *u, uint8_t len) {
  String s;
  for (uint8_t i = 0; i < len; i++) { char b[4]; snprintf(b, sizeof b, i ? ":%02X" : "%02X", u[i]); s += b; }
  return s;
}
void addDone(const String &id, const char *type, bool ok, const String &msg) {
  if (!doneDoc.is<JsonArray>()) doneDoc.to<JsonArray>();
  JsonObject o = doneDoc.as<JsonArray>().add<JsonObject>();
  o["id"] = id; o["type"] = type; o["ok"] = ok; o["msg"] = msg;
}

// ---------- Waage ----------
void resetWindow() { wN = 0; wI = 0; stable = false; }
// Median aus n Rohwerten – robust gegen einzelne Lesefehler (statt read_average)
long rawMedian(int n) {
  long v[25]; int k = 0; uint32_t t0 = millis();
  n = min(n, 25);
  while (k < n && millis() - t0 < 4000) {
    if (!scale.is_ready()) { delay(2); continue; }
    long r = scale.read();
    if (r >= 8388607L || r <= -8388608L || r == -1L) continue;
    v[k++] = r;
  }
  if (!k) return scale.get_offset();
  for (int i = 1; i < k; i++) { long t = v[i]; int j = i - 1; while (j >= 0 && v[j] > t) { v[j + 1] = v[j]; j--; } v[j + 1] = t; }
  return v[k / 2];
}
void doTare() { scale.set_offset(rawMedian(15)); prefs.putLong("offset", scale.get_offset()); resetWindow(); }
long lastRaw = 0; uint32_t badReads = 0;
void readScale() {
  if (!scale.is_ready()) return;
  long r = scale.read();
  // Lesefehler des HX711 (z. B. durch Störungen auf DT/SCK) liefern Sättigungswerte – verwerfen
  if (r >= 8388607L || r <= -8388608L || r == -1L) { badReads++; return; }
  lastRaw = r;
  float sc = scale.get_scale(); if (sc == 0) sc = 1;
  float g = (r - scale.get_offset()) / sc;
  // Ausreißer: Ein großer Sprung wird erst übernommen, wenn der nächste Messwert ihn bestätigt
  static float pend = NAN;
  if (wN > 0) {
    float last = wBuf[(wI + 9) % 10];
    if (fabsf(g - last) > SPIKE_G) {
      if (isnan(pend) || fabsf(g - pend) > SPIKE_G / 4) { pend = g; badReads++; return; }
      resetWindow();                 // bestätigter Sprung (Spule aufgelegt/abgenommen): neu beginnen
    }
  }
  pend = NAN;
  wBuf[wI] = g; wI = (wI + 1) % 10; if (wN < 10) wN++;
  float v[10], mn = 1e9, mx = -1e9;
  for (int i = 0; i < wN; i++) { v[i] = wBuf[i]; mn = min(mn, v[i]); mx = max(mx, v[i]); }
  // Median statt Mittelwert: einzelne Ausreißer verschieben die Anzeige nicht
  for (int i = 1; i < wN; i++) { float t = v[i]; int j = i - 1; while (j >= 0 && v[j] > t) { v[j + 1] = v[j]; j--; } v[j + 1] = t; }
  weight = wN % 2 ? v[wN / 2] : (v[wN / 2 - 1] + v[wN / 2]) / 2;
  stable = wN == 10 && (mx - mn) < STABLE_RANGE_G;
}

// ---------- NFC ----------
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

bool writeNdef(const String &json) {
  int pl = 3 + json.length();
  if (pl > 250) return false;
  uint8_t buf[180] = {0}; int n = 0;
  buf[n++] = 0x03; buf[n++] = 4 + pl;
  buf[n++] = 0xD1; buf[n++] = 1; buf[n++] = pl; buf[n++] = 'T';
  buf[n++] = 0x02; buf[n++] = 'e'; buf[n++] = 'n';
  memcpy(buf + n, json.c_str(), json.length()); n += json.length();
  buf[n++] = 0xFE;
  if (n > 144) return false;               // Kapazität NTAG213
  int pages = (n + 3) / 4;
  for (int p = 0; p < pages; p++) if (!nfc.ntag2xx_WritePage(4 + p, buf + p * 4)) return false;
  return true;
}

void finishWrite(bool ok, const String &msg) {
  if (!doneDoc.is<JsonArray>()) doneDoc.to<JsonArray>();
  JsonObject o = doneDoc.as<JsonArray>().add<JsonObject>();
  o["id"] = writeCmdId; o["type"] = "write"; o["ok"] = ok; o["msg"] = msg;
  o["spool"] = writeSpool; o["uid"] = curUid;
  writeCmdId = ""; writeSpool = ""; writeJson = "";
}

void pollNfc() {
  // Nach einem Gewichtssprung (Spule aufgelegt/abgenommen) den Leser 4 s lang schnell abfragen
  static float lastW = 0; static uint32_t fastUntil = 0; static uint8_t ndefRetry = 0;
  if (fabsf(weight - lastW) > 15.0f) { fastUntil = millis() + 4000; lastW = weight; }
  if (!nfcOk || millis() - lastNfcPoll < (millis() < fastUntil ? 100u : 300u)) return;
  lastNfcPoll = millis();
  uint8_t uid[7]; uint8_t len = 0;
  if (nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &len, 50)) {
    String u = hexUid(uid, len);
    lastSeen = millis();
    if (u != curUid) {
      curUid = u; curUidLen = len; resetWindow();
      tagPayloadId = len == 7 ? readNdefSpoolId() : "";
      Serial.printf("Tag %s, Spulen-ID '%s'\n", u.c_str(), tagPayloadId.c_str());
      ndefRetry = (len == 7 && tagPayloadId.isEmpty()) ? 3 : 0;
      tagLoaded = false;
    } else if (ndefRetry && tagPayloadId.isEmpty()) {
      ndefRetry--;                         // Tag lag beim ersten Lesen noch nicht ruhig
      tagPayloadId = readNdefSpoolId();
    }
    if (!writeCmdId.isEmpty()) {
      if (len != 7) finishWrite(false, "Nur NTAG213/215/216 werden unterstützt");
      else if (writeNdef(writeJson)) { tagPayloadId = writeSpool; finishWrite(true, "Tag beschrieben und zugewiesen"); }
      else finishWrite(false, "Schreiben fehlgeschlagen – Tag ruhig auflegen");
    }
  } else if (!curUid.isEmpty() && millis() - lastSeen > 1500) {
    // Lese-Feld vorne: Der Tag bleibt gemerkt, bis die Spule aufgelegt und wieder
    // abgenommen wurde – oder TAG_HOLD_MS lang nichts aufgelegt wird.
    bool empty = weight < MIN_SPOOL_WEIGHT_G;
    if ((tagLoaded && empty) || (!tagLoaded && millis() - lastSeen > TAG_HOLD_MS)) {
      curUid = ""; tagPayloadId = ""; curUidLen = 0;
      tagLoaded = false;
    }
  }
  if (!curUid.isEmpty() && stable && weight >= MIN_SPOOL_WEIGHT_G) tagLoaded = true;
  if (!writeCmdId.isEmpty() && millis() > writeUntil) finishWrite(false, "Schreiben abgebrochen: kein Tag");
}

// Kennung in der Firmware-Datei: daran erkennt der Server Variante und Version
const char FW_ID[] = "FILAMENTOR-FW:waage:" FW_VERSION;

// Grund des letzten Neustarts – hilft bei Aussetzern (z. B. „Spannungseinbruch“ = Netzteil/Kabel zu schwach)
String resetReason() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "Einschalten";
    case ESP_RST_SW: return "Neustart (Software)";
    case ESP_RST_PANIC: return "Absturz";
    case ESP_RST_INT_WDT: case ESP_RST_TASK_WDT: case ESP_RST_WDT: return "Watchdog";
    case ESP_RST_BROWNOUT: return "Spannungseinbruch";
    case ESP_RST_DEEPSLEEP: return "Tiefschlaf";
    case ESP_RST_EXT: return "Reset-Taste";
    default: return "unbekannt";
  }
}

// Firmware-Update per WLAN (Befehl vom Server)
bool otaPending = false;
String otaId, otaUrl, otaVersion, otaMd5;

// ---------- Befehle vom Server ----------
void runCommand(JsonObject c) {
  String id = c["id"] | "", type = c["type"] | "";
  if (type == "tare") {
    doTare();
    addDone(id, "tare", true, "Tara gesetzt");
  } else if (type == "calibrate") {
    float g = c["grams"] | 0.0f;
    long raw = rawMedian(15);
    float f = g > 0 ? (raw - scale.get_offset()) / g : 0;
    if (fabsf(f) < 0.01f) { addDone(id, "calibrate", false, "Kein Gewicht erkannt – Verkabelung prüfen"); return; }
    scale.set_scale(f); calFactor = f; calibrated = true;
    prefs.putFloat("factor", f); prefs.putBool("cal", true); resetWindow();
    addDone(id, "calibrate", true, "Kalibriert");
  } else if (type == "write") {
    if (!nfcOk) { addDone(id, "write", false, "NFC-Leser fehlt"); return; }
    writeCmdId = id; writeSpool = c["spool"] | ""; writeJson = c["json"] | "";
    writeUntil = millis() + 15000;
    curUid = "";   // Tag neu erkennen, auch wenn er schon aufliegt
  } else if (type == "cancel") {
    writeCmdId = ""; writeSpool = ""; writeJson = "";
  } else if (type == "ota") {
    otaId = id; otaUrl = c["url"] | ""; otaVersion = c["version"] | ""; otaMd5 = c["md5"] | "";
    otaPending = otaUrl.startsWith("/");   // nur vom eigenen Server laden
    if (!otaPending) addDone(id, "ota", false, "Ungültige Update-Adresse");
  }
}

// WPS: 0 aus, 1 wartet auf den Router, 2 Daten erhalten (verbindet), 3 verbunden, -1 fehlgeschlagen
volatile int8_t wpsState = 0;
uint32_t wpsAt = 0;
void wpsStart();
#include "setup_page.h"
#include "improv.h"

// ---------- Bericht an den Server ----------
void report() {
  if (millis() - lastReport < REPORT_MS) return;
  lastReport = millis();
  if (WiFi.status() != WL_CONNECTED || !cfgComplete()) { online = false; return; }

  JsonDocument d;
  d["device"] = cfg.name;
  d["w"] = roundf(weight * 10) / 10; d["stable"] = stable; d["cal"] = calibrated;
  d["uid"] = curUid; d["payload"] = tagPayloadId; d["nfc"] = nfcOk; d["fw"] = FW_VERSION; d["raw"] = lastRaw; d["bad"] = badReads;
  d["up"] = millis() / 1000; d["rst"] = resetReason();
  if (doneDoc.is<JsonArray>() && doneDoc.as<JsonArray>().size()) d["done"] = doneDoc.as<JsonArray>();
  String body; serializeJson(d, body);

  HTTPClient http;
  http.setConnectTimeout(1000);   // NAS kurz weg: Anzeige und Waage nicht sekundenlang anhalten
  http.setTimeout(1500);
  http.begin(cfg.server + "/api/device/report");
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Token", cfg.token);
  int code = http.POST(body);
  srvCode = code;
  if (code == 200) {
    online = true;
    doneDoc.clear();
    JsonDocument r;
    if (!deserializeJson(r, http.getString())) {
      for (JsonObject c : r["cmds"].as<JsonArray>()) runCommand(c);
      srvBooked = r["booked"] | false;
      haveSpool = r["spool"].is<JsonObject>();
      if (haveSpool) { srvBrand = r["spool"]["brand"] | ""; srvName = r["spool"]["name"] | ""; srvRemaining = r["spool"]["remaining"] | 0;
                      srvHex = r["spool"]["hex"] | "#888888"; srvPct = r["spool"]["pct"] | 0; }
      srvMsg = r["msg"] | "";
    }
  } else {
    online = false;
    if (code == 401) Serial.println("Server lehnt ab: Geräte-Token prüfen");
  }
  http.end();
}

#include "tft_ui.h"
#include "touch.h"
#include "ota.h"

// Tara über den Knopf auf dem Display
void touchTare() {
  taraBusy = true;
#if USE_TFT
  tftWeight();                  // Knopf sofort als gedrückt zeigen
#endif
  doTare();
  taraBusy = false;
  localMsg = "Tara gesetzt"; localMsgUntil = millis() + 3000;
  Serial.println("Tara über Touch");
}

// Fortschritt eines Updates anzeigen (pct < 0: zurück zur normalen Anzeige)
void otaShow(int pct, const String &line) {
  static uint32_t lastLog = 0;
  if (pct >= 0 && (millis() - lastLog > 1000 || pct == 100)) { lastLog = millis(); Serial.printf("Update %d %% %s\n", pct, line.c_str()); }
  tftOta(pct, line);
#if USE_OLED
  if (oledOk) {
    oled.clearDisplay(); oled.setTextColor(SSD1306_WHITE); oled.setTextSize(2); oled.setCursor(0, 0);
    if (pct >= 0) { oled.print("UPDATE"); oled.setCursor(0, 24); oled.printf("%d %%", pct); oled.setTextSize(1); oled.setCursor(0, 52); oled.print(line.substring(0, 21)); }
    oled.display();
  }
#endif
}

void runOta() {
  otaPending = false;
  Serial.printf("Firmware-Update %s -> %s\n", FW_VERSION, otaVersion.c_str());
  otaShow(0, "Lade Version " + otaVersion + " ...");
  String err;
  if (ota::fromUrl(cfg.server + otaUrl, cfg.token, otaMd5, err)) {
    addDone(otaId, "ota", true, "Update auf " + otaVersion + " installiert - Neustart");
    otaShow(100, "Installiert - Neustart ...");
    lastReport = 0; report();   // Ergebnis noch an den Server melden
    delay(800);
    ESP.restart();
    return;
  }
  Serial.println("Update fehlgeschlagen: " + err);
  addDone(otaId, "ota", false, "Update fehlgeschlagen: " + err);
  otaShow(-1, "");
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
  if (!writeCmdId.isEmpty()) { oled.println("Tag auflegen zum"); oled.println("Beschreiben ..."); }
  else if (haveSpool && !curUid.isEmpty()) {
    oled.println(srvBrand.substring(0, 21));
    oled.println(srvName.substring(0, 21));
    oled.printf("Rest %d g%s\n", srvRemaining, srvBooked ? " *" : "");
  } else if (!curUid.isEmpty()) { oled.println("Unbekannter Tag"); oled.println(curUid.substring(0, 21)); }
  else oled.println(nfcOk ? "Kein Tag" : "NFC-Leser fehlt");
  oled.setCursor(0, 56);
  if (WiFi.status() != WL_CONNECTED) oled.print("WLAN getrennt");
  else if (!online) oled.print("Server offline");
  else oled.print(WiFi.localIP().toString());
  oled.display();
#endif
}

void startWifi();

void setup() {
  Serial.begin(115200); delay(200);
  Serial.println("\nFilamentor-Waage startet");
  Serial.println(FW_ID);
  prefs.begin("spulenlager", false);
  loadCfg();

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

  tftBegin();
  touchBegin();

  scale.begin(PIN_HX_DOUT, PIN_HX_SCK);
  calibrated = prefs.getBool("cal", false);
  calFactor = prefs.getFloat("factor", 1.0f);
  long off = prefs.getLong("offset", 0);
  scale.set_scale(calFactor);
  if (off) scale.set_offset(off); else doTare();

  nfc.begin();
  uint32_t ver = nfc.getFirmwareVersion();
  if (ver) { nfcOk = true; nfc.SAMConfig(); Serial.printf("PN532 Firmware %d.%d\n", (ver >> 16) & 0xFF, (ver >> 8) & 0xFF); }
  else Serial.println("PN532 nicht gefunden – I2C-Modus (DIP-Schalter) und Verkabelung prüfen");

  startWifi();
  setupWeb();
}

// ---------- WLAN ----------
uint32_t wifiStart = 0;

void startAp() {
  if (apMode) return;
  apMode = true;
  WiFi.mode(WIFI_AP_STA);
  WiFi.softAP(AP_SSID);
  Serial.printf("Hotspot \"%s\" – Einrichtung unter http://%s/\n", AP_SSID, WiFi.softAPIP().toString().c_str());
}

static esp_err_t wpsBegin() {
#if ESP_IDF_VERSION_MAJOR >= 5
  return esp_wifi_wps_start();
#else
  return esp_wifi_wps_start(0);
#endif
}

// WPS-Taste: Waage holt sich WLAN-Name und Passwort vom Router (dort innerhalb von 2 Minuten WPS drücken)
void wpsStart() {
  if (wpsState == 1) return;
  Serial.println("WPS: gestartet – jetzt am Router die WPS-Taste drücken");
  if (apMode) { WiFi.softAPdisconnect(true); apMode = false; }
  WiFi.disconnect();
  WiFi.mode(WIFI_STA);
  esp_wifi_wps_disable();
  esp_wps_config_t c;
  memset(&c, 0, sizeof c);
  c.wps_type = WPS_TYPE_PBC;
  strcpy(c.factory_info.manufacturer, "FILAMENTOR");
  strcpy(c.factory_info.model_number, "WAAGE");
  strcpy(c.factory_info.model_name, "Filamentor-Waage");
  strcpy(c.factory_info.device_name, "Filamentor");
  if (esp_wifi_wps_enable(&c) != ESP_OK || wpsBegin() != ESP_OK) {
    Serial.println("WPS: konnte nicht gestartet werden");
    esp_wifi_wps_disable();
    wpsState = -1; wpsAt = millis();
    return;
  }
  wpsState = 1; wpsAt = millis();
}

void startWifi() {
  String host = "filamentor-" + cfg.name;
  host.replace(" ", "-");
  WiFi.setHostname(host.c_str());
  WiFi.setAutoReconnect(true);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) { wifiReason = info.wifi_sta_disconnected.reason; },
               ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t) { wifiReason = 0; }, ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.onEvent([](WiFiEvent_t e, WiFiEventInfo_t) {
    esp_wifi_wps_disable();
    if (e == ARDUINO_EVENT_WPS_ER_SUCCESS) { Serial.println("WPS: Daten vom Router erhalten"); wpsState = 2; WiFi.begin(); }
    else { Serial.println("WPS: fehlgeschlagen oder Zeit abgelaufen"); wpsState = -1; }
    wpsAt = millis();
  }, ARDUINO_EVENT_WPS_ER_SUCCESS);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t) { esp_wifi_wps_disable(); wpsState = -1; wpsAt = millis(); }, ARDUINO_EVENT_WPS_ER_FAILED);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t) { esp_wifi_wps_disable(); wpsState = -1; wpsAt = millis(); }, ARDUINO_EVENT_WPS_ER_TIMEOUT);
  if (cfg.ssid.isEmpty()) { startAp(); return; }
  WiFi.mode(WIFI_STA);
  WiFi.begin(cfg.ssid.c_str(), cfg.pass.c_str());
  wifiStart = millis();
  Serial.printf("Verbinde mit %s ...\n", cfg.ssid.c_str());
}

// Improv (Webinstaller): WLAN-Daten testen und bei Erfolg speichern
bool improvConnect(const String &ssid, const String &pass) {
  WiFi.mode(apMode ? WIFI_AP_STA : WIFI_STA);
  WiFi.begin(ssid.c_str(), pass.c_str());
  uint32_t t = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t < 20000) delay(100);
  if (WiFi.status() != WL_CONNECTED) return false;
  cfg.ssid = ssid; cfg.pass = pass; saveCfg();
  if (apMode) { WiFi.softAPdisconnect(true); WiFi.mode(WIFI_STA); apMode = false; }
  return true;
}
String improvUrl() { return "http://" + WiFi.localIP().toString() + "/"; }
String improvDeviceName() { return "Filamentor-Waage " + cfg.name; }

void loop() {
  static bool wasConnected = false;
  bool c = WiFi.status() == WL_CONNECTED;
  if (c && !wasConnected) {
    Serial.printf("WLAN ok, IP %s – Server %s\n", WiFi.localIP().toString().c_str(), cfg.server.c_str());
    if (apMode) { WiFi.softAPdisconnect(true); WiFi.mode(WIFI_STA); apMode = false; }   // Hotspot aus, sobald das WLAN steht
  }
  // WPS: nach Erfolg WLAN-Daten speichern, nach Fehler zurück zum Hotspot
  if (wpsState == 2 && c) {
    cfg.ssid = WiFi.SSID(); cfg.pass = WiFi.psk(); saveCfg();
    Serial.printf("WPS: verbunden mit %s – gespeichert\n", cfg.ssid.c_str());
    wpsState = 3; wpsAt = millis();
  }
  if (wpsState == 1 && millis() - wpsAt > 130000) { esp_wifi_wps_disable(); wpsState = -1; wpsAt = millis(); }
  if (wpsState == 2 && millis() - wpsAt > 30000) { wpsState = -1; wpsAt = millis(); }
  if (wpsState == -1 && millis() - wpsAt > 1500 && !c && !apMode) {
    if (cfg.ssid.isEmpty()) startAp(); else { WiFi.begin(cfg.ssid.c_str(), cfg.pass.c_str()); wifiStart = millis(); }
  }
  if ((wpsState == -1 || wpsState == 3) && millis() - wpsAt > 15000) wpsState = 0;
  if (wpsState != 1 && wpsState != 2 && !c && !apMode && !cfg.ssid.isEmpty() && millis() - wifiStart > 30000) startAp();   // WLAN weg: Hotspot zusätzlich
  web.handleClient();
  improv::poll();
  wasConnected = c;

  readScale();
  pollNfc();
  pollTouch();
  report();
  if (otaPending) runOta();
  drawOled();
  drawTft();
  delay(2);
}
