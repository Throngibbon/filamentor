# Filamentor-Waage – Gehäuse mit 2,8″-Farbdisplay

Druckfertige 3MF-Dateien für die Filamentor-Waage: großes Farbdisplay vorne, Wiegeteller hinten. So bleibt das Display auch mit aufgelegter 1-kg-Spule frei. Links neben dem Display sitzt das Filamentor-Logo, rechts das **NFC-Feld mit Funkwellen-Symbol – der NFC-Leser liegt direkt darunter**: Spule kurz mit dem Tag ans NFC-Feld halten, dann auflegen. Schriftzug, Display-Rahmen, Logo, NFC-Symbol und der Ring am Teller sind **bündige Einleger in Akzentfarbe**. Mit AMS, CFS oder X2D-Doppeldüse druckst du sie automatisch farbig, mit einer Farbe druckst du alles einfarbig.

![Waage](vorschau/waage.png)

| Datei | Teil | Maße (mm) | Druckrichtung |
|---|---|---|---|
| `3mf/Filamentor_Unterteil.3mf` | Gehäuse-Unterteil | 200 × 252 × 42 | Boden unten, ohne Stützen |
| `3mf/Filamentor_Deckel.3mf` | Deckel + Einleger | 200 × 252 × 7 | **Oberseite unten** (liegt schon richtig) |
| `3mf/Filamentor_Teller.3mf` | Wiegeteller Ø150 + Akzentring | 150 × 150 × 14 | **Oberseite unten** |
| `3mf/Filamentor_Saeule_Kleinteile.3mf` | Säule + 2 Display-Klemmen | – | stehend / flach |
| `3mf/Filamentor_Passprobe_Display.3mf` | Ausschnitt des Deckels | 114 × 80 × 7 | zuerst drucken! |

Alle Teile passen auf ein 256-mm-Bett (Bambu X1/P1/P2S/X2D, Creality K2).

## Einkaufsliste

| Teil | Hinweis |
|---|---|
| ESP32 DevKit (WROOM-32) | |
| 2,8″-TFT SPI, ILI9341, 320 × 240, Platine 86 × 50 mm | die verbreitete rote Platine, mit oder ohne Touch |
| Wägezelle 5 kg, Biegebalken 80 × 12,7 × 12,7 mm | je Ende 2 Gewindelöcher im Abstand 15 mm, 5 mm vom Rand: ein Ende M5, das andere M4 |
| HX711-Modul | an 3,3 V betreiben; Rot = E+, Schwarz = E−, Grün = A+, Weiß = A− |
| PN532 NFC-Modul (rote Platine 42,7 × 40,4 mm) | auf I2C stellen |
| Lochrasterplatine 50 × 70 mm | für ESP32 + HX711 |
| NFC-Aufkleber NTAG213/215 | einer pro Spule |
| Schrauben | 4 × M3 × 10 (Deckel), 2 × M3 × 8 (Display-Klemmen), 2 × M5 × 20 (M5-Ende der Wägezelle unten), 2 × M4 × 10 (M4-Ende, Säule), 4 × M2,5 × 6 (Platine) |
| 4 Gummifüße, mindestens 5 mm hoch | darunter sitzen die Schraubenköpfe |

## Drucken

- PLA oder PETG, 0,2 mm Schichthöhe, 3 Wände, 15 % Füllung. **Stützen sind nicht nötig.**
- **Farbig (empfohlen):** Nach dem Öffnen besteht der Deckel aus zwei Teilen: „Deckel“ und „Einleger Akzentfarbe“. In Bambu Studio/OrcaSlicer das Teil in der Objektliste anklicken und ihm das orange Filament zuweisen. Beim Teller genauso mit dem „Akzentring“. Die Einleger sind 1 mm tief. Der Farbwechsel findet also nur in den ersten 5 Schichten statt, das spart Spülmaterial.
- **Einfarbig:** einfach so drucken, Einleger und Deckel verschmelzen.
- Bambu Studio meldet beim Öffnen evtl., dass die Datei aus einem anderen Programm stammt. Das ist harmlos, es wird nur die Geometrie geladen.

Vorschlag für die Farben: Gehäuse und Deckel Schwarz oder Anthrazit, Teller Weiß oder Elfenbein, Einleger Orange.

## Passprobe zuerst

Die 2,8″-Displays gibt es in leicht unterschiedlichen Ausführungen. Drucke zuerst `Filamentor_Passprobe_Display.3mf` (ca. 20 Minuten) und prüfe:
- Liegt die Platine sauber im Rahmen?
- Sitzt die sichtbare Bildfläche mittig im Fenster?

Weicht etwas ab, passe in `model.py` die Werte `PCB_L`, `PCB_W`, `VIEW_W`, `VIEW_H`, `VIEW_DX` an und erzeuge die Dateien neu (siehe unten).

## Zusammenbau

![Aufbau](vorschau/explosion.png)

