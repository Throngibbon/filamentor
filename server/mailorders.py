"""Filamentor – Bambu-Lab-Bestellungen aus dem E-Mail-Postfach übernehmen (IMAP, nur Standardbibliothek).

Bestellbestätigung („Ihre Bestellung EN… wurde bestätigt“ / „Your order … has been confirmed“):
  jede bestellte Filamentspule wird als Spule angelegt, Lagerort „Bestellt“.
Zustellung („… has been successfully delivered“ / „… wurde zugestellt“):
  die Spulen dieser Bestellung bekommen den Lagerort „Eingetroffen“.
Jede Bestellung wird nur einmal übernommen (Bestellnummer wird gemerkt).
"""
import email
import email.policy
import html as htmllib
import imaplib
import re
import ssl
from datetime import datetime, timedelta, timezone

SENDER = "bambulab.com"
ORDER_RE = re.compile(r"\b([A-Z]{2}\d{15,20})\b")
ITEM_RE = re.compile(r"^(?P<prod>.+?)\s+[x×]\s*(?P<qty>\d{1,3})$")
WEIGHT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|g)\b", re.I)
PRICE_RE = re.compile(r"^-?\s*€?\s*(\d+(?:[.,]\d{1,2})?)\s*(?:EUR|€)?$")
CODE_RE = re.compile(r"\((\d{5})\)")
REFILL_RE = re.compile(r"nachf[üu]ll|refill", re.I)
WITH_SPOOL_RE = re.compile(r"with spool|mit spule", re.I)
MATERIALS = ["PLA", "PETG", "ABS", "ASA", "TPU", "PA", "PC", "PVA", "HIPS", "PET", "PPS", "PPA"]
END_MARKERS = ("zwischensumme", "subtotal", "versand", "shipping", "gesamtsumme", "total")

# Farbwörter (deutsch und englisch, wie Bambu sie schreibt) → Farbcode; längere Namen zuerst prüfen
COLORS = [
    ("sonnenblumen-gelb", "#FEC600"), ("sunflower yellow", "#FEC600"), ("kastanienrot", "#9D2235"), ("maroon red", "#9D2235"),
    ("kakaobraun", "#6F5034"), ("cocoa brown", "#6F5034"), ("jadeweiß", "#FFFFFF"), ("jade white", "#FFFFFF"),
    ("hellgrau", "#D1D3D5"), ("light gray", "#D1D3D5"), ("dunkelgrau", "#545454"), ("dark gray", "#545454"),
    ("dunkelblau", "#042F56"), ("navy", "#042F56"), ("hellblau", "#5EA9FD"), ("cyan", "#0086D6"), ("türkis", "#00B1B7"),
    ("magenta", "#EC008C"), ("pink", "#F55A74"), ("rosa", "#F55A74"), ("lila", "#5E43B7"), ("violett", "#5E43B7"),
    ("purple", "#5E43B7"), ("orange", "#FF6A13"), ("bronze", "#847D48"), ("gold", "#E4BD68"), ("silber", "#A6A9AA"),
    ("silver", "#A6A9AA"), ("beige", "#F7E6DE"), ("braun", "#6F5034"), ("brown", "#6F5034"), ("grün", "#00AE42"),
    ("green", "#00AE42"), ("blau", "#0A2CA5"), ("blue", "#0A2CA5"), ("gelb", "#F4EE2A"), ("yellow", "#F4EE2A"),
    ("rot", "#C12E1F"), ("red", "#C12E1F"), ("grau", "#8E9089"), ("gray", "#8E9089"), ("grey", "#8E9089"),
    ("schwarz", "#000000"), ("black", "#000000"), ("weiß", "#FFFFFF"), ("weiss", "#FFFFFF"), ("white", "#FFFFFF"),
]


def color_hex(name):
    n = (name or "").lower()
    for word, hx in COLORS:
        if word in n:
            return hx
    return "#888888"


