# Filamentor – ESP32-Filamentwaage mit NFC

Filamentverwaltung, die direkt auf einem ESP32 läuft. Du legst eine Spule mit NFC-Tag auf die Waage: Der Tag wird gelesen, die Spule erkannt, und sobald das Gewicht stabil ist, wird das Restgewicht (Brutto minus Leerspule) automatisch gebucht. Bedient wird alles im Browser am Handy oder PC – im selben WLAN unter **http://filamentor.local**.

## Funktionen

- Live-Gewicht mit Stabilitätsanzeige, Tara und Kalibrierung im Browser
- NFC-Tag erkennen → Spule zuordnen → automatisch oder per Knopf buchen
- Unbekannter Tag: einer vorhandenen Spule zuweisen oder gleich neue Spule anlegen (Restgewicht kommt von der Waage)
- NFC-Tags beschreiben (NDEF-Text mit JSON `{"sm_id":…,"color_hexcode":…,"type":…,"brand":…}`, an FilaMan angelehnt). Tags sind dann auch mit dem Handy lesbar.
- Spulenregal mit Restgewicht, Restmetern, Füllstand, Lagerort, Preis, Verlauf, Suche und Filtern
- Übersicht: Bestand nach Material und Lagerort, fast leere Spulen, Verbrauch der letzten 30 Tage
- Export/Import als JSON – kompatibel mit der Claude-App „Filamentor“
- Optionales OLED zeigt Gewicht, erkannte Spule und IP-Adresse
- WLAN in der Weboberfläche einstellbar, Access-Point-Modus als Rückfall

## Teile

| Teil | Hinweis |
|---|---|
| ESP32 DevKit (WROOM-32) | jedes Board mit „esp32dev“-Pinbelegung |
| Wägezelle 1 kg oder 5 kg + HX711 | 5 kg empfohlen, dann passen auch 2–3-kg-Rollen; 1 kg ist genauer, aber nur für normale Spulen |
| PN532 NFC-Modul | auf **I2C** stellen (DIP-Schalter: SEL0 = ON/1, SEL1 = OFF/0 – je nach Board beschriftet) |
| NFC-Tags NTAG213/215/216 | Aufkleber, ab Werk NDEF-formatiert |
| SSD1306 OLED 128×64 I2C (optional) | Adresse 0x3C |
| Gehäuse/Waagenplatte | z. B. das FilaMan-Waagengehäuse von Printables |

## Verdrahtung

| Modul | Pin am Modul | ESP32 |
|---|---|---|
| HX711 | VCC | 3V3 |
| HX711 | GND | GND |
| HX711 | DT (DOUT) | GPIO 16 |
| HX711 | SCK | GPIO 17 |
| PN532 | VCC | 3V3 (oder 5V, je nach Modul) |
| PN532 | GND | GND |
| PN532 | SDA | GPIO 21 |
| PN532 | SCL | GPIO 22 |
| OLED | VCC / GND / SDA / SCL | 3V3 / GND / GPIO 21 / GPIO 22 |

Wägezelle an den HX711: Rot = E+, Schwarz = E−, Weiß = A−, Grün = A+ (Farben können abweichen – zeigt das Gewicht negativ, A+ und A− tauschen).

Den NFC-Leser so unter der Waagenplatte montieren, dass der Tag auf der Spule beim Auflegen höchstens 2–3 cm entfernt ist. Am besten klebt der Tag innen am Spulenkern oder seitlich an der Spulenwand, die auf der Platte liegt.

Andere Pins stellst du in `src/config.h` ein.

## Flashen

1. [VS Code](https://code.visualstudio.com/) mit der Erweiterung **PlatformIO** installieren.
2. Diesen Ordner in VS Code öffnen.
3. Optional in `src/config.h` dein WLAN eintragen (sonst später im Browser).
4. ESP32 per USB anschließen und unten in der PlatformIO-Leiste auf **Upload** (→) klicken. Oder im Terminal: `pio run -t upload`
5. Mit **Serial Monitor** (115200 Baud) siehst du die IP-Adresse.

Die Bibliotheken (ArduinoJson, HX711, Adafruit PN532, Adafruit SSD1306) lädt PlatformIO beim ersten Bauen automatisch herunter.

**Ohne WLAN-Eintrag** startet das Gerät als Access Point **„Filamentor“** (Passwort `filamentor`). Damit verbinden, **http://192.168.4.1** öffnen, auf ⚙ tippen und dein WLAN eintragen.

## Erste Schritte

1. **Kalibrieren:** Oben auf „Kalibrieren“ → Waage leer → Tara → bekanntes Gewicht auflegen (am besten 500–1000 g) → Gewicht eintragen. Die Kalibrierung bleibt nach einem Neustart erhalten.
2. **Spule anlegen:** Spule mit Tag auflegen. Der Tag erscheint als „Unbekannter Tag“ → „Neue Spule“ → Hersteller, Material, Farbe und **Leerspulengewicht** eintragen. Das Restgewicht wird sofort von der Waage gebucht.
3. **Ab jetzt:** Spule nach dem Drucken kurz auflegen – fertig. Gebucht wird, wenn das Gewicht 1,5 s stabil ist und sich um mindestens 2 g geändert hat (in ⚙ einstellbar).

Tipp: Mit „Auf NFC-Tag schreiben“ wird die Spulen-ID auf den Tag geschrieben. Dann wird die Spule auch an einer zweiten Waage oder nach einem Datenimport noch erkannt. Sonst reicht die Zuordnung über die Tag-UID.

**Leerspulengewichte** (ungefähre Werte, besser selbst wiegen): Bambu Lab Kunststoff ≈ 250 g, Prusament ≈ 193 g, Polymaker Karton ≈ 140 g, eSun ≈ 224 g, Sunlu ≈ 135 g.

## Weboberfläche ändern

Die Oberfläche steht in `web/index.html`. Nach Änderungen einmal `python3 tools/embed_web.py` ausführen (erzeugt `src/web_index.h`) und neu flashen.

## Schnittstelle (REST)

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/api/spools` | alle Spulen |
| POST | `/api/spools` | Spule anlegen/ändern (JSON-Objekt) |
| POST | `/api/spools/delete` | `{"id":…}` |
| GET | `/api/scale` | Gewicht, Stabilität, Tag, erkannte Spule |
| POST | `/api/tare`, `/api/calibrate` | Tara / `{"grams":1000}` |
| POST | `/api/book` | aktuelles Gewicht auf Spule buchen `{"id":…}` |
| POST | `/api/nfc/assign`, `/api/nfc/write` | aufgelegten Tag zuweisen / beschreiben |
| GET/POST | `/api/settings` | Auto-Buchen, Mindeständerung |
| GET / POST | `/api/export`, `/api/import` | JSON-Sicherung |

## Fehlersuche

- **„Kein NFC-Leser gefunden“:** PN532 auf I2C umstellen, SDA/SCL prüfen, Gerät neu starten. Manche Module brauchen 5V.
- **Tag wird nicht erkannt:** Abstand zu groß oder Metall dazwischen. Nur ISO14443A-Tags (NTAG, MIFARE) gehen; beschreiben nur mit NTAG213/215/216.
- **Gewicht springt:** Wägezelle mechanisch sauber montieren (nur an einem Ende befestigt, Platte am anderen), Kabel kurz halten.
- **Gewicht negativ:** A+ und A− am HX711 tauschen, neu kalibrieren.
- **filamentor.local geht nicht:** Manche Android-Geräte können kein mDNS – IP-Adresse vom Display oder seriellen Monitor nutzen.

Die Daten liegen im Flash des ESP32 (`/spools.json`). Mach ab und zu einen Export.
