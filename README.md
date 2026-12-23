# Filamentor mit NAS – Datenbank auf dem UGREEN DXP4800 Plus

Aufteilung:

- **NAS (Docker-Container):** Datenbank (SQLite), Weboberfläche, automatisches Buchen. Läuft rund um die Uhr, Daten liegen auf deinen Platten.
- **ESP32-Waage:** misst nur, liest NFC-Tags und meldet beides alle 0,4 s ans NAS. Tara, Kalibrieren und Tag-Beschreiben steuerst du in der Weboberfläche, die Waage führt es aus.

Die Weboberfläche erreichst du unter **http://<NAS-IP>:8077** – auch wenn die Waage aus ist.

```
filamentor-nas/
├── docker-compose.yml     ← Projekt für UGOS Pro
├── server/                ← Programm (Python, keine Zusatzpakete) + Weboberfläche
│   ├── app.py
│   ├── importers.py       ← FilaMan-/Spoolman-Import
│   ├── printers.py        ← Anbindung Bambu (AMS), Creality K1/K2 (CFS), Snapmaker U1
│   └── web/index.html
├── data/                  ← hier entsteht filamentor.db (leer anlegen)
├── firmware/              ← PlatformIO-Projekt für die Waage (2,8″-TFT oder OLED)
├── gehaeuse/              ← 3MF-Druckdateien für das Waagengehäuse + Anleitung
└── wandleser/             ← NFC-Wandleser: Spule scannen, Drucker/Slot/Düse zuweisen (Raspberry Pi, 4″-Display, Gehäuse)
```

Der **NFC-Wandleser** ist ein eigenes Gerät an der Wand: Spule an den Leser halten, Drucker, Slot und Düse auf dem 4″-Touchdisplay wählen, fertig. Er spricht mit derselben App (ab 1.7.4 mit Düsen). Anleitung, Software und Gehäuse: `wandleser/README.md`.

## 1. Container auf dem NAS einrichten

1. **Docker installieren:** UGOS Pro → App Center → „Docker“ installieren (falls noch nicht da).
2. **Ordner anlegen:** In der Dateien-App z. B. `docker/filamentor` anlegen. Dort hineinkopieren: `docker-compose.yml` und den Ordner `server`. Daneben einen **leeren** Ordner `data` anlegen.
3. **Token festlegen:** In `docker-compose.yml` bei `DEVICE_TOKEN` einen eigenen langen Zufallswert eintragen (z. B. 30 Zeichen). Optional `APP_PASSWORD` setzen, dann fragt der Browser nach einem Passwort (Benutzername egal).
4. **Projekt erstellen:** Docker-App → **Projekt** → **Erstellen** → Name `filamentor`, als Speicherort den Ordner `docker/filamentor` wählen. Die vorhandene `docker-compose.yml` wird übernommen (sonst Inhalt einfügen). Dann erstellen und starten.
5. Im Browser **http://<NAS-IP>:8077** öffnen. Die Oberfläche zeigt „Keine Waage verbunden“, bis die Waage läuft.

Das Image `python:3.12-alpine` lädt das NAS beim ersten Start einmal aus dem Internet.

**Wenn UGOS die relativen Pfade (`./server`, `./data`) nicht annimmt:** durch die vollen Pfade ersetzen, z. B. `/volume1/docker/filamentor/server:/app:ro` und `/volume1/docker/filamentor/data:/data`. Den genauen Pfad zeigt die Dateien-App in den Ordnereigenschaften.

**Tipps:**
- Gib dem NAS im Router eine **feste IP-Adresse**, sonst findet die Waage es nach einem Neustart evtl. nicht mehr.
- Nimm den Ordner `data` in deine NAS-Sicherung auf. Zusätzlich gibt es unter „Übersicht → Export herunterladen“ eine JSON-Sicherung.
- Port 8077 belegt? In `docker-compose.yml` links ändern, z. B. `"8090:8077"`, und in der Firmware ebenfalls.

## 2. Waage flashen

Hardware und Verdrahtung wie bisher (ESP32 + HX711 an GPIO 16/17, PN532 + OLED an I2C 21/22).