def html_lines(body):
    t = re.sub(r"<(style|script|head)[^>]*>.*?</\1>", " ", body, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>|</(p|div|tr|td|th|h\d|li|table)>", "\n", t, flags=re.I)
    t = htmllib.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return [re.sub(r"\s+", " ", ln).strip() for ln in t.splitlines() if ln.strip()]


def _price(s):
    m = PRICE_RE.match(s.replace(" ", "").replace("EUR", "").strip() + "")
    if not m or s.strip().startswith("-"):
        return None
    return float(m.group(1).replace(",", "."))


def parse(subject, body, date=None):
    """Liest eine Bambu-Lab-Mail. Ergebnis: {order, kind: confirm|delivered|other, items: [...]}."""
    subj = subject or ""
    m = ORDER_RE.search(subj) or ORDER_RE.search(body or "")
    order = m.group(1) if m else ""
    sl = subj.lower()
    if re.search(r"bestätigt|confirmed|bestellbestätigung", sl):
        kind = "confirm"
    elif re.search(r"zugestellt|delivered", sl):
        kind = "delivered"
    elif re.search(r"storniert|cancel", sl):
        kind = "cancelled"
    else:
        kind = "other"
    items = []
    if kind == "confirm":
        lines = html_lines(body or "") if "<" in (body or "") else [ln.strip() for ln in (body or "").splitlines() if ln.strip()]
        i = 0
        while i < len(lines):
            ln = lines[i]
            if ln.lower().startswith(END_MARKERS):
                break
            mi = ITEM_RE.match(ln)
            if mi and i + 1 < len(lines):
                prod, qty, variant = mi.group("prod").strip(), int(mi.group("qty")), lines[i + 1]
                parts = [p.strip() for p in variant.split("/")]
                w = WEIGHT_RE.search(variant)
                mat = next((x for x in MATERIALS if re.search(r"\b" + re.escape(x) + r"\b", prod.upper())), "")
                if w and mat:                                      # nur Filament (Zubehör hat kein Gewicht)
                    grams = float(w.group(1).replace(",", ".")) * (1000 if w.group(2).lower() == "kg" else 1)
                    prices = []
                    j = i + 2
                    while j < len(lines) and j < i + 6 and not ITEM_RE.match(lines[j]) and not lines[j].lower().startswith(END_MARKERS):
                        p = _price(lines[j])
                        if p is not None:
                            prices.append(p)
                        j += 1
                    color_raw = parts[0] if parts else ""
                    code = (CODE_RE.search(color_raw) or CODE_RE.search(variant))
                    color = re.sub(r"\(\d{5}\)", "", color_raw).strip()
                    line_total = prices[0] if prices else None   # erster Preis = bezahlt (nach Rabatt), zweiter = Listenpreis
                    items.append({
                        "product": prod, "material": mat, "line": prod[len(mat):].strip() if prod.upper().startswith(mat) else prod,
                        "color": color, "code": code.group(1) if code else "", "qty": qty, "net": round(grams),
                        "refill": bool(REFILL_RE.search(variant)) and not WITH_SPOOL_RE.search(variant),
                        "price": round(line_total / qty, 2) if line_total is not None and qty else None,
                        "gift": line_total == 0,
                    })
                    i = j
                    continue
            i += 1
    return {"order": order, "kind": kind, "items": items, "date": date}


def spools_from(order, refill_tare=250, with_spool_tare=250):
    """Macht aus einer Bestellbestätigung Spulen für Filamentor (je bestelltem Stück eine)."""
    out = []
    bought = (order.get("date") or datetime.now()).strftime("%Y-%m-%d") if isinstance(order.get("date"), datetime) else str(order.get("date") or "")[:10]
    for it in order["items"]:
        for _ in range(it["qty"]):
            out.append({
                "brand": "Bambu Lab", "material": it["material"],
                "colorName": " ".join(x for x in (it["line"], it["color"]) if x),
                "hex": color_hex(it["color"]), "diameter": "1.75", "net": it["net"], "remaining": it["net"],
                "tare": refill_tare if it["refill"] else with_spool_tare,
                "price": "" if it["price"] is None else it["price"], "bought": bought, "location": "Bestellt",
                "notes": f"Bambu Lab Bestellung {order['order']}" + (f" · Farbnummer {it['code']}" if it["code"] else "")
                         + (" · Refill" if it["refill"] else "") + (" · Geschenk" if it["gift"] else ""),
                "order": order["order"],
            })
    return out


# ------------------------------------------------------------------ IMAP
def _decode(msg):
    subj = str(msg.get("Subject", ""))
    body = ""
    part = msg.get_body(preferencelist=("html", "plain")) if hasattr(msg, "get_body") else None
    if part is not None:
        try:
            body = part.get_content()
        except Exception:  # noqa: BLE001
            body = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
    try:
        date = email.utils.parsedate_to_datetime(msg.get("Date"))
    except Exception:  # noqa: BLE001
        date = datetime.now(timezone.utc)
    return subj, body, date


def fetch(cfg, since_days=120, seen=()):
    """Holt neue Bambu-Lab-Mails. cfg: host, port, user, password, folder. Gibt (Liste geparster Mails, neue Message-IDs) zurück."""
    host, user, pw = cfg.get("host", ""), cfg.get("user", ""), cfg.get("password", "")
    if not (host and user and pw):
        raise ValueError("Postfach nicht eingerichtet")
    port = int(cfg.get("port") or 993)
    ctx = ssl.create_default_context()
    m = imaplib.IMAP4_SSL(host, port, ssl_context=ctx, timeout=30)
    try:
        m.login(user, pw)
        typ, _ = m.select(f'"{cfg.get("folder") or "INBOX"}"', readonly=True)
        if typ != "OK":
            raise ValueError(f"Ordner „{cfg.get('folder') or 'INBOX'}“ nicht gefunden")
        since = (datetime.now() - timedelta(days=since_days)).strftime("%d-%b-%Y")
        typ, data = m.search(None, "FROM", f'"{SENDER}"', "SINCE", since)
        ids = (data[0] or b"").split() if typ == "OK" else []
        out, new = [], []
        for i in ids[-300:]:
            typ, hdr = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID SUBJECT)])")
            raw_h = hdr[0][1] if hdr and isinstance(hdr[0], tuple) else b""
            h = email.message_from_bytes(raw_h, policy=email.policy.default)
            mid = str(h.get("Message-ID", "")).strip() or f"{i.decode()}|{h.get('Subject', '')}"
            if mid in seen:
                continue
            s = str(h.get("Subject", "")).lower()
            if not re.search(r"bestätigt|confirmed|zugestellt|delivered|storniert|cancel", s):
                new.append(mid)
                continue
            typ, full = m.fetch(i, "(BODY.PEEK[])")
            raw = full[0][1] if full and isinstance(full[0], tuple) else b""
            msg = email.message_from_bytes(raw, policy=email.policy.default)
            subj, body, date = _decode(msg)
            out.append(parse(subj, body, date))   # Bestätigung/Zustellung: jedes Mal neu lesen (doppelt anlegen verhindert die Bestellnummer)
        return out, new
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass


def test_login(cfg):
    m = imaplib.IMAP4_SSL(cfg["host"], int(cfg.get("port") or 993), ssl_context=ssl.create_default_context(), timeout=20)
    try:
        m.login(cfg["user"], cfg["password"])
        typ, _ = m.select(f'"{cfg.get("folder") or "INBOX"}"', readonly=True)
        return typ == "OK"
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass


