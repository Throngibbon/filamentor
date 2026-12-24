"""Ende-zu-Ende-Test: Backups, Waagen-Firmware, App-Update (inkl. Rückfall).
   Aufruf (dauert ca. 3 Minuten):  python3 -I tests/test_wartung.py server"""
import base64, http.server, io, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request, zipfile, hashlib
SRC = sys.argv[1]
PORT = 8096
D = tempfile.mkdtemp()
AUTH = "Basic " + base64.b64encode(b"x:pw").decode()
ok = fail = 0
def check(c, t):
    global ok, fail
    print(("  ok   " if c else "  FEHLER ") + t, flush=True)
    ok += bool(c); fail += (not c)
def req(path, body=None, raw=None, token=None, auth=True, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, method="POST" if data is not None else "GET")
    if auth: r.add_header("Authorization", AUTH)
    if token: r.add_header("X-Token", token)
    if data is not None: r.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            b = resp.read(); return resp.status, (json.loads(b) if resp.headers.get_content_type() == "application/json" else b)
    except urllib.error.HTTPError as e:
        b = e.read(); 
        try: return e.code, json.loads(b)
        except Exception: return e.code, b
    except Exception as e:
        return 0, str(e)
# Update-Quelle (lokaler Webserver)
upd_dir = tempfile.mkdtemp()
class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=upd_dir, **k)
    def log_message(s, *a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 8097), Q).serve_forever, daemon=True).start()
