"""Head v1: pan-tilt camera head, in build123d. All dimensions in mm.

Run from hardware/cad:
    uv run python -m head.build    writes the STLs and the STEP assembly
    uv run python -m head.check    collision checks against motors, pulleys and screws

Ported from a Fusion script on 2026-12-25 and compared part by part with its STEP export.
The v1.x notes mark what changed in each revision.
"""
import math

from solids import add, box, clean, cut, cyl, move, rbox, rot

# ---------------- key numbers ----------------
NEMA = 42.3
HOLE = 31.0 / 2
BRG_R = 16.15 / 2       # 688 press fit
INS_D = 4.5             # heat-set insert hole, from the coupon
PAN_C = 45.0            # pan motor to pan shaft centre distance
DECK0, DECK1 = 52.0, 59.0
PLATE0, PLATE1 = 77.0, 85.0
TILT_C = 60.0
TM_Z = PLATE1 + 2 + NEMA / 2          # tilt motor axis height
AXIS_Z = TM_Z + TILT_C                # tilt axis height
UP_IN, UP_T = 60.0, 8.0               # upright inner face |y| and thickness


def nema_face_cuts(axis, cx, cy, cz, t0, t1, slot):
    """Boss hole and 4 slotted M3 holes through a plate. axis 'z' or 'y'."""
    cuts = []
    for s in (-slot, slot):
        if axis == 'z':
            cuts.append(cyl((cx + s, cy, t0), (cx + s, cy, t1), 11.5))
        else:
            cuts.append(cyl((cx, t0, cz + s), (cx, t1, cz + s), 11.5))
    if axis == 'z':
        cuts.append(box(cx - slot, cy - 11.5, t0, cx + slot, cy + 11.5, t1))
    else:
        cuts.append(box(cx - 11.5, t0, cz - slot, cx + 11.5, t1, cz + slot))
    for a in (-HOLE, HOLE):
        for b in (-HOLE, HOLE):
            for s in (-slot, slot):
                if axis == 'z':
                    cuts.append(cyl((cx + a + s, cy + b, t0), (cx + a + s, cy + b, t1), 1.7))
                else:
                    cuts.append(cyl((cx + a, t0, cz + b + s), (cx + a, t1, cz + b + s), 1.7))
            if axis == 'z':
                cuts.append(box(cx + a - slot, cy + b - 1.7, t0, cx + a + slot, cy + b + 1.7, t1))
            else:
                cuts.append(box(cx + a - 1.7, t0, cz + b - slot, cx + a + 1.7, t1, cz + b + slot))
    return cuts

# ---------------- BASE ----------------

def make_base():
    b = rbox(-45, -30, 0, 73, 30, DECK1, 5)                        # v1.2: rounded corners
    cut(b, rbox(-42, -27, -1, 70, 27, DECK0, 2))                   # hollow, open bottom
    add(b, cyl((0, 0, 30), (0, 0, DECK0), 13))                     # lower bearing boss
    cut(b, cyl((0, 0, 29), (0, 0, 35), BRG_R))                     # lower 688 pocket
    cut(b, cyl((0, 0, DECK1 - 5), (0, 0, DECK1 + 1), BRG_R))       # upper 688 pocket
    cut(b, cyl((0, 0, 34), (0, 0, DECK1 - 4.9), 6.5))              # shaft clearance
    cut(b, *nema_face_cuts('z', PAN_C, 0, 0, DECK0 - 1, DECK1 + 1, 2.0))  # motor, slotted 2 mm for belt tension
    cut(b, cyl((-38, 0, DECK0 - 1), (-38, 0, DECK1 + 1), INS_D / 2))      # switch-mount insert
    cut(b, box(-46, -8, -1, -41, 8, 12))                           # cable notch, back wall
    return b

# ---------------- TURNTABLE ----------------

