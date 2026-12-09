// Simuliertes ILI9341: Zeichenfläche im Speicher (echter Adafruit-GFX-Code zeichnet)
#pragma once
#include "Adafruit_GFX.h"
class Adafruit_ILI9341 : public GFXcanvas16 {
 public:
  Adafruit_ILI9341(int8_t, int8_t, int8_t = -1) : GFXcanvas16(240, 320) {}
  void begin(uint32_t = 0) {}
};
