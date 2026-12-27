"""Unsichtbarer Mauszeiger für den Kiosk. cage nimmt immer das Thema „default“, daher liegen die leeren
Zeiger dort (und zusätzlich als Thema filamentor-blank). Aufruf (als root): python3 scripts/blank_cursor.py"""
import os
import struct

DIRS = ["/usr/share/icons/filamentor-blank/cursors", "/usr/share/icons/default/cursors"]
NAMES = ["left_ptr", "default", "arrow", "pointer", "hand2", "text", "xterm", "wait", "watch", "progress",
         "crosshair", "grab", "grabbing", "move", "not-allowed", "col-resize", "row-resize", "top_left_arrow"]


def xcursor():
    size, w = 24, 1
    image = struct.pack("<9I", 36, 0xFFFD0002, size, 1, w, w, 0, 0, 0) + struct.pack("<I", 0)  # 1×1 transparent
    toc = struct.pack("<3I", 0xFFFD0002, size, 16 + 12)
    return b"Xcur" + struct.pack("<3I", 16, 0x10000, 1) + toc + image


data = xcursor()
for src in ("/usr/share/icons/Adwaita/cursors", "/usr/share/icons/DMZ-White/cursors", "/usr/share/icons/breeze_cursors/cursors"):
    if os.path.isdir(src):                       # jeden Zeigernamen des Systems unsichtbar machen
        NAMES += [n for n in os.listdir(src) if n not in NAMES]
for d in DIRS:
    os.makedirs(d, exist_ok=True)
    for n in NAMES:
        with open(os.path.join(d, n), "wb") as f:
            f.write(data)
    print("Unsichtbarer Mauszeiger angelegt:", d)
idx = "/usr/share/icons/filamentor-blank/index.theme"
with open(idx, "w") as f:
    f.write("[Icon Theme]\nName=filamentor-blank\n")
