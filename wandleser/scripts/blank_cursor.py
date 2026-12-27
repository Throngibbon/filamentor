"""Legt ein unsichtbares Mauszeiger-Thema an (filamentor-blank), damit im Kiosk kein Pfeil zu sehen ist.
Aufruf (als root): python3 scripts/blank_cursor.py"""
import os
import struct

DIR = "/usr/share/icons/filamentor-blank/cursors"
NAMES = ["left_ptr", "default", "arrow", "pointer", "hand2", "text", "xterm", "wait", "watch", "progress",
         "crosshair", "grab", "grabbing", "move", "not-allowed", "col-resize", "row-resize", "top_left_arrow"]


def xcursor():
    size, w = 24, 1
    image = struct.pack("<9I", 36, 0xFFFD0002, size, 1, w, w, 0, 0, 0) + struct.pack("<I", 0)  # 1×1 transparent
    toc = struct.pack("<3I", 0xFFFD0002, size, 16 + 12)
    return b"Xcur" + struct.pack("<3I", 16, 0x10000, 1) + toc + image


os.makedirs(DIR, exist_ok=True)
data = xcursor()
for n in NAMES:
    with open(os.path.join(DIR, n), "wb") as f:
        f.write(data)
with open(os.path.join(os.path.dirname(DIR), "index.theme"), "w") as f:
    f.write("[Icon Theme]\nName=filamentor-blank\n")
print("Unsichtbarer Mauszeiger angelegt:", DIR)
