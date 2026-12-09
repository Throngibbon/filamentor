"""Test: Open Filament Database – Verknüpfen, Abgleich, Vorschläge (mit nachgebautem Katalog).
Aufruf: python3 tests/test_ofd.py server"""
import json, os, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial

ok = err = 0
def check(c, t):
    global ok, err
    print(("  ok    " if c else "  FEHLER ") + t); ok += bool(c); err += not c

def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

tmp = tempfile.mkdtemp(); B = os.path.join(tmp, "cat", "api", "v1", "brands")
def w(p, o):
    f = os.path.join(B, p); os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(o, open(f, "w"))
w("index.json", {"brands": [{"name": "Bambu Lab", "slug": "bambu_lab", "material_count": 1}]})
w("bambu_lab/index.json", {"name": "Bambu Lab", "materials": [{"material": "PLA", "slug": "PLA", "filament_count": 1}]})
w("bambu_lab/materials/PLA/index.json", {"filaments": [{"name": "PLA Basic", "slug": "basic", "variant_count": 1}]})
w("bambu_lab/materials/PLA/filaments/basic/index.json", {"name": "PLA Basic", "material": "PLA", "density": 1.26, "min_print_temperature": 190,
  "max_print_temperature": 230, "variants": [{"name": "Bambu Green", "color_hex": "#00AE42", "slug": "bambu_green"}]})
w("bambu_lab/materials/PLA/filaments/basic/variants/bambu_green.json", {"name": "Bambu Green", "color_hex": "#00AE42",
  "sizes": [{"id": "s1", "filament_weight": 1000, "diameter": 1.75, "empty_spool_weight": 250}]})
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
cp = port(); cat = ThreadingHTTPServer(("127.0.0.1", cp), partial(Quiet, directory=os.path.join(tmp, "cat")))
threading.Thread(target=cat.serve_forever, daemon=True).start()

sp = port(); data = os.path.join(tmp, "data"); os.makedirs(data)
env = dict(os.environ, DATA_DIR=data, PORT=str(sp), OFD_URL=f"http://127.0.0.1:{cp}/api/v1")
srv = subprocess.Popen([sys.executable, "-u", os.path.join(sys.argv[1] if len(sys.argv) > 1 else "server", "app.py")], env=env,
                       stdout=open(os.path.join(tmp, "log"), "w"), stderr=subprocess.STDOUT)
H = f"http://127.0.0.1:{sp}"
def api(p, body=None):
    r = urllib.request.Request(H + p, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=10).read() or b"{}")
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")
try:
    for _ in range(50):
        try: api("/api/settings"); break
        except Exception: time.sleep(0.2)
    s = api("/api/spools", {"brand": "bambu lab", "material": "PLA", "colorName": "bambu green", "net": 1000, "remaining": 640})
    sid = s.get("id") or [x for x in api("/api/spools")][0]["id"]
    sug = api("/api/ofd/suggest")
    check(len(sug) == 1 and sug[0]["link"]["v"] == "bambu_green" and sug[0]["sure"], f"Vorschlag gefunden: {sug}")
    r = api("/api/ofd/link", dict(sug[0]["link"], id=sid))
    x = r.get("spool", {})
    check(x.get("brand") == "Bambu Lab" and x.get("hex") == "#00ae42" and x.get("density") == 1.26 and x.get("tare") == 250, "Katalogdaten übernommen")
    check(x.get("remaining") == 640, "Restgewicht unverändert")
    w("bambu_lab/materials/PLA/filaments/basic/index.json", {"name": "PLA Basic", "material": "PLA", "density": 1.26, "min_print_temperature": 195,
      "max_print_temperature": 235, "variants": [{"name": "Bambu Green", "color_hex": "#00AE42", "slug": "bambu_green"}]})
    rep = api("/api/ofd/sync", {})
    check(rep.get("checked") == 1 and rep["changed"] and rep["changed"][0]["fields"] == ["temp"], f"Abgleich übernimmt Änderung: {rep}")
    check(api("/api/ofd/status").get("linked") == 1, "Status zählt verknüpfte Spule")
    check("error" in api("/api/ofd/materials?b=../x"), "ungültige Pfade werden abgelehnt")
    s2 = api("/api/spools", {"brand": "Bambu Lab", "material": "PLA", "colorName": "Bambu Green", "remaining": 1000, "tare": 250, "tareSrc": "preset"})
    id2 = s2.get("id") or [x for x in api("/api/spools") if x.get("tareSrc") == "preset"][0]["id"]
    r2 = api("/api/ofd/link", {"id": id2, "b": "bambu_lab", "m": "PLA", "f": "basic", "v": "bambu_green"})
    check(r2.get("spool", {}).get("tare") == 250 and "tare" not in r2.get("changed", []), "eigene Leerspule (Refill-Vorlage) bleibt beim Abgleich erhalten")
    pres = api("/api/settings").get("tarePresets") or []
    check(any("Bambu" in p["name"] for p in pres) and any("Sunlu" in p["name"] for p in pres), f"Leerspulen-Vorlagen Bambu und Sunlu vorhanden: {pres}")
    api("/api/settings", {"tarePresets": pres + [{"name": "Eigene Spule", "g": 180}]})
    check(any(p["name"] == "Eigene Spule" and p["g"] == 180 for p in api("/api/settings").get("tarePresets", [])), "eigene Vorlage gespeichert")
    api("/api/ofd/unlink", {"id": sid})
    check(api("/api/ofd/status").get("linked") == 1, "Verknüpfung gelöst (eine von zwei)")
finally:
    srv.terminate(); cat.shutdown(); shutil.rmtree(tmp, ignore_errors=True)
print(f"\nErgebnis: {ok} ok, {err} Fehler"); sys.exit(1 if err else 0)