def make_turntable():
    t = cyl((0, 0, 60), (0, 0, 61), 27.2)                          # lower flange
    pd = 80 * 2.0 / math.pi
    od = pd - 0.508
    teeth = cyl((0, 0, 61), (0, 0, 68), od / 2)
    rc = od / 2 - 0.15
    angles = [2 * math.pi * i / 80 for i in range(80)]
    cut(teeth, *[cyl((rc * math.cos(a), rc * math.sin(a), 60.5), (rc * math.cos(a), rc * math.sin(a), 68.5), 0.6)
                 for a in angles])
    add(t, teeth)
    add(t, cyl((0, 0, 68), (0, 0, 69), 27.2))                      # upper flange
    add(t, cyl((0, 0, 59), (0, 0, 60), 5.25))                      # standoff on bearing inner race
    add(t, cyl((0, 0, 69), (0, 0, PLATE0), 14))                    # hub, clears motor pulley
    add(t, rbox(-30, -(UP_IN + UP_T), PLATE0, 30, UP_IN + UP_T, PLATE1, 5))  # plate, v1.2 rounded
    f = box(30, -3, 70, 35, 3, PLATE0)                             # pan home finger
    add(t, rot(f, -30, (0, 0, 1), (0, 0, 0)))
    cut(t, cyl((0, 0, 58), (0, 0, PLATE1 + 1), 4.05))              # 8 mm shaft
    cut(t, cyl((0, 7.5, 73), (0, 15, 73), INS_D / 2))              # set screw insert
    cut(t, cyl((0, 3.5, 73), (0, 8, 73), 1.7))
    for (x, y) in UP_SCREWS + BR_SCREWS:                            # inserts for uprights and bracket
        cut(t, cyl((x, y, PLATE1 - 6.5), (x, y, PLATE1 + 1), INS_D / 2))
    for y in (-10, 6):                                             # cable tie slots
        cut(t, box(-27, y, PLATE0 - 1, -24, y + 4, PLATE1 + 1))
    return t

UP_SCREWS = [(sx * 10, sy * 56) for sx in (-1, 1) for sy in (-1, 1)]
BR_SCREWS = [(-16, 47), (16, 47)]   # v1.1: was 18, heads hit the side ribs
FOOT = 6.0


def make_upright(s):
    y0, y1 = sorted((s * UP_IN, s * (UP_IN + UP_T)))
    u = rbox(-16, y0, PLATE1, 16, y1, AXIS_Z + 14, 5, 'y')        # v1.2: rounded corners
    f0, f1 = sorted((s * 52, s * UP_IN))
    add(u, box(-16, f0, PLATE1, 16, f1, PLATE1 + FOOT))
    for (x, y) in UP_SCREWS:
        if y * s > 0:
            cut(u, cyl((x, y, PLATE1 - 1), (x, y, PLATE1 + FOOT + 1), 1.7))
    cut(u, cyl((0, s * (UP_IN - 1), AXIS_Z), (0, s * (UP_IN + 5), AXIS_Z), BRG_R))
    cut(u, cyl((0, s * (UP_IN + 4.9), AXIS_Z), (0, s * (UP_IN + UP_T + 1), AXIS_Z), 5.5))
    if s > 0:   # v1.1: pocket for the tilt motor shaft tip (24 +/- 1 mm shaft)
        cut(u, cyl((0, UP_IN - 1, TM_Z), (0, UP_IN + 3.5, TM_Z), 5.0))
    if s < 0:   # tilt switch-mount insert
        cut(u, cyl((-12, -UP_IN + 1, AXIS_Z - 24), (-12, -UP_IN - 6.5, AXIS_Z - 24), INS_D / 2))
    return u


def make_bracket():
    k = rbox(-23, 37, PLATE1, 23, 42, TM_Z + 23, 5, 'y', ((0, 1), (1, 1)))   # v1.2: top corners rounded
    add(k, box(-23, 42, PLATE1, 23, 52, PLATE1 + FOOT))
    for x0 in (-23, 20):
        add(k, box(x0, 42, PLATE1 + FOOT, x0 + 3, 52, PLATE1 + 15))
    cut(k, *nema_face_cuts('y', 0, 0, TM_Z, 36, 43, 2.0))
    for (x, y) in BR_SCREWS:
        cut(k, cyl((x, y, PLATE1 - 1), (x, y, PLATE1 + FOOT + 1), 1.7))
    for a in (-HOLE, HOLE):   # v1.1: clearance for the lower motor screw heads
        cut(k, cyl((a, 41.9, TM_Z - HOLE), (a, 46.5, TM_Z - HOLE), 3.25))
    return k

# ---------------- CRADLE (built at tilt axis = origin, then moved) ----------------
XA, ZA = 5.0, 3.2     # tilt axis in cradle coordinates
PUL_SCREWS = [(XA - 12, ZA), (XA + 12, ZA)]


