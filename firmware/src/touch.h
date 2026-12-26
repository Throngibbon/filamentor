// Touch des 2,8″-Displays (XPT2046, resistiv) – Tara-Knopf auf dem Display.
// Beim ersten Start wird der Touch eingerichtet (dreimal aufs Kreuz tippen).
// Neu einrichten: Einrichtungsseite der Waage → „Touch neu einrichten“.
// (Das frühere „6 Sekunden drücken“ ist entfallen: drückt der Gehäuserahmen auf den Touch, startete es sich ständig selbst.)
#pragma once
#if USE_TFT && USE_TOUCH
#include <XPT2046_Touchscreen.h>

XPT2046_Touchscreen ts(TOUCH_CS);
bool touchOk = false;                 // Touch-Controller angeschlossen und plausibel
struct TouchCal { int16_t ax0, ax1, ay0, ay1; uint8_t swap, valid; } tcal = {0, 0, 0, 0, 0, 0};
int calTx = -1, calTy = -1;           // aktuelles Ziel der Einrichtung

static bool extreme(int16_t v) { return v <= 0 || v >= 4095; }

// Rohwerte lesen; ein nicht angeschlossener Controller liefert „gedrückt“ mit Werten am Anschlag
#define TOUCH_Z_MIN 700               // Mindestdruck; darunter sind es meist Störungen (Standard der Bibliothek: 400)
bool rawTouch(int16_t &x, int16_t &y) {
  if (!ts.touched()) return false;
  TS_Point p = ts.getPoint();
  if (p.z < TOUCH_Z_MIN) return false;
  if (extreme(p.x) && extreme(p.y)) return false;
  x = p.x; y = p.y;
  return true;
}

bool toScreen(int16_t rx, int16_t ry, int &sx, int &sy) {
  if (!tcal.valid) return false;
  int16_t a = tcal.swap ? ry : rx, b = tcal.swap ? rx : ry;
  sx = 20 + (long)(a - tcal.ax0) * 280 / (tcal.ax1 - tcal.ax0);
  sy = 20 + (long)(b - tcal.ay0) * 200 / (tcal.ay1 - tcal.ay0);
  return true;
}

static void calScreen(int tx, int ty, int step) {
  tft.fillScreen(C_BG);
  tftText(&FreeSansBold12pt7b, 70, 105, C_INK, "Touch einrichten");
  tftText(&FreeSans9pt7b, 70, 132, C_MUTE, "Tippe genau auf das Kreuz");
  tftText(&FreeSans9pt7b, 70, 156, C_ACC, String(step) + " von 3");
  tft.drawFastHLine(tx - 12, ty, 25, C_ACC);
  tft.drawFastVLine(tx, ty - 12, 25, C_ACC);
  tft.drawCircle(tx, ty, 7, C_INK);
}

// Wartet auf einen Tipp auf das Kreuz und mittelt die Rohwerte
static bool waitTap(int tx, int ty, int step, uint32_t timeoutMs, int16_t &rx, int16_t &ry, bool &timedOut) {
  calTx = tx; calTy = ty; timedOut = false;
  calScreen(tx, ty, step);
  int16_t x, y;
  uint32_t t0 = millis();
  while (rawTouch(x, y) && millis() - t0 < 5000) delay(10);      // erst loslassen
  long sx = 0, sy = 0; int n = 0;
  t0 = millis();
  while (n < 12) {
    if (rawTouch(x, y)) { sx += x; sy += y; n++; }
    else if (n > 0) break;                                         // zu kurz getippt
    if (millis() - t0 > timeoutMs) { timedOut = (n == 0); break; }
    delay(15);
  }
  if (n < 4) return false;
  rx = sx / n; ry = sy / n;
  tft.fillCircle(tx, ty, 9, C_OK);
  t0 = millis();
  while (rawTouch(x, y) && millis() - t0 < 3000) delay(10);
  delay(250);
  return true;
}

