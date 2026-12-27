"""NFC-Filamentstation – lokaler Server auf dem Raspberry Pi.

Startet den NFC-Leser, holt Drucker/Spulen aus Filamentor und liefert die
Touch-Oberfläche (web/index.html) an den Kiosk-Browser aus.
"""
import json
import logging
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import yaml
from flask import Flask, Response, jsonify, request, send_from_directory

from filamentor import Filamentor, FilamentorError

VERSION = "1.3.0"
BASE = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((BASE / "config.yaml").read_text("utf-8"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("station")

fil = Filamentor(CFG["filamentor"], BASE)
app = Flask(__name__, static_folder=None)
WEB = Path(__file__).parent / "web"

state = {"printers": [], "printers_t": 0.0}
subscribers: list[queue.Queue] = []
lock = threading.Lock()
reader = None


def broadcast(ev: dict):
    with lock:
        for q in list(subscribers):
            q.put(ev)


def load_printers(force=False):
    if not force and time.time() - state["printers_t"] < CFG.get("printers_refresh_s", 120):
        return state["printers"]
    try:
        if CFG.get("printers_source", "filamentor") == "file":
            pr = json.loads((BASE / "printers.json").read_text("utf-8"))["printers"]
        else:
            pr = fil.printers()
        state.update(printers=pr, printers_t=time.time())
    except (FilamentorError, OSError, ValueError, KeyError) as e:
        log.error("Druckerliste nicht geladen: %s", e)
    return state["printers"]


def handle_tag(uid: str, info: dict):
    spool = None
    try:
        if info.get("spool_id"):
            spool = fil.spool_by_id(info["spool_id"])
        if spool is None:
            spool = fil.spool_by_tag(uid)
    except FilamentorError as e:
        log.error("Spulensuche fehlgeschlagen: %s", e)
    if spool is not None:
        spool.setdefault("tag_uid", uid)
    broadcast({"type": "printers", "printers": load_printers(force=True)})  # Slots frisch aus Filamentor
    broadcast({"type": "scan", "uid": uid, "spool": spool, "tag": info.get("tag") or {}})
    threading.Thread(target=fil.scan, args=(uid, (spool or {}).get("id")), daemon=True).start()



def heartbeat():
    """Meldet den Wandleser bei Filamentor (Status in der App)."""
    name = CFG.get("filamentor", {}).get("station_name") or CFG.get("station_name") or "Wandleser"
    last, sent = None, 0.0
    while True:                      # sofort melden, wenn sich der NFC-Zustand ändert, sonst alle 30 s
        ok = bool(reader and reader.ok)
        if ok != last or time.time() - sent >= 30:
            fil.report(name, VERSION, ok)
            last, sent = ok, time.time()
        time.sleep(2)


def refresh_printers():
    """Druckerliste alle 30 s neu holen; Änderungen (z. B. in Filamentor zugewiesene Spulen) gleich anzeigen."""
    last = None
    while True:
        time.sleep(30)
        pr = load_printers(force=True)
        key = json.dumps(pr, sort_keys=True, default=str)
        if last is not None and key != last:
            broadcast({"type": "printers", "printers": pr})
        last = key

# ---------------- HTTP ----------------
@app.get("/")
def index():
    r = send_from_directory(WEB, "index.html")
    r.headers["Cache-Control"] = "no-store"     # Kiosk-Browser soll nach einem Update nie eine alte Seite zeigen
    return r


@app.get("/api/status")
def status():
    return jsonify(nfc=bool(reader and reader.ok), filamentor=fil.ping(), demo=False)


@app.get("/api/printers")
def printers():
    return jsonify(printers=load_printers(force=request.args.get("refresh") == "1"))


RESTART = {"software": ["/usr/bin/systemctl", "restart", "nfc-kiosk", "nfc-station"],
           "geraet": ["/usr/bin/systemctl", "reboot"]}


@app.post("/api/restart")
def restart():
    """Neustart-Knopf auf dem Display. Braucht die sudo-Regel aus dem Installationsskript."""
    cmd = RESTART.get((request.get_json(silent=True) or {}).get("what"))
    if not cmd:
        return jsonify(error="Unbekannter Neustart"), 400
    if subprocess.run(["sudo", "-n", "-l", *cmd], capture_output=True).returncode != 0:
        return jsonify(error="Neustart nicht erlaubt – Installationsskript erneut ausführen"), 403
    log.info("Neustart über das Display: %s", " ".join(cmd[1:]))
    threading.Timer(1.0, lambda: subprocess.Popen(["sudo", "-n", *cmd])).start()
    return jsonify(ok=True)


@app.post("/api/assign")
def assign():
    b = request.get_json(force=True) or {}
    need = ("spool_id", "printer_id", "slot_id") + (() if b.get("printer_id") == fil.LAGER else ("nozzle_id",))
    missing = [k for k in need if not b.get(k)]
    if missing:
        return jsonify(ok=False, error="Fehlt: " + ", ".join(missing)), 400
    try:
        res = fil.assign({k: b.get(k) for k in ("spool_id", "tag_uid", "printer_id", "slot_id", "nozzle_id")})
    except FilamentorError as e:
        return jsonify(ok=False, error=str(e)), 502
    pr = load_printers(force=True)
    broadcast({"type": "printers", "printers": pr})
    log.info("Spule %s -> %s/%s/%s", b["spool_id"], b["printer_id"], b["slot_id"], b.get("nozzle_id") or "-")
    return jsonify(ok=True, result=res, printers=pr)


@app.post("/api/simulate")
def simulate():
    """Test ohne Hardware: curl -X POST localhost:8080/api/simulate -d '{"uid":"04:AA:..","spool_id":"101"}'"""
    b = request.get_json(force=True) or {}
    handle_tag(b.get("uid", "00:00:00:00"), {"spool_id": b.get("spool_id"), "tag": {}})
    return jsonify(ok=True)


@app.get("/api/events")
def events():
    q: queue.Queue = queue.Queue()
    with lock:
        subscribers.append(q)

    def stream():
        try:
            yield "retry: 3000\n\n"
            while True:
                try:
                    ev = q.get(timeout=15)
                    yield "data: " + json.dumps(ev, ensure_ascii=False) + "\n\n"
                except queue.Empty:
                    yield "data: " + json.dumps({"type": "status", "nfc": bool(reader and reader.ok),
                                                 "filamentor": fil.ok}) + "\n\n"
        finally:
            with lock:
                subscribers.remove(q)

    return Response(stream(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    if CFG.get("nfc", {}).get("enabled", True) and "--no-nfc" not in sys.argv:
        from nfc_reader import NfcReader
        reader = NfcReader(handle_tag, CFG.get("nfc", {}))
        reader.start()
    threading.Thread(target=heartbeat, daemon=True).start()
    threading.Thread(target=refresh_printers, daemon=True).start()
    load_printers(force=True)
    app.run(host=CFG.get("listen", "127.0.0.1"), port=int(CFG.get("port", 8080)), threaded=True)
