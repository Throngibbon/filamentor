"""Wartung für Filamentor: automatische Backups, Waagen-Firmware und App-Update.

Nur Standardbibliothek. Alles liegt im Datenordner (DATA_DIR):
  backups/   automatische Sicherungen der Datenbank (die letzten 30)
  firmware/  hochgeladene Waagen-Firmware (waage.bin + waage.json)
  app/       installiertes App-Update; wird beim Start bevorzugt, wenn es neuer ist
"""
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
import urllib.request
import zipfile

BACKUP_KEEP = 30            # automatische Sicherungen
BACKUP_KEEP_SPECIAL = 10    # je Sorte: manuell, vor-wiederherstellung, vor-update
BACKUP_DEBOUNCE_S = 20      # so lange müssen die Daten unverändert sein, bevor gesichert wird
BACKUP_CHECK_S = 5
BACKUP_RE = re.compile(r"^filamentor_(\d{4}-\d{2}-\d{2})_(\d{2})-(\d{2})-(\d{2})(?:_([a-z-]+))?\.db$")
VERSION_RE = re.compile(r'^VERSION\s*=\s*["\']([0-9][0-9A-Za-z.\-]*)["\']', re.M)
MAX_APP_ZIP = 60 * 1024 * 1024
MAX_APP_FILES_BYTES = 30 * 1024 * 1024
FW_MARK = b"FILAMENTOR-FW:"


class MaintError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4]) or (0,)


def newer(a, b):
    """True, wenn Version a neuer ist als b."""
    return vtuple(a) > vtuple(b)


# ======================================================================
#  Backups
# ======================================================================
class Backups:
    def __init__(self, con, lock, data_dir, after_restore):
        self.con, self.lock, self.after_restore = con, lock, after_restore
        self.dir = os.path.join(data_dir, "backups")
        os.makedirs(self.dir, exist_ok=True)
        self.index_path = os.path.join(self.dir, "index.json")
        self.index = self._load_index()
        self.last_fp = self.index.get("_last")
        self.pending_fp, self.pending_since = None, 0.0
        self.last_error = ""
        self.last_backup_at = 0.0

    # ---- intern ----
    def _load_index(self):
        try:
            with open(self.index_path, encoding="utf-8") as f:
                d = json.load(f)
                return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_index(self):
        tmp = self.index_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.index, f)
        os.replace(tmp, self.index_path)

    def fingerprint(self):
        h, n = hashlib.sha1(), 0
        with self.lock:
            for sid, data in self.con.execute("SELECT id, data FROM spools ORDER BY id"):
                h.update(sid.encode())
                h.update(b"\0")
                h.update(data.encode())
                h.update(b"\1")
                n += 1
        return h.hexdigest(), n

    def files(self):
        return sorted((f for f in os.listdir(self.dir) if BACKUP_RE.match(f)), reverse=True)

    # ---- öffentlich ----
    def create(self, kind=""):
        fp, n = self.fingerprint()
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        name = f"filamentor_{stamp}{'_' + kind if kind else ''}.db"
        path = os.path.join(self.dir, name)
        tmp = path + ".tmp"
        dst = sqlite3.connect(tmp)
        try:
            with self.lock:
                self.con.backup(dst)
        finally:
            dst.close()
        os.replace(tmp, path)
        self.index[name] = {"spools": n, "fp": fp}
        if not kind or kind == "manuell":
            self.last_fp = fp
            self.index["_last"] = fp
        self.last_backup_at = time.time()
        self._prune()
        self._save_index()
        return name

    def _prune(self):
        groups = {}
        for f in self.files():
            kind = BACKUP_RE.match(f).group(5) or ""
            groups.setdefault(kind, []).append(f)
        for kind, fs in groups.items():
            keep = BACKUP_KEEP if kind == "" else BACKUP_KEEP_SPECIAL
            for f in fs[keep:]:
                try:
                    os.remove(os.path.join(self.dir, f))
                except OSError:
                    pass
                self.index.pop(f, None)
        for k in [k for k in self.index if k != "_last" and not os.path.exists(os.path.join(self.dir, k))]:
            self.index.pop(k, None)

    def tick(self):
        """Regelmäßig aufrufen: sichert, sobald sich die Spulendaten geändert haben und kurz ruhig sind."""
        fp, n = self.fingerprint()
        if fp == self.last_fp:
            self.pending_fp = None
            return None
        if self.last_fp is None and n == 0 and not self.files():
            self.last_fp = fp   # leere neue Datenbank: nichts zu sichern
            return None
        now = time.time()
        if fp != self.pending_fp:
            self.pending_fp, self.pending_since = fp, now
            return None
        if now - self.pending_since >= BACKUP_DEBOUNCE_S:
            return self.create()
        return None

    def run_forever(self):
        while True:
            try:
                name = self.tick()
                if name:
                    print(f"Backup erstellt: backups/{name}", flush=True)
                self.last_error = ""
            except Exception as e:  # noqa: BLE001 – Backups dürfen den Server nie stoppen
                if str(e) != self.last_error:
                    print(f"Backup fehlgeschlagen: {e}", flush=True)
                self.last_error = str(e)
            time.sleep(BACKUP_CHECK_S)

    def start(self):
        threading.Thread(target=self.run_forever, name="backups", daemon=True).start()

    def listing(self):
        out = []
        for f in self.files():
            m = BACKUP_RE.match(f)
            path = os.path.join(self.dir, f)
            info = self.index.get(f) or {}
            n = info.get("spools")
            if n is None:
                n = self._count(path)
                self.index[f] = {"spools": n}
            out.append({"name": f, "kind": m.group(5) or "auto", "spools": n, "size": os.path.getsize(path),
                        "time": f"{m.group(1)} {m.group(2)}:{m.group(3)}:{m.group(4)}"})
        return {"backups": out, "keep": BACKUP_KEEP, "error": self.last_error,
                "pending": self.pending_fp is not None, "dir": "backups/"}

    @staticmethod
    def _count(path):
        try:
            c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                return c.execute("SELECT COUNT(*) FROM spools").fetchone()[0]
            finally:
                c.close()
        except sqlite3.Error:
            return None

    def path(self, name):
        if not isinstance(name, str) or not BACKUP_RE.match(name):
            raise MaintError("Ungültiger Backup-Name")
        p = os.path.join(self.dir, name)
        if not os.path.isfile(p):
            raise MaintError("Backup nicht gefunden", 404)
        return p

    def restore(self, name):
        p = self.path(name)
        try:
            src = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
            try:
                rows = src.execute("SELECT id, data FROM spools").fetchall()
            finally:
                src.close()
        except sqlite3.Error as e:
            raise MaintError(f"Backup ist beschädigt: {e}")
        for sid, data in rows:
            json.loads(data)   # wirft bei kaputten Einträgen, bevor etwas geändert wird
        safety = self.create("vor-wiederherstellung")
        with self.lock:
            self.con.execute("DELETE FROM spools")
            self.con.executemany("INSERT INTO spools (id, data) VALUES (?, ?)", rows)
            self.con.commit()
        self.last_fp, _ = self.fingerprint()
        self.index["_last"] = self.last_fp
        self._save_index()
        self.pending_fp = None
        self.after_restore()
        return {"restored": len(rows), "safety": safety}


