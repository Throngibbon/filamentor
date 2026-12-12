// Filamentor – Anzeige auf dem 2,8″-TFT (ILI9341, 320x240) im Filamentor-Look.
// Wird von main.cpp eingebunden; nutzt dessen globale Variablen.
#pragma once
#if USE_TFT
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ILI9341.h>
#include <Fonts/FreeSans9pt7b.h>
#include <Fonts/FreeSansBold9pt7b.h>
#include <Fonts/FreeMonoBold9pt7b.h>
#include <Fonts/FreeSansBold12pt7b.h>
#include <Fonts/FreeSansBold18pt7b.h>
#include <Fonts/FreeSansBold24pt7b.h>

Adafruit_ILI9341 tft(TFT_CS, TFT_DC, TFT_RST);
GFXcanvas16 *wCanvas = nullptr;            // flimmerfreie Gewichtsanzeige

static inline uint16_t rgb(uint8_t r, uint8_t g, uint8_t b) { return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3); }
// Farben – je nach Darstellung (Standard oder HUD) von tftSkin() gesetzt
uint16_t C_BG = rgb(13, 14, 16), C_CARD = rgb(21, 23, 26), C_LINE = rgb(38, 41, 46), C_INK = rgb(237, 233, 225),
         C_MUTE = rgb(167, 171, 179), C_ACC = rgb(255, 77, 26), C_OK = rgb(61, 220, 132), C_TRACK = rgb(36, 38, 43),
         C_WARN = rgb(255, 77, 26), C_GRID = 0;
bool hud = false;

// HUD (Jarvis): Nachtblau, Cyan, feines Punktraster, Eckklammern
void tftSkin() {
  hud = cfg.skin == 1;
  if (!hud) return;
  C_BG = rgb(2, 8, 14);   C_CARD = rgb(6, 24, 34);  C_LINE = rgb(0, 90, 115); C_INK = rgb(220, 248, 255);
  C_MUTE = rgb(0, 150, 180); C_ACC = rgb(0, 229, 255); C_OK = rgb(60, 255, 170); C_TRACK = rgb(12, 38, 50);
  C_WARN = rgb(255, 170, 40); C_GRID = rgb(10, 40, 54);
}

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

// ---------- HUD-Bausteine ----------
// Fläche leeren; im HUD-Stil mit Punktraster (alle 16 Pixel), damit gelöschte Bereiche nicht auffallen
template <class G> void hudClear(G &g, int x, int y, int w, int h, int ox = 0, int oy = 0) {
  g.fillRect(x, y, w, h, C_BG);
  if (!hud) return;
  for (int gx = ((x + ox + 15) / 16) * 16; gx < x + ox + w; gx += 16)
    for (int gy = ((y + oy + 15) / 16) * 16; gy < y + oy + h; gy += 16) g.drawPixel(gx - ox, gy - oy, C_GRID);
}
void tftClear(int x, int y, int w, int h) { hudClear(tft, x, y, w, h); }

template <class G> void hudBrackets(G &g, int x0, int y0, int x1, int y1, int l = 9) {
  g.drawFastHLine(x0, y0, l, C_ACC); g.drawFastVLine(x0, y0, l, C_ACC);
  g.drawFastHLine(x1 - l + 1, y0, l, C_ACC); g.drawFastVLine(x1, y0, l, C_ACC);
  g.drawFastHLine(x0, y1, l, C_ACC); g.drawFastVLine(x0, y1 - l + 1, l, C_ACC);
  g.drawFastHLine(x1 - l + 1, y1, l, C_ACC); g.drawFastVLine(x1, y1 - l + 1, l, C_ACC);
}

// kleine Beschriftung in der eingebauten 5x7-Schrift, wie auf einem Messgerät
template <class G> void hudLabel(G &g, int x, int y, uint16_t col, const String &s) {
  g.setFont(nullptr); g.setTextSize(1); g.setTextColor(col); g.setCursor(x, y);
  String t = ascii(s); t.toUpperCase(); g.print(t);
}

// Segmentierter Zielkreis: 48 Segmente, gefüllt bis pct, außen Strichmarken
void hudReticle(int cx, int cy, int ro, int ri, int pct, uint16_t col) {
  tft.drawCircle(cx, cy, ro + 5, C_LINE);
  for (int k = 0; k < 48; k++) {
    float a0 = radians(k * 7.5f - 90 + 1.0f), a1 = radians(k * 7.5f - 90 + 6.5f);
    uint16_t c = k * 100 / 48 < pct ? col : C_TRACK;
    int x0 = cx + ro * cos(a0), y0 = cy + ro * sin(a0), x1 = cx + ro * cos(a1), y1 = cy + ro * sin(a1);
    int x2 = cx + ri * cos(a1), y2 = cy + ri * sin(a1), x3 = cx + ri * cos(a0), y3 = cy + ri * sin(a0);
    tft.fillTriangle(x0, y0, x1, y1, x2, y2, c);
    tft.fillTriangle(x0, y0, x2, y2, x3, y3, c);
  }
  for (int k = 0; k < 12; k++) {
    float a = radians(k * 30);
    int r1 = ro + (k % 3 == 0 ? 10 : 8);
    tft.drawLine(cx + (ro + 5) * cos(a), cy + (ro + 5) * sin(a), cx + r1 * cos(a), cy + r1 * sin(a), C_ACC);
  }
  tft.drawCircle(cx, cy, ri - 4, C_LINE);
}

