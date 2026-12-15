"""Minimaler NDEF-Parser für NTAG21x-Tags (NTAG213/215/216).

Erkennt:
  * Text-Records   z. B. "SPOOL:123" oder "123"
  * URI-Records    z. B. https://filamentor.local/spool/123  oder ...?spool=123
  * JSON-Records   (MIME application/json), z. B. OpenSpool
                   {"protocol":"openspool","type":"PLA","color_hex":"FFAABB","brand":"..."}
                   oder {"spool_id": 123}
"""
import json
import re

URI_PREFIX = ["", "http://www.", "https://www.", "http://", "https://", "tel:", "mailto:",
              "ftp://anonymous:anonymous@", "ftp://ftp.", "ftps://", "sftp://", "smb://",
              "nfs://", "ftp://", "dav://", "news:", "telnet://", "imap:", "rtsp://", "urn:",
              "pop:", "sip:", "sips:", "tftp:", "btspp://", "btl2cap://", "btgoep://",
              "tcpobex://", "irdaobex://", "file://", "urn:epc:id:", "urn:epc:tag:",
              "urn:epc:pat:", "urn:epc:raw:", "urn:epc:", "urn:nfc:"]


def find_ndef_message(data: bytes) -> bytes | None:
    """Sucht im Nutzdatenbereich (ab Page 4) den NDEF-TLV (Typ 0x03)."""
    i = 0
    while i < len(data):
        t = data[i]
        if t == 0x00:            # NULL-TLV
            i += 1
            continue
        if t == 0xFE:            # Terminator
            return None
        if i + 1 >= len(data):
            return None
        ln = data[i + 1]
        hdr = 2
        if ln == 0xFF:
            ln = (data[i + 2] << 8) | data[i + 3]
            hdr = 4
        if t == 0x03:
            return data[i + hdr:i + hdr + ln]
        i += hdr + ln
    return None


def parse_records(msg: bytes):
    recs, i = [], 0
    while i < len(msg):
        h = msg[i]
        tnf, sr, il = h & 0x07, bool(h & 0x10), bool(h & 0x08)
        tlen = msg[i + 1]
        i += 2
        if sr:
            plen = msg[i]
            i += 1
        else:
            plen = int.from_bytes(msg[i:i + 4], "big")
            i += 4
        idlen = 0
        if il:
            idlen = msg[i]
            i += 1
        rtype = msg[i:i + tlen]
        i += tlen + idlen
        payload = msg[i:i + plen]
        i += plen
        recs.append((tnf, rtype, payload))
        if h & 0x40:  # ME (message end)
            break
    return recs


def interpret(data: bytes) -> dict:
    """Gibt {'spool_id': ..., 'tag': {...}} zurück, soweit auf dem Tag vorhanden."""
    out = {"spool_id": None, "tag": {}}
    msg = find_ndef_message(data)
    if not msg:
        return out
    try:
        recs = parse_records(msg)
    except (IndexError, ValueError):
        return out
    for tnf, rtype, payload in recs:
        text = None
        if tnf == 1 and rtype == b"T" and payload:
            lang_len = payload[0] & 0x3F
            text = payload[1 + lang_len:].decode("utf-8", "replace").strip()
        elif tnf == 1 and rtype == b"U" and payload:
            pre = URI_PREFIX[payload[0]] if payload[0] < len(URI_PREFIX) else ""
            text = pre + payload[1:].decode("utf-8", "replace")
        elif tnf == 2 and rtype.lower() in (b"application/json", b"text/plain"):
            text = payload.decode("utf-8", "replace").strip()
        if not text:
            continue
        if text.startswith("{"):
            try:
                j = json.loads(text)
            except ValueError:
                j = {}
            sid = j.get("spool_id") or j.get("spoolman_id") or j.get("id")
            if sid is not None:
                out["spool_id"] = str(sid)
            out["tag"] = {
                "brand": j.get("brand"),
                "material": j.get("type") or j.get("material"),
                "color_hex": j.get("color_hex"),
                "min_temp": j.get("min_temp"),
                "max_temp": j.get("max_temp"),
            }
            continue
        m = (re.search(r"[?&](?:spool|spool_id|id)=([\w-]+)", text)
             or re.search(r"/spools?/([\w-]+)/?$", text)
             or re.match(r"^(?:SPOOL[:\s#-]*)?(\d+)$", text, re.I))
        if m:
            out["spool_id"] = m.group(1)
        elif re.fullmatch(r"[A-Za-z0-9_\-.~:@+]{1,60}", text):
            out["spool_id"] = text          # Filamentor-Spulen-ID direkt als Text
    return out