def make_cradle():
    c = rbox(-30.15, -46.8, -3, 33.15, 46.8, 9.4, 3, 'z', ((1, 0), (1, 1)))   # v1.2: front corners rounded
    cut(c, box(-31, -38.8, 0, 30.15, 38.8, 7.4))                   # plate pocket 77.6 x 60.3 x 7.4
    cut(c, box(-31, -36.3, 7.3, 30.15, 36.3, 10))                  # top opening, 2.5 mm side lips
    cut(c, box(29, -15, 0, 34, 15, 10))                            # front notch for the lens hinge
    add(c, cyl((XA, -46.0, ZA), (XA, -59.5, ZA), 10))              # left hub
    add(c, box(XA - 24, -58, -3, XA - 8, -50, ZA + 3))             # tilt home finger, points back
    cut(c, box(-40, -70, -20, 40, -45.0, -3))                      # flat bottom, reaches past the hub's inner end at y -46
    for s in (-1, 1):
        cut(c, cyl((XA, s * 40.0, ZA), (XA, s * 60.0, ZA), 4.0))  # 8 mm pin, press fit
        cut(c, cyl((-31, s * 42.8, 3.2), (-30.15 + 6.5, s * 42.8, 3.2), INS_D / 2))  # latch inserts
    for (x, z) in PUL_SCREWS:                                      # pulley inserts in right wall
        cut(c, cyl((x, 47.8, z), (x, 46.8 - 6.5, z), INS_D / 2))
    return c


def make_tilt_pulley():
    pu = cyl((XA, 46.8, ZA), (XA, 50, ZA), 14)
    add(pu, cyl((XA, 50, ZA), (XA, 51, ZA), 20.85))
    pd = 60 * 2.0 / math.pi
    od = pd - 0.508
    rc = od / 2 - 0.15
    teeth = cyl((XA, 51, ZA), (XA, 58, ZA), od / 2)
    angles = [2 * math.pi * i / 60 for i in range(60)]
    cut(teeth, *[cyl((XA + rc * math.cos(a), 50.5, ZA + rc * math.sin(a)),
                     (XA + rc * math.cos(a), 58.5, ZA + rc * math.sin(a)), 0.6) for a in angles])
    add(pu, teeth)
    add(pu, cyl((XA, 58, ZA), (XA, 59, ZA), 20.85))
    add(pu, cyl((XA, 59, ZA), (XA, 59.5, ZA), 5.25))               # standoff on bearing inner race
    cut(pu, cyl((XA, 46, ZA), (XA, 60, ZA), 4.0))                  # 8 mm pin, press fit
    for (x, z) in PUL_SCREWS:
        cut(pu, cyl((x, 46, z), (x, 60, z), 1.7))
        cut(pu, cyl((x, 56, z), (x, 60, z), 3.0))                  # screw head counterbore
    return pu


def make_latch():
    l = rbox(-35.15, -46.8, -3, -30.15, 46.8, 9.4, 2, 'z', ((0, 0), (0, 1)))  # v1.2: back corners rounded
    cut(l, box(-36, -14, 0, -29, 14, 10))                          # USB-C plug notch
    for s in (-1, 1):
        cut(l, cyl((-36, s * 42.8, 3.2), (-29, s * 42.8, 3.2), 1.7))
    return l


def make_collar():
    k = cyl((0, 0, 23.5), (0, 0, 29.5), 11)
    add(k, cyl((0, 0, 29.5), (0, 0, 30), 5.25))
    cut(k, cyl((0, 0, 23), (0, 0, 31), 4.05))
    cut(k, cyl((4.5, 0, 26.5), (12, 0, 26.5), INS_D / 2))
    cut(k, cyl((3.5, 0, 26.5), (5, 0, 26.5), 1.7))                # v1.3: open the hole into the bore
    return k


def make_switch_mount():
    s = rbox(0, -6, 0, 30, 6, 8, 2)                                # v1.2: rounded corners
    cut(s, box(2, -1.7, -1, 12, 1.7, 9))
    cut(s, cyl((2, 0, -1), (2, 0, 9), 1.7), cyl((12, 0, -1), (12, 0, 9), 1.7))
    for x in (19.0, 24.7):
        cut(s, cyl((x, 0, 2), (x, 0, 9), 0.85))                    # M2 self-tapping pilots
    return s


def assembly():
    """Every part in assembly position, by STL file name."""
    parts = {
        "base": make_base(), "turntable": make_turntable(),
        "upright-left": make_upright(-1), "upright-right": make_upright(1),
        "tilt-motor-bracket": make_bracket(),
        "cradle": make_cradle(), "cradle-latch": make_latch(), "tilt-pulley": make_tilt_pulley(),
        "shaft-collar": make_collar(), "switch-mount": make_switch_mount(),
    }
    for name in ("cradle", "cradle-latch", "tilt-pulley"):     # put the tilt axis at world (0, y, AXIS_Z)
        move(parts[name], -XA, 0, AXIS_Z - ZA)
    return {name: clean(b) for name, b in parts.items()}
