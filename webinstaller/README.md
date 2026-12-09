# Filamentor-Webinstaller

Firmware per Browser auf die Waage spielen – mit [ESP Web Tools](https://esphome.github.io/esp-web-tools/).
Nach dem Flashen fragt der Installer direkt nach dem WLAN (Improv-Protokoll über USB).

## Variante A: GitHub Pages (empfohlen, nichts installieren)
1. Diesen Ordner `filamentor` als GitHub-Repository hochladen.
2. Im Repository: **Settings → Pages → Source: „GitHub Actions“**.
3. Unter **Actions → Webinstaller → Run workflow** einmal starten (danach automatisch bei jeder Firmware-Änderung).
4. Nach ca. 3–5 Minuten läuft der Installer unter `https://<dein-name>.github.io/<repo>/`.
   Die fertigen `.bin`-Dateien gibt es zusätzlich als Download im Workflow-Lauf.

## Variante B: lokal am PC
```bash
pip install platformio esptool
./build.sh          # baut beide Firmwares (erstes Mal dauert ein paar Minuten)
python3 serve.py    # öffnet http://localhost:8080
```
Windows: `build.sh` in Git Bash oder WSL ausführen.

## Benutzen
- Browser: **Chrome oder Edge** am Computer (Web Serial). Firefox, Safari und Handys gehen nicht.
- ESP32 per USB anstecken → Variante wählen → **Installieren** → Port wählen.
- Neuinstallation: „Gerät löschen“ anhaken. Update: nicht anhaken, dann bleiben WLAN, Kalibrierung und Einstellungen erhalten.
- Danach WLAN eingeben. **Waage (NAS)**: „Gerät besuchen“ → Server-Adresse + Geräte-Token eintragen.
  **Komplettversion**: „Gerät besuchen“ öffnet direkt Filamentor.
- Ohne WLAN-Eingabe öffnet die Waage einen Hotspot: „Filamentor-Waage“ (offen) bzw. „Filamentor“ (Passwort `filamentor`), Seite `http://192.168.4.1`.

## Dateien
| Datei | Zweck |
|---|---|
| `index.html` | Installer-Seite |
| `manifest-waage.json`, `manifest-komplett.json` | ESP Web Tools-Manifeste (Version wird von `build.sh` aus `config.h` übernommen) |
| `firmware/*.bin` | Komplett-Images ab Adresse 0 (Bootloader, Partitionen, App), von `build.sh` erzeugt |
| `build.sh` | baut mit PlatformIO und fügt die Images mit esptool zusammen |
| `serve.py` | lokaler Server (Web Serial braucht https oder localhost) |
| `../.github/workflows/webinstaller.yml` | baut automatisch und veröffentlicht auf GitHub Pages |
