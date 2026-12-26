"""Temporary printed pins for head v1, used until the 8 mm steel rod arrives.

Plain Python: python3 temp-pins.py writes both files.
Each has one pan shaft and two tilt pins in each of two diameters:
  temp-pins.stl        7.9 mm (plain), 8.0 mm (1 groove)
  temp-pins-small.stl  7.8 mm (2 grooves), 7.7 mm (3 grooves)
All lie on a flat, so layers run lengthwise. The small set is also trimmed along
both edges of the flat, so a squashed first layer does not touch the bearing.
"""
import math
import struct
from collections import Counter
from pathlib import Path

N = 180
FLAT = 3.2            # axis to flat, all parts
CH = 0.6              # end chamfer
TRIM = 1.325          # of the radius, about 0.24 mm off each side of the flat
PAN_LEN = 60.0        # same as the steel shaft
SHANK = 24.5          # hole is blind 25 mm in from the bearing's outer face
HEAD_R, HEAD_LEN = 5.0, 10.0   # passes the 11 mm upright hole, sticks out 7 mm


def pan(r, grooves):
    p = [(0, r - CH), (CH, r)]
    # clear of both bearings whichever end is up (the single groove touches the upper one's edge)
    for x in {0: (), 1: (29,), 2: (14, 18), 3: (14, 18, 22)}[grooves]:
        p += [(x, r), (x + 0.4, r - 0.4), (x + 1.4, r - 0.4), (x + 1.8, r)]
    return p + [(PAN_LEN - CH, r), (PAN_LEN, r - CH)]


def tilt(r, grooves):
    e = SHANK + HEAD_LEN
    p = [(0, r - CH), (CH, r), (SHANK - 0.2, r), (SHANK, HEAD_R)]
    for i in reversed(range(grooves)):
        g = e - 4 - 2.4 * i
        p += [(g, HEAD_R), (g + 0.6, HEAD_R - 0.6), (g + 1.6, HEAD_R - 0.6), (g + 2.2, HEAD_R)]
    return p + [(e - CH, HEAD_R), (e, HEAD_R - CH)]


def section(r, trim):
    pts = []
    for i in range(N):
        c, s = math.cos(2 * math.pi * i / N), math.sin(2 * math.pi * i / N)
        k = min(1, TRIM / (abs(c) + abs(s))) if trim and s < 0 else 1    # 45 degree cut, lower half
        pts.append((k * r * c, max(k * r * s, -FLAT) + FLAT))
    return pts


def solid(profile, x0, y0, trim):
    rings = [[(x0 + x, y0 + y, z) for y, z in section(r, trim)] for x, r in profile]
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


def write(path, sets, trim):
    out, y = [], 0.0
    for d, grooves in sets:
        for name, prof, x in (("pan", pan, 0), ("tilt", tilt, 0), ("tilt", tilt, 45)):
            part = solid(prof(d / 2, grooves), x, y, trim)
            xs, ys, zs = zip(*(p for t in part for p in t))
            print(name, d, "size %.2f x %.2f x %.2f" % tuple(max(v) - min(v) for v in (xs, ys, zs)),
                  "volume %.0f mm3" % check(part))
            out += part
            if name == "pan" or x:
                y += 18
    with open(Path(__file__).with_name(path), "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(out)))
        for t in out:
            n = cross(t)
            m = math.hypot(*n)
            f.write(struct.pack("<12fH", *(c / m for c in n), *(c for p in t for c in p), 0))


if __name__ == "__main__":
    write("temp-pins.stl", ((7.9, 0), (8.0, 1)), False)
    write("temp-pins-small.stl", ((7.8, 2), (7.7, 3)), True)
