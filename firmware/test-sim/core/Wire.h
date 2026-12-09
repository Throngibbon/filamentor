#pragma once
#include "Arduino.h"
class TwoWire : public Stream {
 public:
  bool begin(int sda = -1, int scl = -1, uint32_t f = 0) { (void)sda; (void)scl; (void)f; return true; }
  void setClock(uint32_t) {}
  void beginTransmission(uint8_t) {}
  uint8_t endTransmission(bool stop = true) { (void)stop; return 0; }
  uint8_t requestFrom(uint8_t, size_t n, bool stop = true) { (void)stop; return (uint8_t)n; }
  size_t write(uint8_t) override { return 1; }
  using Print::write;
  int available() override { return 0; }
  int read() override { return 0; }
  int peek() override { return 0; }
  size_t setBufferSize(size_t s) { return s; }
};
extern TwoWire Wire;
