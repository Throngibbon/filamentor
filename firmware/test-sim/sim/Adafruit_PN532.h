// Simulierter PN532 mit NTAG215-Tag im Speicher
#pragma once
#include "Arduino.h"
#include "Wire.h"
#define PN532_MIFARE_ISO14443A 0x00
struct SimTag { bool present = false; uint8_t uid[7] = {0x04, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0x01}; uint8_t uidLen = 7; uint8_t mem[540] = {0}; int writes = 0; bool flaky = false; };
extern SimTag sim_tag;
class Adafruit_PN532 {
 public:
  Adafruit_PN532(uint8_t, uint8_t, TwoWire* = &Wire) {}
  bool begin() { return true; }
  uint32_t getFirmwareVersion() { return 0x32010607; }
  bool SAMConfig() { return true; }
  bool readPassiveTargetID(uint8_t, uint8_t* uid, uint8_t* len, uint16_t = 0) {
    if (!sim_tag.present) return false;
    memcpy(uid, sim_tag.uid, sim_tag.uidLen); *len = sim_tag.uidLen; return true;
  }
  uint8_t ntag2xx_ReadPage(uint8_t page, uint8_t* buf) {
    if (!sim_tag.present || page > 134) return 0;
    if (sim_tag.flaky) { sim_tag.flaky = false; return 0; }   // erster Leseversuch scheitert
    memcpy(buf, sim_tag.mem + page * 4, 4); return 1;
  }
  uint8_t ntag2xx_WritePage(uint8_t page, uint8_t* data) {
    if (!sim_tag.present || page < 4 || page > 129) return 0;
    memcpy(sim_tag.mem + page * 4, data, 4); sim_tag.writes++; return 1;
  }
};