**Am einfachsten: Webinstaller** (Chrome/Edge, siehe `webinstaller/README.md`) – flashen, WLAN eingeben,
dann auf der Einrichtungsseite der Waage (`http://<IP-der-Waage>/`) eintragen:
   - Server-Adresse = `http://<NAS-IP>:8077`
   - Geräte-Token = derselbe Wert wie `DEVICE_TOKEN` in `docker-compose.yml`
   - Name – nur ändern, wenn du mehrere Waagen hast

**Alternativ mit PlatformIO:** Ordner `firmware` in VS Code öffnen → **Upload**. Voreinstellungen kannst du
optional in `firmware/src/config.h` setzen; Werte von der Einrichtungsseite haben Vorrang.

Das Display zeigt unten die IP der Waage, „Einrichten: http://…“ solange der Server fehlt, oder „Server offline“
bzw. „WLAN getrennt“. Ohne WLAN öffnet die Waage den Hotspot „Filamentor-Waage“ (Seite `http://192.168.4.1`).
Im seriellen Monitor (115200 Baud) steht bei falschem Token „Geräte-Token prüfen“.

Die Kalibrierung speichert die Waage selbst. Wenn du vorher die ESP32-Komplettversion benutzt hast, bleibt sie erhalten.

## 3. Bedienung

- **Kalibrieren:** oben „Kalibrieren“ → Waage leer → Tara → bekanntes Gewicht auflegen (500–1000 g) → Gewicht eintragen.
- **Neue Spule:** Spule mit Tag auflegen → „Unbekannter Tag“ → „Neue Spule“ → Daten und Leerspulengewicht eintragen. Das Restgewicht wird sofort gebucht.
- **Danach:** Spule nach dem Druck kurz auflegen. Ist das Gewicht 1,5 s stabil, bucht das NAS automatisch, wenn sich mindestens 2 g geändert haben (einstellbar unter ⚙).
- **Auf NFC-Tag schreiben:** schreibt die Spulen-ID im FilaMan-ähnlichen JSON-Format auf NTAG213/215/216.
- **Mehrere Waagen:** jede Waage mit eigenem `DEVICE_NAME` flashen. Oben erscheint dann eine Auswahl.

## 4. Drucker anbinden (AMS / CFS) – Verbrauch automatisch abziehen

Im Tab **Drucker** → **+ Drucker**. Danach zeigt Filamentor die Slots des AMS bzw. CFS live an. Du ordnest jedem Slot einmal eine Spule aus deinem Lager zu – ab dann wird nach jedem Druck automatisch abgebucht. Im Lager sieht jede Spule, in welchem Slot sie steckt.

Spulen mit RFID (Bambu-Spulen im AMS, Creality-RFID-Spulen im CFS) merkt sich Filamentor bei der ersten Zuordnung. Legst du sie später in einen anderen Slot oder Drucker, wird die Zuordnung automatisch nachgezogen.

### Bambu Lab (X1, P1, P2S, X2D, H2D …)

1. Am Drucker: **Einstellungen → WLAN**: die **IP-Adresse** und den **Zugangscode** (8 Zeichen) notieren. Die **Seriennummer** steht unter Einstellungen → Gerät.
2. In Filamentor: Hersteller „Bambu Lab“, IP, Seriennummer und Zugangscode eintragen.

So wird gerechnet:

| Modus am Drucker | Ergebnis |
|---|---|
| **LAN-only + Entwicklermodus** (empfohlen) | Filamentor holt die Druckdatei per FTP und bucht genau die Grammzahl pro Filament laut Slicer auf den richtigen Slot. Abgebrochene Drucke anteilig nach Fortschritt. |
| Normalbetrieb mit Cloud | Status und Slots werden gelesen. Ist FTP gesperrt, rechnet Filamentor bei Bambu-RFID-Spulen über den AMS-Restanteil (ca. ±10 g bei 1 kg). Andere Spulen werden mit **„bitte wiegen“** markiert – einmal auf die Waage legen, fertig. |

