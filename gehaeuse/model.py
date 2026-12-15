#!/usr/bin/env python3
"""Filamentor-Waage – parametrisches Gehäuse.

Erzeugt druckfertige 3MF-Dateien (Millimeter, bereits in Druckrichtung):
  Filamentor_Unterteil.3mf        Grundgehäuse mit Lastzellen-Sockel und Platinen-Abstandshaltern
  Filamentor_Deckel.3mf           Deckel mit 2,8″-Display-Fenster und App-Logo links und NFC-Lese-Feld rechts; Einleger (Rahmen, Logo, Schriftzug, NFC-Symbol)
                                  als eigenes Teil → im Slicer andere Farbe zuweisen
  Filamentor_Teller.3mf           Wiegeteller Ø150
  Filamentor_Saeule_Kleinteile.3mf Säule zur Lastzelle + 2 Display-Klemmen
  Filamentor_Passprobe_Display.3mf Kleiner Ausschnitt des Deckels zum Testen der Display-Passung

Alle Maße stehen unten in PARAMETER – anpassen und neu erzeugen:  python3 model.py
"""
import math
import os

import geo
from geo import arc_band, box, circle, cyl, extrude, rect, rrect, stadium, tube

# =========================================================== PARAMETER
W, D, R = 200.0, 252.0, 14.0        # Grundfläche (Breite x Tiefe) und Eckradius
H = 42.0                            # Höhe Unterteil
WALL, FLOOR = 3.0, 4.0              # Wand- und Bodenstärke
LID = 3.0                           # Deckelstärke (davon 1 mm Einleger-Ebene)
INLAY = 1.0                         # Tiefe der farbigen Einleger

PC = (100.0, 177.0)                 # Mitte des Wiegetellers (hinten, damit die Spule das Display nicht verdeckt)
COLUMN_OFFSET = 0.0                 # Säule unter der Tellermitte
CC = (PC[0], PC[1] - COLUMN_OFFSET)  # Mitte der Säule = freies Lastzellen-Ende

# Lastzelle (Biegebalken 80 x 12,7 x 12,7 mm, 5 kg oder 10 kg)
CELL_L, CELL_W = 80.0, 12.7
CELL_HOLE_FROM_END, CELL_HOLE_PITCH = 5.0, 15.0      # Löcher je Ende: 5 mm vom Ende, 15 mm Abstand
SCREW_SLOT_W = 5.4                  # Langloch für M4 (Säule)
PEDESTAL_H = 8.0
# Unsichtbare Befestigung: Deckel hält mit Magneten, Wägezelle wird von oben verschraubt
MAGNET_D, MAGNET_H = 6.0, 3.0       # Neodym-Scheibenmagnet 6 x 3 mm (8 Stück)
MAG_FIT = 0.25                      # Spiel für Einpressen (Ø 6,25)
NUT_AF, NUT_T = 8.0, 4.0            # M5-Mutter (Schlüsselweite, Höhe) – im Sockel eingeschoben
M5_HOLE = 5.5
MAG_GAP = MAGNET_H + 0.4            # Dom unter dem Deckel: Magnet bündig, 0,4 mm Boden darüber
MAG_SEAT = 0.4                      # Luft zwischen den Magneten: der Deckel liegt auf den Wänden auf, nicht auf den Magneten
LIP_CLEAR = 0.9                     # Spiel je Seite zwischen Zentrierlippe und Wand (vorher 0,4 – Deckel ging nicht drauf)
LIP_T, LIP_D = 1.6, 3.0             # Lippe: Stärke und Tiefe; unten 1 mm mit Einführschräge (Stufe)
FOOT_D, FOOT_T = 10.5, 1.0
# USB-C-Einbaubuchse hinten, von innen montiert (Flansch 25 x 8,1 mm, Buchse steht 1,2 mm vor, Löcher Ø 3,2 / 17 mm)
USB_X, USB_Z = W / 2, 14.0          # Mitte der Buchse (x) und Höhe über der Unterkante
USB_FLANGE = (25.0, 8.1)            # Flansch – liegt innen in einer Tasche
USB_FRONT = 1.2                     # so weit steht die Buchse vor dem Flansch vor = Wandstärke an der Buchse
USB_SLOT = (9.4, 3.7)               # Ausschnitt für die Buchse (9 x 3,4 mm)
USB_HOLE_PITCH = 17.0               # Schraubenabstand
USB_HOLE = 3.3                      # Durchgang für die beiliegenden Schrauben (von außen in den Flansch)

