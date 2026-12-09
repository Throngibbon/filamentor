"""Test: Protokoll der Bestandsänderungen (Übernahme alter Verläufe, Ereignisse, Filter, CSV, Größengrenze).
Aufruf: python3 tests/test_protokoll.py server"""
import json, os, shutil, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request

ok = err = 0
def check(c, t):
    global ok, err
    print(("  ok    " if c else "  FEHLER ") + t); ok += bool(c); err += not c

def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

SRC = sys.argv[1] if len(sys.argv) > 1 else "server"
tmp = tempfile.mkdtemp(); data = os.path.join(tmp, "data"); os.makedirs(data)
# Datenbank wie vor dem Update: Spule mit Verlauf, aber ohne Protokoll
db = sqlite3.connect(os.path.join(data, "filamentor.db"))
db.execute("CREATE TABLE spools (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
old = {"id": "alt", "brand": "Sunlu", "material": "PLA", "colorName": "#FF0800", "hex": "#ff0800", "net": 1000, "tare": 200, "remaining": 700,
       "log": [{"t": 1000, "d": 1000, "k": "neu"}, {"t": 2000, "d": -250, "k": "druck", "j": "p1:123"}, {"t": 3000, "d": -50, "k": "waage"}]}
db.execute("INSERT INTO spools VALUES (?, ?)", ("alt", json.dumps(old))); db.commit(); db.close()

sp = port(); H = f"http://127.0.0.1:{sp}"
srv = subprocess.Popen([sys.executable, "-u", os.path.join(SRC, "app.py")], env=dict(os.environ, DATA_DIR=data, PORT=str(sp)),
                       stdout=open(os.path.join(tmp, "log"), "w"), stderr=subprocess.STDOUT)
def api(p, body=None, raw=False):
    r = urllib.request.Request(H + p, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        b = urllib.request.urlopen(r, timeout=10).read()
        return b if raw else json.loads(b or b"{}")
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")
try:
    for _ in range(50):
        try: api("/api/settings"); break
        except Exception: time.sleep(0.2)
    r = api("/api/events")
    ev = r["events"]
    check(r["total"] == 3 and [e["k"] for e in ev] == ["waage", "druck", "neu"], f"alter Verlauf übernommen: {[e['k'] for e in ev]}")
    check([e["after"] for e in ev] == [700, 750, 1000], f"Bestand danach nachgerechnet: {[e['after'] for e in ev]}")
    check(ev[0]["name"] == "Sunlu PLA Rot", f"Name mit Farbwort: {ev[0]['name']}")
    check(r["maxBytes"] == 100 * 1024 ** 3, "Grenze 100 GB")

    s = api("/api/spools", {"brand": "Bambu Lab", "material": "PETG", "colorName": "Schwarz", "net": 1000, "remaining": 1000,
                            "log": [{"t": time.time() * 1000, "d": 1000, "k": "neu"}]})
    sid = s["id"]
    s["log"].append({"t": time.time() * 1000 + 1, "d": -120, "k": "verbrauch"}); s["remaining"] = 880
    s = api("/api/spools", s)
    s["remaining"] = 900; s = api("/api/spools", s)           # Rest im Formular geändert, ohne Verlaufseintrag
    s["notes"] = "nur Notiz"; s = api("/api/spools", s)        # keine Bestandsänderung -> kein Eintrag
    api("/api/spools/delete", {"id": sid})
    ev = api("/api/events?limit=10")["events"]
    got = [(e["k"], e["d"], e["after"], e["src"]) for e in ev[:4]]
    check(got == [("geloescht", -900, 0, "App"), ("nachgefuellt", 20, 900, "App (manuell)"), ("verbrauch", -120, 880, "App (manuell)"),
                  ("neu", 1000, 1000, "App")], f"Ereignisse richtig erkannt: {got}")
    check(api("/api/events")["total"] == 7, "Notiz-Änderung erzeugt keinen Eintrag")
    check(api("/api/events?dir=plus")["total"] == 3 and api("/api/events?dir=minus")["total"] == 4, "Filter Zugaben/Entnahmen")
    check(api("/api/events?src=printer")["total"] == 1 and api("/api/events?src=manual")["total"] == 2, "Filter Quelle")
    check(api("/api/events?q=petg")["total"] == 4, "Suche")
    r = api("/api/events?dir=minus")
    check(r["sum"]["out"] == 250 + 50 + 120 + 900 and r["sum"]["printed"] == 250, f"Summen: {r['sum']}")
    page = api("/api/events?limit=3"); nxt = api(f"/api/events?limit=3&before={page['events'][-1]['id']}")
    check(page["more"] and len(nxt["events"]) == 3 and nxt["events"][0]["id"] < page["events"][-1]["id"], "Weiterblättern")
    csv = api("/api/events.csv", raw=True).decode("utf-8-sig")
    check(csv.splitlines()[0].startswith("Zeit;Spule;Art") and "Gelöscht" in csv and len(csv.splitlines()) == 8, "CSV-Export")
    check(os.path.exists(os.path.join(data, "protokoll.db")), "eigene Datei protokoll.db")
finally:
    srv.terminate(); srv.wait()

# Größengrenze: ältere Einträge fallen weg, neue bleiben
sys.path.insert(0, SRC)
import events
p = os.path.join(tmp, "klein.db")
lg = events.EventLog(p, 300 * 1024)
for i in range(6000):
    lg.add(i, "s", "Spule", "#000000", -1, 0, "druck", "X1C", commit=(i % 200 == 0))
lg.con.commit(); lg.prune()
n = lg.con.execute("SELECT COUNT(*), MIN(t), MAX(t) FROM events").fetchone()
check(lg.used_bytes() <= 300 * 1024 and n[0] < 6000 and n[2] == 5999 and lg.pruned > 0, f"Grenze hält, älteste gelöscht: {n}, {lg.used_bytes()} Bytes")
shutil.rmtree(tmp, ignore_errors=True)
print(f"\nErgebnis: {ok} ok, {err} Fehler")
sys.exit(1 if err else 0)
