#pragma once
#include "Arduino.h"
#include <map>
#include <memory>
#include <string>
namespace fsmock { std::map<std::string, std::string>& files(); }
class File : public Stream {
  std::string name, data; size_t pos = 0; bool wr = false, ok = false;
 public:
  File() {}
  File(const std::string& n, bool w) : name(n), wr(w), ok(true) { if (!w) data = fsmock::files()[n]; }
  operator bool() const { return ok; }
  size_t write(uint8_t c) override { data += (char)c; return 1; }
  size_t write(const uint8_t* b, size_t n) override { data.append((const char*)b, n); return n; }
  int available() override { return (int)(data.size() - pos); }
  int read() override { return pos < data.size() ? (uint8_t)data[pos++] : -1; }
  int peek() override { return pos < data.size() ? (uint8_t)data[pos] : -1; }
  void close() { if (ok && wr) fsmock::files()[name] = data; ok = false; }
  size_t size() const { return data.size(); }
};
class FSMock {
 public:
  bool begin(bool = false) { return true; }
  File open(const char* p, const char* mode = "r") { std::string m = mode; if (m == "r" && !fsmock::files().count(p)) return File(); return File(p, m != "r"); }
  bool exists(const char* p) { return fsmock::files().count(p) > 0; }
  bool remove(const char* p) { return fsmock::files().erase(p) > 0; }
  bool rename(const char* a, const char* b) { auto& f = fsmock::files(); if (!f.count(a)) return false; f[b] = f[a]; f.erase(a); return true; }
  size_t usedBytes() { size_t n = 0; for (auto& kv : fsmock::files()) n += kv.second.size(); return n; }
  size_t totalBytes() { return 1441792; }
};
