# Collision check with modeled hardware: motors (from the 17HS19-2004S1 datasheet),
# GT2 20T pulleys, M3 socket heads and 1 mm TPU gaskets, against the printed parts
# built by vessel-head-v1.py. Run in Fusion as a script. Creates no document.
# Any line starting with HIT, PAN, TILT, STATIC or FIXED is a collision.
import adsk.core, adsk.fusion, math
NS = {}
import os
HERE = os.path.dirname(os.path.abspath(__file__))  # set __file__ when exec'ing this from another script
exec(open(os.path.join(HERE, 'vessel-head-v1.py')).read(), NS)
g = NS
box, cyl, add, cut, copy, rot, move, overlap = (g[k] for k in "box cyl add cut copy rot move overlap".split())
NEMA, HOLE, PAN_C, DECK0, DECK1, PLATE1, TM_Z, AXIS_Z, XA, ZA = (g[k] for k in "NEMA HOLE PAN_C DECK0 DECK1 PLATE1 TM_Z AXIS_Z XA ZA".split())
SHAFT = 24.0  # datasheet 24 +/- 1 from mounting face

def gt2_20t(axis_pts, start, sign):
    """20T pulley, hub toward motor. start = coordinate of hub start along axis, sign = direction."""
    (mk, ) = axis_pts,
    segs = [(7.0, 8.0), (1.0, 9.0), (7.0, 6.1), (1.0, 9.0)]  # hub, flange, teeth, flange
    out = None; s = start
    for L, r in segs:
        a, b = mk(s), mk(s + sign * L)
        c = cyl(a, b, r)
        out = c if out is None else add(out, c)
        s += sign * L
    return out

def nema(face_axis, c, face, length, sign):
    """Body, boss and shaft. face_axis 'z' or 'y'. sign: direction from face toward shaft tip."""
    if face_axis == 'z':
        cx, cy = c
        body = box(cx - NEMA/2, cy - NEMA/2, face - sign*length, cx + NEMA/2, cy + NEMA/2, face)
        boss = cyl((cx, cy, face), (cx, cy, face + sign*2), 11)
        shaft = cyl((cx, cy, face), (cx, cy, face + sign*SHAFT), 2.5)
    else:
        cx, cz = c
        body = box(cx - NEMA/2, face - sign*length, cz - NEMA/2, cx + NEMA/2, face, cz + NEMA/2)
        boss = cyl((cx, face, cz), (cx, face + sign*2, cz), 11)
        shaft = cyl((cx, face, cz), (cx, face + sign*SHAFT, cz), 2.5)
    return body, boss, shaft

def shcs_z(x, y, z, up=True):  # M3 socket head: head 5.5 x 3
    return cyl((x, y, z), (x, y, z + (3 if up else -3)), 2.75)

