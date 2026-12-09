// Simulierte Wägezelle: sim_grams = tatsächliche Last
#pragma once
#include "Arduino.h"
extern float sim_grams; extern float sim_noise;
class HX711 {
  long off = 0; float sc = 1.0f; const long base = 84211; const float k = 412.7f;  // echter Rohwert je Gramm
  long rawNow() { return base + (long)(sim_grams * k + ((rand() % 2001) - 1000) / 1000.0f * sim_noise * k); }
 public:
  void begin(uint8_t, uint8_t, uint8_t = 128) {}
  bool is_ready() { return true; }
  long read() { return rawNow(); }
  long read_average(uint8_t t = 10) { long s = 0; for (int i = 0; i < t; i++) s += rawNow(); return s / t; }
  float get_units(uint8_t t = 1) { return (read_average(t) - off) / sc; }
  void tare(uint8_t t = 10) { off = read_average(t); }
  void set_scale(float s = 1.f) { sc = s; }
  float get_scale() { return sc; }
  void set_offset(long o = 0) { off = o; }
  long get_offset() { return off; }
};