# 2,8″-TFT (ILI9341, 320x240, SPI) – Modul mit roter Platine 86 x 50 mm
PCB_L, PCB_W = 86.0, 50.0
GLASS_T = 2.4                       # Glas + Rahmen über der Platine
PCB_T = 1.6
VIEW_W, VIEW_H = 58.5, 44.0         # sichtbare Fläche (aktiv 57,6 x 43,2)
VIEW_DX = 3.5                       # Versatz der sichtbaren Fläche zur Platinenmitte (weg von der Stiftleiste)
DISP_C = (96.0, 48.0)               # Platinenmitte im Deckel (vor der Spule)
BEZEL = 5.0                         # Breite des farbigen Display-Rahmens

EMBLEM_C = (33.0, 48.0)            # App-Logo links neben dem Display
NFC_C = (167.0, 48.0)               # NFC-Symbol rechts = Lese-Feld (PN532 sitzt direkt darunter)

# ESP32-Terminal-Adapter (38 Pin, Schraubklemmen, 63 x 78 mm) – ESP32 steckt obenauf, USB zeigt nach hinten
ADAPTER = (63.0, 78.0)              # Breite (x) x Länge (y) der Platine
ADAPTER_C = (159.5, 145.0)          # Mitte im Unterteil (rechts neben der Wägezelle, hinter den Kabelbügeln)
ADAPTER_PITCH = (56.0, 71.0)        # Lochabstand der 4 Befestigungslöcher (Ø 3 mm, 3,5 mm vom Rand) – nachmessen!
ADAPTER_POST_H = 6.0                # Höhe der Schraubdome (Platz für Lötstellen unter der Platine)
# HX711-Modul (ca. 34 x 21 mm) in einer flachen Mulde hinter dem Adapter, mit Klebepad oder Heißkleber
HX_C, HX_SIZE = (158.0, 204.0), (34.0, 21.0)

# Teller
DISC_R = 75.0                       # Ø150 – Spulen (Ø200) stehen mit dem Flansch sicher darauf
DISC_T = 4.0
DISC_BOTTOM = H + LID + 11.0        # Unterkante Tellerplatte über Boden (Abstand zum Deckel)
PN532 = (42.7, 40.4)                # PN532-Modul (rote Platine)

BED = (256.0, 256.0)                # Druckbett (Bambu X1/P1/X2D/A1; K2 Plus größer)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "3mf")

# =========================================================== Hilfen
CELL_FREE_END = CC[0] + CELL_HOLE_FROM_END + CELL_HOLE_PITCH / 2      # rechtes Ende der Zelle
CELL_FIXED_END = CELL_FREE_END - CELL_L
FIXED_HOLES = [CELL_FIXED_END + CELL_HOLE_FROM_END, CELL_FIXED_END + CELL_HOLE_FROM_END + CELL_HOLE_PITCH]
FREE_HOLES = [CC[0] - CELL_HOLE_PITCH / 2, CC[0] + CELL_HOLE_PITCH / 2]
COL = 30.0                          # Säulenquerschnitt (quadratisch – der Teller kann sich nicht verdrehen)
COL_FIT = 0.5                       # Spiel je Seite zwischen Säule und Teller-Aufnahme (vorher 0,3 – zu stramm)
LEAD_IN = 1.0                       # Einführschräge: Aufnahme unten und Säule oben je 1 mm größer bzw. kleiner
CELL_BOTTOM = FLOOR + PEDESTAL_H
CELL_TOP = CELL_BOTTOM + CELL_W
POST_IN = 11.5                      # Magnet-Pfosten weiter innen: der Dom unter dem Deckel lief vorher in die runde Eckwand (bei 9 mm ~1,3 mm Überschneidung)
CORNER_POSTS = [(POST_IN, POST_IN), (W - POST_IN, POST_IN), (POST_IN, D - POST_IN), (W - POST_IN, D - POST_IN)]
DOME_R = 4.8                        # Außenradius des Magnet-Doms unter dem Deckel (Magnet Ø 6,25 → 1,7 mm Wand)


def rot_rect(cx, cy, l, w, ang):
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2))]


def mesh_of(*bodies):
    m = geo.Mesh()
    for b in bodies:
        m.add(b)
    return m


