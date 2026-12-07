"""OSC-Statustrigger: sendet pro Status eine OSC-Nachricht per UDP an ein Ziel
(z.B. ein Lichtpult). Ein Ziel, eine Adresse; je Status ein Integer-Wert
(z.B. eine Cue-/Preset-Nummer). Ohne Zusatzpakete (reines UDP).

Beispiel: Adresse `/cocktailbot`, Werte ready=10, busy=11, error=99, done=12
-> beim Zapfen sendet die App `/cocktailbot 11` usw.
"""
from __future__ import annotations

import socket
import struct
import threading


def _osc_string(s: str) -> bytes:
    b = s.encode("utf-8") + b"\x00"
    pad = (4 - len(b) % 4) % 4
    return b + b"\x00" * pad


def osc_message(address: str, *args) -> bytes:
    msg = _osc_string(address)
    types = ","
    data = b""
    for a in args:
        if isinstance(a, bool):
            types += "T" if a else "F"
        elif isinstance(a, int):
            types += "i"; data += struct.pack(">i", a)
        elif isinstance(a, float):
            types += "f"; data += struct.pack(">f", a)
        else:
            types += "s"; data += _osc_string(str(a))
    return msg + _osc_string(types) + data


class OscController:
    def __init__(self, enabled: bool = False, host: str = "", port: int = 8000,
                 address: str = "/cocktailbot", values: dict | None = None):
        self.update(enabled, host, port, address, values)

    def update(self, enabled: bool, host: str = "", port: int = 8000,
               address: str = "/cocktailbot", values: dict | None = None):
        self.enabled = bool(enabled)
        self.host = (host or "").strip()
        try:
            self.port = int(port or 8000)
        except (TypeError, ValueError):
            self.port = 8000
        self.address = (address or "/cocktailbot").strip() or "/cocktailbot"
        self.values = values or {}

    def _send(self, value):
        if not self.host:
            return
        addr = self.address if self.address.startswith("/") else "/" + self.address

        def go():
            try:
                pkt = osc_message(addr) if value in (None, "") else osc_message(addr, int(value))
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.sendto(pkt, (self.host, self.port))
                s.close()
            except Exception:
                pass  # Pult nicht erreichbar -> App laeuft normal weiter

        threading.Thread(target=go, daemon=True).start()

    def trigger(self, status: str):
        if not self.enabled:
            return
        v = self.values.get(status)
        if v in (None, ""):
            return
        self._send(v)

    def test(self, value):
        self._send(value)
