// Nachbildung der Arduino-String-Klasse (Verhalten wie arduino-esp32 für die genutzten Funktionen)
#pragma once
#include <string>
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <cctype>
class __FlashStringHelper;
class String {
  std::string s; bool valid = true;
 public:
  String() {}
  String(const char* c) { if (c) s = c; else valid = false; }
  String(const String& o) = default;
  String(String&&) = default;
  String(const __FlashStringHelper* f) : String(reinterpret_cast<const char*>(f)) {}
  explicit String(char c) { s = std::string(1, c); }
  explicit String(unsigned char v, unsigned char base = 10) { from(v, base); }
  explicit String(int v, unsigned char base = 10) { from(v, base); }
  explicit String(unsigned int v, unsigned char base = 10) { from(v, base); }
  explicit String(long v, unsigned char base = 10) { from(v, base); }
  explicit String(unsigned long v, unsigned char base = 10) { from(v, base); }
  explicit String(long long v, unsigned char base = 10) { from(v, base); }
  explicit String(unsigned long long v, unsigned char base = 10) { from(v, base); }
  explicit String(float v, unsigned int dec = 2) { char b[64]; snprintf(b, sizeof b, "%.*f", dec, v); s = b; }
  explicit String(double v, unsigned int dec = 2) { char b[64]; snprintf(b, sizeof b, "%.*f", dec, v); s = b; }
  template <class T> void from(T v, unsigned char base) {
    if (base == 10) { s = std::to_string(v); return; }
    char b[70]; char* p = b + 69; *p = 0; unsigned long long u = (unsigned long long)v;
    do { int d = u % base; *--p = d < 10 ? '0' + d : 'a' + d - 10; u /= base; } while (u);
    s = p;
  }
  String& operator=(const String&) = default;
  String& operator=(String&&) = default;
  String& operator=(const char* c) { if (c) { s = c; valid = true; } else { s.clear(); valid = false; } return *this; }
  typedef void (String::*StringIfHelperType)() const;
  void StringIfHelper() const {}
  operator StringIfHelperType() const { return valid ? &String::StringIfHelper : 0; }
  const char* c_str() const { return s.c_str(); }
  unsigned int length() const { return s.size(); }
  bool isEmpty() const { return s.empty(); }
  char operator[](unsigned int i) const { return i < s.size() ? s[i] : 0; }
  char& operator[](unsigned int i) { return s[i]; }
  char charAt(unsigned int i) const { return (*this)[i]; }
  bool reserve(unsigned int n) { s.reserve(n); return true; }
  bool concat(const char* c) { if (!c) return false; s += c; valid = true; return true; }
  bool concat(const String& o) { s += o.s; return true; }
  bool concat(char c) { s += c; return true; }
  bool concat(int v) { s += std::to_string(v); return true; }
  bool concat(unsigned int v) { s += std::to_string(v); return true; }
  bool concat(long v) { s += std::to_string(v); return true; }
  bool concat(unsigned long v) { s += std::to_string(v); return true; }
  bool concat(float v) { s += String(v).s; return true; }
  bool concat(double v) { s += String(v).s; return true; }
  template <class T> String& operator+=(const T& v) { concat(v); return *this; }
  bool equals(const String& o) const { return s == o.s; }
  bool equals(const char* c) const { return c ? s == c : s.empty(); }
  bool equalsIgnoreCase(const String& o) const {
    if (s.size() != o.s.size()) return false;
    for (size_t i = 0; i < s.size(); i++) if (tolower((unsigned char)s[i]) != tolower((unsigned char)o.s[i])) return false;
    return true;
  }
  bool operator==(const String& o) const { return s == o.s; }
  bool operator==(const char* c) const { return equals(c); }
  bool operator!=(const String& o) const { return s != o.s; }
  bool operator!=(const char* c) const { return !equals(c); }
  bool operator<(const String& o) const { return s < o.s; }
  bool startsWith(const String& p) const { return s.rfind(p.s, 0) == 0; }
  bool endsWith(const String& p) const { return s.size() >= p.s.size() && s.compare(s.size() - p.s.size(), p.s.size(), p.s) == 0; }
  int indexOf(char c, unsigned int from = 0) const { auto p = s.find(c, from); return p == std::string::npos ? -1 : (int)p; }
  int indexOf(const String& o, unsigned int from = 0) const { auto p = s.find(o.s, from); return p == std::string::npos ? -1 : (int)p; }
  String substring(unsigned int a) const { return a >= s.size() ? String("") : String(s.substr(a).c_str()); }
  String substring(unsigned int a, unsigned int b) const { if (a > b) std::swap(a, b); if (a >= s.size()) return String(""); return String(s.substr(a, b - a).c_str()); }
  void replace(char a, char b) { for (auto& c : s) if (c == a) c = b; }
  void replace(const String& a, const String& b) {
    if (a.s.empty()) { return; }
    size_t p = 0;
    while ((p = s.find(a.s, p)) != std::string::npos) { s.replace(p, a.s.size(), b.s); p += b.s.size(); }
  }
  void remove(unsigned int i) { if (i < s.size()) s.erase(i); }
  void remove(unsigned int i, unsigned int n) { if (i < s.size()) s.erase(i, n); }
  void toUpperCase() { for (auto& c : s) c = toupper((unsigned char)c); }
  void toLowerCase() { for (auto& c : s) c = tolower((unsigned char)c); }
  void trim() { size_t a = s.find_first_not_of(" \t\r\n"); size_t b = s.find_last_not_of(" \t\r\n"); s = a == std::string::npos ? "" : s.substr(a, b - a + 1); }
  long toInt() const { return atol(s.c_str()); }
  float toFloat() const { return atof(s.c_str()); }
  std::string& std() { return s; }
};
inline String operator+(const String& a, const String& b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, const char* b) { String r(a); r.concat(b); return r; }
inline String operator+(const char* a, const String& b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, char b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, int b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, unsigned int b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, long b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, unsigned long b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, float b) { String r(a); r.concat(b); return r; }
inline String operator+(const String& a, double b) { String r(a); r.concat(b); return r; }
inline bool operator==(const char* a, const String& b) { return b == a; }