# ======================================================================
#  Waagen-Firmware (Update per WLAN)
# ======================================================================
def parse_firmware(raw):
    """Prüft eine ESP32-Firmware und liefert (App-Image, Variante, Version).
    Nimmt firmware.bin oder das Komplett-Image aus dem Webinstaller (ab Adresse 0)."""
    if len(raw) < 1024:
        raise MaintError("Datei ist zu klein für eine Firmware")
    if len(raw) > 0x10000 and raw[0x8000:0x8002] == b"\xaa\x50" and raw[0x10000] == 0xE9:
        raw = raw[0x10000:]   # Komplett-Image: Bootloader und Partitionstabelle abschneiden
    if raw[0] != 0xE9:
        raise MaintError("Das ist keine ESP32-Firmware (.bin)")
    i = raw.find(FW_MARK)
    if i < 0:
        raise MaintError("Keine Filamentor-Firmware erkannt (Update per WLAN gibt es ab Firmware 1.2.0)")
    j = raw.find(b"\0", i)
    tag = raw[i + len(FW_MARK): j if j > 0 else i + 60].decode("ascii", "replace")
    variant, _, version = tag.partition(":")
    if not version:
        raise MaintError("Firmware-Version nicht lesbar")
    return raw, variant, version


class Firmware:
    def __init__(self, data_dir):
        self.dir = os.path.join(data_dir, "firmware")
        os.makedirs(self.dir, exist_ok=True)
        self.bin = os.path.join(self.dir, "waage.bin")
        self.meta_path = os.path.join(self.dir, "waage.json")

    def meta(self):
        try:
            with open(self.meta_path, encoding="utf-8") as f:
                m = json.load(f)
            return m if os.path.exists(self.bin) else None
        except (OSError, ValueError):
            return None

    def save(self, raw):
        img, variant, version = parse_firmware(raw)
        if variant != "waage":
            raise MaintError("Das ist die Firmware der Komplettversion. Sie wird auf ihrer eigenen Weboberfläche "
                             "unter Einstellungen → Firmware-Update eingespielt.")
        if len(img) > 0x1E0000:
            raise MaintError("Firmware ist zu groß für den Speicher der Waage")
        tmp = self.bin + ".tmp"
        with open(tmp, "wb") as f:
            f.write(img)
        os.replace(tmp, self.bin)
        m = {"version": version, "size": len(img), "md5": hashlib.md5(img).hexdigest(),
             "uploaded": time.strftime("%Y-%m-%d %H:%M")}
        with open(self.meta_path, "w", encoding="utf-8") as f:
            json.dump(m, f)
        return m