# Blockschrift (Schablonenraster 6 x 10, Strichstärke 2) – jedes Zeichen: (Kontur, [Innenflächen])
GLYPHS = {
    "F": ([(0, 0), (2, 0), (2, 4), (5, 4), (5, 6), (2, 6), (2, 8), (6, 8), (6, 10), (0, 10)], []),
    "I": ([(0, 0), (2, 0), (2, 10), (0, 10)], []),
    "L": ([(0, 0), (6, 0), (6, 2), (2, 2), (2, 10), (0, 10)], []),
    "A": ([(0, 0), (2, 0), (2, 4), (4, 4), (4, 0), (6, 0), (6, 10), (0, 10)], [[(2, 6), (4, 6), (4, 8), (2, 8)]]),
    "M": ([(0, 0), (2, 0), (2, 6), (3, 4.2), (4, 6), (4, 0), (6, 0), (6, 10), (4, 10), (3, 8), (2, 10), (0, 10)], []),
    "E": ([(0, 0), (6, 0), (6, 2), (2, 2), (2, 4), (5, 4), (5, 6), (2, 6), (2, 8), (6, 8), (6, 10), (0, 10)], []),
    "N": ([(0, 0), (2, 0), (2, 6), (4, 0), (6, 0), (6, 10), (4, 10), (4, 4), (2, 10), (0, 10)], []),
    "T": ([(2, 0), (4, 0), (4, 8), (6, 8), (6, 10), (0, 10), (0, 8), (2, 8)], []),
    "O": ([(0, 0), (6, 0), (6, 10), (0, 10)], [[(2, 2), (4, 2), (4, 8), (2, 8)]]),
    "C": ([(0, 0), (6, 0), (6, 2), (2, 2), (2, 8), (6, 8), (6, 10), (0, 10)], []),
    "R": ([(0, 0), (2, 0), (2, 4), (3, 4), (4, 0), (6, 0), (4.9, 4.4), (6, 5.2), (6, 10), (0, 10)], [[(2, 6.4), (4, 6.4), (4, 8), (2, 8)]]),
}
GLYPH_W = {k: max(x for x, _ in v[0]) for k, v in GLYPHS.items()}


def wordmark(text, x0, y0, unit, gap=1.4):
    """Liefert [(Kontur, [Innenflächen])] in Weltkoordinaten."""
    out, x = [], x0
    for ch in text:
        o, hs = GLYPHS[ch]
        out.append(([(x + px * unit, y0 + py * unit) for px, py in o], [[(x + px * unit, y0 + py * unit) for px, py in h] for h in hs]))
        x += (GLYPH_W[ch] + gap) * unit
    return out


def wordmark_width(text, unit, gap=1.4):
    return (sum(GLYPH_W[c] for c in text) + gap * (len(text) - 1)) * unit


