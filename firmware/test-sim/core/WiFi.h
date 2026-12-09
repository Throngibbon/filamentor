#pragma once
#include "Arduino.h"
#include "IPAddress.h"
#include <string>
enum { WL_IDLE_STATUS = 0, WL_CONNECTED = 3, WL_DISCONNECTED = 6 };
enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP = 2, WIFI_AP_STA = 3 };
enum { WIFI_AUTH_OPEN = 0, WIFI_AUTH_WPA2_PSK = 3 };
struct WiFiClass {
  int st = WL_CONNECTED;
  int status() { return st; }
  bool mode(int) { return true; }
  bool setHostname(const char*) { return true; }
  bool setAutoReconnect(bool) { return true; }
  int begin(const char* s, const char* p = nullptr) { return begin(String(s), String(p ? p : "")); }
  IPAddress localIP() { return IPAddress(192, 168, 1, 77); }
  IPAddress softAPIP() { return IPAddress(192, 168, 4, 1); }
  bool softAP(const char*, const char* = nullptr) { return true; }
  bool softAPdisconnect(bool = false) { return true; }
  // Simulierte Umgebung
  std::string goodSsid = "Heimnetz", goodPass = "geheim123";
  int begin(const String& s, const String& p) { st = (goodSsid == s.c_str() && goodPass == p.c_str()) ? WL_CONNECTED : WL_DISCONNECTED; return st; }
  int scanNetworks() { return 2; }
  String SSID(int i) { return String(i ? "Nachbar" : "Heimnetz"); }
  int32_t RSSI(int i) { return i ? -80 : -52; }
  int rssiNow = -52;                 // Testhilfe: aktuelle Signalstärke
  int8_t RSSI() { return (int8_t)rssiNow; }
  int encryptionType(int i) { return i ? WIFI_AUTH_OPEN : WIFI_AUTH_WPA2_PSK; }
  void scanDelete() {}
};
extern WiFiClass WiFi;