# ======================================================================
#  App-Update (Filamentor auf dem NAS)
# ======================================================================
def read_version(source):
    m = VERSION_RE.search(source)
    return m.group(1) if m else None


class AppUpdate:
    def __init__(self, data_dir, here, version, entry):
        self.data_dir, self.version, self.entry = data_dir, version, entry
        self.app_dir = os.path.join(data_dir, "app")
        self.running_update = os.path.realpath(here) == os.path.realpath(self.app_dir)
        repo = os.environ.get("UPDATE_REPO", "").strip().strip("/")
        if repo.startswith("https://github.com/"):
            repo = repo[len("https://github.com/"):]
        self.repo = repo if re.match(r"^[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+$", repo) else ""
        self.branch = os.environ.get("UPDATE_BRANCH", "main").strip() or "main"
        self.zip_url = os.environ.get("UPDATE_URL", "").strip()
        self.version_url = os.environ.get("UPDATE_VERSION_URL", "").strip()
        if self.repo and not self.zip_url:
            self.zip_url = f"https://codeload.github.com/{self.repo}/zip/refs/heads/{self.branch}"
        if self.repo and not self.version_url:
            self.version_url = f"https://raw.githubusercontent.com/{self.repo}/{self.branch}/server/app.py"
        self.busy = threading.Lock()
        failed = sorted(f for f in os.listdir(data_dir) if f.startswith("app-fehlgeschlagen")) if os.path.isdir(data_dir) else []
        self.failed = failed[-1] if failed else ""

    def info(self):
        return {"version": self.version, "source": f"github.com/{self.repo} ({self.branch})" if self.repo else
                ("eigene Adresse" if self.zip_url else ""), "online": bool(self.zip_url and self.version_url),
                "runningUpdate": self.running_update, "failed": self.failed}

    @staticmethod
    def _get(url, limit, timeout=60):
        req = urllib.request.Request(url, headers={"User-Agent": "Filamentor-Updater"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 – Adresse kommt aus der Konfiguration
                data = r.read(limit + 1)
        except Exception as e:  # noqa: BLE001
            raise MaintError(f"Update-Server nicht erreichbar: {e}", 502)
        if len(data) > limit:
            raise MaintError("Download zu groß", 502)
        return data

    def check(self):
        if not self.version_url:
            raise MaintError("Keine Update-Quelle eingerichtet (UPDATE_REPO in docker-compose.yml)", 409)
        latest = read_version(self._get(self.version_url, 2 * 1024 * 1024, 20).decode("utf-8", "replace"))
        if not latest:
            raise MaintError("Version der neuen App nicht lesbar", 502)
        return {"current": self.version, "latest": latest, "available": newer(latest, self.version)}

    def install_online(self, before_install):
        if not self.zip_url:
            raise MaintError("Keine Update-Quelle eingerichtet (UPDATE_REPO in docker-compose.yml)", 409)
        return self.install_zip(self._get(self.zip_url, MAX_APP_ZIP), before_install)

    def install_zip(self, raw, before_install, allow_same=False):
        if not self.busy.acquire(blocking=False):
            raise MaintError("Es läuft schon ein Update", 409)
        try:
            return self._install(raw, before_install, allow_same)
        finally:
            self.busy.release()

    def _install(self, raw, before_install, allow_same):
        try:
            z = zipfile.ZipFile(io.BytesIO(raw))
        except zipfile.BadZipFile:
            raise MaintError("Keine gültige ZIP-Datei")
        names = z.namelist()
        prefixes = sorted({n[: -len("app.py")] for n in names if n == "app.py" or n.endswith("/app.py")}, key=len)
        prefix = next((p for p in prefixes if p + "web/index.html" in names and (p == "" or p.endswith("server/"))), None)
        if prefix is None:
            prefix = next((p for p in prefixes if p + "web/index.html" in names), None)
        if prefix is None:
            raise MaintError("In der ZIP-Datei fehlt der Ordner server/ mit app.py und web/index.html")
        version = read_version(z.read(prefix + "app.py").decode("utf-8", "replace"))
        if not version:
            raise MaintError("Version der neuen App nicht lesbar")
        if not newer(version, self.version) and not (allow_same and version == self.version):
            raise MaintError(f"Version {version} ist nicht neuer als die laufende Version {self.version}", 409)

        staging = os.path.join(self.data_dir, "app-neu")
        shutil.rmtree(staging, ignore_errors=True)
        os.makedirs(staging)
        total = 0
        try:
            for info in z.infolist():
                n = info.filename
                if not n.startswith(prefix) or n.endswith("/"):
                    continue
                rel = n[len(prefix):]
                parts = rel.split("/")
                if (not rel or "\\" in rel or rel.startswith("/") or any(p in ("", ".", "..") for p in parts)
                        or "__pycache__" in parts or ":" in rel):
                    continue
                total += info.file_size
                if total > MAX_APP_FILES_BYTES:
                    raise MaintError("Update ist zu groß")
                dest = os.path.join(staging, *parts)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(info) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
            # Prüfen, bevor irgendetwas ersetzt wird
            for root, _, files in os.walk(staging):
                for f in files:
                    if f.endswith(".py"):
                        p = os.path.join(root, f)
                        with open(p, encoding="utf-8") as fh:
                            try:
                                compile(fh.read(), p, "exec")
                            except SyntaxError as e:
                                raise MaintError(f"Update ist fehlerhaft ({f}, Zeile {e.lineno})")
            for need in ("app.py", os.path.join("web", "index.html")):
                if not os.path.isfile(os.path.join(staging, need)):
                    raise MaintError(f"Im Update fehlt {need}")
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

        before_install()   # Datenbank sichern
        old = os.path.join(self.data_dir, "app-alt")
        shutil.rmtree(old, ignore_errors=True)
        if os.path.isdir(self.app_dir):
            os.rename(self.app_dir, old)
        os.rename(staging, self.app_dir)
        return {"installed": version}

    def reset(self):
        """Installiertes Update entfernen – beim Neustart läuft wieder die Version aus dem Projektordner."""
        if not os.path.isdir(self.app_dir):
            raise MaintError("Es ist kein Update installiert", 409)
        old = os.path.join(self.data_dir, "app-alt")
        shutil.rmtree(old, ignore_errors=True)
        os.rename(self.app_dir, old)
        return {}

    def restart_later(self, delay=1.0):
        """Startet den Server im selben Prozess neu (der Container läuft weiter)."""
        def go():
            time.sleep(delay)
            try:   # gewollter Neustart – kein gescheiterter Start
                os.remove(os.path.join(self.data_dir, "update-starting"))
            except OSError:
                pass
            env = {k: v for k, v in os.environ.items() if k != "FILAMENTOR_CHILD"}
            print("Starte Filamentor neu …", flush=True)
            sys.stdout.flush()
            os.execve(sys.executable, [sys.executable, "-u", self.entry], env)
        threading.Thread(target=go, name="restart", daemon=True).start()


# ======================================================================
#  Start: installiertes Update bevorzugen
# ======================================================================
def bootstrap(this_file, version):
    """Wird ganz am Anfang von app.py aufgerufen. Startet das Update aus DATA_DIR/app, wenn es neuer ist.
    Ist der letzte Start eines Updates gescheitert, wird es beiseitegelegt und die mitgelieferte Version läuft."""
    entry = os.environ.get("FILAMENTOR_ENTRY") or os.path.abspath(this_file)
    os.environ["FILAMENTOR_ENTRY"] = entry
    if os.environ.get("FILAMENTOR_CHILD"):
        return
    data = os.environ.get("DATA_DIR", "/data")
    app_dir = os.path.join(data, "app")
    main = os.path.join(app_dir, "app.py")
    mark = os.path.join(data, "update-starting")
    if os.path.realpath(os.path.dirname(os.path.abspath(this_file))) == os.path.realpath(app_dir):
        return
    if not os.path.isfile(main):
        try:
            os.remove(mark)   # veraltete Startmarke
        except OSError:
            pass
        return
    if os.path.exists(mark):
        dest = os.path.join(data, "app-fehlgeschlagen-" + time.strftime("%Y%m%d-%H%M%S"))
        try:
            os.rename(app_dir, dest)
            os.remove(mark)
        except OSError:
            pass
        print(f"Das installierte Update ließ sich nicht starten und wurde nach {os.path.basename(dest)} verschoben. "
              f"Es läuft die Version aus dem Projektordner.", flush=True)
        return
    try:
        with open(main, encoding="utf-8") as f:
            ver = read_version(f.read())
    except OSError:
        return
    if not ver or not newer(ver, version):
        return   # Projektordner ist gleich alt oder neuer (z. B. von Hand aktualisiert)
    with open(mark, "w") as f:
        f.write(ver)
    env = dict(os.environ, FILAMENTOR_CHILD="1")
    print(f"Starte installiertes Update {ver} …", flush=True)
    os.execve(sys.executable, [sys.executable, "-u", main], env)


def started_ok(data_dir, delay=3):
    """Nach erfolgreichem Start die Startmarke entfernen."""
    def go():
        time.sleep(delay)
        try:
            os.remove(os.path.join(data_dir, "update-starting"))
        except OSError:
            pass
    threading.Thread(target=go, name="startmark", daemon=True).start()