# =========================================================== Unterteil
def unterteil():
    b = []
    # geschlossener Boden, unten nur vier flache Mulden für Gummifüße
    feet = [circle(x, y, FOOT_D / 2, 32) for x, y in ((24, 24), (W - 24, 24), (24, D - 24), (W - 24, D - 24))]
    b.append(extrude(rrect(0, 0, W, D, R), feet, 0, FOOT_T))
    b.append(extrude(rrect(0, 0, W, D, R), [], FOOT_T, FLOOR))
    # Wände aus Geraden + Eckbögen; hinten Kabelkerbe (oben offen)
    z0, z1 = FLOOR, H
    b.append(box(R, 0, W - R, WALL, z0, z1))
    b += rueckwand(z0, z1)
    b.append(box(0, R, WALL, D - R, z0, z1))
    b.append(box(W - WALL, R, W, D - R, z0, z1))
    for cx, cy, a in ((R, R, 180), (W - R, R, 270), (W - R, D - R, 0), (R, D - R, 90)):
        b.append(extrude(arc_band(cx, cy, R - WALL, R, a, a + 90, 14), [], z0, z1))
    # Eckpfosten mit Magnet oben – der Deckel sitzt ohne sichtbare Schrauben
    mr = (MAGNET_D + MAG_FIT) / 2
    for x, y in CORNER_POSTS:
        b.append(cyl(x, y, 5.2, z0, z1 - MAG_GAP - MAG_SEAT - MAGNET_H, 40))
        b.append(tube(x, y, 5.2, mr, z1 - MAG_GAP - MAG_SEAT - MAGNET_H, z1 - MAG_GAP - MAG_SEAT, 40))
        # Steg zur Eckwand: der Pfosten steht frei und wird so seitlich gestützt
        sx, sy = (-1 if x < W / 2 else 1), (-1 if y < D / 2 else 1)
        b.append(extrude(rot_rect(x + sx * 3.4, y + sy * 3.4, 8.0, 2.4, 45 if sx == sy else -45), [], z0, z1 - MAG_GAP - MAG_SEAT))
    # Lastzellen-Sockel (festes Ende): M5 von oben durch die Zelle, Mutter seitlich eingeschoben
    px0, px1, py0, py1 = CELL_FIXED_END - 2.5, CELL_FIXED_END + 27.5, CC[1] - 12, CC[1] + 12
    holes = [circle(x, CC[1], M5_HOLE / 2, 24) for x in FIXED_HOLES]
    nz0 = FLOOR + 2.0
    nz1 = nz0 + NUT_T + 0.4
    na = NUT_AF / 2 + 0.2
    b.append(extrude(rrect(px0, py0, px1, py1, 3), holes, FLOOR, nz0))
    xs = [px0] + [v for x in FIXED_HOLES for v in (x - na, x + na)] + [px1]
    for i in range(0, len(xs), 2):          # Mutterschächte offen zur Vorderseite (-y)
        b.append(box(xs[i], py0, xs[i + 1], py1, nz0, nz1))
    b.append(box(px0, CC[1] + NUT_AF / 2 * 1.16 + 0.3, px1, py1, nz0, nz1))
    b.append(extrude(rrect(px0, py0, px1, py1, 3), holes, nz1, FLOOR + PEDESTAL_H))
    # Schraubdome für den ESP32-Terminal-Adapter (M3 x 8 selbstschneidend, Kernloch 2,6 mm)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.append(tube(ADAPTER_C[0] + sx * ADAPTER_PITCH[0] / 2, ADAPTER_C[1] + sy * ADAPTER_PITCH[1] / 2, 3.6, 1.3,
                          FLOOR, FLOOR + ADAPTER_POST_H, 32))
    # Rahmen für das HX711-Modul (2 mm hohe Leisten, an den Schmalseiten offen für die Kabel)
    hx0, hx1 = HX_C[0] - HX_SIZE[0] / 2 - 0.4, HX_C[0] + HX_SIZE[0] / 2 + 0.4
    hy0, hy1 = HX_C[1] - HX_SIZE[1] / 2 - 0.4, HX_C[1] + HX_SIZE[1] / 2 + 0.4
    b.append(box(hx0 + 4, hy0 - 1.6, hx1 - 4, hy0, FLOOR, FLOOR + 2.5))
    b.append(box(hx0 + 4, hy1, hx1 - 4, hy1 + 1.6, FLOOR, FLOOR + 2.5))
    # Kabelführung Display → Platine: zwei kleine Bügel auf dem Boden
    for y in (86.0, 98.0):
        b.append(box(150, y, 152, y + 6, FLOOR, FLOOR + 8))
        b.append(box(160, y, 162, y + 6, FLOOR, FLOOR + 8))
    return mesh_of(*b)


def rueckwand(z0, z1):
    """Rückwand mit USB-C-Einbaubuchse: innen eine Tasche für den Flansch, außen bleibt die Wand glatt
    und die Buchse schließt bündig ab."""
    out = []
    fx0, fx1 = USB_X - USB_FLANGE[0] / 2 - 0.3, USB_X + USB_FLANGE[0] / 2 + 0.3
    fz0, fz1 = USB_Z - USB_FLANGE[1] / 2 - 0.3, USB_Z + USB_FLANGE[1] / 2 + 0.3
    sx0, sx1 = USB_X - USB_SLOT[0] / 2, USB_X + USB_SLOT[0] / 2
    sz0, sz1 = USB_Z - USB_SLOT[1] / 2, USB_Z + USB_SLOT[1] / 2
    hx = [USB_X - USB_HOLE_PITCH / 2, USB_X + USB_HOLE_PITCH / 2]
    hr = USB_HOLE / 2
    yi, ym, yo = D - WALL, D - USB_FRONT, D
    out.append(box(R, yi, fx0, yo, z0, z1))
    out.append(box(fx1, yi, W - R, yo, z0, z1))
    out.append(box(fx0, yi, fx1, yo, z0, fz0))
    out.append(box(fx0, yi, fx1, yo, fz1, z1))
    # dünne Außenhaut vor der Tasche: Ausschnitt für die Buchse und zwei Schraublöcher
    xs = sorted({fx0, fx1, sx0, sx1} | {h + d for h in hx for d in (-hr, hr)})
    zs = sorted({fz0, fz1, sz0, sz1, USB_Z - hr, USB_Z + hr})
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            in_slot = sx0 < cx < sx1 and sz0 < cz < sz1
            in_hole = any(abs(cx - h) < hr for h in hx) and abs(cz - USB_Z) < hr
            if not (in_slot or in_hole):
                out.append(box(xs[i], ym, xs[i + 1], yo, zs[j], zs[j + 1]))
    return out


