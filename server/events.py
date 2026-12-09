"""Protokoll: jede Bestandsänderung einer Spule als eigener Eintrag.

Liegt in einer eigenen Datei (data/protokoll.db), damit die stündlichen Backups der Spulen klein bleiben.
Wird die Datei größer als EVENTS_MAX_GB (Standard 100 GB), löscht Filamentor die ältesten Einträge.
"""
import csv
import io
import sqlite3
import threading
import time

KINDS = {"neu": "Angelegt", "druck": "Druck", "waage": "Gewogen", "wiegen": "Gewogen", "verbrauch": "Verbrauch",
         "korrektur": "Korrektur", "nachgefuellt": "Nachgefüllt", "import": "Import", "filaman": "Import",
         "geloescht": "Gelöscht"}
SOURCES = {"printer": ("druck",), "scale": ("waage", "wiegen"), "manual": ("korrektur", "nachgefuellt", "verbrauch"),
           "other": ("neu", "import", "filaman", "geloescht")}
PAGE_MAX = 500
CHECK_EVERY = 500          # so viele neue Einträge, dann wird die Größe geprüft
PRUNE_BATCH = 5000


class EventLog:
    def __init__(self, path, max_bytes):
        self.max_bytes = max(1, int(max_bytes))
        self.lock = threading.RLock()
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, t REAL NOT NULL, spool TEXT, name TEXT, hex TEXT,
            d REAL NOT NULL, after REAL, k TEXT, src TEXT, job TEXT, ref TEXT, note TEXT)""")
        self.con.execute("CREATE INDEX IF NOT EXISTS ev_t ON events (t)")
        self.con.execute("CREATE INDEX IF NOT EXISTS ev_ref ON events (ref)")
        self.con.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        self.con.commit()
        self.since_check = 0
        self.pruned = int(self.meta("pruned") or 0)

    # ---------- Grundlagen ----------
    def meta(self, k, v=None):
        with self.lock:
            if v is None:
                r = self.con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
                return r[0] if r else None
            self.con.execute("INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)", (k, str(v)))
            self.con.commit()

    def used_bytes(self):
        with self.lock:
            pc = self.con.execute("PRAGMA page_count").fetchone()[0]
            fl = self.con.execute("PRAGMA freelist_count").fetchone()[0]
            ps = self.con.execute("PRAGMA page_size").fetchone()[0]
        return (pc - fl) * ps

    def add(self, t, spool, name, hex_, d, after, k, src="", job="", ref="", note="", commit=True):
        if not d:
            return
        with self.lock:
            self.con.execute("INSERT INTO events (t, spool, name, hex, d, after, k, src, job, ref, note) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                             (t, spool, name, hex_, round(float(d), 1), after, k, src, job, ref, note))
            if commit:
                self.con.commit()
            self.since_check += 1
            if self.since_check >= CHECK_EVERY:
                self.since_check = 0
                self.prune()

    def prune(self):
        """Ältere Einträge löschen, solange das Protokoll größer als erlaubt ist."""
        with self.lock:
            n = 0
            while self.used_bytes() > self.max_bytes:
                total = self.con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                step = max(100, min(PRUNE_BATCH, total // 50))   # jeweils ca. 2 % der ältesten Einträge
                c = self.con.execute("DELETE FROM events WHERE id IN (SELECT id FROM events ORDER BY t, id LIMIT ?)", (step,)).rowcount
                self.con.commit()
                if not c:
                    break
                n += c
            if n:
                self.pruned += n
                self.meta("pruned", self.pruned)
                self.meta("prunedAt", time.time() * 1000)
            return n

    def label_job(self, ref, job):
        if not ref or not job:
            return
        with self.lock:
            self.con.execute("UPDATE events SET job=? WHERE ref=?", (str(job)[:120], ref))
            self.con.commit()

    # ---------- Abfragen ----------
    @staticmethod
    def _where(f):
        w, a = [], []
        days = f.get("days")
        if days:
            w.append("t >= ?")
            a.append(time.time() * 1000 - float(days) * 86400000)
        if f.get("dir") == "minus":
            w.append("d < 0")
        elif f.get("dir") == "plus":
            w.append("d > 0")
        kinds = SOURCES.get(f.get("src") or "")
        if kinds:
            w.append("k IN (%s)" % ",".join("?" * len(kinds)))
            a += list(kinds)
        if f.get("spool"):
            w.append("spool = ?")
            a.append(f["spool"])
        q = (f.get("q") or "").strip().lower()
        if q:
            w.append("(lower(name) LIKE ? OR lower(job) LIKE ? OR lower(src) LIKE ? OR lower(note) LIKE ?)")
            a += [f"%{q}%"] * 4
        return (" WHERE " + " AND ".join(w)) if w else "", a

    def query(self, f, limit=PAGE_MAX, before=None):
        where, a = self._where(f)
        with self.lock:
            tot, out, inn, prn = self.con.execute(
                "SELECT COUNT(*), COALESCE(-SUM(CASE WHEN d<0 THEN d END),0), COALESCE(SUM(CASE WHEN d>0 THEN d END),0), "
                "COALESCE(-SUM(CASE WHEN k='druck' THEN d END),0) FROM events" + where, a).fetchone()
            w2, a2 = where, list(a)
            if before:
                w2 = (w2 + " AND " if w2 else " WHERE ") + "id < ?"
                a2.append(int(before))
            rows = self.con.execute("SELECT id, t, spool, name, hex, d, after, k, src, job, note FROM events" + w2 +
                                    " ORDER BY t DESC, id DESC LIMIT ?", a2 + [max(1, min(PAGE_MAX, int(limit)))]).fetchall()
            all_n = self.con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            oldest = self.con.execute("SELECT MIN(t) FROM events").fetchone()[0]
        ev = [{"id": r[0], "t": r[1], "spool": r[2], "name": r[3], "hex": r[4], "d": r[5], "after": r[6], "k": r[7],
               "src": r[8] or "", "j": r[9] or "", "note": r[10] or ""} for r in rows]
        return {"events": ev, "total": tot, "sum": {"out": out, "in": inn, "printed": prn},
                "more": len(ev) == min(PAGE_MAX, int(limit)) and tot > len(ev) and bool(ev),
                "all": all_n, "oldest": oldest, "bytes": self.used_bytes(), "maxBytes": self.max_bytes, "pruned": self.pruned}

    def csv(self, f):
        where, a = self._where(f)
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["Zeit", "Spule", "Art", "Änderung (g)", "Bestand danach (g)", "Quelle", "Druckauftrag", "Notiz"])
        with self.lock:
            rows = self.con.execute("SELECT t, name, k, d, after, src, job, note FROM events" + where + " ORDER BY t DESC, id DESC", a).fetchall()
        for t, name, k, d, after, src, job, note in rows:
            vals = [time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(t / 1000)), name or "", KINDS.get(k, k or ""),
                    f"{d:g}".replace(".", ","), "" if after is None else f"{after:g}", src or "", job or "", note or ""]
            w.writerow(["'" + v if v[:1] in ("=", "+", "@") or (v[:1] == "-" and i not in (3,)) else v for i, v in enumerate(vals)])
        return ("﻿" + buf.getvalue()).encode("utf-8")

    # ---------- Übernahme der bisherigen Verläufe ----------
    def migrate(self, spools, label, printer_name):
        """Einmalig: die bisherigen Verläufe (je Spule max. 50 Einträge) ins Protokoll übernehmen."""
        if self.meta("migrated"):
            return 0
        n = 0
        with self.lock:
            for s in spools:
                log = sorted([e for e in s.get("log") or [] if isinstance(e, dict)], key=lambda e: e.get("t") or 0)
                after = float(s.get("remaining") or 0)
                rows = []
                for e in reversed(log):
                    d = float(e.get("d") or 0)
                    k = str(e.get("k") or "")
                    j = str(e.get("j") or "")
                    src = {"waage": "Waage", "wiegen": "App (manuell)", "verbrauch": "App (manuell)", "korrektur": "App (manuell)",
                           "import": "Import", "filaman": "Import (FilaMan)", "neu": "App"}.get(k, "")
                    if k == "druck":
                        src = printer_name(j.split(":")[0]) if ":" in j else "Drucker"
                    rows.append((e.get("t") or 0, s.get("id"), label(s), s.get("hex"), d, after, k, src, "" if ":" in j else j, j if ":" in j else "", "aus Spulenverlauf übernommen"))
                    after -= d
                for r in rows:
                    if r[4]:
                        self.con.execute("INSERT INTO events (t, spool, name, hex, d, after, k, src, job, ref, note) VALUES (?,?,?,?,?,?,?,?,?,?,?)", r)
                        n += 1
            self.con.commit()
            self.meta("migrated", time.time() * 1000)
        return n
