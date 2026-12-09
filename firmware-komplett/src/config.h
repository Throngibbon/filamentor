#pragma once
// ===== Filamentor – Einstellungen =====
#define FW_VERSION    "1.2.0"

// WLAN (kann später auch in der Weboberfläche geändert werden).
// Leer lassen = Gerät startet direkt als Access Point "Filamentor".
#define WIFI_SSID     ""
#define WIFI_PASS     ""

// Access Point, falls kein WLAN erreichbar ist (Adresse dann 192.168.4.1)
#define AP_SSID       "Filamentor"
#define AP_PASS       "filamentor"   // mind. 8 Zeichen

// Hostname im Netz: http://filamentor.local
#define HOSTNAME      "filamentor"

// Pins HX711 (Wägezellen-Verstärker)
#define PIN_HX_DOUT   16
#define PIN_HX_SCK    17

// I2C für PN532 (NFC) und OLED – Standardpins ESP32
#define PIN_SDA       21
#define PIN_SCL       22

// OLED SSD1306 128x64 über I2C (0 = kein Display)
#define USE_OLED      1
#define OLED_ADDR     0x3C

// Waage
#define STABLE_RANGE_G     1.5f   // max. Schwankung im Messfenster für "stabil"
#define STABLE_HOLD_MS     1500   // so lange muss es stabil sein, bevor automatisch gebucht wird
#define MIN_SPOOL_WEIGHT_G 30.0f  // darunter gilt die Waage als leer

// Verlaufseinträge pro Spule
#define MAX_LOG 15

// NFC-Lese-Feld: so lange wartet die Waage nach dem Scannen aufs Auflegen (ms)
#define TAG_HOLD_MS   60000