# =========================================================== Passprobe Deckelrand
def passprobe_rand():
    """Ecke von Unterteil und Deckel (je 70 x 70 mm, flach) zum Testen der Passung, bevor die großen Teile gedruckt werden."""
    S, HT = 70.0, 10.0
    a = [extrude(rrect(0, 0, S, S, R), [], 0, 1.6)]
    a.append(box(R, 0, S, WALL, 0, HT))
    a.append(box(0, R, WALL, S, 0, HT))
    a.append(extrude(arc_band(R, R, R - WALL, R, 180, 270, 14), [], 0, HT))
    mr = (MAGNET_D + MAG_FIT) / 2
    x, y = CORNER_POSTS[0]
    top = HT - MAG_GAP - MAG_SEAT
    a.append(cyl(x, y, 5.2, 0, top - MAGNET_H, 40))
    a.append(tube(x, y, 5.2, mr, top - MAGNET_H, top, 40))
    b = [extrude(rrect(0, 0, S, S, R), [], 0, LID)]              # Deckel-Ecke, Oberseite unten wie beim echten Deckel
    for step, (za, zb) in enumerate(((0, LIP_D - 1.0), (LIP_D - 1.0, LIP_D))):
        lip0 = WALL + LIP_CLEAR + 0.6 * step
        lip1 = WALL + LIP_CLEAR + LIP_T
        b.append(box(R + 10, lip0, S - 4, lip1, LID + za, LID + zb))
        b.append(box(lip0, R + 10, lip1, S - 4, LID + za, LID + zb))
    b.append(tube(x, y, DOME_R, mr, LID + MAG_GAP - MAGNET_H, LID + MAG_GAP, 40))
    b.append(cyl(x, y, DOME_R, LID, LID + MAG_GAP - MAGNET_H, 40))
    return mesh_of(*a), mesh_of(*b).moved(S + 10, 0, 0)


