"""Collision checks for the head. Run from hardware/cad: uv run python -m head.check

Checks the printed parts against each other and against modeled hardware: motors, GT2 20T
pulleys, M3 screw heads, 1 mm TPU gaskets, the camera barrel and the printed temporary pins.
Pan sweeps +/-150 and tilt +/-45 degrees. Exits with an error if anything touches.

--self-test shifts parts into each other and passes only if every kind of check notices.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

from head.model import (AXIS_Z, BR_SCREWS, DECK0, DECK1, FOOT, HOLE, NEMA, PAN_C, PLATE1, TM_Z,
                        UP_SCREWS, assembly)
from solids import add, box, copy, cyl, move, overlap, rot

LIMIT = 0.01            # mm3
SHAFT = 25.0            # longest motor shaft from the face: datasheet 24 +/- 1, Creality 42-40 measured 24.5
PAN_BODY = 48           # 17HS19, the longest candidate. The 42-40 fitted now is 40
TILT_BODY = 30          # 17HS12
GASKET = 1.0
HEAD_R, SOCKET_H, BUTTON_H = 2.85, 3.0, 1.65     # M3 heads: button radius, socket and button heights


def stack(point, start, segments):
    """Cylinders end to end along an axis. point(s) gives the 3D point at coordinate s."""
    out, s = None, start
    for length, r in segments:
        c = cyl(point(s), point(s + length), r)
        out = c if out is None else add(out, c)
        s += length
    return out


def scene(shift_cradle=0.0, shift_upper=0.0):
    p = assembly()
    pan_face, tilt_face = DECK0 - GASKET, 37 - GASKET

    def pan(s): return (PAN_C, 0, s)
    def tilt(s): return (0, s, TM_Z)

    hw = {
        "pan motor": box(PAN_C - NEMA / 2, -NEMA / 2, pan_face - PAN_BODY, PAN_C + NEMA / 2, NEMA / 2, pan_face),
        "pan boss": cyl(pan(pan_face), pan(pan_face + 2), 11),
        "pan motor shaft": cyl(pan(pan_face), pan(pan_face + SHAFT), 2.5),
        "pan 20T": stack(pan, 60, [(1, 9), (7, 6.1), (1, 9), (7, 8)]),          # hub up
        "tilt motor": box(-NEMA / 2, tilt_face - TILT_BODY, TM_Z - NEMA / 2, NEMA / 2, tilt_face, TM_Z + NEMA / 2),
        "tilt boss": cyl(tilt(tilt_face), tilt(tilt_face + 2), 11),
        "tilt motor shaft": cyl(tilt(tilt_face), tilt(tilt_face + SHAFT), 2.5),
        "tilt 20T": stack(tilt, 43, [(7, 8), (1, 9), (7, 6.1), (1, 9)]),        # hub toward the motor
        "barrel": cyl((25.15, 0, AXIS_Z + 5), (25.15 + 23.6, 0, AXIS_Z + 5), 9),
        "pan shaft": cyl((0, 0, 24.5), (0, 0, 84.5), 4),
    }
    for side, s in (("left", -1), ("right", 1)):
        hw[f"{side} pin"] = add(cyl((0, s * 40.5, AXIS_Z), (0, s * 65, AXIS_Z), 4),
                                cyl((0, s * 65, AXIS_Z), (0, s * 75, AXIS_Z), 5))
    for i, (x, y) in enumerate(BR_SCREWS + UP_SCREWS):
        hw[f"foot screw {i}"] = cyl((x, y, PLATE1 + FOOT), (x, y, PLATE1 + FOOT + SOCKET_H), HEAD_R)
    # The tilt motor needs button heads: socket heads on its lower two hit the bracket foot screws.
    for a in (-HOLE, HOLE):
        for b in (-HOLE, HOLE):
            hw[f"pan motor screw {a:+.0f} {b:+.0f}"] = cyl((PAN_C + a, b, DECK1), (PAN_C + a, b, DECK1 + SOCKET_H), HEAD_R)
            hw[f"tilt motor screw {a:+.0f} {b:+.0f}"] = cyl((a, 42, TM_Z + b), (a, 42 + BUTTON_H, TM_Z + b), HEAD_R)

    del p["switch-mount"]           # its position is set on the bench
    everything = {**p, **hw}
    tilting = {"cradle", "cradle-latch", "tilt-pulley", "barrel", "left pin", "right pin"}
    fixed = {n for n in everything if n in ("base", "pan motor", "pan boss", "pan motor shaft", "pan 20T")
             or n.startswith("pan motor screw")}
    on_pan_shaft = {"pan shaft", "shaft-collar"}
    turning = set(everything) - fixed - on_pan_shaft - tilting

    for n in tilting:
        move(everything[n], 0, 0, shift_cradle)
    for n in turning | tilting:
        move(everything[n], 0, 0, shift_upper)
    return everything, fixed, on_pan_shaft, turning, tilting


# touching by design: the shaft and boss belong to the motor, the pulley sits on the shaft,
# and the barrel stand-in is part of the camera that sits in the cradle
def together(a, b):
    pair = {a, b}
    if pair == {"barrel", "cradle"}:
        return True
    return any(pair <= {f"{m} motor", f"{m} boss", f"{m} motor shaft", f"{m} 20T"} for m in ("pan", "tilt"))


def compare(kind, As, Bs):
    hits, n = [], 0
    for an, a in As:
        for bn, b in Bs:
            if an != bn and not together(an, bn):
                n += 1
                v = overlap(a, b)
                if v > LIMIT:
                    hits.append(f"{kind}: {an} / {bn} {v:.2f} mm3")
    return n, hits


def job(args):
    kind, angles, shifts = args
    all_, fixed, on_shaft, turning, tilting = scene(*shifts)
    pick = lambda names: [(n, all_[n]) for n in sorted(names)]
    total, hits = 0, []
    if kind == "still":
        names = sorted(all_)
        for i, n in enumerate(names):
            c, h = compare("still", [(n, all_[n])], pick(names[i + 1:]))
            total, hits = total + c, hits + h
    for ang in angles:
        if kind == "pan":       # everything that turns, against everything that does not
            moved = [(n, rot(b, ang, (0, 0, 1), (0, 0, 0))) for n, b in pick(turning | tilting)]
            c, h = compare(f"pan {ang}", moved, pick(fixed))
        else:                   # everything that tilts, against everything that only pans
            moved = [(n, rot(b, ang, (0, 1, 0), (0, 0, AXIS_Z))) for n, b in pick(tilting)]
            c, h = compare(f"tilt {ang}", moved, pick(turning))
        total, hits = total + c, hits + h
    return kind, total, hits


def run(shifts=(0.0, 0.0)):
    pan, tilt = list(range(-150, 151, 10)), list(range(-45, 46, 5))
    jobs = [("still", [], shifts)]
    jobs += [("pan", pan[i::3], shifts) for i in range(3)] + [("tilt", tilt[i::2], shifts) for i in range(2)]
    counts, hits = {}, []
    with ProcessPoolExecutor(4) as ex:
        for kind, n, h in ex.map(job, jobs):
            counts[kind] = counts.get(kind, 0) + n
            hits += h
    return counts, hits


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        ok = True
        for label, shifts in (("cradle down 25 mm", (-25.0, 0.0)), ("upper half down 2 mm", (0.0, -2.0))):
            kinds = {h.split()[0].rstrip(":") for h in run(shifts)[1]}
            print(label, "noticed by", sorted(kinds))
            ok &= {"still", "tilt"} <= kinds if shifts[0] else {"still", "pan"} <= kinds
        sys.exit(0 if ok else "self-test failed: a planted collision was missed")
    counts, hits = run()
    print("pairs checked:", counts)
    print("\n".join(hits) or "no collisions")
    sys.exit(bool(hits))