// Radar (Scan-Modus): Kreis, Bogen, NFC-Wellen
void hudRadar(int cx, int cy, uint16_t col) {
  tft.drawCircle(cx, cy, 47, C_LINE);
  for (int r = 40; r < 44; r++) {
    for (int a = -90; a < 30; a += 2) tft.drawPixel(cx + r * cos(radians(a)), cy + r * sin(radians(a)), col);
    for (int a = 90; a < 150; a += 2) tft.drawPixel(cx + r * cos(radians(a)), cy + r * sin(radians(a)), C_LINE);
  }
  for (int k = 0; k < 3; k++)
    for (int r = 12 + k * 8; r < 14 + k * 8; r++)
      for (int a = -45; a <= 45; a += 2) tft.drawPixel(cx - 6 + r * cos(radians(a)), cy + r * sin(radians(a)), col);
}

void tftSplash() {
  if (hud) {
    tftClear(0, 0, 320, 240);
    hudBrackets(tft, 8, 8, 311, 231, 14);
    hudReticle(160, 96, 50, 38, 75, C_ACC);
    tftText(&FreeMonoBold9pt7b, 105, 188, C_ACC, "FILAMENTOR");
    hudLabel(tft, 112, 204, C_MUTE, "System online");
    return;
  }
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
  tftSkin();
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
  tftClear(0, 0, 320, 240);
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
  String sig = st + "|" + String(conn ? bars : -1) + (nfcOk ? "N" : "-");
  if (!force && sig == lastHeader) return;
  lastHeader = sig;
  if (hud) {
    tftClear(0, 0, 320, 34);
    tftText(&FreeMonoBold9pt7b, 8, 16, C_ACC, "FILAMENTOR");
    tft.drawFastHLine(8, 22, 112, C_LINE);
    tft.fillTriangle(120, 22, 126, 16, 126, 22, C_LINE);
    // Status-Chips rechts: NAS, NFC, WLAN
    const char *lab[3] = {"NAS", "NFC", "WLAN"};
    bool ok[3] = {st == "online", nfcOk, conn && bars >= 2};
    int x = 316;
    for (int i = 2; i >= 0; i--) {
      int w = strlen(lab[i]) * 6 + 14;
      x -= w + 4;
      tft.drawRect(x, 5, w, 13, C_LINE);
      tft.fillCircle(x + 5, 11, 2, ok[i] ? C_OK : C_WARN);
      hudLabel(tft, x + 10, 8, C_ACC, lab[i]);
    }
    hudLabel(tft, 140, 26, st == "online" ? C_MUTE : C_WARN, st);
    return;
  }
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
  hudClear(c, 0, 0, 320, 66, 0, 36);
  if (hud) {
    hudBrackets(c, 6, 0, 313, 65, 9);
    hudLabel(c, 14, 4, C_MUTE, "Gewicht // live");
    c.fillCircle(17, 59, 2, stable ? C_OK : C_WARN);
    hudLabel(c, 23, 56, stable ? C_OK : C_WARN, stable ? "stabil" : "misst");
  }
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
  c.setTextColor(hud ? C_ACC : C_MUTE);
  c.setCursor(280, 52);
  c.print("g");
  if (!hud) c.fillCircle(16, 34, 6, stable ? C_OK : C_TRACK);
  if (btn && hud) {                           // Tara-Knopf im HUD-Stil: abgeschrägte Ecken
    int x0 = TB_X, y0 = TB_Y - 36, x1 = TB_X + TB_W - 1, y1 = y0 + TB_H - 1;
    const uint16_t lc = C_ACC;
    if (taraBusy) { c.fillRect(x0 + 6, y0, TB_W - 12, TB_H, C_ACC); c.fillRect(x0, y0 + 6, TB_W, TB_H - 12, C_ACC); }
    c.drawLine(x0 + 6, y0, x1, y0, lc); c.drawLine(x1, y0, x1, y1 - 6, lc); c.drawLine(x1, y1 - 6, x1 - 6, y1, lc);
    c.drawLine(x1 - 6, y1, x0, y1, lc); c.drawLine(x0, y1, x0, y0 + 6, lc); c.drawLine(x0, y0 + 6, x0 + 6, y0, lc);
    c.setFont(&FreeMonoBold9pt7b);
    c.setTextColor(taraBusy ? C_BG : C_ACC);
    c.getTextBounds("TARA", 0, 0, &bx, &by, &bw, &bh);
    c.setCursor(TB_X + (TB_W - bw) / 2 - bx, TB_Y - 36 + (TB_H + bh) / 2 - 1);
    c.print("TARA");
  } else if (btn) {                           // Tara-Knopf (Canvas beginnt bei y = 36)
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
    c.setTextColor(C_WARN);
    c.setCursor(btn ? TB_X : 32, btn ? 64 : 40);
    c.print("kalibrieren");
  }
  tft.drawRGBBitmap(0, 36, c.getBuffer(), 320, 66);
}

