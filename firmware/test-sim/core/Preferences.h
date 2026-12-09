#pragma once
#include "Arduino.h"
#include <map>
#include <string>
#include <cstring>
#include <algorithm>
class Preferences {
  static std::map<std::string, std::string>& m() { static std::map<std::string, std::string> x; return x; }
 public:
  bool begin(const char*, bool = false) { return true; }
  void end() {}
  bool getBool(const char* k, bool d = false) { auto i = m().find(k); return i == m().end() ? d : i->second == "1"; }
  size_t putBool(const char* k, bool v) { m()[k] = v ? "1" : "0"; return 1; }
  float getFloat(const char* k, float d = 0) { auto i = m().find(k); return i == m().end() ? d : atof(i->second.c_str()); }
  size_t putFloat(const char* k, float v) { m()[k] = std::to_string(v); return 4; }
  long getLong(const char* k, long d = 0) { auto i = m().find(k); return i == m().end() ? d : atol(i->second.c_str()); }
  size_t putLong(const char* k, long v) { m()[k] = std::to_string(v); return 4; }
  int getInt(const char* k, int d = 0) { return (int)getLong(k, d); }
  size_t putInt(const char* k, int v) { return putLong(k, v); }
  String getString(const char* k, const String& d = String()) { auto i = m().find(k); return i == m().end() ? d : String(i->second.c_str()); }
  size_t putString(const char* k, const String& v) { m()[k] = v.c_str(); return v.length(); }
  size_t putBytes(const char* k, const void* v, size_t n) { m()[k] = std::string((const char*)v, n); return n; }
  size_t getBytes(const char* k, void* buf, size_t n) { auto i = m().find(k); if (i == m().end()) return 0; size_t c = std::min(n, i->second.size()); memcpy(buf, i->second.data(), c); return c; }
  bool remove(const char* k) { return m().erase(k) > 0; }
};
