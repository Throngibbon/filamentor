// Improv-WLAN über USB (https://www.improv-wifi.com/serial/)
// Damit fragt der Webinstaller direkt nach dem Flashen nach dem WLAN.
// Das Hauptprogramm stellt bereit:
//   bool   improvConnect(const String &ssid, const String &pass)  – verbinden + speichern
//   String improvUrl()                                             – Adresse der Einrichtungsseite
//   String improvDeviceName()
#pragma once
#include <Arduino.h>
#include <WiFi.h>

bool improvConnect(const String &ssid, const String &pass);
String improvUrl();
String improvDeviceName();

namespace improv {
enum : uint8_t { TYPE_STATE = 0x01, TYPE_ERROR = 0x02, TYPE_RPC = 0x03, TYPE_RESULT = 0x04 };
enum : uint8_t { STATE_READY = 0x02, STATE_PROVISIONING = 0x03, STATE_PROVISIONED = 0x04 };
enum : uint8_t { ERR_NONE = 0x00, ERR_INVALID = 0x01, ERR_UNKNOWN_CMD = 0x02, ERR_CONNECT = 0x03 };
enum : uint8_t { CMD_WIFI = 0x01, CMD_STATE = 0x02, CMD_INFO = 0x03, CMD_SCAN = 0x04 };

static uint8_t buf[256];
static size_t pos = 0;

inline void send(uint8_t type, const uint8_t *data, size_t len) {
  uint8_t p[10 + 255];
  memcpy(p, "IMPROV", 6);
  p[6] = 1;            // Protokollversion
  p[7] = type;
  p[8] = (uint8_t)len;
  memcpy(p + 9, data, len);
  uint8_t sum = 0;
  for (size_t i = 0; i < 9 + len; i++) sum += p[i];
  p[9 + len] = sum;
  Serial.write(p, 10 + len);
  Serial.write('\n');
}

inline void sendState(uint8_t s) { send(TYPE_STATE, &s, 1); }
inline void sendError(uint8_t e) { send(TYPE_ERROR, &e, 1); }

// RPC-Ergebnis: Befehl, Gesamtlänge, dann Zeichenketten mit Längenbyte
inline void sendResult(uint8_t cmd, const String *strs, size_t n) {
  uint8_t d[255];
  size_t k = 2;
  for (size_t i = 0; i < n; i++) {
    size_t l = strs[i].length();
    if (k + 1 + l > sizeof d) break;
    d[k++] = (uint8_t)l;
    memcpy(d + k, strs[i].c_str(), l);
    k += l;
  }
  d[0] = cmd;
  d[1] = (uint8_t)(k - 2);
  send(TYPE_RESULT, d, k);
}

inline uint8_t currentState() { return WiFi.status() == WL_CONNECTED ? STATE_PROVISIONED : STATE_READY; }

inline void handle(const uint8_t *d, size_t len) {
  if (len < 2 || d[1] != len - 2) { sendError(ERR_INVALID); return; }
  uint8_t cmd = d[0];
  const uint8_t *pl = d + 2;
  size_t pll = d[1];
  switch (cmd) {
    case CMD_WIFI: {
      if (pll < 1) { sendError(ERR_INVALID); return; }
      size_t sl = pl[0];
      if (1 + sl + 1 > pll) { sendError(ERR_INVALID); return; }
      size_t pwl = pl[1 + sl];
      if (1 + sl + 1 + pwl > pll) { sendError(ERR_INVALID); return; }
      String ssid, pass;
      for (size_t i = 0; i < sl; i++) ssid += (char)pl[1 + i];
      for (size_t i = 0; i < pwl; i++) pass += (char)pl[2 + sl + i];
      sendState(STATE_PROVISIONING);
      if (improvConnect(ssid, pass)) {
        sendState(STATE_PROVISIONED);
        String u = improvUrl();
        sendResult(CMD_WIFI, &u, 1);
      } else {
        sendError(ERR_CONNECT);
        sendState(STATE_READY);
      }
      break;
    }
    case CMD_STATE: {
      uint8_t s = currentState();
      sendState(s);
      if (s == STATE_PROVISIONED) { String u = improvUrl(); sendResult(CMD_STATE, &u, 1); }
      break;
    }
    case CMD_INFO: {
      String info[4] = {"Filamentor", FW_VERSION, "ESP32", improvDeviceName()};
      sendResult(CMD_INFO, info, 4);
      break;
    }
    case CMD_SCAN: {
      int n = WiFi.scanNetworks();
      String sent = "\n";
      for (int i = 0, k = 0; i < n && k < 20; i++) {
        String ssid = WiFi.SSID(i);
        if (ssid.isEmpty() || sent.indexOf("\n" + ssid + "\n") >= 0) continue;   // versteckte und doppelte Netze weglassen
        sent += ssid + "\n"; k++;
        String r[3] = {ssid, String(WiFi.RSSI(i)), WiFi.encryptionType(i) == WIFI_AUTH_OPEN ? "NO" : "YES"};
        sendResult(CMD_SCAN, r, 3);
      }
      sendResult(CMD_SCAN, nullptr, 0);   // Ende der Liste
      WiFi.scanDelete();
      break;
    }
    default:
      sendError(ERR_UNKNOWN_CMD);
  }
}

// In loop() aufrufen: liest Bytes vom USB-Seriell-Port und erkennt Improv-Pakete
inline void poll() {
  static const char hdr[] = "IMPROV";
  while (Serial.available()) {
    int c = Serial.read();
    if (c < 0) break;
    if (pos < 6) {
      if (c == hdr[pos]) buf[pos++] = (uint8_t)c;
      else pos = (c == 'I') ? (buf[0] = 'I', 1) : 0;
      continue;
    }
    buf[pos++] = (uint8_t)c;
    if (pos == 7 && buf[6] != 1) { pos = 0; continue; }
    if (pos >= 9) {
      size_t len = buf[8];
      if (pos == 9 + len + 1) {
        uint8_t sum = 0;
        for (size_t i = 0; i < 9 + len; i++) sum += buf[i];
        if (sum == buf[9 + len]) {
          if (buf[7] == TYPE_RPC) handle(buf + 9, len);
        } else {
          sendError(ERR_INVALID);
        }
        pos = 0;
      }
    }
    if (pos >= sizeof buf) pos = 0;
  }
}
}  // namespace improv
