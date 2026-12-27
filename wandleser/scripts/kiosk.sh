#!/bin/sh
# Startet die Anzeige im Vollbild. Läuft innerhalb von cage (Wayland).
# ROTATE: 0, 90, 180 oder 270 – das 4,3-Zoll-Display arbeitet quer (800 x 480), so ist es eingebaut;
# 180, falls das Bild auf dem Kopf steht; 90 bzw. 270 für hochkant.
ROT="${ROTATE:-0}"
OUT=$(wlr-randr 2>/dev/null | awk '/^DSI/{print $1; exit}')
if [ -n "$OUT" ] && [ "$ROT" != "0" ]; then
  wlr-randr --output "$OUT" --transform "$ROT"
fi
exec "${CHROMIUM:-chromium}" --ozone-platform=wayland --kiosk --noerrdialogs --disable-infobars --no-first-run \
  --touch-events=enabled --overscroll-history-navigation=0 --disable-pinch \
  --password-store=basic --app=http://127.0.0.1:8080
