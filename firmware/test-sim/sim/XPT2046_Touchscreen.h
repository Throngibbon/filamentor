// Nachbildung des XPT2046-Touchcontrollers für die Simulation.
// Simulierte Hardware: Achsen vertauscht und eine Achse gespiegelt (wie bei vielen 2,8″-Modulen).
#pragma once
#include "Arduino.h"
#include "SPI.h"
#include <functional>
class TS_Point {
 public:
  TS_Point() : x(0), y(0), z(0) {}
  TS_Point(int16_t a, int16_t b, int16_t c) : x(a), y(b), z(c) {}
  int16_t x, y, z;
};
struct SimTouch {
  bool present = true;                              // Controller angeschlossen?
  std::function<bool(int&, int&)> provider;         // liefert Bildschirmpunkt, solange gedrückt
};
inline SimTouch simTouch;
class XPT2046_Touchscreen {
 public:
  XPT2046_Touchscreen(uint8_t, uint8_t = 255) {}
  bool begin() { return true; }
  bool begin(SPIClass&) { return true; }
  void setRotation(uint8_t) {}
  bool touched() { if (!simTouch.present) return true; int a, b; return cur(a, b); }
  TS_Point getPoint() {
    if (!simTouch.present) return TS_Point(4095, 4095, 4095);
    int sx, sy;
    if (!cur(sx, sy)) return TS_Point(0, 0, 0);
    int16_t rx = 3850 - sy * 3500 / 240 + (rand() % 31 - 15);
    int16_t ry = 260 + sx * 3550 / 320 + (rand() % 31 - 15);
    return TS_Point(rx, ry, 1500);
  }
 private:
  bool cur(int& sx, int& sy) { return simTouch.provider ? simTouch.provider(sx, sy) : false; }
};
