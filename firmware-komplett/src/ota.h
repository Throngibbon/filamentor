// Firmware-Update per WLAN (OTA) – zwei Wege:
//  1. Die Waage lädt eine Firmware vom Filamentor-Server (Befehl "ota" aus der App).
//  2. Upload einer .bin über die Einrichtungsseite der Waage (http://<IP>/ → Firmware-Update).
// Das Hauptprogramm stellt bereit:  void otaShow(int pct, const String &line)   (pct < 0 = Anzeige zurücksetzen)
#pragma once
#include <Arduino.h>
#include <HTTPClient.h>
#include <Update.h>
#include <string.h>

void otaShow(int pct, const String &line);

namespace ota {

// Lädt die Firmware von url (mit Geräte-Token) und installiert sie. MD5 wird geprüft.
inline bool fromUrl(const String &url, const String &token, const String &md5, String &err) {
  HTTPClient http;
  http.setTimeout(15000);
  if (!http.begin(url)) { err = "Ungültige Adresse"; return false; }
  if (token.length()) http.addHeader("X-Token", token);
  int code = http.GET();
  if (code != 200) { err = "Download fehlgeschlagen (HTTP " + String(code) + ")"; http.end(); return false; }
  int len = http.getSize();
  if (len <= 0) { err = "Unbekannte Dateigröße"; http.end(); return false; }
  if (!Update.begin(len)) { err = String("Kein Platz: ") + Update.errorString(); http.end(); return false; }
  if (md5.length() == 32) Update.setMD5(md5.c_str());
  WiFiClient *s = http.getStreamPtr();
  static uint8_t buf[1024];
  int got = 0, lastPct = -1;
  uint32_t lastData = millis();
  while (got < len) {
    size_t avail = s->available();
    if (avail) {
      int n = s->readBytes(buf, avail < sizeof buf ? avail : sizeof buf);
      if (n <= 0) continue;
      if (Update.write(buf, n) != (size_t)n) { err = String("Schreibfehler: ") + Update.errorString(); Update.abort(); http.end(); return false; }
      got += n;
      lastData = millis();
      int pct = (int)((int64_t)got * 100 / len);
      if (pct != lastPct) { lastPct = pct; otaShow(pct, String(got / 1024) + " / " + String(len / 1024) + " KB"); }
    } else {
      if (!s->connected()) break;
      if (millis() - lastData > 20000) { err = "Zeitüberschreitung beim Download"; Update.abort(); http.end(); return false; }
      delay(2);
    }
  }
  http.end();
  if (got != len) { err = "Download unvollständig"; Update.abort(); return false; }
  if (!Update.end()) { err = String("Prüfung fehlgeschlagen: ") + Update.errorString(); return false; }
  return true;
}

// Upload über WebServer (multipart). Nimmt firmware.bin oder das Komplett-Image aus dem Webinstaller:
// beginnt die Datei mit 0xFF (Komplett-Image ab Adresse 0), wird bis zur App bei 0x10000 übersprungen.
struct Upload {
  String err;
  bool started = false, ok = false, found = false;
  size_t off = 0, skip = 0, tailLen = 0;
  const char *need;      // Kennung, die in der Firmware stehen muss, z. B. "FILAMENTOR-FW:waage:"
  char tail[40];
  explicit Upload(const char *kennung) : need(kennung) {}

  void start() { err = ""; started = ok = found = false; off = skip = tailLen = 0; otaShow(0, "Empfange Firmware ..."); }
  // Sucht die Kennung auch über Blockgrenzen hinweg
  void scan(const uint8_t *d, size_t n) {
    size_t L = strlen(need);
    if (found || !n || L >= sizeof tail) return;
    uint8_t joint[2 * sizeof tail];
    size_t k = n < L ? n : L;
    memcpy(joint, tail, tailLen);
    memcpy(joint + tailLen, d, k);
    if (memmem(joint, tailLen + k, need, L) || memmem(d, n, need, L)) { found = true; return; }
    if (n >= L - 1) { memcpy(tail, d + n - (L - 1), L - 1); tailLen = L - 1; }
    else {
      size_t keep = tailLen + n > L - 1 ? L - 1 - n : tailLen;
      memmove(tail, tail + tailLen - keep, keep);
      memcpy(tail + keep, d, n);
      tailLen = keep + n;
    }
  }
  void write(const uint8_t *data, size_t n) {
    if (err.length() || !n) return;
    if (off == 0 && data[0] == 0xFF) skip = 0x10000;
    size_t s = 0;
    if (off < skip) s = (skip - off) < n ? (skip - off) : n;
    off += n;
    if (s >= n) return;
    if (!started) {
      if (!Update.begin(UPDATE_SIZE_UNKNOWN)) { err = String("Kein Platz: ") + Update.errorString(); return; }
      started = true;
    }
    scan(data + s, n - s);
    if (Update.write((uint8_t *)data + s, n - s) != n - s) {
      err = String(Update.errorString());
      if (err.indexOf("Magic") >= 0) err = "Das ist keine ESP32-Firmware (.bin)";
      Update.abort();
      return;
    }
    otaShow(0, String(off / 1024) + " KB empfangen");
  }
  void end() {
    if (err.length()) return;
    if (!started) { err = "Datei ist leer"; return; }
    if (!found) { Update.abort(); err = "Das ist nicht die passende Filamentor-Firmware für dieses Gerät"; return; }
    if (Update.end(true)) ok = true;
    else err = String("Prüfung fehlgeschlagen: ") + Update.errorString();
  }
  void aborted() { if (started) Update.abort(); err = "Upload abgebrochen"; }
};

}  // namespace ota
