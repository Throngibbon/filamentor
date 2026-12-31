"""Filamentor-Waage „M“ – schmale Bauform, Spule hochkant.

Teile (alle Maße in mm, x nach rechts, y nach hinten, z nach oben; Ursprung vorne links unten):
  Bodenplatte   118 x 250 x 5, Schrauben von unten versenkt, Zellensockel und Platinen-Dome
  Gehäuse       Schale mit Schräge (Display), Öffnung für die Mulde, USB-C rechts
  Arm           fester NFC-Arm (PN532 steckt senkrecht darin), von unten angeschraubt
  Mulde         wiegt – liegt über das Distanzstück auf dem freien Ende der Wägezelle
  Distanzstück  zwischen Wägezelle und Mulde
  Display-Rahmen  hält das 2,8″-Display (4x M3 von unten)

python3 model_m.py  → 3mf_m/*.3mf und vorschau_m/*.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo
from geo import box, cyl, tube, extrude, rrect, rect, circle, arc_band

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "3mf_m")
PRE = os.path.join(HERE, "vorschau_m")

# ------------------------------------------------------------------ Hauptmaße
BW, BL = 118.0, 250.0          # Grundfläche
BP = 5.0                       # Bodenplatte
BH = 58.0                      # Oberkante Gehäuse hinten
FRONT_H = 20.0                 # Höhe vorne
SLOPE_Y0, SLOPE_Y1 = 12.0, 104.0
WALL = 2.4
FIL = 6.0                      # Rundung der Außenkanten (Seitenprofil)
GAP = 3.0                      # Luft rund um die Mulde

# Mulde
X0, X1 = 18.0, 110.0
Y0, Y1 = 114.0, 240.0
ZB = 44.0                      # Unterkante Mulde
LOW = 64.0                     # tiefster Punkt der Rundung
RM = 104.0                     # Radius der Rundung
CYS = (Y0 + Y1) / 2            # Spulenmitte (y)
RIB_T, RIB_H = 3.0, 12.0       # Anschlagleiste

# Wägezelle (5 kg, 80 x 12,7 x 12,7), längs in y unter der Muldenmitte
CX = (X0 + X1) / 2
CELL_Y0 = CYS - 40
FIX_H = [CELL_Y0 + 5, CELL_Y0 + 20]           # festes Ende (vorne) – M5 von unten
FREE_H = [CELL_Y0 + 60, CELL_Y0 + 75]         # freies Ende (hinten) – M4 von oben durch die Mulde
PED_H = 7.0
CELL_Z0 = BP + PED_H
CELL_Z1 = CELL_Z0 + 12.7
WELL_Z = 50.0                                  # Schraubenkopf M4 sitzt auf dieser Höhe (in der Mulde versenkt)

# Schraubdome Gehäuse (M3-Gewindeeinsätze Ø4,0) – Löcher in der Bodenplatte
BOSS_R, INSERT_R, INSERT_D, BOSS_H = 4.4, 2.0, 6.5, 12.0
CASE = [(6.8, 6.8), (BW - 6.8, 6.8), (6.8, 120.0), (BW - 6.8, 150.0), (6.8, BL - 6.8), (BW - 6.8, BL - 6.8)]

# ESP32-Terminal-Adapter ca. 81 x 66 (quer, USB zeigt nach rechts)
AD_C, AD_S, AD_P, AD_POST = (70.0, 100.0), (81.0, 66.0), (74.0, 59.0), 6.0   # Lochabstand 74 x 59 gemessen
ESP_H = [(AD_C[0] + sx * AD_P[0] / 2, AD_C[1] + sy * AD_P[1] / 2) for sx in (-1, 1) for sy in (-1, 1)]
# USB-C-Einbaubuchse hinten wie beim ersten Gehäuse: von innen montiert, Flansch 25 x 8,1 mm in einer Tasche,
# Buchse steht 1,2 mm vor (= Wandstärke an der Buchse), Ausschnitt 9,4 x 3,7 mm, 2 Löcher Ø 3,3 im Abstand 17 mm
USB_X, USB_Z = BW / 2, BP + 10.0
USB_FLANGE, USB_FRONT, USB_SLOT, USB_HOLE_PITCH, USB_HOLE = (25.0, 8.1), 1.2, (9.4, 3.7), 17.0, 3.3
# HX711 (21 x 34, 2 Löcher M2 im Abstand 26 – nachmessen!)
HX_C = (92.0, 160.0)
HX_H = [(HX_C[0], HX_C[1] - 13), (HX_C[0], HX_C[1] + 13)]

# Arm
ARM_X0, ARM_X1 = 3.0, 15.0
ARM_L = 62.0
ARM_Y0 = CYS - ARM_L / 2
ARM_H = 53.0                    # über der Gehäuse-Oberkante
ARM_WALL_NFC = 1.2              # dünne Wand zur Spule
ARM_SCREWS = [((ARM_X0 + ARM_X1) / 2, ARM_Y0 + 4.5), ((ARM_X0 + ARM_X1) / 2, ARM_Y0 + ARM_L - 4.5)]
NFC_Z = BH + 10.6 + 20.2        # Mitte PN532 (liegt auf 10,6 mm hohen Füßchen)

# Schräge / Display
SL_L = math.hypot(SLOPE_Y1 - SLOPE_Y0, BH - FRONT_H)
SDY, SDZ = (SLOPE_Y1 - SLOPE_Y0) / SL_L, (BH - FRONT_H) / SL_L
SNY, SNZ = -SDZ, SDY
LCD_U = (24.0, 94.0)            # Öffnung für das LCD-Glas (u = x)
LCD_V = (18.0, 70.0)
DISP_C = (59.0, 44.0)
DISP_P = (77.0, 44.0)           # Lochabstand der Display-Platine (86 x 50), gemessen
DISP_H = [(DISP_C[0] + sx * DISP_P[0] / 2, DISP_C[1] + sv * DISP_P[1] / 2) for sx in (-1, 1) for sv in (-1, 1)]
BEZ_U, BEZ_V = (8.0, 110.0), (5.0, 94.0)
# Sichtfenster = Bildbereich des LCD (57,6 x 43,2). Der Bildbereich sitzt nicht mittig auf der
# Platine, sondern ~2,2 mm zur linken Seite (von vorne gesehen; aus dem Foto vom 30.12. ausgemessen).
ACT_W, ACT_H, ACT_DU, ACT_DV = 57.2, 42.8, -2.2, 0.0
BEZ_WIN_U = (DISP_C[0] + ACT_DU - ACT_W / 2, DISP_C[0] + ACT_DU + ACT_W / 2)
BEZ_WIN_V = (DISP_C[1] + ACT_DV - ACT_H / 2, DISP_C[1] + ACT_DV + ACT_H / 2)
BOSS_RO, BOSS_RI, SLOPE_HOLE_R = 2.6, 1.25, 2.8
BEZ_T, BOSS_L = 1.8, 5.0
SL_VA, SL_VB = 10.0, 88.0       # Bereich der Schräge mit Öffnungen
OPFER_MULDE = (46.0, 82.0)      # Opferstege in der Mulden-Öffnung (x)
OPFER_LCD = (47.0, 71.0)        # Opferstege in der Display-Öffnung (u)


# ------------------------------------------------------------------ Helfer
def M(*ms):
    m = geo.Mesh()
    for x in ms:
        m.add(x)
    return m


def swap(m, ax):
    n = geo.Mesh()
    n.v = [(z, y, x) if ax == 'x' else (x, z, y) for x, y, z in m.v]
    n.t = [(a, c, b) for a, b, c in m.t]
    return n


def prof(pts_yz, x0, x1, holes_yz=()):
    """Polygon in der y-z-Ebene entlang x extrudieren."""
    return swap(extrude(geo.ccw([(z, y) for y, z in pts_yz]), [[(z, y) for y, z in h] for h in holes_yz], x0, x1), 'x')


def onslope(m):
    n = geo.Mesh()
    n.v = [(u, SLOPE_Y0 + v * SDY + h * SNY, FRONT_H + v * SDZ + h * SNZ) for u, v, h in m.v]
    n.t = list(m.t)
    return n


def fillet(poly, rad, idx, n=8):
    out = []
    for i, p in enumerate(poly):
        if i not in idx:
            out.append(p)
            continue
        a, b = poly[i - 1], poly[(i + 1) % len(poly)]

        def u(q):
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            return ((q[0] - p[0]) / d, (q[1] - p[1]) / d)
        ua, ub = u(a), u(b)
        ang = math.acos(max(-1, min(1, ua[0] * ub[0] + ua[1] * ub[1])))
        t = rad / math.tan(ang / 2)
        pa = (p[0] + ua[0] * t, p[1] + ua[1] * t)
        pb = (p[0] + ub[0] * t, p[1] + ub[1] * t)
        for k in range(n + 1):
            s = k / n
            out.append(((1 - s) ** 2 * pa[0] + 2 * (1 - s) * s * p[0] + s ** 2 * pb[0],
                        (1 - s) ** 2 * pa[1] + 2 * (1 - s) * s * p[1] + s ** 2 * pb[1]))
    return out


def offset_chain(chain, d):
    """Linienzug (y,z) um d nach innen versetzen (Innenseite = rechts der Laufrichtung)."""
    out = []
    n = len(chain)
    for i in range(n):
        ns = []
        for j in (i - 1, i):
            if 0 <= j < n - 1:
                (y0, z0), (y1, z1) = chain[j], chain[j + 1]
                L = math.hypot(y1 - y0, z1 - z0)
                ns.append(((z1 - z0) / L, -(y1 - y0) / L))
        ny = sum(a for a, _ in ns) / len(ns)
        nz = sum(b for _, b in ns) / len(ns)
        L = math.hypot(ny, nz)
        ny, nz = ny / L, nz / L
        if len(ns) == 2:
            c = ns[0][0] * ny + ns[0][1] * nz
            k = d / max(c, 0.3)
        else:
            k = d
        out.append((chain[i][0] + ny * k, chain[i][1] + nz * k))
    return out


# ------------------------------------------------------------------ Seitenprofil
def outer_chain():
    """Außenkontur von vorne unten über die Oberseite nach hinten unten, mit Rundungen und
    eingefügten Punkten an den Grenzen der Schrägplatte."""
    pts = [(0, BP), (0, FRONT_H), (SLOPE_Y0, FRONT_H), (SLOPE_Y1, BH), (BL, BH), (BL, BP)]
    f = fillet(pts, FIL, {1, 2, 3, 4}, 10)
    # Punkte auf der Schräge bei v = SL_VA und SL_VB einfügen
    def pv(v):
        return (SLOPE_Y0 + v * SDY, FRONT_H + v * SDZ)
    res = []
    for i in range(len(f) - 1):
        res.append(f[i])
        a, b = f[i], f[i + 1]
        if abs((b[1] - a[1]) * SDY - (b[0] - a[0]) * SDZ) < 1e-6 and b[0] - a[0] > 20:   # Schräge
            res += [pv(SL_VA), pv(SL_VB)]
    res.append(f[-1])
    return res


def chain_index(chain, pred):
    for i, p in enumerate(chain):
        if pred(p):
            return i
    raise ValueError


# ------------------------------------------------------------------ Mulde
def cradle_top():
    hs = (Y1 - Y0) / 2 - 5
    top = LOW + RM - math.sqrt(RM ** 2 - hs ** 2)
    zc = top + math.sqrt(RM ** 2 - hs ** 2)
    am = math.asin(hs / RM)
    arc = [(CYS + RM * math.sin(a), zc - RM * math.cos(a)) for a in [am * (1 - 2 * i / 60) for i in range(61)]]
    poly = [(Y0, ZB), (Y1, ZB), (Y1, top)] + arc + [(Y0, top)]
    n = len(poly)
    poly = fillet(poly, 3.0, {2, n - 1}, 8)          # Außenkante der Randlippe
    n2 = len(poly)
    i_a = 2 + 9                                     # Übergang Lippe → Bogen (vorne/hinten)
    poly = fillet(poly, 4.0, {i_a, n2 - 10}, 6)
    chain = poly[2:]                 # Oberkante von hinten nach vorne
    return chain[::-1], top, arc


def top_between(chain, ya, yb):
    """Oberkante zwischen ya und yb (aufsteigend) als Punktliste, an den Grenzen interpoliert."""
    def z_at(y):
        for (a, za), (b, zb) in zip(chain, chain[1:]):
            if a <= y <= b and b > a:
                return za + (zb - za) * (y - a) / (b - a)
        return chain[0][1] if y < chain[0][0] else chain[-1][1]
    pts = [(ya, z_at(ya))] + [p for p in chain if ya < p[0] < yb] + [(yb, z_at(yb))]
    return pts


def mulde():
    chain, top, arc = cradle_top()
    full = [(Y0, ZB), (Y1, ZB)] + chain[::-1]
    b = [prof(full, X0, CX - 5), prof(full, CX + 5, X1)]
    # Mittelstreifen: Schraubschächte für 2x M4 (Kopf sitzt versenkt auf z = WELL_Z)
    cuts = [(h - 5, h + 5) for h in FREE_H]
    ys = [Y0] + [v for c in cuts for v in c] + [Y1]
    for i in range(0, len(ys), 2):
        ya, yb = ys[i], ys[i + 1]
        if yb - ya > 0.1:
            t = top_between(chain, ya, yb)
            b.append(prof([(ya, ZB), (yb, ZB)] + t[::-1], CX - 5, CX + 5))
    for h in FREE_H:
        b.append(extrude(rect(CX - 5, h - 5, CX + 5, h + 5), [circle(CX, h, 2.25, 24)], ZB, WELL_Z))
    # Anschlagleiste auf der Arm-Seite
    inner = arc[6:-6]
    b.append(prof([(y, z - 0.6) for y, z in inner] + [(y, z + RIB_H) for y, z in inner[::-1]], X0, X0 + RIB_T))
    return M(*b), top


def wordmark_on_front(text, x0, x1, zc, h, yface, depth=0.8):
    from model import wordmark, wordmark_width
    unit = h / 10.0
    w = wordmark_width(text, unit)
    if w > x1 - x0:
        unit *= (x1 - x0) / w
        w = x1 - x0
    xs = (x0 + x1) / 2 - w / 2
    m = geo.Mesh()
    for outer, holes in wordmark(text, xs, zc - 5 * unit, unit):
        m.add(swap(extrude(geo.ccw(outer), holes, yface - depth, yface + 0.01), 'y'))
    return m


def mulde_akzent(top):
    """(Schriftzug, Logo) vorne an der Mulde – getrennt, damit beide eine eigene Farbe bekommen können."""
    fz = (BH + 2 + top) / 2
    txt = wordmark_on_front("FILAMENTOR", X0 + 30, X1 - 6, fz, 8.0, Y0)
    lx = X0 + 15
    def band(r0, r1, a0, a1):
        return swap(extrude(geo.ccw(arc_band(lx, fz, r0, r1, a0, a1, 40)), [], Y0 - 0.8, Y0 + 0.01), 'y')
    logo = M(band(5.4, 8.2, -180, 90), swap(cyl(lx, fz, 3.3, Y0 - 0.8, Y0 + 0.01, 32), 'y'))
    return txt, logo


def distanzstueck():
    return extrude(rrect(CX - 9, FREE_H[0] - 8, CX + 9, FREE_H[1] + 8, 3), [circle(CX, y, 2.25, 24) for y in FREE_H], CELL_Z1, ZB)


# ------------------------------------------------------------------ Bodenplatte
def bodenplatte():
    o = rrect(0, 0, BW, BL, 1.0)
    big = [circle(x, y, 3.3, 32) for x, y in CASE]
    small = [circle(x, y, 1.7, 24) for x, y in CASE]
    ped = rrect(CX - 9, CELL_Y0 - 3, CX + 9, CELL_Y0 + 28, 2)
    b = [extrude(o, big + [ped], 0, 3.2), extrude(o, small + [ped], 3.2, BP)]
    # Zellensockel: M5 von unten, Kopf versenkt (Ø9,6 x 5,2)
    b.append(extrude(ped, [circle(CX, y, 4.8, 32) for y in FIX_H], 0, 5.2))
    b.append(extrude(ped, [circle(CX, y, 2.75, 24) for y in FIX_H], 5.2, BP + PED_H))
    # Dome ESP32-Adapter (M3 x 8 selbstschneidend) und HX711 (M2)
    for x, y in ESP_H:
        b.append(tube(x, y, 3.6, 1.3, BP, BP + AD_POST, 32))
    for x, y in HX_H:
        b.append(tube(x, y, 2.6, 0.8, BP, BP + 4, 24))
    return M(*b)


# ------------------------------------------------------------------ Gehäuse
def rueckwand(z0, z1):
    """Gerader Teil der Rückwand mit USB-C-Einbaubuchse: innen Tasche für den Flansch, außen bündig."""
    out = []
    x0w, x1w = WALL - 0.01, BW - WALL + 0.01
    fx0, fx1 = USB_X - USB_FLANGE[0] / 2 - 0.3, USB_X + USB_FLANGE[0] / 2 + 0.3
    fz0, fz1 = USB_Z - USB_FLANGE[1] / 2 - 0.3, USB_Z + USB_FLANGE[1] / 2 + 0.3
    sx0, sx1 = USB_X - USB_SLOT[0] / 2, USB_X + USB_SLOT[0] / 2
    sz0, sz1 = USB_Z - USB_SLOT[1] / 2, USB_Z + USB_SLOT[1] / 2
    hx = [USB_X - USB_HOLE_PITCH / 2, USB_X + USB_HOLE_PITCH / 2]
    hr = USB_HOLE / 2
    yi, ym, yo = BL - WALL, BL - USB_FRONT, BL
    out.append(box(x0w, yi, fx0, yo, z0, z1))
    out.append(box(fx1, yi, x1w, yo, z0, z1))
    out.append(box(fx0, yi, fx1, yo, z0, fz0))
    out.append(box(fx0, yi, fx1, yo, fz1, z1))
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


def gehaeuse():
    b = []
    oc = outer_chain()
    closed = oc + [(BL, BP)]          # Seitenwand = volles Profil
    # linke Seitenwand
    b.append(prof(oc, 0, WALL))
    # rechte Seitenwand
    b.append(prof(oc, BW - WALL, BW))
    # Schale zwischen den Seitenwänden, in Abschnitten
    ic = offset_chain(oc, WALL)
    def piece(i, j):
        return [(y, z) for y, z in oc[i:j + 1]] + [(y, z) for y, z in ic[i:j + 1][::-1]]
    ydeck0, ydeck1 = 108.0, 243.9
    # Deckpunkte bei 108 und 246 einfügen
    oc2, ic2 = [], []
    for k in range(len(oc)):
        oc2.append(oc[k]); ic2.append(ic[k])
        if k + 1 < len(oc) and abs(oc[k][1] - BH) < 1e-6 and abs(oc[k + 1][1] - BH) < 1e-6:
            for yy in (ydeck0, ydeck1):
                if oc[k][0] < yy < oc[k + 1][0]:
                    oc2.append((yy, BH)); ic2.append((yy, BH - WALL))
    oc, ic = oc2, ic2
    va = chain_index(oc, lambda p: abs(p[0] - (SLOPE_Y0 + SL_VA * SDY)) < 1e-6)
    vb = chain_index(oc, lambda p: abs(p[0] - (SLOPE_Y0 + SL_VB * SDY)) < 1e-6)
    d0 = chain_index(oc, lambda p: abs(p[0] - ydeck0) < 1e-6 and abs(p[1] - BH) < 1e-6)
    d1 = chain_index(oc, lambda p: abs(p[0] - ydeck1) < 1e-6 and abs(p[1] - BH) < 1e-6)
    b52 = chain_index(oc, lambda p: abs(p[0] - BL) < 1e-6 and abs(p[1] - (BH - FIL)) < 1e-6)
    for i, j in ((0, va), (vb, d0), (d1, b52)):
        b.append(prof(piece(i, j), WALL - 0.01, BW - WALL + 0.01))
    b += rueckwand(BP, BH - FIL + 0.01)
    # Schrägplatte mit Display-Öffnung und Löchern für die Rahmen-Dome
    holes = [rect(LCD_U[0], LCD_V[0], LCD_U[1], LCD_V[1])] + [circle(u, v, SLOPE_HOLE_R, 28) for u, v in DISP_H]
    b.append(onslope(extrude(rect(WALL - 0.01, SL_VA, BW - WALL + 0.01, SL_VB), holes, -WALL, 0)))
    # Deckplatte mit Mulden-Öffnung, Arm-Schrauben und Kabelschlitz
    dh = [rect(X0 - GAP, Y0 - GAP, X1 + GAP, Y1 + GAP)]
    dh += [circle(x, y, 1.7, 24) for x, y in ARM_SCREWS]
    ax = (ARM_X0 + ARM_X1) / 2
    dh += [rect(ax - 3.5, CYS - 9, ax + 3.5, CYS + 9)]
    b.append(extrude(rect(WALL - 0.01, ydeck0, BW - WALL + 0.01, ydeck1), dh, BH - WALL, BH))
    # seitliche Schürzen an der Mulden-Öffnung (verdecken das Innenleben)
    b.append(box(X0 - GAP - 1.6, Y0 - GAP, X0 - GAP, BL - WALL + 0.01, 35, BH - WALL + 0.01))
    b.append(box(X1 + GAP, Y0 - GAP, X1 + GAP + 1.6, BL - WALL + 0.01, 35, BH - WALL + 0.01))
    # Schraubdome für M3-Gewindeeinsätze (von unten durch die Bodenplatte)
    # Opferstege (nach dem Druck mit dem Seitenschneider entfernen): Sie stützen beim Druck auf der Rückwand die
    # Oberkanten der Mulden-Öffnung und der Display-Öffnung, die sonst 98 bzw. 70 mm frei überbrücken müssten
    for cx in OPFER_MULDE:
        b.append(box(cx - 1.5, Y0 - GAP - 0.1, cx + 1.5, Y1 + GAP + 0.1, BH - WALL, BH))
    for cu in OPFER_LCD:
        b.append(onslope(box(cu - 0.6, LCD_V[0] - 0.1, cu + 0.6, LCD_V[1] + 0.1, -WALL, 0)))
    # Schraubdome als Blöcke an der Seitenwand, mit 45°-Stütze zur Rückseite hin – druckt liegend ohne Stützmaterial
    for x, y in CASE:
        b += dom_block(x, y)
    # Rippen hinter der Vorderwand: Beim Druck auf der Rückwand ist die Vorderwand die letzte Schicht und
    # überbrückt so nur noch ~25 mm statt der ganzen Breite
    for rx in (24.0, 47.0, 71.0, 94.0):
        b.append(prof([(WALL - 0.01, BP), (WALL - 0.01, FRONT_H - WALL + 0.1), (13.0, FRONT_H - WALL + 0.1)], rx - 0.8, rx + 0.8))
    return M(*b)


def dom_block(x, y):
    """Block mit Loch für den M3-Gewindeeinsatz, an der nächsten Seitenwand angesetzt. Zur +y-Seite läuft er
    unter 45° in die Wand aus (beim Druck auf der Rückwand ist +y unten)."""
    left = x < BW / 2
    xw = WALL - 0.01 if left else BW - WALL + 0.01
    xo = x + BOSS_R if left else x - BOSS_R
    ya, yb = y - BOSS_R, y + BOSS_R
    yg = min(yb + abs(xo - xw), BL - WALL + 0.01)
    if y - BOSS_R < WALL:
        ya = WALL - 0.01
    poly = [(xw, ya), (xo, ya), (xo, yb), (xw, yg)]
    poly = geo.ccw(poly)
    return [extrude(poly, [circle(x, y, INSERT_R, 24)], BP, BP + INSERT_D), extrude(poly, [], BP + INSERT_D, BP + BOSS_H)]


# ------------------------------------------------------------------ Arm
def arm(local=False):
    """Fester NFC-Arm. local=True: eigene Koordinaten (z = 0 auf der Gehäuse-Oberkante)."""
    L, Wd, H = ARM_L, ARM_X1 - ARM_X0, ARM_H
    b = []
    cy0, cy1 = 9.0, L - 9.0                       # Hohlraum für den PN532 (44 lang)
    cx0, cx1 = 2.0, Wd - ARM_WALL_NFC
    # Endblöcke mit Gewindeeinsatz (von unten)
    for y0, y1, yc in ((0, cy0, 4.5), (cy1, L, L - 4.5)):
        b.append(extrude(rect(0, y0, Wd, y1), [circle(Wd / 2, yc, INSERT_R, 24)], 0, INSERT_D + 1))
        b.append(box(0, y0, Wd, y1, INSERT_D + 1, H))
    b.append(box(0, cy0, cx0, cy1, 0, H))                 # Außenwand
    b.append(box(cx1, cy0, Wd, cy1, 0, H))                # dünne Wand zur Spule
    b.append(box(0, cy0, Wd, cy1, H - 2.0, H))            # Deckel
    # Füßchen, auf denen der PN532 steht (Mitte des Lesers 25 mm über dem Spulenrand)
    for y0 in (cy0, cy1 - 2.5):
        b.append(box(cx1 - 2.5, y0, cx1, y0 + 2.5, 0, 10.6))
    m = M(*b)
    return m if local else m.moved(ARM_X0, ARM_Y0, BH)


# ------------------------------------------------------------------ Display-Rahmen
def rahmen(local=False):
    b = [extrude(rrect(BEZ_U[0], BEZ_V[0], BEZ_U[1], BEZ_V[1], 9), [rrect(BEZ_WIN_U[0], BEZ_WIN_V[0], BEZ_WIN_U[1], BEZ_WIN_V[1], 1.5)], 0, BEZ_T)]
    for u, v in DISP_H:
        b.append(tube(u, v, BOSS_RO, BOSS_RI, -BOSS_L, 0.01, 28))
    m = M(*b)
    return m if local else onslope(m)


# ------------------------------------------------------------------ Ausgabe
def report(name, mesh):
    n = len(mesh.t)
    xs, ys, zs = zip(*mesh.v)
    print(f"  {name:28s} {n:6d} Dreiecke  {max(xs) - min(xs):6.1f} x {max(ys) - min(ys):6.1f} x {max(zs) - min(zs):6.1f} mm")


def on_bed(m):
    xs, ys, zs = zip(*m.v)
    return m.moved(-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))


def flip_z(m):
    n = geo.Mesh()
    n.v = [(x, -y, -z) for x, y, z in m.v]       # 180° um x – nicht gespiegelt
    n.t = list(m.t)
    return n


def lie_on_back(m):
    """Gehäuse auf die Rückwand legen: neue z = BL - y, neue y = z (Drehung um x, nicht gespiegelt)."""
    n = geo.Mesh()
    n.v = [(x, z, BL - y) for x, y, z in m.v]
    n.t = list(m.t)
    return n


def main():
    os.makedirs(OUT, exist_ok=True)
    mul, top = mulde()
    txt, logo = mulde_akzent(top)
    akz = M(txt, logo)
    parts = {
        "Bodenplatte": bodenplatte(),
        "Gehaeuse": gehaeuse(),
        "Arm": arm(),
        "Mulde": mul,
        "Distanzstueck": distanzstueck(),
        "Display-Rahmen": rahmen(),
    }
    print("Teile (Einbaulage):")
    for k, v in parts.items():
        report(k, v)
    report("Mulde Schrift/Logo", akz)
    # Druckausrichtung
    pr = {
        "Bodenplatte": on_bed(parts["Bodenplatte"]),
        "Gehaeuse": on_bed(lie_on_back(parts["Gehaeuse"])),
        "Arm": on_bed(flip_z(arm(local=True))),
        "Distanzstueck": on_bed(parts["Distanzstueck"]),
        "Display-Rahmen": on_bed(flip_z(rahmen(local=True))),
    }
    mm = on_bed(M(mul, akz))
    xs, ys, zs = zip(*M(mul, akz).v)
    dx, dy, dz = -(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs)
    geo.write_3mf(os.path.join(OUT, "Filamentor_M_Bodenplatte.3mf"), [("Bodenplatte", [("Bodenplatte", pr["Bodenplatte"])])], "Filamentor M – Bodenplatte")
    geo.write_3mf(os.path.join(OUT, "Filamentor_M_Gehaeuse.3mf"), [("Gehäuse", [("Gehäuse", pr["Gehaeuse"])])], "Filamentor M – Gehäuse (auf der Rückwand liegend)")
    geo.write_3mf(os.path.join(OUT, "Filamentor_M_Mulde.3mf"),
                  [("Mulde", [("Mulde (Makita-Blau)", mul.moved(dx, dy, dz)), ("Schriftzug + Logo (grau)", M(txt, logo).moved(dx, dy, dz))])], "Filamentor M – Mulde")
    small = [("Arm", [("Arm", pr["Arm"].moved(-45, 0, 0))]), ("Distanzstück", [("Distanzstück", pr["Distanzstueck"].moved(0, 0, 0))]),
             ("Display-Rahmen", [("Display-Rahmen (Makita-Blau)", pr["Display-Rahmen"].moved(0, 90, 0))])]
    geo.write_3mf(os.path.join(OUT, "Filamentor_M_Kleinteile.3mf"), small, "Filamentor M – Arm, Distanzstück, Display-Rahmen")
    geo.write_3mf(os.path.join(OUT, "Filamentor_M_Display-Rahmen.3mf"), [("Display-Rahmen", [("Display-Rahmen (Makita-Blau)", pr["Display-Rahmen"])])],
                  "Filamentor M – Display-Rahmen einzeln")
    print("Druckmaße:")
    for k, v in pr.items():
        report(k, v)
    report("Mulde", mm)
    return parts, akz


if __name__ == "__main__":
    main()
