"""Vorschau: eingebaute Elektronik im Unterteil (ohne Deckel und Teller) und Unterseite des Deckels."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import geo, model as M
from render import render, hexrgb

def wire(pts, z, d=1.3):
    """Kabel als Kette dünner Quader entlang der Punkte (x, y)."""
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        out.append(geo.box(min(x0, x1) - d / 2, min(y0, y1) - d / 2, max(x0, x1) + d / 2, max(y0, y1) + d / 2, z, z + d))
    return out

def innen():
    px, py = M.ADAPTER_C
    z0 = M.FLOOR + M.ADAPTER_POST_H                       # Oberkante Schraubdome
    aw, al = M.ADAPTER[0] / 2, M.ADAPTER[1] / 2
    perf = geo.box(px - aw, py - al, px + aw, py + al, z0, z0 + 1.6)                   # Terminal-Adapter
    terms = [geo.box(px + s * aw - (8 if s > 0 else 0), py - 33, px + s * aw + (0 if s > 0 else 8), py + 33, z0 + 1.6, z0 + 11.5) for s in (-1, 1)]
    terms += [geo.box(px + s * (aw - 9.5) - (5 if s > 0 else 0), py - 33, px + s * (aw - 9.5) + (0 if s > 0 else 5), py + 33, z0 + 1.6, z0 + 9.5) for s in (-1, 1)]
    hdr = [geo.box(px - 13.9, py - 25, px - 11.4, py + 25, z0 + 1.6, z0 + 10.1), geo.box(px + 11.4, py - 25, px + 13.9, py + 25, z0 + 1.6, z0 + 10.1)]
    esp = geo.box(px - 14, py - 27.5, px + 14, py + 27.5, z0 + 10.1, z0 + 11.7)          # ESP32 DevKit
    can = geo.box(px - 9, py - 27, px + 9, py - 9, z0 + 11.7, z0 + 14.7)                 # WROOM-Modul (Blech)
    usb = geo.box(px - 4.5, py + 24, px + 4.5, py + 29, z0 + 11.7, z0 + 14.9)            # USB-C hinten
    hxx, hxy = M.HX_C
    hx = geo.box(hxx - 17, hxy - 10.5, hxx + 17, hxy + 10.5, M.FLOOR, M.FLOOR + 1.6)      # HX711 im Rahmen
    hxc = geo.box(hxx - 3, hxy - 4, hxx + 5, hxy + 4, M.FLOOR + 1.6, M.FLOOR + 2.8)
    zc = M.CELL_TOP + 0.5
    red = wire([(M.CELL_FIXED_END + 3, M.PC[1] + 8), (122, M.PC[1] + 8), (122, hxy - 3), (hxx - 17, hxy - 3)], M.FLOOR + 2)
    blk = wire([(M.CELL_FIXED_END + 3, M.PC[1] + 10), (124, M.PC[1] + 10), (124, hxy - 1), (hxx - 17, hxy - 1)], M.FLOOR + 2)
    grn = wire([(M.CELL_FIXED_END + 3, M.PC[1] + 12), (126, M.PC[1] + 12), (126, hxy + 1), (hxx - 17, hxy + 1)], M.FLOOR + 2)
    wht = wire([(M.CELL_FIXED_END + 3, M.PC[1] + 14), (128, M.PC[1] + 14), (128, hxy + 3), (hxx - 17, hxy + 3)], M.FLOOR + 2)
    hxw = wire([(hxx + 17, hxy), (px + aw - 4, hxy), (px + aw - 4, py + 20)], M.FLOOR + 2)
    yb = M.D - M.USB_FRONT - 1.8                          # Flansch der USB-C-Einbaubuchse
    ub = geo.box(M.USB_X - 6, yb - 23, M.USB_X + 6, yb, M.USB_Z - 3.4, M.USB_Z + 3.4)
    uf = geo.box(M.USB_X - M.USB_FLANGE[0] / 2, yb, M.USB_X + M.USB_FLANGE[0] / 2, M.D - M.USB_FRONT, M.USB_Z - M.USB_FLANGE[1] / 2, M.USB_Z + M.USB_FLANGE[1] / 2)
    usbc = wire([(M.USB_X, yb - 23), (M.USB_X, py + 50), (px, py + 50), (px, py + 29)], z0 + 13, 3.2)
    mags = [geo.cyl(x, y, 3, M.H - M.MAG_GAP - M.MAGNET_H, M.H - M.MAG_GAP, 24) for x, y in M.CORNER_POSTS]
    nuts = [geo.cyl(x, M.CC[1], 4.6, M.FLOOR + 2.2, M.FLOOR + 6.2, 6) for x in M.FIXED_HOLES]
    heads = [geo.cyl(x, M.CC[1], 4.2, M.CELL_TOP, M.CELL_TOP + 3.5, 24) for x in M.FIXED_HOLES]
    front = []
    for i, col in enumerate(('#e8c547', '#3f7de0', '#2fae5d', '#c64ae0', '#e0e0e0', '#ff7a1a')):
        x = 151.3 + i * 1.6
        front.append((wire([(x, py - 30), (x, 106), (x, 84), (x, 60)], z0 + 2 if False else M.FLOOR + 1.2, 1.2), col))
    parts = [(M.unterteil(), '#2b2d32'), (M.saeule()[0].moved(M.CC[0], M.CC[1], M.CELL_TOP), '#3a3d44'),
             (geo.box(M.CELL_FIXED_END, M.PC[1] - M.CELL_W / 2, M.CELL_FREE_END, M.PC[1] + M.CELL_W / 2, M.CELL_BOTTOM, M.CELL_TOP), '#b9bec6'),
             (perf, '#1d4f9c'), (ub, '#1b1b1d'), (uf, '#1b1b1d'), (esp, '#16181c'), (can, '#c9ccd1'), (usb, '#9aa0a8'), (hx, '#1d7a47'), (hxc, '#111111')]
    parts += [(h, '#111111') for h in hdr]
    parts += [(t, '#2f7d3a') for t in terms]
    parts += [(m, '#c9ccd2') for m in mags + nuts + heads]
    for ws, col in ((red, '#d32f2f'), (blk, '#151515'), (grn, '#2e9e4f'), (wht, '#f2f2f2'), (usbc, '#3a3a3a'), (hxw, '#e8c547')):
        parts += [(w, col) for w in ws]
    for ws, col in front:
        parts += [(w, col) for w in ws]
    return parts

def deckel_unten():
    lid, inl = M.deckel_parts()                              # Druckrichtung = Unterseite oben
    dx, dy = M.DISP_C
    nx, ny = M.NFC_C
    yy = lambda y: M.D - y                                   # Druckrichtung: y gespiegelt durch die Drehung
    disp = geo.box(dx - 43, yy(dy) - 25, dx + 43, yy(dy) + 25, M.LID + 0.0, M.LID + 1.6)
    dmod = geo.box(dx - 35, yy(dy) - 24, dx + 28, yy(dy) + 24, M.LID + 1.6, M.LID + 4.0)
    pin = geo.box(dx + 36, yy(dy) - 18, dx + 40, yy(dy) + 18, M.LID + 1.6, M.LID + 10)
    pn = geo.box(nx - M.PN532[0] / 2, yy(ny) - M.PN532[1] / 2, nx + M.PN532[0] / 2, yy(ny) + M.PN532[1] / 2, M.LID, M.LID + 1.6)
    pnc = geo.box(nx - 6, yy(ny) - 6, nx + 6, yy(ny) + 6, M.LID + 1.6, M.LID + 2.6)
    mags = [geo.cyl(x, yy(y), 3, M.LID, M.LID + M.MAGNET_H, 24) for x, y in M.CORNER_POSTS]
    return [(lid, '#1f2125'), (disp, '#b0182c'), (dmod, '#d9d9d9'), (pin, '#111111'), (pn, '#b0182c'), (pnc, '#111111')] + [(m, '#c9ccd2') for m in mags]

def project(parts, pts, elev, azim, size, ss=2):
    Wp, Hp = size[0] * ss, size[1] * ss
    a, e = np.radians(azim), np.radians(elev)
    Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(e - np.pi / 2), -np.sin(e - np.pi / 2)], [0, np.sin(e - np.pi / 2), np.cos(e - np.pi / 2)]])
    Rm = Rx @ Rz
    allV = np.vstack([np.array(m.v) for m, _ in parts]); c = (allV.min(0) + allV.max(0)) / 2
    P = (allV - c) @ Rm.T; span = max(np.ptp(P[:, 0]) / Wp, np.ptp(P[:, 1]) / Hp) * 1.18
    S = (np.array(pts, float) - c) @ Rm.T
    return [((sx / span + Wp / 2) / ss, (Hp / 2 - sy / span) / ss) for sx, sy, _ in S]

def labels(path, parts, items, elev, azim, size, title):
    im = Image.open(path).convert("RGB"); d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    except OSError:
        f = ft = ImageFont.load_default()
    d.text((40, 30), title, fill=(236, 233, 225), font=ft)
    pts = project(parts, [p for p, _, _ in items], elev, azim, size)
    for (x, y), (_, text, (ox, oy)) in zip(pts, items):
        tx, ty = x + ox, y + oy
        d.line([(x, y), (tx, ty)], fill=(255, 122, 26), width=2)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 77, 26))
        bb = d.textbbox((tx, ty), text, font=f); pad = 7
        d.rounded_rectangle([bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad], 8, fill=(20, 22, 26), outline=(255, 122, 26), width=2)
        d.text((tx, ty), text, fill=(236, 233, 225), font=f)
    im.save(path)

if __name__ == "__main__":
    os.makedirs("vorschau", exist_ok=True)
    size = (1800, 1250)
    p = innen(); px, py = M.ADAPTER_C; z0 = M.FLOOR + M.ADAPTER_POST_H
    render(p, "vorschau/innen.png", elev=48, azim=-35, size=size)
    labels("vorschau/innen.png", p, [
        ((px, py - 18, z0 + 14), "ESP32 auf Terminal-Adapter (4 × M3)", (40, -230)),
        ((M.HX_C[0], M.HX_C[1], M.FLOOR + 2), "HX711 im Rahmen", (230, 60)),
        (((M.CELL_FIXED_END + M.CELL_FREE_END) / 2 - 15, M.PC[1], M.CELL_TOP), "Wägezelle (5 kg)", (-260, -150)),
        ((M.CC[0], M.CC[1], M.CELL_TOP + 20), "Säule → Teller", (-80, -190)),
        ((M.FIXED_HOLES[0], M.PC[1], M.CELL_TOP + 3), "M5 × 20 von oben, Muttern im Sockel", (-420, 40)),
        ((M.CORNER_POSTS[0][0], M.CORNER_POSTS[0][1], M.H - M.MAG_GAP), "Magnet 6 × 3 mm (4 ×)", (-60, 90)),
        ((156, 92, M.FLOOR + 4), "Kabel zu Display + NFC-Leser (im Deckel)", (-470, 120)),
        ((M.USB_X, M.D - 4, M.USB_Z + 3), "USB-C-Einbaubuchse (Rückwand)", (-150, -130)),
    ], 48, -35, size, "Unterteil – eingebaute Elektronik (Deckel und Teller abgenommen)")
    q = deckel_unten()
    render(q, "vorschau/deckel_innen.png", elev=55, azim=-20, size=(1600, 1000))
    dx, dy = M.DISP_C; nx, ny = M.NFC_C
    labels("vorschau/deckel_innen.png", q, [
        ((dx, M.D - dy, M.LID + 4), "2,8″-Display mit Klemmen", (-60, -200)),
        ((nx, M.D - ny, M.LID + 2.6), "PN532 NFC-Leser (unter dem NFC-Feld)", (-200, -170)),
        ((M.CORNER_POSTS[1][0], M.D - M.CORNER_POSTS[1][1], M.LID + 3), "Magnet (4 ×)", (-80, 80)),
    ], 55, -20, (1600, 1000), "Deckel von unten – Display und NFC-Leser")
    print("ok")
