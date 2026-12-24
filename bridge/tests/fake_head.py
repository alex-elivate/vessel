"""A pretend head on a pseudo-terminal, following the rules in firmware/src/main.cpp."""
import json
import os
import pty
import select
import threading
import time
import tty

LIMITS = {"tilt": (-40, 40), "pan": (-145, 145)}


class FakeHead:
    def __init__(self, home_s=0.6):
        self.fd, self._slave = pty.openpty()
        tty.setraw(self.fd)
        tty.setraw(self._slave)
        self.port = os.ttyname(self._slave)
        self.home_s = home_s
        self.pos = {"tilt": 0.0, "pan": 0.0}
        self.target = dict(self.pos)
        self.dps = 45.0
        self.homed = self.enabled = False
        self.home_end = None
        self.fault = None
        self.last = time.monotonic()
        self.seen = []
        self.running = True
        threading.Thread(target=self._run, daemon=True).start()

    def moving(self):
        return self.home_end is not None or self.pos != self.target

    def send(self, m):
        os.write(self.fd, (json.dumps(m) + "\r\n").encode())

    def raise_fault(self, f):
        self.fault, self.target, self.home_end = f, dict(self.pos), None
        if f != "heartbeat":
            self.homed = False
        self.send({"event": "fault", "detail": f})

    def _run(self):
        buf, t = b"", time.monotonic()
        while self.running:
            if select.select([self.fd], [], [], 0.01)[0]:
                buf += os.read(self.fd, 1024)
                *lines, buf = buf.split(b"\n")
                for line in lines:
                    self._handle(json.loads(line))
            now = time.monotonic()
            for a in self.pos:
                d, step = self.target[a] - self.pos[a], self.dps * (now - t)
                self.pos[a] = self.target[a] if abs(d) <= step else self.pos[a] + step * (d > 0 or -1)
            t = now
            if self.home_end and now > self.home_end:
                self.home_end, self.homed = None, True
                self.pos = {"tilt": 0.0, "pan": 0.0}
                self.target = dict(self.pos)
                self.send({"event": "homed"})
            if self.moving() and now - self.last > 1.5:
                self.raise_fault("heartbeat")

    def _handle(self, m):
        self.last = time.monotonic()
        self.seen.append(m["cmd"])
        if self.fault == "heartbeat":
            self.fault = None
        r = {"id": m.get("id"), "ok": True}
        cmd = m["cmd"]
        if cmd == "status":
            r.update(homed=self.homed, homing=self.home_end is not None, moving=self.moving(),
                     enabled=self.enabled, fault=self.fault, joints=dict(self.pos),
                     targets=dict(self.target), limits=LIMITS)
        elif cmd == "home":
            self.fault, self.enabled, self.homed = None, True, False
            self.home_end = time.monotonic() + self.home_s
            r["homing"] = True
        elif cmd == "move":
            if self.fault:
                r.update(ok=False, error="fault", fault=self.fault)
            elif not self.homed:
                r.update(ok=False, error="not homed")
            else:
                self.dps = 90 * m.get("speed", 0.5)
                want = {a: m[a] for a in self.pos if a in m}
                got = {a: float(min(max(v, LIMITS[a][0]), LIMITS[a][1])) for a, v in want.items()}
                self.target.update(got)
                r.update(clamped=want != got, targets=dict(self.target))
        elif cmd == "stop":
            self.home_end, self.target = None, dict(self.pos)
        elif cmd == "release":
            self.homed = self.enabled = False
            self.target = dict(self.pos)
        self.send(r)