1. **Wägezelle:** festes Ende auf den Sockel im Unterteil legen, von unten mit 2 × M5 × 20 verschrauben (M5-Ende auf den Sockel). Der Pfeil auf der Zelle zeigt nach unten. Das freie Ende ragt nach rechts zur Tellermitte.
2. **Säule** auf das freie Ende setzen und von oben durch die Säule mit 2 × M4 × 10 verschrauben.
3. **Lochrasterplatine** mit ESP32 und HX711 auf die vier Abstandshalter schrauben (M2,5). Die Kabel der Wägezelle gehen zum HX711.
4. **Display** von unten in den Rahmen des Deckels legen, Glas zum Fenster. Mit den beiden Klemmen und 2 × M3 × 8 festschrauben. Die Kabel laufen durch die Halter auf dem Boden zur Platine.
5. **NFC-Leser** von unten in den Rahmen unter dem NFC-Symbol (rechts neben dem Display) legen, mit der flachen Rückseite (ohne Bauteile) zum Deckel. Die Stiftleiste zeigt zur offenen Rahmenseite Richtung Display. Mit zwei Tropfen Heißkleber fixieren und das Kabel zur Platine führen.
6. Das USB-Kabel durch die Kerbe hinten führen, den Deckel aufsetzen und mit 4 × M3 × 10 verschrauben. Gummifüße aufkleben.
7. **Teller** auf die eckige Säule stecken. Er sitzt allein durch die Passung, kann sich nicht verdrehen und lässt sich zum Reinigen abnehmen.
8. **Kalibrieren** mit dem Referenzgewicht in der Tellermitte.

## So funktioniert das NFC-Lese-Feld

1. **Spule ans NFC-Feld halten.** Den NFC-Aufkleber der Spule kurz an das NFC-Symbol rechts vorne auf dem Deckel halten. Der Leser liegt direkt darunter, nur 3 mm Deckel dazwischen. Das Display zeigt sofort die erkannte Spule, oder „Unbekannter Tag“.
2. **Auflegen.** Die Waage merkt sich den Tag. Sobald das Gewicht stabil ist, wird das Restgewicht auf diese Spule gebucht.
3. **Abnehmen.** Wenn die Spule herunter ist, vergisst die Waage den Tag. Die nächste Spule wird wieder gescannt.

Legst du nach dem Scannen 60 Sekunden lang nichts auf, verfällt der Tag ebenfalls (einstellbar mit `TAG_HOLD_MS` in `config.h`).

- Den NFC-Aufkleber klebst du irgendwo gut erreichbar auf die Spule, am besten außen auf die Seitenwand.
- Tags beschreiben geht genauso: in der App „Auf NFC-Tag schreiben“ wählen und den Tag ans NFC-Feld halten.
- Bambu-Spulen haben eigene RFID-Chips im Kern. Davon liest der PN532 nur die Kennung (UID), das reicht zum Zuordnen. Halte dazu die Spulennabe ans NFC-Feld.

## Verkabelung Display (zusätzlich zu Wägezelle und NFC)

| Display | ESP32 |
|---|---|
| VCC, LED | 3V3 |
| GND | GND |
| CS | GPIO 5 |
| RESET | GPIO 4 |
| DC/RS | GPIO 2 |
| SDI (MOSI) | GPIO 23 |
| SCK | GPIO 18 |
| SDO (MISO) | frei lassen |
| **Touch (optional, für den Tara-Knopf)** | |
| T_CLK | GPIO 18 (zusammen mit SCK) |
| T_DIN | GPIO 23 (zusammen mit SDI) |
| T_DO | GPIO 19 |
| T_CS | GPIO 13 |
| T_IRQ | frei lassen |

Die Firmware (`firmware/` im NAS-Projekt) hat Display und Touch bereits eingeschaltet (`USE_TFT 1`, `USE_TOUCH 1` in `config.h`).
Steht das Bild auf dem Kopf, auf der Einrichtungsseite der Waage „Display drehen“ wählen.

**Touch:** Beim ersten Start mit angeschlossenem Touch zeigt das Display nacheinander drei Kreuze – jeweils kurz
mit dem Stift oder Fingernagel draufdrücken. Danach erscheint links neben dem Gewicht der Knopf **TARA**.
Tippt er daneben: auf der Einrichtungsseite „Touch neu einrichten“ oder 6 Sekunden irgendwo aufs Display drücken.
Ohne angeschlossenen Touch schaltet die Firmware ihn automatisch ab. Wichtig: SDO (MISO) des Displays frei lassen
– nur T_DO kommt an GPIO 19, sonst stören sich Display und Touch.

![Display](vorschau/display.png)

## Selbst anpassen

`model.py` erzeugt alle Dateien neu und braucht nur Python 3, keine Zusatzpakete:

```
python3 model.py
```

Alle Maße stehen oben in der Datei unter PARAMETER, z. B. Gehäusegröße, Display-Maße, Lastzellen-Lochabstand, Tellergröße, Lage von Logo (`EMBLEM_C`) und NFC-Lese-Feld (`NFC_C`). Jedes Teil wird beim Erzeugen auf geschlossene, druckbare Flächen geprüft. `render.py` erzeugt die Vorschaubilder (braucht numpy und Pillow).
