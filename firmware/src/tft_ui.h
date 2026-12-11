// Filamentor – Anzeige auf dem 2,8″-TFT (ILI9341, 320x240) im Filamentor-Look.
// Wird von main.cpp eingebunden; nutzt dessen globale Variablen.
#pragma once
#if USE_TFT
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ILI9341.h>
#include <Fonts/FreeSans9pt7b.h>
#include <Fonts/FreeSansBold12pt7b.h>
#include <Fonts/FreeSansBold18pt7b.h>
#include <Fonts/FreeSansBold24pt7b.h>

Adafruit_ILI9341 tft(TFT_CS, TFT_DC, TFT_RST);
GFXcanvas16 *wCanvas = nullptr;            // flimmerfreie Gewichtsanzeige

static inline uint16_t rgb(uint8_t r, uint8_t g, uint8_t b) { return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3); }
const uint16_t C_BG = rgb(13, 14, 16), C_CARD = rgb(21, 23, 26), C_LINE = rgb(38, 41, 46), C_INK = rgb(237, 233, 225),
               C_MUTE = rgb(167, 171, 179), C_ACC = rgb(255, 77, 26), C_OK = rgb(61, 220, 132), C_TRACK = rgb(36, 38, 43);

uint16_t hex565(const String &h) {
  if (h.length() < 7) return C_MUTE;
  long v = strtol(h.c_str() + 1, nullptr, 16);
  return rgb((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF);
}

// Ring (Spulen-Emblem / Füllstand): von oben im Uhrzeigersinn
void tftRing(int cx, int cy, int ro, int ri, int pct, uint16_t col, uint16_t track) {
  for (int a = 0; a < 360; a += 3) {
    float a0 = radians(a - 90), a1 = radians(a + 3 - 90);
    uint16_t c = (a < pct * 36 / 10) ? col : track;
    int x0 = cx + ro * cos(a0), y0 = cy + ro * sin(a0), x1 = cx + ro * cos(a1), y1 = cy + ro * sin(a1);
    int x2 = cx + ri * cos(a1), y2 = cy + ri * sin(a1), x3 = cx + ri * cos(a0), y3 = cy + ri * sin(a0);
    tft.fillTriangle(x0, y0, x1, y1, x2, y2, c);
    tft.fillTriangle(x0, y0, x2, y2, x3, y3, c);
  }
}

// Die Adafruit-Schriften kennen nur ASCII: Umlaute umschreiben
String ascii(const String &s) {
  String t = s;
  const char *from[] = {"ä", "ö", "ü", "Ä", "Ö", "Ü", "ß", "–", "—", "·", "°", "…"};
  const char *to[] = {"ae", "oe", "ue", "Ae", "Oe", "Ue", "ss", "-", "-", "-", "", ".."};
  for (int i = 0; i < 12; i++) t.replace(from[i], to[i]);
  String o;
  for (unsigned i = 0; i < t.length(); i++) if ((uint8_t)t[i] < 128) o += t[i];
  return o;
}

void tftText(const GFXfont *f, int x, int y, uint16_t col, const String &s, int maxW = 0) {
  tft.setFont(f);
  tft.setTextColor(col);
  String t = ascii(s);
  if (maxW > 0) {
    int16_t bx, by; uint16_t bw, bh;
    tft.getTextBounds(t, 0, 0, &bx, &by, &bw, &bh);
    if (bw > maxW) {                       // zu breit: Zeichen für Zeichen kürzen und ".." anhängen
      String base = t;
      while (base.length() > 1) {
        base.remove(base.length() - 1);
        String c = base + "..";
        tft.getTextBounds(c, 0, 0, &bx, &by, &bw, &bh);
        if (bw <= maxW) break;
      }
      t = base + "..";
    }
  }
  tft.setCursor(x, y);
  tft.print(t);
}

void tftSplash() {
  tft.fillScreen(C_BG);
  tftRing(160, 92, 54, 34, 75, C_ACC, C_TRACK);
  tft.fillCircle(160, 92, 18, C_INK);
  tft.fillCircle(160, 92, 6, C_BG);
  tft.fillRect(214, 89, 16, 6, C_ACC);
  tft.setFont(&FreeSansBold18pt7b);
  int16_t bx, by; uint16_t bw, bh;
  tft.getTextBounds("FILAMENTOR", 0, 0, &bx, &by, &bw, &bh);
  tftText(&FreeSansBold18pt7b, (320 - bw) / 2, 200, C_INK, "FILAMENTOR");
  tftText(&FreeSans9pt7b, 104, 226, C_MUTE, "Wiegt. Erkennt. Bucht ab.");
}

void tftBegin() {
  tft.begin(TFT_SPI_HZ);
  tft.setRotation(cfg.rot);
  tft.setTextWrap(false);                  // sonst springt zu langer Text an den linken Rand
  tftSplash();
  delay(1500);
  wCanvas = new GFXcanvas16(320, 66);
  wCanvas->setTextWrap(false);
}

String lastHeader, lastSpoolSig, lastFooter, lastWeight;

bool touchActive();
// Tara-Knopf auf dem Display (Bildschirmkoordinaten, Querformat)
const int TB_X = 30, TB_Y = 46, TB_W = 76, TB_H = 44;
// Alles neu zeichnen (nach Update- oder Touch-Bildschirm)
void tftReset() {
  lastHeader = lastSpoolSig = lastFooter = lastWeight = "";
  tft.fillScreen(C_BG);
}

// WLAN-Stärke in Balken (0–4), geglättet und mit etwas Hysterese, damit die Anzeige nicht flackert
int wifiBars() {
  static float avg = -100;
  static int bars = 0;
  if (WiFi.status() != WL_CONNECTED) { avg = -100; bars = 0; return 0; }
  int r = WiFi.RSSI();
  if (r >= 0 || r < -110) return bars;                   // ungültiger Messwert
  avg = avg <= -100 ? r : avg * 0.8f + r * 0.2f;
  const float lim[4] = {-85, -75, -67, -58};             // ab hier 1, 2, 3, 4 Balken
  int n = 0;
  for (int i = 0; i < 4; i++) if (avg >= lim[i]) n = i + 1;
  if (n > bars && avg >= lim[n - 1] + 2) bars = n;       // hoch erst mit 2 dB Abstand
  else if (n < bars) bars = n;
  return bars;
}

// WLAN-Symbol: vier Balken, rechts unten bei (x, y)
void tftWifi(int x, int y, int bars, bool connected) {
  for (int i = 0; i < 4; i++) {
    int h = 4 + i * 4, bx = x + i * 6;
    uint16_t c = !connected ? C_TRACK : (i < bars ? (bars <= 1 ? C_ACC : C_INK) : C_TRACK);
    tft.fillRect(bx, y - h, 4, h, c);
  }
  if (!connected) {                                        // getrennt: kleines Kreuz über den Balken
    tft.drawLine(x + 12, y - 15, x + 21, y - 6, C_ACC);
    tft.drawLine(x + 13, y - 15, x + 22, y - 6, C_ACC);
    tft.drawLine(x + 21, y - 15, x + 12, y - 6, C_ACC);
    tft.drawLine(x + 22, y - 15, x + 13, y - 6, C_ACC);
  }
}

void tftHeader(bool force) {
  // kurze Texte: rechts neben „FILAMENTOR“ ist nur Platz für etwa 100 Pixel
  String st = apMode ? "Hotspot" : WiFi.status() != WL_CONNECTED ? "kein WLAN" : !cfgComplete() ? "einrichten" : (online ? "online" : "offline");
  bool conn = WiFi.status() == WL_CONNECTED;
  int bars = wifiBars();
  String sig = st + "|" + String(conn ? bars : -1);
  if (!force && sig == lastHeader) return;
  lastHeader = sig;
  tft.fillRect(0, 0, 320, 32, C_BG);
  tftText(&FreeSansBold12pt7b, 10, 23, C_INK, "FILAMENTOR");
  tftWifi(288, 23, bars, conn);                          // WLAN-Symbol ganz rechts
  uint16_t dot = st == "online" ? C_OK : C_ACC;
  tft.setFont(&FreeSans9pt7b);
  int16_t bx, by; uint16_t bw, bh;
  tft.getTextBounds(ascii(st), 0, 0, &bx, &by, &bw, &bh);
  tftText(&FreeSans9pt7b, 280 - bw, 21, C_MUTE, st);
  tft.fillCircle(280 - bw - 10, 16, 4, dot);
  tft.drawFastHLine(0, 32, 320, C_LINE);
}

void tftWeight() {
  char buf[16];
  float shown = fabsf(weight) < 0.05f ? 0.0f : weight;      // kein "-0,0"
  if (calibrated) snprintf(buf, sizeof buf, "%.1f", shown); else snprintf(buf, sizeof buf, "----");
  String w = String(buf);
  w.replace(".", ",");
  bool btn = touchActive();
  String sig = w + (stable ? "S" : "-") + (btn ? (taraBusy ? "T" : "B") : "");
  if (sig == lastWeight || !wCanvas) return;
  lastWeight = sig;
  GFXcanvas16 &c = *wCanvas;
  c.fillScreen(C_BG);
  c.setFont(&FreeSansBold24pt7b);
  c.setTextColor(C_INK);
  int16_t bx, by; uint16_t bw, bh;
  c.getTextBounds(w, 0, 0, &bx, &by, &bw, &bh);
  int x = 270 - bw;
  if (btn && x < TB_X + TB_W + 8) {          // lange Zahl: kleinere Schrift, damit der Tara-Knopf frei bleibt
    c.setFont(&FreeSansBold18pt7b);
    c.getTextBounds(w, 0, 0, &bx, &by, &bw, &bh);
    x = 270 - bw;
  }
  c.setCursor(x, 52);
  c.print(w);
  c.setFont(&FreeSansBold18pt7b);
  c.setTextColor(C_MUTE);
  c.setCursor(280, 52);
  c.print("g");
  c.fillCircle(16, 34, 6, stable ? C_OK : C_TRACK);
  if (btn) {                                  // Tara-Knopf (Canvas beginnt bei y = 36)
    c.fillRoundRect(TB_X, TB_Y - 36, TB_W, TB_H, 10, taraBusy ? C_ACC : C_CARD);
    c.drawRoundRect(TB_X, TB_Y - 36, TB_W, TB_H, 10, taraBusy ? C_ACC : C_LINE);
    c.setFont(&FreeSansBold12pt7b);
    c.setTextColor(taraBusy ? C_BG : C_INK);
    c.getTextBounds("TARA", 0, 0, &bx, &by, &bw, &bh);
    c.setCursor(TB_X + (TB_W - bw) / 2 - bx, TB_Y - 36 + (TB_H + bh) / 2 - 1);
    c.print("TARA");
  }
  if (!calibrated) {
    c.setFont(&FreeSans9pt7b);
    c.setTextColor(C_ACC);
    c.setCursor(btn ? TB_X : 32, btn ? 64 : 40);
    c.print("kalibrieren");
  }
  tft.drawRGBBitmap(0, 36, c.getBuffer(), 320, 66);
}

void tftSpool() {
  String sig = writeCmdId + "|" + curUid + "|";
  sig += (weight >= MIN_SPOOL_WEIGHT_G) ? "L|" : "E|";
  if (haveSpool) sig += srvBrand + "|" + srvName + "|" + String(srvRemaining) + "|" + srvHex + "|" + String(srvPct) + (srvBooked ? "|B" : "|-");
  if (sig == lastSpoolSig) return;
  lastSpoolSig = sig;
  tft.fillRect(0, 104, 320, 112, C_BG);
  tft.drawFastHLine(10, 106, 300, C_LINE);
  if (!writeCmdId.isEmpty()) {
    tftRing(58, 160, 40, 28, 100, C_ACC, C_TRACK);
    tftText(&FreeSansBold12pt7b, 116, 152, C_INK, "Tag beschreiben", 200);
    tftText(&FreeSans9pt7b, 116, 178, C_MUTE, "ans NFC-Feld halten", 200);
  } else if (haveSpool && !curUid.isEmpty()) {
    tftRing(58, 160, 42, 28, srvPct, hex565(srvHex), C_TRACK);
    tft.fillCircle(58, 160, 6, C_ACC);
    tftText(&FreeSans9pt7b, 116, 132, C_MUTE, srvBrand, 196);
    tftText(&FreeSansBold12pt7b, 116, 158, C_INK, srvName, 196);
    tftText(&FreeSansBold18pt7b, 116, 198, srvBooked ? C_ACC : C_INK, String(srvRemaining) + " g");
    if (weight < MIN_SPOOL_WEIGHT_G) tftText(&FreeSans9pt7b, 222, 198, C_ACC, "auflegen!");
    else if (srvBooked) tftText(&FreeSans9pt7b, 238, 198, C_ACC, "gebucht");
  } else if (!curUid.isEmpty()) {
    tftRing(58, 160, 40, 28, 0, C_ACC, C_TRACK);
    tftText(&FreeSansBold12pt7b, 116, 152, C_INK, "Unbekannter Tag", 200);
    tftText(&FreeSans9pt7b, 116, 178, C_MUTE, curUid, 196);
    tftText(&FreeSans9pt7b, 116, 200, C_MUTE, "In der App zuordnen");
  } else {
    tftRing(58, 160, 40, 28, 0, C_ACC, C_TRACK);
    tftText(&FreeSansBold12pt7b, 116, 152, C_INK, nfcOk ? "Spule scannen" : "NFC-Leser fehlt", 200);
    tftText(&FreeSans9pt7b, 116, 178, C_MUTE, nfcOk ? "Tag ans NFC-Feld," : "Verkabelung pruefen", 200);
    if (nfcOk) tftText(&FreeSans9pt7b, 116, 198, C_MUTE, "dann auflegen", 200);
  }
}

void tftFooter() {
  String f = millis() < localMsgUntil ? localMsg : srvMsg;
  bool isMsg = f.length() > 0;
  if (!f.length()) {
    if (apMode) f = String("WLAN \"") + AP_SSID + "\"  -  192.168.4.1";
    else if (WiFi.status() != WL_CONNECTED) f = "verbinde mit " + cfg.ssid;
    else if (!cfgComplete()) f = "Einrichten: http://" + WiFi.localIP().toString();
    else f = WiFi.localIP().toString() + "  -  " + cfg.name;
  }
  if (f == lastFooter) return;
  lastFooter = f;
  tft.fillRect(0, 216, 320, 24, C_BG);
  tftText(&FreeSans9pt7b, 10, 233, isMsg ? C_ACC : C_MUTE, f, 300);
}

// Selbstheilung: Hat das Display durch eine Störung auf der Leitung seine Einstellungen verloren
// (leeres, weißes oder verrauschtes Bild), stellt das die Anzeige spätestens nach TFT_HEAL_MS wieder her.
// Ohne MISO-Leitung kann die Firmware den Zustand des Displays nicht abfragen, deshalb regelmäßig.
void tftHeal() {
  static const uint8_t pix = 0x55;                       // 16 Bit pro Pixel
  tft.sendCommand(ILI9341_SLPOUT);
  delay(5);
  tft.sendCommand(ILI9341_PIXFMT, &pix, 1);
  tft.setRotation(cfg.rot);
  tft.sendCommand(ILI9341_DISPON);
  lastHeader = lastSpoolSig = lastFooter = lastWeight = "";  // alles neu zeichnen, ohne den Schirm zu leeren
}

void drawTft() {
  static uint32_t last = 0, lastHeal = 0;
  static bool first = true;
  if (millis() - last < 150) return;
  last = millis();
  if (first) { tft.fillScreen(C_BG); first = false; lastHeal = millis(); }
  if (millis() - lastHeal > TFT_HEAL_MS) { lastHeal = millis(); tftHeal(); }
  tftHeader(false);
  tftWeight();
  tftSpool();
  tftFooter();
}
// Update-Anzeige (pct < 0: zurück zur normalen Anzeige)
void tftOta(int pct, const String &line) {
  static bool drawn = false;
  static int lastPct = -2;
  if (pct < 0) {
    drawn = false; lastPct = -2;
    tftReset();
    return;
  }
  if (!drawn) {
    tft.fillScreen(C_BG);
    tftText(&FreeSansBold12pt7b, 20, 50, C_ACC, "FIRMWARE-UPDATE");
    tftText(&FreeSans9pt7b, 20, 76, C_MUTE, "Bitte nicht ausschalten");
    drawn = true;
  }
  if (pct != lastPct) {
    lastPct = pct;
    tft.fillRoundRect(20, 100, 280, 18, 9, C_LINE);
    if (pct > 0) tft.fillRoundRect(20, 100, max(18, 280 * pct / 100), 18, 9, C_ACC);
    tft.fillRect(20, 128, 280, 44, C_BG);
    tftText(&FreeSansBold24pt7b, 20, 168, C_INK, String(pct) + " %");
  }
  tft.fillRect(20, 180, 290, 30, C_BG);
  tftText(&FreeSans9pt7b, 20, 200, C_MUTE, line, 280);
}
#else
inline void tftBegin() {}
inline void drawTft() {}
inline void tftReset() {}
inline void tftWeight() {}
inline void tftOta(int, const String &) {}
#endif
