"""NFC-Leser-Thread für einen PN532 am I2C-Bus des Raspberry Pi.

Liest die UID jedes Tags. Bei NTAG21x (7-Byte-UID) wird zusätzlich der
NDEF-Inhalt gelesen (Spulen-ID, OpenSpool-JSON). MIFARE-Classic-Tags
(z. B. Bambu-Lab-Spulen) liefern nur die UID; die Zuordnung UID -> Spule
macht dann Filamentor.
"""
import logging
import threading
import time

from ndef import interpret

log = logging.getLogger("nfc")


class NfcReader(threading.Thread):
    def __init__(self, on_tag, cfg):
        super().__init__(daemon=True)
        self.on_tag = on_tag
        self.debounce = float(cfg.get("debounce_s", 3))
        self.max_pages = int(cfg.get("ntag_max_pages", 135))  # NTAG215: Pages 4..129
        self.ok = False
        self._pn = None

    def _connect(self):
        import board
        import busio
        from adafruit_pn532.i2c import PN532_I2C
        i2c = busio.I2C(board.SCL, board.SDA)
        pn = PN532_I2C(i2c, debug=False)
        ic, ver, rev, _ = pn.firmware_version
        log.info("PN532 gefunden, Firmware %d.%d", ver, rev)
        pn.SAM_configuration()
        self._pn = pn

    def _read_ntag(self):
        data = bytearray()
        for page in range(4, self.max_pages):
            block = self._pn.ntag2xx_read_block(page)
            if block is None:
                break
            data += block
            # früh abbrechen, sobald der Terminator-TLV gelesen wurde
            if 0xFE in block and len(data) > 8:
                break
        return bytes(data)

    def run(self):
        last_uid, last_t = None, 0.0
        while True:
            try:
                if self._pn is None:
                    self._connect()
                self.ok = True
                uid = self._pn.read_passive_target(timeout=0.4)
                if uid is None:
                    if time.time() - last_t > self.debounce:
                        last_uid = None
                    continue
                uid_s = ":".join(f"{b:02X}" for b in uid)
                now = time.time()
                if uid_s == last_uid and now - last_t < self.debounce:
                    last_t = now
                    continue
                last_uid, last_t = uid_s, now
                info = {"spool_id": None, "tag": {}}
                if len(uid) == 7:
                    try:
                        info = interpret(self._read_ntag())
                    except Exception as e:  # Lesefehler -> nur UID verwenden
                        log.warning("NDEF nicht lesbar: %s", e)
                log.info("Tag %s gelesen, Spulen-ID %s", uid_s, info["spool_id"])
                self.on_tag(uid_s, info)
            except Exception as e:
                self.ok = False
                self._pn = None
                log.error("PN532 nicht erreichbar: %s – neuer Versuch in 5 s", e)
                time.sleep(5)
