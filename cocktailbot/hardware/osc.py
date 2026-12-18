"""OSC-Statustrigger per UDP, z.B. für grandMA3.

Je Status (ready/busy/error/done) eine eigene OSC-Adresse (voller Pfad),
z.B. busy -> /gma3/Page11/Key103. Beim Eintreten des Status wird ein echter
Tastendruck gesendet: erst 1.0 (drücken), nach kurzer Pause 0.0 (loslassen) –
so wie es grandMA3 für eine Key erwartet. Reines UDP, keine Zusatzpakete.
"""
from __future__ import annotations

import socket
import struct
import threading
import time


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
    """Hält Ziel (Host/Port) und je Status eine Adresse; sendet Tastendrücke."""

    RELEASE_DELAY = 0.12   # Sekunden zwischen drücken (1.0) und loslassen (0.0)

    def __init__(self, enabled: bool = False, host: str = "", port: int = 8000,
                 addresses: dict | None = None):
        self.update(enabled, host, port, addresses)

    def update(self, enabled: bool, host: str = "", port: int = 8000,
               addresses: dict | None = None):
        self.enabled = bool(enabled)
        self.host = (host or "").strip()
        try:
            self.port = int(port or 8000)
        except (TypeError, ValueError):
            self.port = 8000
        # je Status ein Pfad; leere Felder werden ignoriert
        self.addresses = {k: (v or "").strip()
                          for k, v in (addresses or {}).items() if (v or "").strip()}

    # --- Senden -----------------------------------------------------------
    def _send_packet(self, pkt: bytes):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.sendto(pkt, (self.host, self.port))
        finally:
            s.close()

    def _press(self, address: str):
        """Tastendruck: 1.0 (drücken) -> kurze Pause -> 0.0 (loslassen)."""
        if not self.host or not address:
            return
        addr = address if address.startswith("/") else "/" + address

        def go():
            try:
                self._send_packet(osc_message(addr, 1.0))
                time.sleep(self.RELEASE_DELAY)
                self._send_packet(osc_message(addr, 0.0))
            except Exception:
                pass   # Pult nicht erreichbar -> App läuft normal weiter

        threading.Thread(target=go, daemon=True).start()

    # --- öffentlich -------------------------------------------------------
    def trigger(self, status: str):
        if not self.enabled:
            return
        self._press(self.addresses.get(status, ""))

    def test(self, address: str):
        """Direkt eine Adresse testen (unabhängig vom aktiv-Schalter)."""
        self._press((address or "").strip())