Entwicklermodus einschalten: Einstellungen → WLAN → **LAN-only-Modus** an → darunter **Entwicklermodus** an. Achtung: Dann funktionieren Bambu Handy und Cloud-Druck nicht mehr; gedruckt wird über Bambu Studio/OrcaSlicer im LAN.

Welches Filament auf welchem Slot lief, liest Filamentor aus dem Druckbefehl des Slicers (AMS-Zuordnung). Fehlt diese, wird über den aktiven Slot bzw. Farbe und Material zugeordnet.

### Creality K1 / K1C / K1 Max / K1 SE, K2 / K2 Plus / K2 Pro, Hi

Hersteller „Creality“, nur die **IP-Adresse** eintragen – kein Root, keine Zusatzsoftware nötig. K1 und K2 sprechen
dieselbe lokale Schnittstelle (Port 9999). Filamentor liest die verbrauchte Filamentlänge und den gerade aktiven
CFS-Slot und rechnet daraus Gramm (Länge × Querschnitt × Materialdichte). Bei langen Drucken wird zwischendurch alle 10 g gebucht.

- **Mit CFS bzw. CFS-C:** jeder CFS-Slot erscheint einzeln, Creality-RFID-Spulen werden wiedererkannt.
- **Ohne CFS (z. B. K1 mit Spulenhalter):** es gibt einen Slot „Spulenhalter“ – dort die aktuelle Spule zuordnen.

### Snapmaker U1

Hersteller „Snapmaker U1“, **IP-Adresse** eintragen. Filamentor spricht mit Moonraker (Port 7125, sonst 80 – derselbe
Weg wie Fluidd). Einen API-Schlüssel braucht es nur, wenn am Drucker eine Anmeldung für Moonraker eingerichtet ist.

- Die vier Werkzeugköpfe erscheinen als **Kopf 1–4**, mit Material und Farbe der Snapmaker-RFID-Spulen.
- Während des Drucks wird der Verbrauch dem gerade aktiven Kopf zugerechnet. Nach einem fertigen Druck nimmt
  Filamentor die **genauen Gewichte pro Kopf aus der Druckdatei** (wenn der Slicer sie eingetragen hat und sie zu den
  benutzten Köpfen passen), sonst Länge × Dichte. Abgebrochene Drucke werden über die gemessene Länge gebucht.

### Gut zu wissen

- Filamentor muss **während des Drucks** laufen. Drucke, die komplett ohne laufenden Container stattfinden, werden nicht erfasst – dann einmal wiegen.
- Unter „Letzte Drucke“ siehst du jeden Druck mit Verbrauch pro Slot und Rechenweg (3MF, AMS-Rest-%, Länge × Dichte).
- Ein Slot ohne zugeordnete Spule wird dort als „keine Spule zugeordnet“ angezeigt – nichts wird falsch abgebucht.
- Die Waage bleibt die Kontrolle: Wiegen überschreibt immer den gerechneten Wert.

## Etiketten drucken (Brother QL-800)

In jeder Spule: **Etikett drucken**. Auf dem Etikett stehen Hersteller, Material, Farbe (mit Farbfeld), Düsen- und Betttemperatur und ein QR-Code, der die Spule in der App öffnet.

- **Drucker am Windows-PC (Druck-Brücke):** Einstellungen → Etikettendrucker → „meinem PC (Druck-Brücke)“ → **Druck-Brücke herunterladen**. ZIP auf dem PC entpacken, `Start.bat` starten (Adresse und Geräte-Token sind schon eingetragen), optional `Autostart einrichten.bat`. Das Programm holt die Etiketten beim NAS ab und schickt sie unverändert (RAW) an den Brother-Treiber – Druck von jedem Gerät aus, solange der PC an ist. Kein Python nötig, nur Windows PowerShell.
- **Drucker am NAS (USB):** Den QL-800 per USB an den NAS anschließen, am Drucker **„Editor Lite“ ausschalten** (Taste gedrückt halten, bis die grüne LED aus ist) und in der `docker-compose.yml` die Zeilen `devices: - /dev/usb/lp0:/dev/usb/lp0` aktivieren. Danach in der App unter Einstellungen → Etikettendrucker „Speichern & prüfen“.
- Die App erkennt die eingelegte Rolle und wählt das passende Etikett. Unterstützt: DK-11209 (62 × 29), DK-22205 (62 mm endlos), DK-11202 (62 × 100), DK-11201 (29 × 90), DK-11203 (29 × 42), DK-22210 (29 mm endlos), DK-11204 (17 × 54).
- **Drehen:** 0°, 90°, 180° oder 270° – schmale Etiketten (29 × 90, 17 × 54) werden standardmäßig um 90° gedreht bedruckt.
- **Ohne USB am NAS:** „Drucken über → Druckdialog“ nutzt den Brother-Treiber am PC.

