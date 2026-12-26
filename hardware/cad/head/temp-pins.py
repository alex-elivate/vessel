"""Temporary printed pins for head v1, used until the 8 mm steel rod arrives.

Plain Python, no Fusion needed: python3 temp-pins.py writes temp-pins.stl.
One pan shaft and two tilt pins in each of two diameters, 7.9 and 8.0 mm.
The 8.0 set has a groove around it. All lie on a flat, so layers run lengthwise.
"""
import math
import struct
from collections import Counter
from pathlib import Path

N = 180
FLAT = 3.2            # axis to flat, all parts
CH = 0.6              # end chamfer
PAN_LEN = 60.0        # same as the steel shaft
SHANK = 24.5          # hole is blind 25 mm in from the bearing's outer face
HEAD_R, HEAD_LEN = 5.0, 10.0   # passes the 11 mm upright hole, sticks out 7 mm


def pan(r, groove):
    p = [(0, r - CH), (CH, r)]
    if groove:        # lands between the two bearings
        p += [(29, r), (29.4, r - 0.4), (30.4, r - 0.4), (30.8, r)]
    return p + [(PAN_LEN - CH, r), (PAN_LEN, r - CH)]


def tilt(r, groove):
    e = SHANK + HEAD_LEN
    p = [(0, r - CH), (CH, r), (SHANK - 0.2, r), (SHANK, HEAD_R)]
    if groove:
        p += [(e - 4, HEAD_R), (e - 3.4, HEAD_R - 0.6), (e - 2.4, HEAD_R - 0.6), (e - 1.8, HEAD_R)]
    return p + [(e - CH, HEAD_R), (e, HEAD_R - CH)]


def solid(profile, x0, y0):
    rings = [[(x0 + x, y0 + r * math.cos(2 * math.pi * i / N),
               max(r * math.sin(2 * math.pi * i / N), -FLAT) + FLAT) for i in range(N)]
             for x, r in profile]
    tris = []
    for a, b in zip(rings, rings[1:]):
        for i in range(N):
            j = (i + 1) % N
            tris += [(a[i], a[j], b[j]), (a[i], b[j], b[i])]
    ca = (x0 + profile[0][0], y0, FLAT)
    cb = (x0 + profile[-1][0], y0, FLAT)
    for i in range(N):
        j = (i + 1) % N
        tris += [(ca, rings[0][j], rings[0][i]), (cb, rings[-1][i], rings[-1][j])]
    return tris


def cross(t):
    u, v = ([t[k][i] - t[0][i] for i in range(3)] for k in (1, 2))
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def check(tris):
    edges = Counter((t[i], t[(i + 1) % 3]) for t in tris for i in range(3))
    assert all(n == 1 and edges[(b, a)] == 1 for (a, b), n in edges.items()), "not watertight"
    assert min(math.hypot(*cross(t)) for t in tris) > 1e-9, "degenerate triangle"
    vol = sum(sum(p * c for p, c in zip(t[0], cross(t))) for t in tris) / 6
    assert vol > 0, "inside out"
    return vol


if __name__ == "__main__":
    out, y = [], 0.0
    for d, groove in ((7.9, False), (8.0, True)):
        for name, prof, x in (("pan", pan, 0), ("tilt", tilt, 0), ("tilt", tilt, 45)):
            part = solid(prof(d / 2, groove), x, y)
            xs, ys, zs = zip(*(p for t in part for p in t))
            print(name, d, "size %.2f x %.2f x %.2f" % tuple(max(v) - min(v) for v in (xs, ys, zs)),
                  "volume %.0f mm3" % check(part))
            out += part
            if name == "pan" or x:
                y += 18
    with open(Path(__file__).with_name("temp-pins.stl"), "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(out)))
        for t in out:
            n = cross(t)
            m = math.hypot(*n)
            f.write(struct.pack("<12fH", *(c / m for c in n), *(c for p in t for c in p), 0))
