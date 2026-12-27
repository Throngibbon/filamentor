# NFC-Filamentstation (Wandgerät, 4-Zoll-Display)

Spule an den Leser halten → Spule erscheint auf dem Display → **Drucker**, **Slot** und **Düse**
per Auswahlliste wählen → **Zuweisen**. Die Zuweisung wird direkt in Filamentor gespeichert.

## 1. Hardware

| Teil | Empfehlung | Hinweis |
|---|---|---|
| Rechner | Raspberry Pi 5 (2 GB) | gleiche Größe und gleiches Lochbild wie der Pi 4B (der passt auch); Display an DISP 1 |
| Display | Waveshare 4.3inch DSI LCD, 4,3 Zoll, 800 × 480, kapazitiver Touch (Berrybase WS-16239) | treiberfrei, wird quer eingebaut (800 × 480, wie das Display von Haus aus arbeitet); das 12-cm-Kabel für den Pi 5 liegt bei. **Am Pi 5 nur Platine Rev2.2 oder neuer** (aufgedruckt), ältere starten nicht |
| NFC-Leser | PN532-Modul (z. B. Elechouse NFC Module V3) | liest NTAG213/215/216 und MIFARE Classic |
| Kühlung | Raspberry Pi Active Cooler | Pflicht im geschlossenen Gehäuse; am Lüfteranschluss (FAN) des Pi 5 |
| Strom | offizielles USB-C-Netzteil 27 W (5,1 V / 5 A) | Kabel unten aus dem Gehäuse oder durch die Rückwand aus der Unterputzdose |
| Gehäuse | `gehaeuse/` (3D-Druck) | der NFC-Leser sitzt **unter** dem Display, nicht dahinter, weil Platine und Metall des Displays die Funkwellen abschirmen |