bool calibrateTouch() {
  int16_t x1, y1, x2, y2, x3, y3;
  bool timedOut = false;
  bool ok = waitTap(20, 20, 1, 20000, x1, y1, timedOut) && waitTap(300, 20, 2, 20000, x2, y2, timedOut) &&
            waitTap(20, 220, 3, 20000, x3, y3, timedOut);
  calTx = calTy = -1;
  if (ok) {
    TouchCal c;
    c.swap = abs(y2 - y1) > abs(x2 - x1);   // ändert sich beim Schritt nach rechts der y-Rohwert, sind die Achsen vertauscht
    c.ax0 = c.swap ? y1 : x1; c.ax1 = c.swap ? y2 : x2;
    c.ay0 = c.swap ? x1 : y1; c.ay1 = c.swap ? x3 : y3;
    c.valid = abs(c.ax1 - c.ax0) > 400 && abs(c.ay1 - c.ay0) > 400;
    ok = c.valid;
    if (ok) { tcal = c; prefs.putBytes("tcal", &tcal, sizeof tcal); prefs.putBool("tskip", false); }
  } else if (timedOut) {
    prefs.putBool("tskip", true);            // niemand hat getippt: beim nächsten Start nicht erneut fragen
  }
  tft.fillScreen(C_BG);
  tftText(&FreeSansBold12pt7b, 40, 115, ok ? C_OK : C_ACC, ok ? "Touch eingerichtet" : "Touch nicht eingerichtet");
  if (!ok) tftText(&FreeSans9pt7b, 40, 142, C_MUTE, "Spaeter: Einrichtungsseite der Waage");
  delay(1200);
  tftReset();
  Serial.println(ok ? "Touch eingerichtet" : "Touch nicht eingerichtet");
  return ok;
}

void touchBegin() {
  if (cfg.touchOff) { Serial.println("Touch: abgeschaltet (Einrichtungsseite)"); return; }
  ts.begin();
  int stuck = 0;
  for (int i = 0; i < 5; i++) {                // nicht angeschlossen? Dann meldet er dauerhaft Werte am Anschlag
    if (ts.touched()) { TS_Point p = ts.getPoint(); if (extreme(p.x) && extreme(p.y)) stuck++; }
    delay(5);
  }
  if (stuck >= 3) { Serial.println("Touch: kein Touch-Controller erkannt"); return; }
  touchOk = true;
  if (prefs.getBytes("tcal", &tcal, sizeof tcal) != sizeof tcal) tcal.valid = 0;
  if (!tcal.valid && !prefs.getBool("tskip", false)) calibrateTouch();
}

bool touchActive() { return touchOk && tcal.valid; }

// Tara erst beim Loslassen und nur bei einem kurzen Tipp (60 ms bis 1,5 s).
// Bleibt der Touch länger als 3 s „gedrückt“, ist es eine Störung (z. B. Rahmen drückt aufs Display):
// dann wird er ignoriert, bis er wieder frei ist.
bool touchStuck = false;
void pollTouch() {
  if (!touchOk) return;
  static uint32_t last = 0, downAt = 0;
  static bool down = false, onTare = false, onWps = false;
  static int upCount = 0;
  if (touchCalReq) { touchCalReq = false; down = false; calibrateTouch(); return; }
  if (millis() - last < 30) return;
  last = millis();
  int16_t rx, ry;
  bool t = rawTouch(rx, ry);
  if (t) {
    upCount = 0;
    if (!down) {
      down = true; downAt = millis();
      int sx, sy;
      bool in = toScreen(rx, ry, sx, sy);
      onTare = in && sx >= TB_X - 10 && sx <= TB_X + TB_W + 10 && sy >= TB_Y - 10 && sy <= TB_Y + TB_H + 10;
      onWps = in && (apMode || wpsState == -1) && sx >= WPS_X - 8 && sx <= WPS_X + WPS_W + 8 && sy >= WPS_Y - 8 && sy <= WPS_Y + WPS_H + 8;
    } else if (!touchStuck && millis() - downAt > 3000) {
      touchStuck = true;
      Serial.println("Touch: Dauerdruck erkannt - wird ignoriert (drueckt der Rahmen aufs Display?)");
    }
  } else if (down && ++upCount >= 3) {
    uint32_t held = millis() - downAt;
    if (onWps && !touchStuck && held >= 60 && held <= 1500) wpsStart();
    else if (onTare && !touchStuck && held >= 60 && held <= 1500) touchTare();
    down = false; onTare = false; onWps = false; touchStuck = false;
  }
}
#else
inline void touchBegin() {}
inline void pollTouch() {}
inline bool touchActive() { return false; }
#endif
