"""Deutsche Farbnamen aus Farbcodes (gleiche Liste wie in web/index.html)."""
import math
import re

COLOR_WORDS = [('Schwarz', '#000000'), ('Anthrazit', '#383e42'), ('Dunkelgrau', '#5a5a5a'), ('Grau', '#8e8e8e'), ('Hellgrau', '#c8c8c8'), ('Silber', '#b4b8bc'), ('Weiß', '#ffffff'), ('Elfenbein', '#f2ead8'), ('Beige', '#d8c3a0'), ('Sand', '#c9b28a'), ('Hellbraun', '#a87a4e'), ('Braun', '#6e4630'), ('Braun', '#7d6556'), ('Dunkelbraun', '#3e2a1e'), ('Bordeaux', '#6e1424'), ('Dunkelrot', '#9b1c1c'), ('Rot', '#d42a2a'), ('Koralle', '#f46e5a'), ('Orange', '#f5821f'), ('Gold', '#c9a227'), ('Gelb', '#f5d50a'), ('Gelb', '#e2b850'), ('Hellgelb', '#f8ea7a'), ('Oliv', '#6f7a2a'), ('Limette', '#a3d334'), ('Hellgrün', '#7cd27c'), ('Grün', '#2e9e44'), ('Dunkelgrün', '#1d5232'), ('Mint', '#9ee6c8'), ('Türkis', '#1fb5ad'), ('Petrol', '#14636e'), ('Hellblau', '#8cc4ee'), ('Himmelblau', '#3a9ae0'), ('Blau', '#1f5fbf'), ('Blau', '#0000ff'), ('Blau', '#2a3cf0'), ('Dunkelblau', '#16306e'), ('Marineblau', '#1a2440'), ('Violett', '#6a3cb4'), ('Lila', '#9a5cc8'), ('Flieder', '#c3a6e2'), ('Magenta', '#c8288c'), ('Pink', '#f05aa0'), ('Rosa', '#f4b6c8')]
HEX_NAME = re.compile(r"^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


def _lab(h):
    v = []
    for i in (1, 3, 5):
        c = int(h[i:i + 2], 16) / 255
        v.append(((c + .055) / 1.055) ** 2.4 if c > .04045 else c / 12.92)
    x = (v[0] * .4124 + v[1] * .3576 + v[2] * .1805) / .95047
    y = v[0] * .2126 + v[1] * .7152 + v[2] * .0722
    z = (v[0] * .0193 + v[1] * .1192 + v[2] * .9505) / 1.08883
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


_LAB = [(n, _lab(h)) for n, h in COLOR_WORDS]


def color_word(h):
    h = h if isinstance(h, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", h) else "#888888"
    L, a, b = _lab(h)
    C = math.hypot(a, b)
    best, d = "", 1e18
    for n, (L2, a2, b2) in _LAB:
        C2 = math.hypot(a2, b2)
        dC = C - C2
        dH2 = max(0, (a - a2) ** 2 + (b - b2) ** 2 - dC ** 2)
        e = (L - L2) ** 2 + (dC / (1 + .045 * C)) ** 2 + dH2 / (1 + .015 * C) ** 2
        if e < d:
            best, d = n, e
    return best


def color_label(s):
    """Farbname der Spule; steht dort nur ein Farbcode, der passende deutsche Name."""
    c = str((s or {}).get("colorName") or "").strip()
    m = HEX_NAME.match(c)
    if m:
        return color_word("#" + m.group(1))
    return c or color_word((s or {}).get("hex"))
