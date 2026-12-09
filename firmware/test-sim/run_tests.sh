#!/usr/bin/env bash
# Testet beide Firmwares auf dem PC (Linux/macOS mit g++, git, curl, python3):
#  1. Übersetzen gegen die echten Bibliotheken (ArduinoJson, Adafruit GFX/ILI9341/SSD1306/PN532/BusIO, HX711)
#  2. Simulation der NAS-Waage gegen den echten Filamentor-Server (Waage, NFC-Tag und Display simuliert)
#  3. Simulation der ESP32-Komplettversion (Webserver + Datenbank im Flash)
# Display-Bilder landen als .ppm in ./shots
set -euo pipefail
cd "$(dirname "$0")"
HERE=$(pwd)
FW="$HERE/.."
SERVER="$HERE/../../server"
SOLO="${SOLO:-$HERE/../../firmware-komplett}"   # Pfad zur ESP32-Komplettversion (optional)

mkdir -p libs build shots
cd libs
for r in adafruit/Adafruit-GFX-Library adafruit/Adafruit_ILI9341 adafruit/Adafruit_SSD1306 adafruit/Adafruit-PN532 adafruit/Adafruit_BusIO bogde/HX711 PaulStoffregen/XPT2046_Touchscreen; do
  [ -d "$(basename $r)" ] || git clone -q --depth 1 "https://github.com/$r.git"
done
[ -f ArduinoJson.h ] || curl -sSL -o ArduinoJson.h https://github.com/bblanchon/ArduinoJson/releases/download/v7.2.1/ArduinoJson-v7.2.1.h
cd ..
cp libs/ArduinoJson.h core/ArduinoJson.h
INC="-Icore -Ilibs/Adafruit-GFX-Library/src -Ilibs/Adafruit_ILI9341 -Ilibs/Adafruit_SSD1306 -Ilibs/Adafruit-PN532 -Ilibs/Adafruit_BusIO -Ilibs/HX711/src -Ilibs/XPT2046_Touchscreen"
FLAGS="-std=gnu++17 -Wall -Wextra -DARDUINO=10819"

echo "== 1. Übersetzen (echte Bibliotheks-Header)"
g++ $FLAGS -fsyntax-only $INC -I"$FW/src" "$FW/src/main.cpp" && echo "   NAS-Firmware: ok"
[ -d "$SOLO/src" ] && g++ $FLAGS -fsyntax-only $INC -I"$SOLO/src" "$SOLO/src/main.cpp" && echo "   ESP32-Komplettversion: ok"

echo "== 2. Simulation NAS-Waage gegen den Server"
rm -rf build/nas && cp -r "$FW/src" build/nas
sed -i.bak 's#^\#define SERVER_URL .*#\#define SERVER_URL    "http://127.0.0.1:8111"#; s#^\#define DEVICE_TOKEN .*#\#define DEVICE_TOKEN  "geheim"#; s#^\#define WIFI_SSID .*#\#define WIFI_SSID     "Heimnetz"#; s#^\#define WIFI_PASS .*#\#define WIFI_PASS     "geheim123"#' build/nas/config.h
g++ $FLAGS -O1 -Isim $INC -Ibuild/nas -o build/sim_nas sim_nas.cpp core/core.cpp libs/Adafruit-GFX-Library/src/Adafruit_GFX.cpp -lcrypto
DATA=$(mktemp -d)
(DATA_DIR="$DATA" DEVICE_TOKEN=geheim PORT=8111 python3 -I "$SERVER/app.py" filamentor_test_app >/dev/null 2>&1 &)
sleep 1
./build/sim_nas || true
pkill -f filamentor_test_app || true

if [ -d "$SOLO/src" ]; then
  echo "== 3. Simulation ESP32-Komplettversion"
  rm -rf build/solo && cp -r "$SOLO/src" build/solo
  sed -i.bak 's#^\#define USE_OLED      1#\#define USE_OLED      0#' build/solo/config.h
  g++ $FLAGS -O1 -Isim $INC -Ibuild/solo -o build/sim_solo sim_solo.cpp core/core.cpp core/sim_extra.cpp -lcrypto
  ./build/sim_solo
fi
