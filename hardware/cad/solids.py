"""Small helpers for building parts from boxes and cylinders with build123d.

All dimensions are in mm. Body holds one shape. add, cut and move change a Body
in place and return it. copy and rot return a new one.
"""
from build123d import Axis, Compound, Location, Plane, ShapeList, Solid, Vector


class Body:
    def __init__(self, shape):
        self.shape = shape

    @property
    def volume(self):
        return self.shape.volume

    def bounds(self):
        b = self.shape.bounding_box()
        return tuple(b.min), tuple(b.max)

    def solids(self):
        return self.shape.solids()


def _one(result):
    """Boolean results can be a shape, a list of shapes or nothing."""
    if result is None:
        return None
    if isinstance(result, ShapeList):
        return Compound(children=list(result)) if len(result) != 1 else result[0]
    return result


def box(x0, y0, z0, x1, y1, z1):
    lo = (min(x0, x1), min(y0, y1), min(z0, z1))
    return Body(Solid.make_box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), Plane(lo)))


def cyl(a, b, r):
    d = Vector(*b) - Vector(*a)
    return Body(Solid.make_cylinder(r, d.length, Plane(origin=a, z_dir=d)))


def add(t, *tools):
    t.shape = _one(t.shape.fuse(*(s.shape for s in tools)))
    return t


def cut(t, *tools):
    t.shape = _one(t.shape.cut(*(s.shape for s in tools)))
    return t


def copy(b):
    return Body(b.shape)      # boolean results are new shapes, so sharing is safe


def move(b, dx, dy, dz):
    b.shape = b.shape.moved(Location((dx, dy, dz)))
    return b


def rot(b, deg, axis, origin):
    return Body(b.shape.rotate(Axis(origin, axis), deg))


def clean(b):
    """Merge faces that booleans left split."""
    b.shape = b.shape.clean()
    return b


def _volume(result):
    r = _one(result)
    return sum(s.volume for s in r.solids()) if r is not None else 0.0


def overlap(a, b):
    """Shared volume in mm3.

    OCCT can return an empty intersection for solids whose faces coincide exactly, which
    would hide a collision. So the answer is worked out three ways and they must agree.
    """
    (al, ah), (bl, bh) = a.bounds(), b.bounds()
    if any(al[i] >= bh[i] or bl[i] >= ah[i] for i in range(3)):
        return 0.0
    ways = (_volume(a.shape.intersect(b.shape)),
            a.volume - _volume(a.shape.cut(b.shape)),
            b.volume - _volume(b.shape.cut(a.shape)))
    if max(ways) - min(ways) > 0.01 + 1e-6 * (a.volume + b.volume):
        raise ArithmeticError(f"overlap is unreliable here: {ways}")
    return ways[0]


def rbox(x0, y0, z0, x1, y1, z1, r, axis='z', corners=((0, 0), (0, 1), (1, 0), (1, 1))):
    """Box with the edges parallel to axis rounded to radius r.

    corners picks which edges: (iu, iv) with u, v the two other axes in x, y, z order,
    0 = low, 1 = high.
    """
    b = box(x0, y0, z0, x1, y1, z1)
    lo, hi = (x0, y0, z0), (x1, y1, z1)
    k = 'xyz'.index(axis)
    iu, iv = [i for i in range(3) if i != k]
    for cu, cv in corners:
        u = (lo[iu], lo[iu] + r) if cu == 0 else (hi[iu] - r, hi[iu])
        v = (lo[iv], lo[iv] + r) if cv == 0 else (hi[iv] - r, hi[iv])
        a, c = list(lo), list(hi)
        a[iu], c[iu], a[iv], c[iv] = u[0], u[1], v[0], v[1]
        ctr = [0.0, 0.0, 0.0]
        ctr[iu] = lo[iu] + r if cu == 0 else hi[iu] - r
        ctr[iv] = lo[iv] + r if cv == 0 else hi[iv] - r
        e0, e1 = list(ctr), list(ctr)
        e0[k], e1[k] = lo[k], hi[k]
        cut(b, cut(box(*a, *c), cyl(e0, e1, r)))
    return b
