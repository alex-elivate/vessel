"""Serial link to the head: one JSON object per line."""
import itertools
import json
import threading
from collections import deque

import serial
from serial.tools import list_ports

from . import config

ESPRESSIF_VID = 0x303A


class HeadError(Exception):
    """The head is missing, silent, or refused a command."""


def find_port() -> str:
    if config.PORT:
        return config.PORT
    ports = [p.device for p in list_ports.comports() if p.vid == ESPRESSIF_VID]
    if not ports:
        raise HeadError("head not connected: no ESP32 found on USB")
    if len(ports) > 1:
        raise HeadError(f"more than one ESP32 on USB ({', '.join(ports)}): set VESSEL_PORT")
    return ports[0]


class HeadLink:
    """Opens on first use and again after an unplug. Safe to call from several threads."""

    def __init__(self):
        self._ser = None
        self._lock = threading.Lock()          # guards open, close and write
        self._ids = itertools.count(1)
        self._waiting = {}                     # id -> [threading.Event, reply]
        self.events = deque(maxlen=20)

    def _open(self):
        if self._ser is not None:
            return
        port = find_port()
        try:
            self._ser = serial.Serial(port, 115200, timeout=0.2, write_timeout=1)
        except (serial.SerialException, OSError) as e:
            raise HeadError(f"cannot open {port}: {e}") from e
        threading.Thread(target=self._read, args=(self._ser,), daemon=True).start()

    def _drop(self, ser):
        """Close ser and wake everyone waiting on it."""
        with self._lock:
            if self._ser is not ser:
                return
            self._ser = None
            waiting, self._waiting = self._waiting, {}
        try:
            ser.close()
        except OSError:
            pass
        for slot in waiting.values():
            slot[0].set()

    def close(self):
        if self._ser is not None:
            self._drop(self._ser)

    def _read(self, ser):
        buf = b""
        while self._ser is ser:
            try:
                buf += ser.read(ser.in_waiting or 1)
            except (serial.SerialException, OSError, TypeError):
                self._drop(ser)
                return
            *lines, buf = buf.split(b"\n")
            for line in lines:
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue                   # boot messages and partial lines
                if not isinstance(msg, dict):
                    continue
                if "event" in msg:
                    self.events.append(msg)
                    continue
                slot = self._waiting.pop(msg.get("id"), None)
                if slot:
                    slot[1] = msg
                    slot[0].set()

    def request(self, cmd: str, timeout: float = 1.0, **fields) -> dict:
        with self._lock:
            self._open()
            ser = self._ser
            rid = next(self._ids)
            slot = [threading.Event(), None]
            self._waiting[rid] = slot
            line = json.dumps({"id": rid, "cmd": cmd, **fields}) + "\n"
            try:
                ser.write(line.encode())
                failed = None
            except (serial.SerialException, OSError) as e:
                failed = e
        if failed:
            self._drop(ser)
            raise HeadError(f"lost the head: {failed}")
        answered = slot[0].wait(timeout)
        self._waiting.pop(rid, None)
        if not answered:
            raise HeadError(f"no answer to '{cmd}'")
        if slot[1] is None:
            raise HeadError("lost the head: USB link closed")
        reply = slot[1]
        if not reply.get("ok"):
            detail = reply.get("fault") or ""
            raise HeadError(f"head refused '{cmd}': {reply.get('error')} {detail}".strip())
        return reply
