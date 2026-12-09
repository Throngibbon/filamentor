"""Kleine Geometrie-Bibliothek: 2D-Profile mit Löchern extrudieren, 3MF schreiben.

Jeder Körper ist ein geschlossenes, wasserdichtes Prisma. Bauteile werden aus
mehreren Körpern zusammengesetzt, die sich berühren oder überlappen dürfen –
Slicer (Bambu Studio, OrcaSlicer, PrusaSlicer) vereinigen sie beim Slicen.
"""
import math
import zipfile
from xml.sax.saxutils import escape


# ---------------------------------------------------------------- 2D-Profile
def area(poly):
    return 0.5 * sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly))) * -1


def ccw(poly):
    return poly if area(poly) > 0 else poly[::-1]


def cw(poly):
    return poly[::-1] if area(poly) > 0 else poly


def rrect(x0, y0, x1, y1, r, seg=10):
    r = max(0.0, min(r, (x1 - x0) / 2 - 1e-6, (y1 - y0) / 2 - 1e-6))
    if r <= 0:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def circle(cx, cy, r, n=64):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def stadium(cx, cy, length, width, angle=0.0, seg=10):
    """Langloch: Gesamtlänge length, Breite width, gedreht um angle (Grad)."""
    r = width / 2
    h = max(0.0, length / 2 - r)
    pts = []
    for sx, a0 in ((h, -90), (-h, 90)):
        for k in range(seg + 1):
            a = math.radians(a0 + 180 * k / seg)
            pts.append((sx + r * math.cos(a), r * math.sin(a)))
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def arc_band(cx, cy, r0, r1, a0, a1, seg=12):
    """Ringsegment von Winkel a0 bis a1 (Grad)."""
    o = [(cx + r1 * math.cos(math.radians(a0 + (a1 - a0) * k / seg)), cy + r1 * math.sin(math.radians(a0 + (a1 - a0) * k / seg))) for k in range(seg + 1)]
    i = [(cx + r0 * math.cos(math.radians(a1 - (a1 - a0) * k / seg)), cy + r0 * math.sin(math.radians(a1 - (a1 - a0) * k / seg))) for k in range(seg + 1)]
    return o + i


# ---------------------------------------------------------------- Triangulierung
def triangulate(outer, holes):
    """Trapez-Zerlegung entlang aller y-Ebenen. Robust für beliebige Löcher.
    Liefert (Punkte, Dreiecke, Ringe als Indexlisten) – Dreiecke gegen den Uhrzeigersinn."""
    rings_xy = [ccw(outer)] + [cw(h) for h in holes]
    key = lambda x, y: (round(x, 7), round(y, 7))
    P, index = [], {}

    def pid(x, y):
        k = key(x, y)
        if k not in index:
            index[k] = len(P)
            P.append((x, y))
        return index[k]

    levels = sorted({round(y, 7) for r in rings_xy for _, y in r})
    import bisect
    rings = []
    edges = []          # (x0,y0,x1,y1) nicht waagerecht, y0<y1
    for r in rings_xy:
        ids = []
        n = len(r)
        for i in range(n):
            (x0, y0), (x1, y1) = r[i], r[(i + 1) % n]
            ids.append(pid(x0, y0))
            ya, yb = round(y0, 7), round(y1, 7)
            if ya != yb:
                lo, hi = min(ya, yb), max(ya, yb)
                a, b = bisect.bisect_right(levels, lo), bisect.bisect_left(levels, hi)
                mids = levels[a:b]
                if ya > yb:
                    mids = mids[::-1]
                lm = {ya: ids[-1]}
                for yl in mids:
                    t = (yl - y0) / (y1 - y0)
                    ids.append(pid(x0 + t * (x1 - x0), yl))
                    lm[yl] = ids[-1]
                lm[yb] = pid(x1, y1)
                edges.append(((x0, y0, x1, y1) if y0 < y1 else (x1, y1, x0, y0)) + (lm,))
        # aufeinanderfolgende Duplikate entfernen
        clean = [v for i, v in enumerate(ids) if v != ids[i - 1]]
        rings.append(clean)
    by_level = {}
    for i, (x, y) in enumerate(P):
        by_level.setdefault(round(y, 7), []).append((x, i))
    for v in by_level.values():
        v.sort()

    def chain(yl, xl, xr):
        return [i for x, i in by_level.get(yl, []) if xl - 1e-9 <= x <= xr + 1e-9]

    tris = []
    for k in range(len(levels) - 1):
        ya, yb = levels[k], levels[k + 1]
        ym = (ya + yb) / 2
        xs = []
        for x0, y0, x1, y1, lm in edges:
            if round(y0, 7) <= ya and round(y1, 7) >= yb:
                xm = x0 + (ym - y0) / (y1 - y0) * (x1 - x0)
                xs.append((xm, lm[ya], lm[yb]))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            L, R = xs[j], xs[j + 1]
            bot = chain(ya, P[L[1]][0], P[R[1]][0])
            top = chain(yb, P[L[2]][0], P[R[2]][0])
            if L[1] not in bot: bot.insert(0, L[1])
            if R[1] not in bot: bot.append(R[1])
            if L[2] not in top: top.insert(0, L[2])
            if R[2] not in top: top.append(R[2])
            # Leiter-Triangulierung zwischen unterer und oberer Kette
            i, j2 = 0, 0
            while i < len(bot) - 1 or j2 < len(top) - 1:
                if j2 >= len(top) - 1 or (i < len(bot) - 1 and P[bot[i + 1]][0] - P[bot[0]][0] <= P[top[j2 + 1]][0] - P[top[0]][0] + 1e-9 and
                                          (P[bot[i + 1]][0] + P[top[j2]][0]) <= (P[top[j2 + 1]][0] + P[bot[i]][0]) + 1e-9):
                    tris.append((bot[i], bot[i + 1], top[j2]))
                    i += 1
                else:
                    tris.append((bot[i], top[j2 + 1], top[j2]))
                    j2 += 1
    tris = [t for t in tris if abs(_cross(P[t[0]], P[t[1]], P[t[2]])) > 1e-12]
    return P, tris, rings


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


