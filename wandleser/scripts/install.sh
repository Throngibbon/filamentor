#!/usr/bin/env bash
# Installation auf Raspberry Pi OS (Bookworm/Trixie, Lite reicht).
# Aufruf im Programmordner:  sudo ./scripts/install.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
USER_NAME="${SUDO_USER:-pi}"

echo "==> Pakete installieren"
apt-get update
apt-get install -y python3-venv python3-pip python3-dev build-essential i2c-tools cage wlr-randr
apt-get install -y chromium-browser 2>/dev/null || apt-get install -y chromium
CHROMIUM="$(command -v chromium-browser || command -v chromium)"

echo "==> I2C einschalten"
raspi-config nonint do_i2c 0 || true
usermod -aG i2c,gpio,video,input,render "$USER_NAME" || true

echo "==> Display (Waveshare 4.3inch DSI LCD, treiberfrei)"
CFG=/boot/firmware/config.txt; [ -f "$CFG" ] || CFG=/boot/config.txt
grep -q "^dtoverlay=vc4-kms-dsi-7inch" "$CFG" || echo "dtoverlay=vc4-kms-dsi-7inch" >> "$CFG"
chmod +x "$DIR/scripts/kiosk.sh"

echo "==> Python-Umgebung"
sudo -u "$USER_NAME" python3 -m venv "$DIR/venv"
sudo -u "$USER_NAME" "$DIR/venv/bin/pip" install -q -r "$DIR/requirements.txt"

[ -f "$DIR/config.yaml" ]   || sudo -u "$USER_NAME" cp "$DIR/config.example.yaml" "$DIR/config.yaml"
[ -f "$DIR/printers.json" ] || sudo -u "$USER_NAME" cp "$DIR/printers.example.json" "$DIR/printers.json"
[ -f "$DIR/duesen.json" ]   || sudo -u "$USER_NAME" cp "$DIR/duesen.example.json" "$DIR/duesen.json"

echo "==> HDMI-CEC nicht als Maus verwenden (sonst zeigt cage einen Mauszeiger)"
cp "$DIR/udev/90-wandleser-hdmi-cec.rules" /etc/udev/rules.d/
udevadm control --reload && udevadm trigger --subsystem-match=input

echo "==> Unsichtbarer Mauszeiger"
python3 "$DIR/scripts/blank_cursor.py"

echo "==> Neustart-Knopf erlauben"
echo "$USER_NAME ALL=(root) NOPASSWD: /usr/bin/systemctl reboot, /usr/bin/systemctl restart nfc-kiosk nfc-station" > /etc/sudoers.d/nfc-wandleser
chmod 440 /etc/sudoers.d/nfc-wandleser
visudo -cf /etc/sudoers.d/nfc-wandleser >/dev/null || rm -f /etc/sudoers.d/nfc-wandleser

echo "==> Dienste einrichten"
for s in nfc-station nfc-kiosk; do
  sed -e "s#__USER__#$USER_NAME#g" -e "s#__DIR__#$DIR#g" -e "s#__CHROMIUM__#$CHROMIUM#g" \
      "$DIR/systemd/$s.service" > "/etc/systemd/system/$s.service"
done
systemctl daemon-reload
systemctl enable nfc-station nfc-kiosk
systemctl set-default graphical.target

echo
echo "Fertig. Jetzt config.yaml anpassen (basic_password = APP_PASSWORD aus Filamentor)"
echo "und neu starten:  sudo reboot"
echo "PN532 prüfen:     sudo i2cdetect -y 1   (Adresse 24 muss erscheinen)"
