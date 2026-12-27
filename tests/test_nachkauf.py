"""Test: Nachkaufliste – leer gewordene Spulen landen automatisch darauf.
Aufruf: python3 tests/test_nachkauf.py server"""
import json, os, shutil, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request

ok = err = 0
def check(c, t):
    global ok, err
    print(("  ok    " if c else "  FEHLER ") + t); ok += bool(c); err += not c

def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

SRC = sys.argv[1] if len(sys.argv) > 1 else "server"
tmp = tempfile.mkdtemp(); data = os.path.join(tmp, "data"); os.makedirs(data)
now = time.time() * 1000
db = sqlite3.connect(os.path.join(data, "filamentor.db"))
db.execute("CREATE TABLE spools (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
for sid, t in (("frisch", now - 3600e3), ("alt", now - 90 * 86400e3)):      # vor dem Update leer geworden
    sp = {"id": sid, "brand": "Bambu Lab", "material": "PLA", "colorName": "Violett", "hex": "#8040c0", "net": 1000, "tare": 200,
          "remaining": 0, "log": [{"t": t - 1000, "d": 1000, "k": "neu"}, {"t": t, "d": -182, "k": "verbrauch"}]}
    db.execute("INSERT INTO spools VALUES (?, ?)", (sid, json.dumps(sp)))
db.commit(); db.close()

pp = port(); H = f"http://127.0.0.1:{pp}"
srv = subprocess.Popen([sys.executable, "-u", os.path.join(SRC, "app.py")], env=dict(os.environ, DATA_DIR=data, PORT=str(pp)),
                       stdout=open(os.path.join(tmp, "log"), "w"), stderr=subprocess.STDOUT)
def api(p, body=None):
    r = urllib.request.Request(H + p, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=10).read() or b"{}")
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")
def get(sid):
    return next(s for s in api("/api/spools") if s["id"] == sid)
try:
    for _ in range(50):
        try: api("/api/settings"); break
        except Exception: time.sleep(0.2)
    check(get("frisch").get("restock", 0) > 0, "kürzlich leer gewordene Spule wurde beim Start nachgetragen")
    check(not get("alt").get("restock"), "alte leere Spulen werden nicht nachgetragen")

    s = api("/api/spools", {"brand": "Sunlu", "material": "PETG", "colorName": "Blau", "net": 1000, "remaining": 182,
                            "log": [{"t": now, "d": 182, "k": "neu"}]})
    check(not s.get("restock"), "Spule mit Rest steht nicht auf der Liste")
    s["log"].append({"t": now + 1, "d": -182, "k": "verbrauch"}); s["remaining"] = 0
    s = api("/api/spools", s)
    check(s.get("restock", 0) > 0, "leer gebucht → automatisch auf der Nachkaufliste")
    s.pop("restock"); s["notes"] = "alte Ansicht ohne Feld"; s = api("/api/spools", s)
    check(s.get("restock", 0) > 0, "Speichern ohne das Feld nimmt sie nicht von der Liste")
    s = api("/api/spools/restock", {"id": s["id"], "on": False})
    check(not s.get("restock") and not get(s["id"]).get("restock"), "von Hand von der Liste genommen")
    s = api("/api/spools/restock", {"id": s["id"], "on": True})
    check(s.get("restock", 0) > 0, "von Hand wieder auf die Liste")
    s["remaining"] = 1000; s = api("/api/spools", s)
    check(not s.get("restock"), "wieder befüllt → fliegt von der Liste")
    check(api("/api/spools/restock", {"id": "gibtsnicht", "on": True}).get("error") is not None, "unbekannte Spule → Fehler")
finally:
    srv.terminate(); srv.wait(); shutil.rmtree(tmp, ignore_errors=True)
print(f"\nErgebnis: {ok} ok, {err} Fehler")
sys.exit(1 if err else 0)
