#pragma once
// ===== Filamentor-Waage – Einstellungen =====

#define FW_VERSION    "1.6.1"

// Voreinstellungen. Leer lassen, wenn du über den Webinstaller flashst:
// WLAN fragt der Installer direkt ab, Server und Token stellst du danach auf der
// Einrichtungsseite der Waage ein (http://<IP-der-Waage>/). Die Werte dort haben Vorrang.
#define WIFI_SSID     ""
#define WIFI_PASS     ""
// Adresse des Filamentor-Containers auf dem NAS, z. B. "http://192.168.1.20:8077"
#define SERVER_URL    ""
// Muss mit DEVICE_TOKEN in docker-compose.yml übereinstimmen
#define DEVICE_TOKEN  ""
// Name der Waage (bei mehreren Waagen unterschiedlich wählen)
#define DEVICE_NAME   "waage"

// Hotspot, falls kein WLAN eingerichtet oder erreichbar ist (Einrichtung unter http://192.168.4.1)
#define AP_SSID       "Filamentor-Waage"

// Wie oft die Waage dem Server berichtet (ms)
#define REPORT_MS     400

// Pins HX711 (Wägezellen-Verstärker)
#define PIN_HX_DOUT   16
#define PIN_HX_SCK    17

// I2C für PN532 (NFC) und OLED
#define PIN_SDA       21
#define PIN_SCL       22

// Display: 2,8″-TFT (empfohlen, passt ins Filamentor-Gehäuse) oder kleines OLED
#define USE_TFT       1
#define TFT_CS        5
#define TFT_DC        2
#define TFT_RST       4         // MOSI = GPIO 23, SCK = GPIO 18, LED an 3V3
#define TFT_ROTATION  3         // 1 oder 3 – je nachdem, wie das Display im Deckel sitzt
// SPI-Takt des Displays. 40 MHz (Standard der Bibliothek) ist über Steckkabel zu viel und führt zu
// zeitweise leeren oder verrauschten Bildern – 16 MHz ist sicher und immer noch schnell genug.
#define TFT_SPI_HZ    16000000
#define TFT_HEAL_MS   60000     // so oft werden Display-Einstellungen erneut gesendet und alles neu gezeichnet
// Touch des Displays (XPT2046): T_CLK = GPIO 18, T_DIN = GPIO 23, T_DO = GPIO 19, T_CS = TOUCH_CS, T_IRQ frei.
// Ohne angeschlossenen Touch wird er automatisch abgeschaltet.
#define USE_TOUCH     1
#define TOUCH_CS      13

// OLED SSD1306 128x64 über I2C (0 = kein OLED)
#define USE_OLED      0
#define OLED_ADDR     0x3C

// Stabilität: max. Schwankung (g) im Messfenster von ca. 1 s
#define STABLE_RANGE_G 1.5f
#define SPIKE_G        150.0f   // größere Sprünge müssen vom nächsten Messwert bestätigt werden

// NFC-Lese-Feld: so lange wartet die Waage nach dem Scannen aufs Auflegen (ms)
#define TAG_HOLD_MS   60000
#define MIN_SPOOL_WEIGHT_G 30.0f  // darunter gilt die Waage als leer