void tftSpoolHud() {
  tftClear(0, 104, 320, 113);
  hudBrackets(tft, 6, 106, 313, 213, 9);
  const int cx = 58, cy = 160, tx = 114;
  if (!writeCmdId.isEmpty()) {
    hudReticle(cx, cy, 40, 30, 100, C_ACC);
    hudLabel(tft, tx, 114, C_MUTE, "Schreibmodus // NFC");
    tftText(&FreeSansBold12pt7b, tx, 148, C_INK, "Tag beschreiben", 196);
    tftText(&FreeSans9pt7b, tx, 172, C_ACC, "ans NFC-Feld halten", 196);
  } else if (haveSpool && !curUid.isEmpty()) {
    hudReticle(cx, cy, 40, 30, srvPct, C_ACC);
    String p = String(srvPct) + "%";
    tft.setFont(&FreeSansBold12pt7b);
    int16_t bx, by; uint16_t bw, bh;
    tft.getTextBounds(p, 0, 0, &bx, &by, &bw, &bh);
    tftText(&FreeSansBold12pt7b, cx - bw / 2 - bx, cy + 6, C_INK, p);
    hudLabel(tft, cx - 11, cy + 12, C_MUTE, "Rest");
    String uid = curUid; uid.replace(":", "");
    hudLabel(tft, tx, 112, C_MUTE, "Spule erkannt // " + uid.substring(0, 8));
    tftText(&FreeSans9pt7b, tx, 136, C_ACC, srvBrand, 170);
    tftText(&FreeSansBold12pt7b, tx, 160, C_INK, srvName, 150);
    tft.fillRect(278, 146, 12, 12, hex565(srvHex));               // Farbfeld
    tft.drawRect(277, 145, 14, 14, C_ACC);
    hudLabel(tft, tx, 176, C_MUTE, "Rest");
    tftText(&FreeSansBold9pt7b, tx + 40, 186, srvBooked ? C_WARN : C_INK, String(srvRemaining) + " g");
    hudLabel(tft, tx, 196, C_MUTE, "Status");
    String stt = weight < MIN_SPOOL_WEIGHT_G ? "auflegen!" : srvBooked ? "gebucht" : "bereit";
    tftText(&FreeSansBold9pt7b, tx + 40, 206, weight < MIN_SPOOL_WEIGHT_G || srvBooked ? C_WARN : C_OK, stt);
    for (int i = 0; i < 10; i++)                                  // Pegel rechts
      tft.fillRect(292, 202 - i * 8, 14, 5, i * 10 < srvPct ? C_ACC : C_TRACK);
  } else if (!curUid.isEmpty()) {
    hudReticle(cx, cy, 40, 30, 0, C_ACC);
    hudLabel(tft, tx, 114, C_WARN, "Unbekannter Tag");
    tftText(&FreeSansBold12pt7b, tx, 148, C_INK, "Nicht zugeordnet", 196);
    hudLabel(tft, tx, 160, C_MUTE, curUid);
    tftText(&FreeSans9pt7b, tx, 190, C_ACC, "In der App zuordnen", 196);
  } else {
    hudRadar(cx, cy, nfcOk ? C_ACC : C_WARN);
    hudLabel(tft, tx, 114, nfcOk ? C_MUTE : C_WARN, nfcOk ? "Scan-Modus // NFC aktiv" : "NFC-Leser fehlt");
    tftText(&FreeSansBold12pt7b, tx, 148, C_INK, nfcOk ? "Spule scannen" : "Verkabelung", 196);
    tftText(&FreeSans9pt7b, tx, 172, C_ACC, nfcOk ? "Tag ans NFC-Feld halten," : "pruefen: SDA 21, SCL 22", 196);
    if (nfcOk) tftText(&FreeSans9pt7b, tx, 192, C_ACC, "dann auflegen", 196);
  }
}

void tftSpool() {
  String sig = writeCmdId + "|" + curUid + "|";
  sig += (weight >= MIN_SPOOL_WEIGHT_G) ? "L|" : "E|";
  if (haveSpool) sig += srvBrand + "|" + srvName + "|" + String(srvRemaining) + "|" + srvHex + "|" + String(srvPct) + (srvBooked ? "|B" : "|-");
  if (sig == lastSpoolSig) return;
  lastSpoolSig = sig;
  if (hud) { tftSpoolHud(); return; }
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
  if (hud) {
    tftClear(0, 217, 320, 23);
    tft.drawFastHLine(6, 220, 308, C_LINE);
    hudLabel(tft, 8, 228, isMsg ? C_WARN : C_MUTE, f.substring(0, 42));
    hudLabel(tft, 278, 228, C_LINE, String("v") + FW_VERSION);
    return;
  }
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
  if (first) { tftClear(0, 0, 320, 240); first = false; lastHeal = millis(); }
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