# =========================================================== Deckel
def deckel_parts(crop=None):
    """Liefert (Deckelkörper, Einleger) in Druckrichtung (Oberseite unten)."""
    window = rect(DISP_C[0] + VIEW_DX - VIEW_W / 2, DISP_C[1] - VIEW_H / 2, DISP_C[0] + VIEW_DX + VIEW_W / 2, DISP_C[1] + VIEW_H / 2)
    bx0, by0 = DISP_C[0] + VIEW_DX - VIEW_W / 2 - BEZEL, DISP_C[1] - VIEW_H / 2 - BEZEL
    bx1, by1 = DISP_C[0] + VIEW_DX + VIEW_W / 2 + BEZEL, DISP_C[1] + VIEW_H / 2 + BEZEL
    bezel_outer = rrect(bx0, by0, bx1, by1, 4)
    ex, ey = EMBLEM_C
    emblem_hole = circle(ex, ey, 20, 72)
    unit = 1.1
    text = "FILAMENTOR"
    tw = wordmark_width(text, unit)
    glyphs = wordmark(text, (bx0 + bx1) / 2 - tw / 2, 6.0, unit)
    # NFC-Symbol (Funkwellen + „NFC“) rechts – genau über dem Leser
    nx, ny = NFC_C
    nfc_marks = [arc_band(nx - 8.6, ny + 6.8, r0, r0 + 1.8, -45, 45, 18) for r0 in (2.0, 6.0, 10.0, 14.0)]
    nfc_glyphs = wordmark("NFC", nx - wordmark_width("NFC", unit) / 2, ny - 18.0, unit)
    nfc_area = rect(nx - PN532[0] / 2, ny - PN532[1] / 2, nx + PN532[0] / 2, ny + PN532[1] / 2)
    corner_holes = []                       # keine Schrauben mehr: der Deckel hält mit Magneten
    plat_hole = rrect(CC[0] - COL / 2 - 5.5, CC[1] - COL / 2 - 5.5, CC[0] + COL / 2 + 5.5, CC[1] + COL / 2 + 5.5, 8)

    if crop:
        outer = rect(*crop)
        inside = lambda poly: all(crop[0] + 1 <= x <= crop[2] - 1 and crop[1] + 1 <= y <= crop[3] - 1 for x, y in poly)
    else:
        outer = rrect(0, 0, W, D, R)
        inside = lambda poly: True

    body, inlay = [], []
    holes_a = [h for h in [window, plat_hole] + corner_holes if inside(h)]
    body.append(extrude(outer, holes_a, 0, LID - INLAY))
    # obere Ebene (Einleger-Ebene): Löcher für alle Einleger
    holes_b = [h for h in [bezel_outer, emblem_hole, plat_hole] + corner_holes if inside(h)]
    holes_b += [g[0] for g in glyphs + nfc_glyphs if inside(g[0])]
    holes_b += [m for m in nfc_marks if inside(m)]
    body.append(extrude(outer, holes_b, LID - INLAY, LID))
    zb0, zb1 = LID - INLAY, LID
    if inside(bezel_outer):
        inlay.append(extrude(bezel_outer, [window], zb0, zb1))
    if inside(emblem_hole):
        # wie das App-Logo: Ring im Uhrzeigersinn von oben, 80 % orange, Lücke oben links (ohne Strich)
        inlay.append(extrude(arc_band(ex, ey, 13.5, 20, -198, 90, 58), [], zb0, zb1))   # Ring (Akzent)
        body.append(extrude(arc_band(ex, ey, 13.5, 20, 90, 162, 16), [], zb0, zb1))     # Lücke in Deckelfarbe
        body.append(extrude(circle(ex, ey, 13.5, 48), [circle(ex, ey, 6.5, 32)], zb0, zb1))
        inlay.append(extrude(circle(ex, ey, 6.5, 32), [], zb0, zb1))
    for m in nfc_marks:
        if inside(m):
            inlay.append(extrude(m, [], zb0, zb1))
    for o, hs in glyphs + nfc_glyphs:
        if inside(o):
            inlay.append(extrude(o, hs, zb0, zb1))
            for h in hs:
                body.append(extrude(h, [], zb0, zb1))
    # Unterseite (z < 0): Zentrierlippe, Display-Tasche, Klemmdome
    if not crop:
        for step, (za, zb) in enumerate(((-LIP_D + 1.0, 0), (-LIP_D, -LIP_D + 1.0))):
            lip0 = WALL + LIP_CLEAR + 0.6 * step          # unterste 1 mm: 0,6 mm weiter innen = Einführschräge
            lip1 = WALL + LIP_CLEAR + LIP_T
            body.append(box(R + 10, lip0, W - R - 10, lip1, za, zb))
            body.append(box(R + 10, D - lip1, W - R - 10, D - lip0, za, zb))
            body.append(box(lip0, R + 10, lip1, D - R - 10, za, zb))
            body.append(box(W - lip1, R + 10, W - lip0, D - R - 10, za, zb))
    # Magnet-Dome über den Eckpfosten (Magnet von unten eingepresst, oben bleibt der Deckel geschlossen)
    if not crop:
        mr = (MAGNET_D + MAG_FIT) / 2
        for x, y in CORNER_POSTS:
            body.append(tube(x, y, DOME_R, mr, -MAG_GAP, -MAG_GAP + MAGNET_H, 40))
            body.append(cyl(x, y, DOME_R, -MAG_GAP + MAGNET_H, 0, 40))
    fr_h = GLASS_T + PCB_T
    px0, py0 = DISP_C[0] - PCB_L / 2 - 0.3, DISP_C[1] - PCB_W / 2 - 0.3
    px1, py1 = DISP_C[0] + PCB_L / 2 + 0.3, DISP_C[1] + PCB_W / 2 + 0.3
    body.append(extrude(rrect(px0 - 2, py0 - 2, px1 + 2, py1 + 2, 2), [rect(px0, py0, px1, py1)], -fr_h, 0))
    for yb in (py0 - 2 - 4.0, py1 + 2 + 4.0):
        body.append(tube(DISP_C[0], yb, 3.8, 1.25, -fr_h, 0, 28))
        body.append(box(DISP_C[0] - 3.8, min(yb, py0 - 2) if yb < py0 else py1 + 2, DISP_C[0] + 3.8,
                        py0 - 2 if yb < py0 else max(yb, py1 + 2), -fr_h, 0))
    # NFC-Leser (PN532) direkt unter dem NFC-Symbol: Rahmen, Stiftleiste zeigt zum Display
    ex, ey = NFC_C
    if inside(nfc_area):
        qx, qy = PN532[0] / 2 + 0.4, PN532[1] / 2 + 0.4
        fh = PCB_T + 2.4                       # Platine + Platz für Kleber/Klemme
        body.append(box(ex - qx - 2, ey - qy - 2, ex + qx + 2, ey - qy, -fh, 0))
        body.append(box(ex - qx - 2, ey + qy, ex + qx + 2, ey + qy + 2, -fh, 0))
        body.append(box(ex + qx, ey - qy, ex + qx + 2, ey + qy, -fh, 0))
        body.append(box(ex - qx - 2, ey - qy, ex - qx, ey - 8, -fh, 0))     # linke Seite offen für das Kabel
        body.append(box(ex - qx - 2, ey + 8, ex - qx, ey + qy, -fh, 0))
    # Drehen: Oberseite aufs Druckbett
    flip = lambda bodies: mesh_of(*bodies).rotated_x(LID, D)     # drehen, nicht spiegeln – sonst steht die Schrift verkehrt
    return flip(body), flip(inlay)