def make_update(ver, crash=False, name="update.zip"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for root, _, files in os.walk(SRC):
            if "__pycache__" in root: continue
            for f in files:
                p = os.path.join(root, f); rel = "filamentor-main/server/" + os.path.relpath(p, SRC)
                data = open(p, "rb").read()
                if f == "app.py":
                    data = re.sub(rb'^VERSION = "[^"]+"', b'VERSION = "' + ver.encode() + b'"', data, flags=re.M)
                    if crash: data = data.replace(b"maintenance.bootstrap(__file__, VERSION)", b"maintenance.bootstrap(__file__, VERSION)\nraise SystemExit('kaputt')")
                    open(os.path.join(upd_dir, "app.py"), "wb").write(data)
                z.writestr(rel, data)
        z.writestr("filamentor-main/../../boese.txt", "x")   # darf nicht entpackt werden
    open(os.path.join(upd_dir, name), "wb").write(buf.getvalue()); return buf.getvalue()

env = dict(os.environ, DATA_DIR=D, PORT=str(PORT), DEVICE_TOKEN="tok", APP_PASSWORD="pw",
           UPDATE_URL="http://127.0.0.1:8097/update.zip", UPDATE_VERSION_URL="http://127.0.0.1:8097/app.py")
env.pop("FILAMENTOR_ENTRY", None); env.pop("FILAMENTOR_CHILD", None)
log = open(os.path.join(D, "server.log"), "w")
# wie Docker "restart: unless-stopped": Prozess wird nach dem Beenden neu gestartet
wrapper = subprocess.Popen(["bash", "-c", f"while true; do python3 -u {SRC}/app.py; sleep 1; done"], env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
def wait_version(v, t=40):
    end = time.time() + t
    while time.time() < end:
        c, s = req("/api/settings")
        if c == 200 and s.get("version") == v: return True
        time.sleep(0.5)
    return False
try:
    check(wait_version("1.10.1"), "Server startet (1.10.1)")
    print("== Backups")
    for i, (sid, name) in enumerate((("s1", "Schwarz"), ("s2", "Orange"))):
        req("/api/spools", {"id": sid, "brand": "Test", "material": "PLA", "colorName": name, "net": 1000, "tare": 200, "remaining": 900 - i * 100, "price": "20"})
    c, b = req("/api/backups"); check(c == 200 and b["backups"] == [], "direkt nach Änderung noch kein Backup (wartet, bis Ruhe ist)")
    time.sleep(30)
    c, b = req("/api/backups"); bk = b["backups"]
    check(len(bk) == 1 and bk[0]["spools"] == 2 and bk[0]["kind"] == "auto", f"automatisches Backup nach Änderung: {[(x['name'], x['spools']) for x in bk]}")
    time.sleep(12); c, b = req("/api/backups"); check(len(b["backups"]) == 1, "ohne Änderung kein weiteres Backup")
    first = bk[0]["name"]
    req("/api/spools", {"id": "s3", "brand": "Test", "material": "PETG", "colorName": "Blau", "net": 1000, "tare": 200, "remaining": 500})
    time.sleep(30)
    c, b = req("/api/backups"); check(len(b["backups"]) == 2 and b["backups"][0]["spools"] == 3, "neues Backup nach weiterer Änderung")
    c, f = req("/api/backups/file?name=" + first); check(c == 200 and f[:16] == b"SQLite format 3\x00", "Backup herunterladen (SQLite)")
    c, e = req("/api/backups/file?name=../filamentor.db"); check(c == 400, "Pfad-Tricks werden abgelehnt")
    c, r = req("/api/backups/restore", {"name": first}); check(c == 200 and r["restored"] == 2, f"Wiederherstellen: {r}")
    c, sp = req("/api/spools"); check(sorted(x["id"] for x in sp) == ["s1", "s2"], "Spulen entsprechen dem Backup")
    c, b = req("/api/backups"); check(any(x["kind"] == "vor-wiederherstellung" and x["spools"] == 3 for x in b["backups"]), "Sicherheitskopie vor dem Wiederherstellen")
    c, r = req("/api/backups/now", {}); check(c == 200 and r["name"].endswith("_manuell.db"), "manuelles Backup")
    # Aufräumen: nur die letzten 30 automatischen
    sys.path.insert(0, SRC); import maintenance
    bdir = os.path.join(D, "backups")
    for i in range(35): open(os.path.join(bdir, f"filamentor_2020-01-01_00-00-{i:02d}.db"), "wb").write(open(os.path.join(bdir, first), "rb").read())
    req("/api/spools", {"id": "s4", "brand": "Test", "material": "ASA", "colorName": "Grau", "net": 1000, "tare": 200, "remaining": 700})
    time.sleep(30)
    autos = [f for f in os.listdir(bdir) if re.match(r"^filamentor_[\d_-]+\.db$", f)]
    old = sorted(f for f in autos if f.startswith("filamentor_2020"))
    check(len(autos) == 30 and len(old) == 27 and old[0] == "filamentor_2020-01-01_00-00-08.db", f"es bleiben genau die neuesten 30 automatischen Backups ({len(autos)}, älteste übrige: {old[:1]})")

    print("== Waagen-Firmware")
    app = b"\xe9" + bytes(300) + b"FILAMENTOR-FW:waage:1.7.3\x00" + os.urandom(3000)
    c, m = req("/api/firmware/upload", raw=app, ctype="application/octet-stream"); check(c == 200 and m["version"] == "1.7.3", f"firmware.bin hochladen: {m}")
    merged = bytearray(b"\xe9" + bytes(0x10000 + len(app))); merged[0x8000:0x8002] = b"\xaa\x50"; merged[0x10000:] = app
    c, m = req("/api/firmware/upload", raw=bytes(merged), ctype="application/octet-stream"); check(c == 200 and m["size"] == len(app), "Komplett-Image aus dem Webinstaller wird erkannt und zugeschnitten")
    c, m = req("/api/firmware/upload", raw=b"\xe9" + bytes(300) + b"FILAMENTOR-FW:komplett:1.7.3\x00" + bytes(2000), ctype="application/octet-stream"); check(c == 400 and "Komplettversion" in m["error"], "Komplettversion wird abgelehnt")
    c, m = req("/api/firmware/upload", raw=b"PK" + bytes(4000), ctype="application/octet-stream"); check(c == 400, "falsche Datei wird abgelehnt")
    rep = {"device": "waage", "w": 0, "stable": True, "cal": True, "nfc": True}
    c, r = req("/api/device/report", dict(rep), token="tok", auth=False)
    c, e = req("/api/firmware/install", {"device": "waage"}); check(c == 409 and "Webinstaller" in e["error"], "alte Firmware ohne WLAN-Update wird erkannt")
    c, r = req("/api/device/report", dict(rep, fw="1.7.3"), token="tok", auth=False)
    c, r = req("/api/firmware"); check(r["devices"][0]["fw"] == "1.7.3" and r["firmware"]["version"] == "1.7.3", "Version der Waage wird angezeigt")
    c, e = req("/api/firmware/install", {"device": "waage"}); check(c == 200, "Update an die Waage schicken")
    c, r = req("/api/device/report", dict(rep, fw="1.7.3"), token="tok", auth=False)
    cmd = next((x for x in r.get("cmds", []) if x["type"] == "ota"), None)
    check(cmd and cmd["version"] == "1.7.3" and cmd["md5"] == hashlib.md5(app).hexdigest(), "Waage bekommt den Update-Befehl mit MD5")
    c, bin_ = req(cmd["url"], token="tok", auth=False); check(c == 200 and bin_ == app, "Waage lädt die Firmware mit ihrem Token")
    c, _ = req(cmd["url"], token="falsch", auth=False); check(c == 401, "ohne richtigen Token kein Download")

    print("== App-Update")
    c, i = req("/api/update"); check(i["version"] == "1.10.1" and i["online"], "Update-Quelle eingerichtet")
    make_update("9.9.3")
    c, r = req("/api/update/check"); check(r.get("available") and r["latest"] == "9.9.3", f"neue Version gefunden: {r}")
    c, r = req("/api/update/install", {}); check(c == 200 and r["installed"] == "9.9.3", f"Update installiert: {r}")
    check(wait_version("9.9.3"), "Server läuft nach Neustart mit 9.9.3")
    check(not os.path.exists(os.path.join(D, "boese.txt")) and not os.path.exists(os.path.join(os.path.dirname(D), "boese.txt")), "nichts außerhalb des App-Ordners entpackt")
    c, sp = req("/api/spools"); check(len(sp) == 3, "Daten nach dem Update vollständig")
    c, b = req("/api/backups"); check(any(x["kind"] == "vor-update" for x in b["backups"]), "Backup vor dem Update")
    c, r = req("/api/update/check"); check(not r["available"], "danach kein weiteres Update")
    c, r = req("/api/update/install", {}); check(c == 409, "gleiche Version wird nicht erneut installiert")
    z = make_update("9.9.4", name="upload.zip")
    c, r = req("/api/update/upload", raw=z, ctype="application/zip"); check(c == 200 and r["installed"] == "9.9.4", "Update per ZIP-Datei")
    check(wait_version("9.9.4"), "läuft mit 9.9.4 (zweites Update kurz nach dem ersten)")
    c, r = req("/api/update/upload", raw=b"kein zip", ctype="application/zip"); check(c == 400, "kaputte ZIP wird abgelehnt")
    print("== Rückfall bei kaputtem Update")
    z = make_update("9.9.5", crash=True, name="upload.zip")
    c, r = req("/api/update/upload", raw=z, ctype="application/zip"); check(c == 200, "fehlerhaftes Update installiert (startet nicht)")
    check(wait_version("1.10.1", 60), "nach gescheitertem Start läuft automatisch wieder die Version aus dem Projektordner")
    check(any(f.startswith("app-fehlgeschlagen") for f in os.listdir(D)), "kaputtes Update beiseitegelegt")
    c, i = req("/api/update"); check(i.get("failed", "").startswith("app-fehlgeschlagen"), "Hinweis in der Oberfläche")
    print("== Zurück zur Originalversion")
    make_update("9.9.6"); req("/api/update/install", {}); check(wait_version("9.9.6"), "Update 9.9.6 läuft")
    c, r = req("/api/update/reset", {}); check(c == 200 and wait_version("1.10.1"), "Zurücksetzen auf die Version aus dem Projektordner")
finally:
    os.killpg(wrapper.pid, 9)
    log.close()
print(f"\nErgebnis: {ok} ok, {fail} Fehler   (Log: {D}/server.log)")
sys.exit(1 if fail else 0)
