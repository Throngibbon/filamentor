// Nachbildung von Update.h (ESP32) für die Simulation: sammelt die Daten und prüft MD5 wie das Original
#pragma once
#include "Arduino.h"
#include <string>
#include <openssl/evp.h>
#define UPDATE_SIZE_UNKNOWN 0xFFFFFFFF
#define U_FLASH 0
class UpdateClass {
 public:
  std::string data, md5exp, err; size_t expected = 0; bool begun = false, done = false; int installs = 0;
  size_t maxSize = 0x1E0000;
  static std::string md5hex(const std::string& d) {
    unsigned char o[EVP_MAX_MD_SIZE]; unsigned int n = 0; EVP_Digest(d.data(), d.size(), o, &n, EVP_md5(), nullptr);
    char h[3]; std::string s; for (unsigned i = 0; i < n; i++) { snprintf(h, sizeof h, "%02x", o[i]); s += h; } return s;
  }
  bool begin(size_t size = UPDATE_SIZE_UNKNOWN, int = U_FLASH) {
    data.clear(); err.clear(); done = false; md5exp.clear();
    if (size != UPDATE_SIZE_UNKNOWN && size > maxSize) { err = "Not Enough Space"; return false; }
    expected = size; begun = true; return true;
  }
  bool setMD5(const char* m) { md5exp = m; return true; }
  size_t write(uint8_t* b, size_t n) {
    if (!begun) { if (err.empty()) err = "Not started"; return 0; }
    if (data.empty() && n && b[0] != 0xE9) { err = "Magic byte is wrong, not 0xE9"; begun = false; return 0; }
    if (data.size() + n > maxSize) { err = "Not Enough Space"; begun = false; return 0; }
    data.append((const char*)b, n); return n;
  }
  bool end(bool evenIfRemaining = false) {
    if (!begun) { if (err.empty()) err = "Not started"; return false; }
    begun = false;
    if (expected != UPDATE_SIZE_UNKNOWN && data.size() != expected && !evenIfRemaining) { err = "Premature end"; return false; }
    if (!md5exp.empty() && md5hex(data) != md5exp) { err = "MD5 Check Failed"; return false; }
    done = true; installs++; return true;
  }
  void abort() { begun = false; if (err.empty()) err = "Aborted"; }
  bool hasError() { return !err.empty(); }
  const char* errorString() { return err.c_str(); }
  bool isFinished() { return done; }
};
inline UpdateClass Update;