# =========================================================== Säule
def saeule():
    """Quadratische Hohlsäule: unten Platte mit Langlöchern, oben/unten Kabeldurchlass zur Tellermitte (+y)."""
    h = DISC_BOTTOM - CELL_TOP
    half, wall = COL / 2, 3.0
    b = [extrude(rrect(-half, -half, half, half, 3), [stadium(x - CC[0], 0, 8, SCREW_SLOT_W) for x in FREE_HOLES], 0, 4)]
    # Wände; +y-Wand mit Kabelschlitz oben (zum NFC-Leser) und unten (ins Gehäuse).
    # Die obersten 2 mm sind außen schmaler (in zwei Stufen) – so findet die Säule leicht in den Teller.
    slot = 5.0
    for z0, z1, d in ((4, h - 2, 0.0), (h - 2, h - 1, LEAD_IN / 2), (h - 1, h, LEAD_IN)):
        o, w2 = half - d, wall - d
        b.append(box(-o, -o, o, -o + w2, z0, z1))
        b.append(box(-o, -o + w2, -o + w2, o - w2, z0, z1))
        b.append(box(o - w2, -o + w2, o, o - w2, z0, z1))
        b.append(box(-o, o - w2, -slot, o, z0, z1))
        b.append(box(slot, o - w2, o, o, z0, z1))
    b.append(box(-slot, half - wall, slot, half, 14, h - 10))      # Steg zwischen den beiden Schlitzen
    return mesh_of(*b), h


def klemme():
    return extrude(rrect(0, 0, 12, 18, 2), [circle(6, 4.5, 1.7, 24)], 0, 2.2)


# =========================================================== Teller
def teller_parts():
    """Liefert (Teller, Akzentring) in Druckrichtung (Oberseite unten)."""
    body, inlay = [], []
    body.append(extrude(circle(0, 0, DISC_R, 180), [], 0, DISC_T - INLAY))
    ring_o, ring_i = DISC_R - 4, DISC_R - 7          # dünner Akzentring am Rand
    body.append(extrude(circle(0, 0, DISC_R, 180), [circle(0, 0, ring_o, 180)], DISC_T - INLAY, DISC_T))
    body.append(extrude(circle(0, 0, ring_i, 180), [], DISC_T - INLAY, DISC_T))
    inlay.append(extrude(circle(0, 0, ring_o, 180), [circle(0, 0, ring_i, 180)], DISC_T - INLAY, DISC_T))
    # Aufnahme für die quadratische Säule
    i, w = COL / 2 + COL_FIT, 3.0
    body.append(extrude(rrect(-i - w, -i - w, i + w, i + w, 4), [rect(-i, -i, i, i)], -8, 0))
    # Einführschräge am offenen Ende der Aufnahme (zwei Stufen)
    body.append(extrude(rrect(-i - w, -i - w, i + w, i + w, 4), [rect(-i - LEAD_IN / 2, -i - LEAD_IN / 2, i + LEAD_IN / 2, i + LEAD_IN / 2)], -9, -8))
    body.append(extrude(rrect(-i - w, -i - w, i + w, i + w, 4), [rect(-i - LEAD_IN, -i - LEAD_IN, i + LEAD_IN, i + LEAD_IN)], -10, -9))
    for k in range(6):
        a = 30 + 60 * k
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        r0, r1 = i + w - 1.0, DISC_R - 9
        c = ((r0 + r1) / 2 * ca, (r0 + r1) / 2 * sa)
        body.append(extrude(rot_rect(c[0], c[1], r1 - r0, 3.0, a), [], -6, 0))
    flip = lambda bodies: mesh_of(*bodies).rotated_x(DISC_T)
    return flip(body), flip(inlay)


