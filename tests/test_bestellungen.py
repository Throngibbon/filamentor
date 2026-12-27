"""Tests: Bambu-Lab-Bestellungen per E-Mail (Erkennung + Anlegen der Spulen), ohne echtes Postfach.
Aufruf: python3 tests/test_bestellungen.py server"""
import os
import sys
import tempfile
from datetime import datetime

srv = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "server")
os.environ["DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, srv)
import mailorders as M  # noqa: E402

ok = bad = 0


def check(name, cond):
    global ok, bad
    print(("  ok   " if cond else "  FEHL ") + name)
    ok += bool(cond)
    bad += not cond


def item(prod, qty, variant, *prices):
    cells = "".join(f'<tr><td><p style="color:#999">{p}</p></td></tr>' for p in prices)
    return (f'<table><tr><td><img src="x.png"></td><td><p><b>{prod}</b> x {qty}</p><p>{variant}</p></td></tr>{cells}</table>')


# Aufbau wie die echte Bestellbestätigung (anonymisiert)
CONFIRM = ("<html><head><style>p{margin:0}</style></head><body><h1>Bestellbestätigung</h1><p>Hi kunde,</p>"
           "<p>Vielen Dank für Ihre Bestellung.</p><h2>Bestellübersicht</h2>"
           + item("PETG Basic", 2, "Grau (30107) / Nachfüllpackung / 1 kg", "Filament-Großverkauf -€11.19 EUR", "€20.79 EUR", "€31.98 EUR")
           + item("Mag-Alloy Scraper", 1, "Mag-Alloy Schaber", "€19.99 EUR")
           + item("PLA Basic", 3, "Sonnenblumen-Gelb (10402) / Nachfüllung / 1 kg", "Filament-Großverkauf -€23.96 EUR", "€27.01 EUR", "€50.97 EUR")
           + "<p>Geschenk</p>" + item("PETG Matte", 1, "Gray(35102) / Filament with spool / 1kg", "€0.00 EUR")
           + "<p>Zwischensumme</p><p>€62.36 EUR</p><p>Versand Standard Shipping</p><p>€5.00 EUR</p>"
           + "<p>Gesamtsumme</p><p>€55.60 EUR</p></body></html>")
o = M.parse("Ihre Bestellung EN812407910989639680 wurde bestätigt", CONFIRM, datetime(2026, 12, 23, 12))
check("Bestellnummer und Art erkannt", o["order"] == "EN812407910989639680" and o["kind"] == "confirm")
check("3 Filament-Positionen, Zubehör übersprungen", [i["product"] for i in o["items"]] == ["PETG Basic", "PLA Basic", "PETG Matte"])
a, b, c = o["items"]
check("PETG Basic: 2 Stück, Grau, Nr. 30107, Refill, 10,39 €/Spule",
      (a["qty"], a["color"], a["code"], a["refill"], a["price"]) == (2, "Grau", "30107", True, 10.39))
check("PLA Basic: Farbe mit Bindestrich, 9,00 €", (b["color"], b["price"], b["qty"]) == ("Sonnenblumen-Gelb", 9.0, 3))
check("Geschenk mit Spule, 0 €", c["gift"] and not c["refill"] and c["net"] == 1000 and c["color"] == "Gray")
sp = M.spools_from(o, 250, 250)
check("6 Spulen (eine je Stück)", len(sp) == 6)
check("Spule vollständig", sp[0]["brand"] == "Bambu Lab" and sp[0]["material"] == "PETG" and sp[0]["colorName"] == "Basic Grau"
      and sp[0]["hex"] == "#8E9089" and sp[0]["bought"] == "2026-12-23" and sp[0]["location"] == "Bestellt"
      and "EN812407910989639680" in sp[0]["notes"])
check("Farbe Gelb richtig", sp[2]["hex"] == "#FEC600")
check("Zustellmail erkannt", M.parse("Your order EN812407910989639680 has been successfully delivered", "<p>Delivered</p>")["kind"] == "delivered")
check("Versandmail wird ignoriert", M.parse("Eine Sendung von Bestellung EN812407910989639680 ist unterwegs", "")["kind"] == "other")
check("Stornomail erkannt", M.parse("Ihre Bestellung EN812407910989639680 wurde storniert", "")["kind"] == "cancelled")

# Übernahme in Filamentor (ohne Postfach: fetch wird ersetzt)
import app  # noqa: E402
mails = [o, M.parse("Your order EN812407910989639680 has been successfully delivered", "")]
M.real_fetch = M.fetch
M.fetch = lambda cfg, days, seen: (mails, ["<a@x>", "<b@x>"])
app.set_mail_cfg({"host": "imap.example.org", "user": "a@b.de", "password": "abcd efgh ijkl mnop", "since": "2026-12-01"})
check("App-Passwort ohne Leerzeichen gespeichert, nicht ausgegeben",
      app.mail_cfg()["password"] == "abcdefghijklmnop" and "password" not in app.mail_cfg(public=True))
leer = app.sanitize({"brand": "Bambu Lab", "material": "PLA", "colorName": "Basic Sonnenblumen-Gelb", "hex": "#FEC600", "net": 1000,
                     "remaining": 0, "restock": 1, "location": "Regal 1"})
app.put_spool(leer)
r = app.mail_check()
spools = [s for s in app.all_spools() if s.get("order") == "EN812407910989639680"]
gelb = app.get_spool(leer["id"])
check("Nachkaufliste: leere gelbe PLA-Spule wird durch die Bestellung als nachbestellt markiert",
      gelb.get("reordered") in [s["id"] for s in spools] and not app.on_list(gelb))
check("die passende neue Spule kommt bei Zustellung an den alten Lagerort",
      any(s.get("replaces") == leer["id"] and s.get("location") == "Regal 1" for s in spools))
check("6 Spulen angelegt", len(spools) == 6 and r["added"][0]["spools"] == 6)
check("Zustellung: Lagerort geleert", all(s.get("location") == "" for s in spools if not s.get("replaces")))
r2 = app.mail_check()
check("Bestellung nicht doppelt angelegt", len([s for s in app.all_spools() if s.get("order") == "EN812407910989639680"]) == 6
      and not r2["added"])

# IMAP-Abruf mit nachgebautem Postfach
from email.message import EmailMessage  # noqa: E402


def mk(subj, html, mid):
    m = EmailMessage()
    m["Subject"], m["From"], m["Message-ID"], m["Date"] = subj, "Bambu Lab <noreply@notify-eu.bambulab.com>", mid, "Tue, 23 Dec 2026 23:12:00 +0000"
    m.set_content("Bitte HTML-Ansicht verwenden")
    m.add_alternative(html, subtype="html", cte="quoted-printable")
    return m.as_bytes()


BOX = {b"1": mk("Ihre Bestellung EN900000000000000001 wurde bestätigt", CONFIRM, "<c1@x>"),
       b"2": mk("Eine Sendung von Bestellung EN900000000000000001 ist unterwegs", "<p>DHL</p>", "<s1@x>")}


class FakeImap:
    def __init__(self, *a, **k):
        pass

    def login(self, u, p):
        if p != "richtig":
            raise M.imaplib.IMAP4.error("[AUTHENTICATIONFAILED] Invalid credentials")
        return "OK", [b""]

    def select(self, f, readonly=False):
        return "OK", [b"2"]

    def search(self, *a):
        return "OK", [b" ".join(BOX)]

    def fetch(self, i, what):
        raw = BOX[i]
        if "HEADER.FIELDS" in what:
            raw = raw.split(b"\n\n", 1)[0] if b"\n\n" in raw else raw.split(b"\r\n\r\n", 1)[0]
        return "OK", [(b"x", raw)]

    def logout(self):
        pass


M.imaplib.IMAP4_SSL = FakeImap
found, new = M.real_fetch({"host": "h", "user": "u", "password": "richtig"}, 120, set())
check("IMAP: Bestätigung gelesen (HTML, quoted-printable)", len(found) == 1 and found[0]["order"] == "EN900000000000000001"
      and sum(i["qty"] for i in found[0]["items"]) == 6)
check("IMAP: nur die Versandmail als erledigt gemerkt", new == ["<s1@x>"])
check("IMAP: Bestätigung wird erneut gelesen (Schutz über Bestellnummer)", len(M.real_fetch({"host": "h", "user": "u", "password": "richtig"}, 120, set(new))[0]) == 1)
try:
    M.real_fetch({"host": "h", "user": "u", "password": "falsch"}, 120, set())
    check("falsches Passwort → Fehler", False)
except Exception as e:  # noqa: BLE001
    check("falsches Passwort → verständliche Meldung", "App-Passwort" in app.mail_error(e))
old = M.parse("Ihre Bestellung EN700000000000000001 wurde bestätigt", CONFIRM, datetime(2026, 11, 2))
M.fetch = lambda cfg, days, seen: ([old], [])
r3 = app.mail_check()
check("Bestellung vor dem Startdatum wird übersprungen", not r3["added"] and r3.get("older") == 1 and "übersprungen" in r3["msg"])
print(f"\nErgebnis: {ok} ok, {bad} Fehler")
sys.exit(1 if bad else 0)
