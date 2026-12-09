// Nachbildung des Arduino/ESP32-Kerns für Tests auf dem Rechner
#pragma once
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <cctype>
#include <algorithm>
#include <initializer_list>
#include "WString.h"
#include <string>
using std::min; using std::max;
typedef uint8_t byte; typedef bool boolean;
#define PROGMEM
#define PGM_P const char*
#define PSTR(s) (s)
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define pgm_read_byte(a) (*(const uint8_t*)(a))
#define pgm_read_word(a) (*(const uint16_t*)(a))
#define pgm_read_dword(a) (*(const uint32_t*)(a))
#define pgm_read_ptr(a) (*(void* const*)(a))
#define strlen_P strlen
#define strcpy_P strcpy
#define memcpy_P memcpy
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LSBFIRST 0
#define MSBFIRST 1
#ifndef PI
#define PI 3.14159265358979323846
#endif
#define DEG_TO_RAD 0.017453292519943295
#define radians(d) ((d) * DEG_TO_RAD)
#define constrain(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
#define _BV(b) (1UL << (b))
#define bitRead(v, b) (((v) >> (b)) & 1)
// Simulierte Zeit
extern uint64_t sim_ms;
inline unsigned long millis() { return (unsigned long)sim_ms; }
inline unsigned long micros() { return (unsigned long)(sim_ms * 1000); }
void sim_on_delay(unsigned long ms);
inline void delay(unsigned long ms) { sim_on_delay(ms); }
inline void delayMicroseconds(unsigned int) {}
inline void yield() {}
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline int digitalRead(int) { return 0; }
inline uint8_t shiftIn(int, int, int) { return 0; }
inline uint32_t esp_random() { return (uint32_t)rand() * 2654435761u; }
class Print {
 public:
  virtual ~Print() {}
  virtual size_t write(uint8_t c) = 0;
  virtual size_t write(const uint8_t* b, size_t n) { size_t k = 0; while (n--) k += write(*b++); return k; }
  size_t write(const char* s) { return s ? write((const uint8_t*)s, strlen(s)) : 0; }
  size_t write(const char* s, size_t n) { return write((const uint8_t*)s, n); }
  size_t print(const char* s) { return write(s); }
  size_t print(const __FlashStringHelper* s) { return write(reinterpret_cast<const char*>(s)); }
  size_t print(const String& s) { return write(s.c_str()); }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(int v, int base = 10) { return print(String(v, base)); }
  size_t print(unsigned v, int base = 10) { return print(String(v, base)); }
  size_t print(long v, int base = 10) { return print(String(v, base)); }
  size_t print(unsigned long v, int base = 10) { return print(String(v, base)); }
  size_t print(double v, int dec = 2) { return print(String(v, dec)); }
  size_t println() { return write("\r\n"); }
  template <class T> size_t println(const T& v) { size_t n = print(v); return n + println(); }
  size_t printf(const char* fmt, ...) __attribute__((format(printf, 2, 3))) {
    char b[512]; va_list a; va_start(a, fmt); int n = vsnprintf(b, sizeof b, fmt, a); va_end(a); write(b); return n;
  }
  virtual void flush() {}
};
class Printable { public: virtual ~Printable() {} virtual size_t printTo(Print& p) const = 0; };
class Stream : public Print {
 public:
  unsigned long _timeout = 1000;
  virtual int available() = 0;
  virtual int read() = 0;
  virtual int peek() = 0;
  void setTimeout(unsigned long t) { _timeout = t; }
  size_t readBytes(char* b, size_t n) { size_t k = 0; while (k < n) { int c = read(); if (c < 0) break; b[k++] = (char)c; } return k; }
  size_t readBytes(uint8_t* b, size_t n) { return readBytes((char*)b, n); }
};
class HardwareSerial : public Stream {
 public:
  bool quiet = false;
  std::string in, out;            // Testhilfen: Eingabe für die Firmware, aufgezeichnete Ausgabe
  void begin(unsigned long) {}
  size_t write(uint8_t c) override { out += (char)c; if (!quiet) fputc(c, stdout); return 1; }
  using Print::write;
  int available() override { return (int)in.size(); }
  int read() override { if (in.empty()) return -1; int c = (uint8_t)in[0]; in.erase(0, 1); return c; }
  int peek() override { return in.empty() ? -1 : (uint8_t)in[0]; }
};
extern HardwareSerial Serial;
struct EspClass { int restarts = 0; uint32_t getFreeHeap() { return 200000; } void restart() { restarts++; } };
extern EspClass ESP;

#include <ctime>
inline void configTzTime(const char*, const char*, const char* = nullptr, const char* = nullptr) {}
