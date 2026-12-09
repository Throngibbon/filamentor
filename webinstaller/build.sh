#!/usr/bin/env bash
# Baut die Firmwares mit PlatformIO und legt sie als Komplett-Images für den Webinstaller ab.
#   Voraussetzung: Python 3 und  pip install platformio esptool
#   Danach:        python3 serve.py   → Browser öffnet den Installer
set -euo pipefail
cd "$(dirname "$0")"
HERE=$(pwd)
ROOT="$HERE/.."
OUT="$HERE/firmware"
mkdir -p "$OUT"

command -v pio >/dev/null || { echo "PlatformIO fehlt:  pip install platformio esptool"; exit 1; }
ESPTOOL=$(command -v esptool.py || command -v esptool || true)
[ -n "$ESPTOOL" ] || { echo "esptool fehlt:  pip install esptool"; exit 1; }

build() {   # $1 = Projektordner, $2 = Ausgabename
  local dir="$ROOT/$1" name="$2"
  echo "== Baue $name ($1)"
  pio run -d "$dir" -e esp32dev
  local b="$dir/.pio/build/esp32dev"
  local app0
  app0=$(find "${PLATFORMIO_CORE_DIR:-$HOME/.platformio}/packages" -path "*framework-arduinoespressif32*" -name boot_app0.bin | head -1)
  [ -n "$app0" ] || { echo "boot_app0.bin nicht gefunden"; exit 1; }
  "$ESPTOOL" --chip esp32 merge_bin -o "$OUT/$name.bin" \
    --flash_mode dio --flash_freq 40m --flash_size 4MB \
    0x1000 "$b/bootloader.bin" 0x8000 "$b/partitions.bin" 0xe000 "$app0" 0x10000 "$b/firmware.bin"
  echo "   -> webinstaller/firmware/$name.bin ($(du -h "$OUT/$name.bin" | cut -f1))"
}

build firmware filamentor-waage
if [ -d "$ROOT/firmware-komplett" ]; then
  # Weboberfläche der Komplettversion in die Firmware einbetten
  python3 "$ROOT/firmware-komplett/tools/embed_web.py"
  build firmware-komplett filamentor-komplett
else
  echo "== Komplettversion nicht im Repository – nur die Waage gebaut"
fi

# Versionen aus config.h in die Manifeste übernehmen
python3 - "$ROOT" "$HERE" <<'EOF'
import json, re, sys, pathlib
root, here = map(pathlib.Path, sys.argv[1:])
for proj, man in (("firmware", "manifest-waage.json"), ("firmware-komplett", "manifest-komplett.json")):
    if not (root / proj).is_dir() or not (here / man).exists():
        continue
    m = re.search(r'#define\s+FW_VERSION\s+"([^"]+)"', (root / proj / "src/config.h").read_text(encoding="utf-8"))
    p = here / man
    d = json.loads(p.read_text(encoding="utf-8"))
    d["version"] = m.group(1)
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"   {man}: Version {d['version']}")
EOF
echo "Fertig. Installer starten:  python3 serve.py"
