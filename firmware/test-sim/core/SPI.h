#pragma once
#include "Arduino.h"
typedef uint8_t BitOrder;
#define SPI_MODE0 0
#define SPI_MODE1 1
#define SPI_MODE2 2
#define SPI_MODE3 3
class SPISettings { public: SPISettings() {} SPISettings(uint32_t, uint8_t, uint8_t) {} };
class SPIClass {
 public:
  void begin(int8_t a = -1, int8_t b = -1, int8_t c = -1, int8_t d = -1) { (void)a; (void)b; (void)c; (void)d; }
  void end() {}
  void beginTransaction(SPISettings) {}
  void endTransaction() {}
  uint8_t transfer(uint8_t) { return 0; }
  uint16_t transfer16(uint16_t) { return 0; }
  void transfer(void*, size_t) {}
  void setFrequency(uint32_t) {}
  void setDataMode(uint8_t) {}
  void setBitOrder(uint8_t) {}
  void write(uint8_t) {}
  void write16(uint16_t) {}
  void write32(uint32_t) {}
  void writeBytes(const uint8_t*, uint32_t) {}
  void writePixels(const void*, uint32_t) {}
};
extern SPIClass SPI;