# =========================================================== Ausgabe
def center_on_bed(meshes):
    (x0, y0, z0), (x1, y1, _) = mesh_of(*meshes).bounds()
    dx, dy = BED[0] / 2 - (x0 + x1) / 2, BED[1] / 2 - (y0 + y1) / 2
    return [m.moved(dx, dy, -z0) for m in meshes]


def report(name, meshes):
    for m in meshes:
        bad, vol = geo.check(m)
        if bad:
            raise SystemExit(f"{name}: {bad} offene Kanten")
    (x0, y0, z0), (x1, y1, z1) = mesh_of(*meshes).bounds()
    vol = sum(geo.check(m)[1] for m in meshes)
    print(f"  {name:34s} {x1 - x0:6.1f} x {y1 - y0:6.1f} x {z1 - z0:5.1f} mm   ~{vol / 1000 * 1.24:5.0f} g PLA (massiv)")


def main():
    os.makedirs(OUT, exist_ok=True)
    print("Erzeuge 3MF-Dateien:")

    base = center_on_bed([unterteil()])
    report("Unterteil", base)
    geo.write_3mf(os.path.join(OUT, "Filamentor_Unterteil.3mf"), [("Unterteil", [("Unterteil", base[0])])], "Filamentor – Unterteil")

    lid, inl = deckel_parts()
    lid, inl = center_on_bed([lid, inl])
    report("Deckel (mit Einlegern)", [lid, inl])
    geo.write_3mf(os.path.join(OUT, "Filamentor_Deckel.3mf"), [("Deckel", [("Deckel", lid), ("Einleger Akzentfarbe", inl)])], "Filamentor – Deckel")

    disc, mark = teller_parts()
    disc, mark = center_on_bed([disc, mark])
    report("Teller (mit Akzentring)", [disc, mark])
    geo.write_3mf(os.path.join(OUT, "Filamentor_Teller.3mf"), [("Teller", [("Teller", disc), ("Akzentring", mark)])], "Filamentor – Teller")

    col, hcol = saeule()
    k1, k2 = klemme(), klemme()
    parts = [col.moved(-30, 0, 0), k1.moved(5, -20, 0), k2.moved(5, 2, 0)]
    shift = center_on_bed([mesh_of(*parts)])[0]
    (sx0, sy0, _), _ = mesh_of(*parts).bounds()
    (tx0, ty0, _), _ = shift.bounds()
    parts = [p.moved(tx0 - sx0, ty0 - sy0, 0) for p in parts]
    report("Säule + 2 Klemmen", parts)
    geo.write_3mf(os.path.join(OUT, "Filamentor_Saeule_Kleinteile.3mf"),
                  [("Säule", [("Säule", parts[0])]), ("Display-Klemme 1", [("Display-Klemme 1", parts[1])]),
                   ("Display-Klemme 2", [("Display-Klemme 2", parts[2])])], "Filamentor – Säule und Kleinteile")

    crop = (DISP_C[0] - PCB_L / 2 - 14, DISP_C[1] - PCB_W / 2 - 16, DISP_C[0] + PCB_L / 2 + 14, DISP_C[1] + PCB_W / 2 + 14)
    t_lid, t_inl = deckel_parts(crop)
    t_lid, t_inl = center_on_bed([t_lid, t_inl])
    report("Passprobe Display", [t_lid, t_inl])
    geo.write_3mf(os.path.join(OUT, "Filamentor_Passprobe_Display.3mf"), [("Passprobe Display", [("Passprobe", t_lid), ("Rahmen Akzentfarbe", t_inl)])], "Filamentor – Passprobe Display")
    pa, pb = center_on_bed([*passprobe_rand()])
    report("Passprobe Deckelrand", [pa, pb])
    geo.write_3mf(os.path.join(OUT, "Filamentor_Passprobe_Deckelrand.3mf"),
                  [("Ecke Unterteil", [("Ecke Unterteil", pa)]), ("Ecke Deckel", [("Ecke Deckel", pb)])], "Filamentor – Passprobe Deckelrand")
    print(f"Säulenhöhe {hcol:.1f} mm · Gesamthöhe Waage ca. {DISC_BOTTOM + DISC_T:.0f} mm (ohne Füße)")


if __name__ == "__main__":
    main()