Das Installationsskript trägt für das Display `dtoverlay=vc4-kms-dsi-7inch` in die `config.txt` ein (laut Waveshare-Wiki
ist das 4,3-Zoll-Display treiberfrei). Das Display ist quer eingebaut, das Bild bleibt ungedreht (`ROTATE=0`). Steht es auf dem Kopf: mit
`sudo nano /etc/systemd/system/nfc-kiosk.service` dort `ROTATE=180` eintragen, dann
`sudo systemctl daemon-reload && sudo systemctl restart nfc-kiosk`; für hochkant 90 oder 270.
Der Touch dreht sich mit, weil die Anzeige (cage) ihn dem Display zuordnet.
Die Oberfläche zeigt im Querformat Spule links und Auswahl rechts, im HUD-Design von Filamentor (Makita-Blau #008C95),
mit demselben Schriftzug „FILAMENTOR“ und NFC-Zeichen wie auf dem Gehäuse.

### PN532 anschließen (I2C)

Am PN532 die DIP-Schalter auf **I2C** stellen (bei Elechouse V3: Schalter 1 = ON, Schalter 2 = OFF, laut Aufdruck prüfen).

| PN532 | Raspberry Pi |
|---|---|
| VCC | Pin 1 (3,3 V) |
| GND | Pin 9 (GND) |
| SDA | Pin 3 (GPIO 2) |
| SCL | Pin 5 (GPIO 3) |

Das Display bekommt seinen Strom über das DSI-Kabel (laut Waveshare etwa 1,2 W), es braucht keine Kabel am GPIO.

Test: `sudo i2cdetect -y 1` (über SSH direkt: `ssh -t … "sudo /usr/sbin/i2cdetect -y 1"`) muss die Adresse `24` zeigen.

Alle Teile mit Preisen und Links: Tabelle „Filamentor-Wandleser – Materialliste“ (rund 150 € ohne Filament, Stand 15.12.2026 – Preise schwanken, vor dem Kauf im Shop prüfen).

## 2. Installation

1. Raspberry Pi OS Lite (64 Bit, Bookworm oder neuer) mit dem Raspberry Pi Imager aufspielen, WLAN und SSH dabei einstellen.
2. Das Display mit dem mitgelieferten 12-cm-DSI-Kabel an den Anschluss **DISP 1** des Pi 5 stecken (Kontakte richtig herum, siehe Waveshare-Wiki).
   Den Active Cooler aufstecken und an FAN anschließen. Die `config.txt` erledigt das Skript.
3. Per SSH auf den Pi und die Software aus GitHub holen:
   ```bash
   sudo apt install -y git
   git clone --depth 1 https://github.com/Throngibbon/filamentor.git
   cd filamentor/wandleser
   sudo ./scripts/install.sh
   nano config.yaml        # unter filamentor: basic_password = APP_PASSWORD aus der docker-compose.yml
   sudo reboot
   ```
Nach dem Neustart startet die Oberfläche automatisch im Vollbild.

**Ohne Filamentor testen:** in `config.yaml` `filamentor.mode: mock` und `printers_source: file` setzen.
Dann werden die 54 Drucker aus `printers.json` genommen und Zuweisungen in `zuweisungen.jsonl` geschrieben.
Einen Scan ohne Leser auslösen:
```bash
curl -X POST localhost:8080/api/simulate -H 'Content-Type: application/json' -d '{"uid":"04:A1:7C:22:91:5E:80"}'
```

## 3. Bedienung

- Nach dem Scan öffnet sich automatisch die Druckerliste (Filter nach Halle/Gruppe oben).
- Der Slot wird vorbelegt: erster freier Slot. Hat der Drucker nur eine Düse, ist sie schon gewählt.
- Der zuletzt gewählte Drucker bleibt stehen. So lassen sich mehrere Spulen nacheinander in denselben Drucker legen.
- Warnungen: belegter Slot (alte Spule wird ersetzt), abrasives Filament (CF/GF) auf Messingdüse.
- Nach 90 s ohne Eingabe setzt sich das Gerät zurück.

## 4. Welche Tags werden erkannt?

| Tag | Was gelesen wird |
|---|---|
| NTAG213/215/216 mit Spulen-ID | Text `123` oder `SPOOL:123`, URL `…/spool/123` oder `…?spool=123`, JSON `{"spool_id":123}` |
| NTAG mit OpenSpool-JSON | Marke, Material, Farbe (wird angezeigt, falls Spule unbekannt) |
| Alle anderen (z. B. Bambu-Lab-Spulen, MIFARE Classic) | nur die UID → Filamentor sucht die Spule über die verknüpfte UID |

## 5. Anbindung an Filamentor

Adresse: `http://192.168.178.92:8077` (in `config.yaml`). Der Leser nutzt dieselben Pfade wie die Filamentor-Weboberfläche:

| Zweck | Aufruf |
|---|---|
| Spulen laden, Spule zum Tag finden | `GET /api/spools` (Feld `nfc` = Tag-UID, z. B. `04:A1:7C:22:91:5E:80`) |
| Drucker mit Slots und Belegung | `GET /api/printers` (`status.slots[]`, `assign{slot: spule}`) |
| Spule zuweisen | `POST /api/printers/assign` mit `{"printer", "slot", "spool", "nozzle"}` (Düse ab 1.7.4) |
| Verbindungstest | `GET /api/settings` |

Filamentor entfernt die Spule dabei aus ihrem bisherigen Slot. Erkannt wird eine Spule über die Tag-UID
(Feld `nfc`) oder über eine Spulen-ID, die auf dem Tag steht.

**Düsen:** Ab Filamentor 1.7.4 trägst du die Düsen in Filamentor ein (Drucker → Bearbeiten → Düsen). Der Leser übernimmt sie
von dort, wählt die Düse vor, die am Slot schon hinterlegt ist, und speichert die gewählte Düse mit der Zuweisung in Filamentor.
Bei älteren Filamentor-Versionen gilt `duesen.json` als Ersatz.

**Drucker ohne Verbindung:** Filamentor kennt die Slots eines Druckers erst, wenn er verbunden ist. Solche Drucker zeigt der
Leser als „nicht verbunden“ an.

**Anmeldung:** Filamentor schützt die API mit HTTP-Basic und dem `APP_PASSWORD` aus der `docker-compose.yml`
(der Benutzername ist egal). Das Passwort in `config.yaml` unter `basic_password` eintragen.
Die Datei `config.yaml` liegt nur auf dem Pi und sollte nicht ins Git-Repository.

## 6. Wandgehäuse

Druckdateien in `gehaeuse/3mf/` (wie bei der Waage):

| Datei | Inhalt | Drucklage |
|---|---|---|
| `Wandleser_Front.3mf` | „Front“ + „Einleger Akzentfarbe“ (Displayrahmen mit Schriftzug FILAMENTOR und NFC-Symbol) | Front unten (liegt schon richtig) |
| `Wandleser_Rueckwand.3mf` | Rückwand mit Schlüssellöchern und Haltern | Wandseite unten |

Außenmaß 121,4 × 144,4 × 44 mm (quer). Der Pi 5 liegt im Gehäuse quer hinter dem Display. Der Einleger ist **bündig 1 mm tief in die Front eingelassen**, nichts wird geklebt.
Die Buchstaben sind im Einleger ausgespart und zeigen das Grau des Gehäuses.

- **Farbig (empfohlen):** In Bambu Studio/OrcaSlicer in der Objektliste das Teil „Einleger Akzentfarbe“ anklicken und Teal
  (Makita-Blau #008C95) zuweisen, „Front“ Grau. Der Farbwechsel betrifft nur die ersten 5 Schichten.
- **Einfarbig:** einfach so drucken, Einleger und Front verschmelzen (Schriftzug dann nicht sichtbar).

Dazu die Rohdaten: `wandgehaeuse.scad` (OpenSCAD, alle Maße als Variablen oben, Schrift Orbitron nötig) und die STL-Dateien
`wandgehaeuse_shell.stl`, `wandgehaeuse_einleger.stl`, `wandgehaeuse_back.stl`. Ansichten: `ansicht_*.png`.
Schriftzug ändern: `logo` und `logo_w` in der .scad-Datei.

**Vor dem Druck messen und in der .scad-Datei anpassen:** sichtbare Fläche `act_w`/`act_h` (angenommen 95 × 54 mm)
und ihre Lage (`win_dx`, `win_dy`), Displaydicke `disp_t` (14,05 mm laut Waveshare) und NFC-Platine (`nfc_w`, `nfc_h`).
Die Druckstifte der Rückwand drücken Display und NFC-Platine gegen die Front. Ihre Länge
berechnet sich aus `disp_t`, deshalb ist dieser Wert wichtig.

Druck: PETG oder PLA, 0,2 mm Schichthöhe, 4 Wände, ohne Stützen. Farben wie bei der Waage: Gehäuse grau, Rückwand und Rahmen Makita-Blau #008C95.
Frontschale mit der Front nach unten drucken, Rückwand mit der Wandseite nach unten.
Die Front ist 2 mm dick. Mehr Material sollte nicht vor der NFC-Antenne sitzen.

Schrauben: 4 × M3 × 8 Senkkopf (Rückwand an Schale), 4 × M2,5 × 6 (Pi),
2 × Holzschraube 4 mm mit Dübel (Schlüssellöcher, Abstand 112,4 mm, senkrecht übereinander).

Montage: Pi auf die Rückwand schrauben, NFC-Platine (Antenne nach vorn) in den Rahmen der Front legen,
Display in die Führung legen, Kabel stecken, Rückwand aufsetzen und verschrauben, an die Wand hängen.

## 7. Dateien

```
app/main.py          Server (Flask), Live-Ereignisse an die Anzeige
app/nfc_reader.py    PN532-Leser, Entprellung, NTAG-Auslesen
app/ndef.py          NDEF-Auswertung (Text, URL, JSON/OpenSpool)
app/filamentor.py    Filamentor-Anbindung (filamentor | mock)
app/web/index.html   Touch-Oberfläche (öffnet sich ohne Server im Demomodus)
printers.example.json  54 Beispieldrucker für den Testmodus
duesen.example.json  Düsen pro Drucker / Typ
config.example.yaml  Einstellungen
scripts/install.sh   Einrichtung auf dem Pi
systemd/             Autostart von Server und Kiosk-Anzeige
gehaeuse/            Wandgehäuse (OpenSCAD + STL)
```