## Open Filament Database (Katalog)

Filamentor kann jede Spule mit der [Open Filament Database](https://openfilamentdatabase.org) verknüpfen – einem offenen, gemeinschaftlich gepflegten Filament-Katalog (MIT-Lizenz). Verknüpfte Spulen übernehmen Hersteller, Material, Farbname und Farbcode, Dichte, Drucktemperatur, Spulengewicht, Durchmesser und Leerspulengewicht und werden bei jedem Abgleich aktualisiert. **Das Restgewicht wird nie verändert.**

- **Einzeln:** Spule öffnen → *Katalog* → **Im Katalog suchen** → Hersteller, Material, Filament, Farbe und Größe wählen → **Verknüpfen & übernehmen**.
- **Alle auf einmal:** ⚙ Einstellungen → *Open Filament Database* → **Vorschläge suchen**. Filamentor sucht passende Einträge nach Hersteller, Material und Farbname bzw. Farbcode; sichere Treffer sind vorausgewählt → **Ausgewählte verknüpfen**.
- **Abgleich:** täglich automatisch (abschaltbar) oder mit **Jetzt abgleichen**. Wer an einer verknüpften Spule Hersteller oder Farbe von Hand ändert, bekommt beim nächsten Abgleich wieder die Katalogwerte – dann vorher **Lösen**.
- Die Katalogdaten werden im Ordner `data/ofd` zwischengespeichert; ohne Internet gilt der letzte Stand. Eine andere Quelle (z. B. ein eigener Spiegel) lässt sich mit `OFD_URL` in der `docker-compose.yml` einstellen.
- Die Dichte aus dem Katalog wird auch für Restlänge und den Verbrauch „Länge × Dichte“ der Drucker benutzt.

## Daten übernehmen (Import)

Unter **Übersicht → Importieren → Datei wählen**. Das Format wird automatisch erkannt, vor dem Import siehst du eine Vorschau (neu / aktualisiert / übersprungen).

| Quelle | So exportierst du dort |
|---|---|
| **FilaMan-System** | Admin → Datenbank-Backup & Wiederherstellung → **Inventar exportieren** (`filaman_inventory_….jsonl`). Ein Vollbackup (`filaman_backup_….jsonl` oder älteres `.json`) geht auch. Es werden nur Spulen-Daten gelesen, keine Benutzer oder Passwörter. |
| **FilaMan mit Spoolman-API-Plugin** | `http://<FilaMan>:8000/spoolman/api/v1/export/spools` als JSON speichern |
| **Alte FilaMan-Waage / Spoolman** | In Spoolman die Spulen als JSON exportieren (`/api/v1/export/spools?fmt=json`) |
| **Filamentor** (Claude-App, ESP32-Version, dieser Server) | JSON-Export |

Was übernommen wird: Hersteller, Material, Farbe(n) mit Farbcode, Durchmesser, Netto- und Leerspulengewicht, Restgewicht, Lagerort, Drucktemperatur, Preis, Kaufdatum, NFC-UID, Charge und – bei FilaMan – die Wiege-Ereignisse als Verlauf. Archivierte Spulen werden standardmäßig übersprungen (in der Vorschau umschaltbar).

Ein zweiter Import derselben Datei aktualisiert die Spulen statt sie doppelt anzulegen (IDs `fm-…` für FilaMan, `sm-…` für Spoolman). **Prüfe nach dem Import bei einer Spule Netto- und Leerspulengewicht** – FilaMan speichert diese Werte an mehreren Stellen (Spule, Filament, Hersteller), übernommen wird der jeweils genaueste vorhandene Wert.

Bereits zugewiesene NFC-Tags funktionieren danach sofort auf der Waage, weil die UID mit übernommen wird.

## Datenbank exportieren

Unter **Übersicht → Datenbank exportieren**:

- **JSON** – alle Spulen mit Verlauf, wieder importierbar
- **CSV (Excel)** – Semikolon-getrennt, deutsches Zahlenformat, öffnet per Doppelklick in Excel
- **SQLite-Datenbank** – vollständige, konsistente Kopie der Datenbankdatei (auch im laufenden Betrieb)

Direkt abrufbar auch per `http://<NAS-IP>:8077/api/export`, `/api/export.csv` und `/api/export.db` – z. B. für ein nächtliches Sicherungsskript.

## Automatische Backups

Sobald sich Spulendaten ändern (neue Spule, Buchung auf der Waage, Verbrauch vom Drucker, Import …), sichert
Filamentor die Datenbank automatisch – etwa 20 Sekunden nach der letzten Änderung, damit eine Serie von Änderungen
nur ein Backup ergibt. Die **letzten 30** automatischen Backups bleiben erhalten, ältere werden gelöscht.

- Ablage: `data/backups/filamentor_JJJJ-MM-TT_hh-mm-ss.db` (vollständige SQLite-Datenbank)
- In der App unter **⚙ → Backups**: herunterladen, „Jetzt sichern“ oder **Wiederherstellen**
- Vor jedem Wiederherstellen und vor jedem App-Update entsteht zusätzlich eine Sicherheitskopie
  (`…_vor-wiederherstellung.db`, `…_vor-update.db`; je die letzten 10)
- Wiederherstellen setzt die Spulen auf den Stand des Backups. Drucker, Zuordnungen und Einstellungen bleiben, wie sie sind.

Tipp: Der Ordner `data` gehört in die Sicherung des NAS – dann liegen die Backups auch außerhalb des NAS.

## Updates

### Filamentor-App auf dem NAS
**⚙ → App-Update**:
- **Nach Updates suchen / installieren**: In der `docker-compose.yml` `UPDATE_REPO=deinname/filamentor` eintragen
  (dein öffentliches GitHub-Repository) und das Projekt neu erstellen. Filamentor vergleicht dann mit dem
  Stand auf GitHub (Branch `main`) und installiert neuere Versionen per Knopfdruck.
- **Update-Datei (.zip)**: das Filamentor-Projekt als ZIP (enthält den Ordner `server/`). Nur möglich, wenn
  `APP_PASSWORD` gesetzt ist, weil dabei Programmcode eingespielt wird.

So läuft ein Update ab: Datei prüfen → Datenbank sichern → neue Version nach `data/app` legen → Filamentor startet
im laufenden Container neu (wenige Sekunden). Startet die neue Version nicht, nimmt Filamentor sie beim nächsten
Start automatisch zurück (`data/app-fehlgeschlagen-…`) und läuft mit der Version aus dem Projektordner weiter.
„Zurück zur Version aus dem Projektordner“ entfernt ein eingespieltes Update wieder.
Wenn du den Ordner `server` von Hand durch eine neuere Version ersetzt, gilt automatisch die neuere.

### Waagen-Firmware (per WLAN)
**⚙ → Waagen-Firmware**: `filamentor-waage.bin` hochladen (aus dem Webinstaller-Build bzw. GitHub Actions; eine
`firmware.bin` aus PlatformIO geht auch) und bei der Waage auf **Aktualisieren** tippen. Die Waage lädt die Datei
mit ihrem Geräte-Token, prüft die MD5-Prüfsumme, zeigt den Fortschritt auf dem Display und startet neu.
Kalibrierung, WLAN und Einstellungen bleiben erhalten.

Alternativ direkt an der Waage: Einrichtungsseite `http://<IP-der-Waage>/` → Firmware-Update.
Die Komplettversion (ohne NAS) aktualisierst du in ihrer Weboberfläche unter **⚙ → Firmware-Update**.

Updates per WLAN gibt es ab Firmware **1.2.0** – ältere Waagen einmal per Webinstaller (USB) flashen.
Die Firmware prüft, ob die Datei zur Variante passt (Waage bzw. Komplettversion), und lehnt andere Dateien ab.

## Sicherheit

Die Oberfläche ist für dein Heimnetz gedacht. Gib Port 8077 **nicht** im Router nach außen frei. Für Zugriff von unterwegs nutze den Fernzugriff bzw. VPN deines NAS und setze `APP_PASSWORD`.

## Schnittstelle (für eigene Erweiterungen)

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/api/spools` | alle Spulen |
| POST | `/api/spools` | Spule anlegen/ändern |
| POST | `/api/spools/delete` | `{"id":…}` |
| POST | `/api/import/file` | Datei importieren (Format automatisch, `?dry=1` = Vorschau) |
| GET | `/api/export`, `/api/export.csv`, `/api/export.db` | Export JSON / CSV / SQLite |
| GET | `/api/backups`, `/api/backups/file?name=…` | Backups auflisten / herunterladen |
| POST | `/api/backups/now`, `/api/backups/restore` `{name}` | Backup erstellen / wiederherstellen |
| GET/POST | `/api/firmware`, `/api/firmware/upload`, `/api/firmware/install` `{device}` | Waagen-Firmware |
| GET/POST | `/api/update`, `/api/update/check`, `/api/update/install`, `/api/update/upload`, `/api/update/reset` | App-Update |
| GET | `/api/scale?device=…` | Live-Zustand einer Waage |
| POST | `/api/book`, `/api/tare`, `/api/calibrate`, `/api/nfc/assign`, `/api/nfc/write` | Aktionen (optional `?device=…`) |
| POST | `/api/device/report` | Waage → Server (Header `X-Token`) |
| GET/POST | `/api/printers`, `/api/printers/assign`, `/api/printers/delete` | Drucker und Slot-Zuordnung |
| GET | `/api/jobs` | letzte Drucke mit Verbrauch |

## Fehlersuche

- **Bambu „MQTT-Anmeldung abgelehnt“:** Zugangscode prüfen – er ändert sich, wenn LAN-only aus- und wieder eingeschaltet wird.
- **Bambu „FTP: …“ unter „Letzte Drucke“:** Entwicklermodus ist aus oder der Drucker gibt die Datei nicht heraus. Dann greift AMS-Rest-% bzw. „bitte wiegen“.
- **Creality nicht verbunden:** IP prüfen und ob Creality Print den Drucker im LAN findet. Firmware aktuell halten.
- **Snapmaker U1 nicht verbunden:** IP prüfen – öffnet `http://<IP>` im Browser die Fluidd-Oberfläche, findet auch Filamentor den Drucker. Meldet er „API-Schlüssel“, den Schlüssel aus Fluidd (Einstellungen → Authentifizierung) eintragen.

- **„Noch keine Waage hat sich gemeldet“:** Server-Adresse (IP + Port) und Geräte-Token auf der Einrichtungsseite der Waage prüfen. Am PC testen, ob `http://<NAS-IP>:8077` erreichbar ist.
- **Waage offline, obwohl sie läuft:** WLAN-Empfang am Aufstellort prüfen. Das OLED zeigt, ob WLAN oder Server fehlt.
- **Container startet nicht:** In der Docker-App das Protokoll des Containers ansehen. Meist stimmt ein Pfad bei `volumes` nicht.
- **NFC/Gewicht:** siehe Hinweise zur Hardware – PN532 auf I2C stellen, bei negativem Gewicht A+/A− am HX711 tauschen.

## Firmware flashen – Webinstaller
Am einfachsten über den Browser: siehe `webinstaller/README.md`. Repository auf GitHub hochladen, Pages aktivieren –
GitHub baut die Firmware und stellt den Installer bereit. WLAN, Server-Adresse und Geräte-Token stellst du danach
ohne Neukompilieren ein (Installer bzw. Einrichtungsseite der Waage unter `http://<IP-der-Waage>/`).
