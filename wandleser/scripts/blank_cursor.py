"""Unsichtbarer Mauszeiger für den Kiosk. cage nimmt immer das Thema „default“, daher liegen die leeren
Zeiger dort (und zusätzlich als Thema filamentor-blank). Aufruf (als root): python3 scripts/blank_cursor.py"""
import os
import struct

DIRS = ["/usr/share/icons/filamentor-blank/cursors", "/usr/share/icons/default/cursors"]
NAMES = ["left_ptr", "default", "arrow", "pointer", "hand2", "text", "xterm", "wait", "watch", "progress",
         "crosshair", "grab", "grabbing", "move", "not-allowed", "col-resize", "row-resize", "top_left_arrow"]


def xcursor():
    """Durchsichtige Zeiger in den Größen 24, 32, 48 und 64 (ein 1×1-Bild verwerfen manche Systeme)."""
    sizes = [24, 32, 48, 64]
    head = 16 + 12 * len(sizes)
    toc, chunks, pos = b"", b"", head
    for n in sizes:
        chunk = struct.pack("<9I", 36, 0xFFFD0002, n, 1, n, n, 0, 0, 0) + bytes(4 * n * n)
        toc += struct.pack("<3I", 0xFFFD0002, n, pos)
        chunks += chunk
        pos += len(chunk)
    return b"Xcur" + struct.pack("<3I", 16, 0x10000, len(sizes)) + toc + chunks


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