def run(_context: str):
    base = g['make_base'](); tt = g['make_turntable']()
    upl, upr, brk = g['make_upright'](-1), g['make_upright'](1), g['make_bracket']()
    cr, la, tpu = g['make_cradle'](), g['make_latch'](), g['make_tilt_pulley']()
    for b in (cr, la, tpu): move(b, -XA, 0, AXIS_Z - ZA)
    # pan motor: face at deck underside, shaft up
    pb, pboss, psh = nema('z', (PAN_C, 0), DECK0 - 1, 48, 1)   # 1 mm TPU gasket
    # tilt motor: face against bracket at y=37, shaft toward +y
    tb, tboss, tsh = nema('y', (0, TM_Z), 36.0, 30, 1)   # 1 mm TPU gasket
    # pulleys: teeth must line up with printed teeth (pan z 61..68, tilt y 51..58)
    ppul = gt2_20t(lambda s: (PAN_C, 0, s), 52.0, 1)        # hub 52..59 in deck hole, teeth 60..67?  adjusted below
    ppul2 = gt2_20t(lambda s: (PAN_C, 0, s), 53.0, 1)       # hub 53..60, flange 60..61, teeth 61..68
    tpul = gt2_20t(lambda s: (0, s, TM_Z), 43.0, 1)         # hub 43..50, flange 50..51, teeth 51..58
    print("pan shaft tip z", DECK0 - 1 + SHAFT, "+/-1; plate underside z", g['PLATE0'])
    print("tilt shaft tip y", 36 + SHAFT, "+/-1; upright inner face y", g['UP_IN'])
    # tilt motor shaft and pulley vs uprights etc
    for nm, part in (("tilt shaft", tsh), ("tilt pulley 20T", tpul), ("tilt boss", tboss)):
        for on, other in (("upright R", upr), ("upright L", upl), ("bracket", brk), ("turntable", tt)):
            v = overlap(part, other)
            if v > 0.01: print("HIT", nm, "vs", on, round(v, 2), "mm3")
    # longest-tolerance shaft
    tsh_long = cyl((0, 36, TM_Z), (0, 36 + SHAFT + 1, TM_Z), 2.5)
    print("tilt shaft at 25 mm vs upright R", round(overlap(tsh_long, upr), 2))
    # pan: pulley in deck hole
    for nm, part in (("pan pulley hub-down", ppul2), ("pan boss", pboss), ("pan body", pb)):
        v = overlap(part, base)
        if v > 0.01: print("HIT", nm, "vs base", round(v, 2))
    # screw heads
    heads = []
    for (x, y) in g['BR_SCREWS']: heads.append(("bracket screw", shcs_z(x, y, PLATE1 + g['FOOT'])))
    for (x, y) in g['UP_SCREWS']: heads.append(("upright screw", shcs_z(x, y, PLATE1 + g['FOOT'])))
    for a in (-HOLE, HOLE):
        for b in (-HOLE, HOLE):
            heads.append(("pan motor screw", shcs_z(PAN_C + a, b, DECK1)))
            heads.append(("tilt motor screw", cyl((a, 42, TM_Z + b), (a, 45, TM_Z + b), 2.75)))
    for nm, h in heads:
        for on, other in (("bracket", brk), ("upright R", upr), ("upright L", upl), ("tilt body", tb), ("tilt pulley 20T", tpul), ("turntable", tt)):
            v = overlap(h, other)
            if v > 0.01: print("HIT", nm, "vs", on, round(v, 2))
    # pan sweep: upper assembly incl tilt motor, its pulley, shaft, screw heads, vs pan shaft tip + pulley + pan screw heads
    upper = copy(tt)
    for part in (upl, upr, brk, cr, la, tpu, tb, tpul, tsh):
        add(upper, copy(part))
    for nm, h in heads:
        if nm in ("bracket screw", "upright screw", "tilt motor screw"): add(upper, copy(h))
    hubup = add(cyl((PAN_C,0,60),(PAN_C,0,61),9), cyl((PAN_C,0,61),(PAN_C,0,68),6.1), cyl((PAN_C,0,68),(PAN_C,0,69),9), cyl((PAN_C,0,69),(PAN_C,0,76),8))
    print("hub-up pulley vs base", round(overlap(hubup, base),2), "vs turntable", round(overlap(hubup, tt),2))
    fixed_low = copy(psh); add(fixed_low, copy(ppul2)); add(fixed_low, copy(hubup))
    for nm, h in heads:
        if nm == "pan motor screw": add(fixed_low, copy(h))
    psh_long = cyl((PAN_C, 0, DECK0 - 1), (PAN_C, 0, DECK0 - 1 + SHAFT + 1), 2.5)
    worst = 0
    for ang in range(-150, 151, 10):
        r = rot(upper, ang, (0, 0, 1), (0, 0, 0))
        v, vl = overlap(r, fixed_low), overlap(r, psh_long)
        worst = max(worst, vl)
        if v > 0.01: print("PAN", ang, "hit", round(v, 2))
    print("pan sweep, 25 mm shaft worst overlap", round(worst, 2))
    # tilt sweep vs real tilt motor parts
    for ang in range(-45, 46, 5):
        o = (0, 0, AXIS_Z)
        for nm, part in (("cradle", cr), ("latch", la), ("tilt pulley 60T", tpu)):
            p2 = rot(part, ang, (0, 1, 0), o)
            for on, other in (("tilt shaft", tsh), ("20T", tpul), ("tilt body", tb)):
                v = overlap(p2, other)
                if v > 0.01: print("TILT", ang, nm, on, round(v, 2))
    # minimum gaps: shaft tip to plate/upright
    # rerun v1 static and sweep checks on the edited parts
    col = g['make_collar']()
    for a_, b_, n_ in ((base, tt, 'base-turntable'), (base, col, 'base-collar'), (tt, col, 'turntable-collar'), (cr, la, 'cradle-latch'), (cr, tpu, 'cradle-pulley'), (pb, base, 'pan motor-base'), (tb, tt, 'tilt motor-turntable'), (tb, brk, 'tilt motor-bracket'), (tb, upr, 'tilt motor-upright R')):
        v = overlap(a_, b_)
        if v > 0.01: print('STATIC', n_, round(v, 2))
    fx = [('turntable', tt), ('upright L', upl), ('upright R', upr), ('bracket', brk)]
    for i in range(4):
        for j in range(i+1, 4):
            v = overlap(fx[i][1], fx[j][1])
            if v > 0.01: print('FIXED', fx[i][0], fx[j][0], round(v, 2))
    for ang in range(-45, 46, 5):
        o = (0, 0, AXIS_Z)
        for nm, part in (("cradle", cr), ("latch", la), ("60T", tpu)):
            p2 = rot(part, ang, (0, 1, 0), o)
            for on, other in fx:
                v = overlap(p2, other)
                if v > 0.01: print("TILT2", ang, nm, on, round(v, 2))
    for ang in range(-150, 151, 10):
        r = rot(upper, ang, (0, 0, 1), (0, 0, 0))
        v = overlap(r, base)
        if v > 0.01: print("PAN base", ang, round(v, 2))
    print("done")