# ---------------------------------------------------------------- 3D-Netze
class Mesh:
    def __init__(self):
        self.v, self.t = [], []

    def add(self, other):
        o = len(self.v)
        self.v.extend(other.v)
        self.t.extend((a + o, b + o, c + o) for a, b, c in other.t)
        return self

    def moved(self, dx=0, dy=0, dz=0):
        m = Mesh()
        m.v = [(x + dx, y + dy, z + dz) for x, y, z in self.v]
        m.t = list(self.t)
        return m

    def flipped_z(self, h):
        """Spiegelt an der Ebene z=h/2 (für Teile, die kopfüber gedruckt werden)."""
        m = Mesh()
        m.v = [(x, y, h - z) for x, y, z in self.v]
        m.t = [(a, c, b) for a, b, c in self.t]
        return m

    def rotated_x(self, h, d=0.0):
        """Dreht um 180° um eine Achse parallel zu X (Teil kopfüber aufs Druckbett legen, ohne zu spiegeln).
        Zweimal angewendet ergibt wieder das Original."""
        m = Mesh()
        m.v = [(x, d - y, h - z) for x, y, z in self.v]
        m.t = list(self.t)
        return m

    def mirrored_x(self, cx):
        m = Mesh()
        m.v = [(2 * cx - x, y, z) for x, y, z in self.v]
        m.t = [(a, c, b) for a, b, c in self.t]
        return m

    def bounds(self):
        xs, ys, zs = zip(*self.v)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def extrude(outer, holes=(), z0=0.0, z1=1.0):
    P, tris, rings = triangulate(outer, list(holes))
    n = len(P)
    m = Mesh()
    m.v = [(x, y, z0) for x, y in P] + [(x, y, z1) for x, y in P]
    m.t = [(a + n, b + n, c + n) for a, b, c in tris] + [(a, c, b) for a, b, c in tris]
    for r in rings:
        k = len(r)
        for i in range(k):
            a, b = r[i], r[(i + 1) % k]
            m.t.append((a, b, b + n))
            m.t.append((a, b + n, a + n))
    return m


def box(x0, y0, x1, y1, z0, z1):
    return extrude(rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), [], min(z0, z1), max(z0, z1))


def cyl(cx, cy, r, z0, z1, n=48):
    return extrude(circle(cx, cy, r, n), [], z0, z1)


def tube(cx, cy, r_out, r_in, z0, z1, n=48):
    return extrude(circle(cx, cy, r_out, n), [circle(cx, cy, r_in, n)], z0, z1)


def check(mesh, name=""):
    """Prüft Wasserdichtheit (jede Kante genau zweimal, gegenläufig) und Volumen."""
    edges = {}
    for a, b, c in mesh.t:
        for u, w in ((a, b), (b, c), (c, a)):
            edges[(u, w)] = edges.get((u, w), 0) + 1
    bad = sum(1 for (u, w), k in edges.items() if k != 1 or edges.get((w, u)) != 1)
    vol = 0.0
    for a, b, c in mesh.t:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = mesh.v[a], mesh.v[b], mesh.v[c]
        vol += (x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1)) / 6
    return bad, vol


# ---------------------------------------------------------------- 3MF
def write_3mf(path, parts, title="Filamentor", plate=(128, 128)):
    """parts: Liste von (Name, [(Teilname, Mesh), …]). Jedes Element wird ein Objekt;
    mehrere Teile werden als Komponenten angelegt (im Slicer einzeln einfärbbar)."""
    objs, items, oid = [], [], 1
    for name, sub in parts:
        comp_ids = []
        for sname, mesh in sub:
            vs = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in mesh.v)
            ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.t)
            objs.append(f'<object id="{oid}" name="{escape(sname)}" type="model"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
            comp_ids.append(oid)
            oid += 1
        if len(comp_ids) == 1:
            main = comp_ids[0]
        else:
            comps = "".join(f'<component objectid="{c}"/>' for c in comp_ids)
            objs.append(f'<object id="{oid}" name="{escape(name)}" type="model"><components>{comps}</components></object>')
            main = oid
            oid += 1
        items.append(main)
    # Bauteile auf der Platte nebeneinander zentrieren (Modelle sind bereits in Druckrichtung)
    build = "".join(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for i in items)
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<metadata name="Title">{escape(title)}</metadata><metadata name="Designer">Filamentor</metadata>'
             f'<metadata name="Application">Filamentor-Gehäuse-Generator</metadata>'
             f'<resources>{"".join(objs)}</resources><build>{build}</build></model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
