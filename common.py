"""common.py - small helpers.  Rule: place shapes with Pos(...) * Rot(...) * shape.
Never use .locate(): it REPLACES a position instead of adding to it."""
import math
from build123d import (Box, Cylinder, Sphere, Pos, Rot, Solid, Vector, Face, Wire, Edge,
                       Plane, Compound, Axis, extrude)
import config as C

def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)

def rod(p0, p1, r, r1=None):
    """Solid cylinder (or cone) from point p0 to point p1."""
    p0, d = Vector(*p0), Vector(*p1) - Vector(*p0)
    plane = Plane(origin=p0, z_dir=d.normalized())
    if r1 is None or r1 == r:
        return Solid.make_cylinder(r, d.length, plane)
    return Solid.make_cone(r, r1, d.length, plane)

def tube(p0, p1, r, wall):
    return (rod(p0, p1, r) - rod(p0, p1, r - wall)).solids()[0]

def solids(*shapes):
    out = []
    for s in shapes:
        if isinstance(s, (list, tuple)):
            out += solids(*s)
        elif s is not None:
            out += list(s.solids())
    return out

# ---- catenary arch ----
def _solve_a(w, h):
    lo, hi = 100.0, 1e6
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if m * (math.cosh(min(w / m, 50)) - 1) > h else (lo, m)
    return lo

CL_W = C.INNER_HALF_W + C.SHIELD_T / 2          # centreline half width at ground
CL_H = C.INNER_H + C.SHIELD_T / 2               # centreline crown height
CAT_A = _solve_a(CL_W, CL_H)
X_BELOW = CAT_A * math.acosh((CL_H + 1500) / CAT_A + 1)    # run curve below grade

def arch_xz(x, off):
    """Point on the arch centreline, pushed `off` mm outward along the normal."""
    z = CL_H - CAT_A * (math.cosh(x / CAT_A) - 1)
    u = x / CAT_A
    return (x + off * math.tanh(u), z + off / math.cosh(u))

def _curve(off, n=48):
    return [arch_xz(X_BELOW * math.sin(math.pi / 2 * (2 * i / n - 1)), off) for i in range(n + 1)]

def _prism(wire_edges, y0, y1):
    return extrude(Face(Wire(wire_edges)), amount=y1 - y0, dir=(0, 1, 0)).moved(Pos(0, y0, 0))

def _v(p):
    return Vector(p[0], 0, p[1])

def above_ground(shape, z=0.0):
    return shape & box(-40000, 40000, -40000, 40000, z, 40000)

def arch_band(off0, off1, y0, y1):
    """Arch-shaped slab between two normal offsets, trimmed at ground level."""
    a, b = [_v(p) for p in _curve(off0)], [_v(p) for p in _curve(off1)]
    edges = [Edge.make_spline(a), Edge.make_line(a[-1], b[-1]),
             Edge.make_spline(b[::-1]), Edge.make_line(b[0], a[0])]
    return above_ground(_prism(edges, y0, y1))

def arch_fill(off, y0, y1):
    """Everything under the arch curve (used for end walls)."""
    a = [_v(p) for p in _curve(off)]
    edges = [Edge.make_spline(a), Edge.make_line(a[-1], a[0])]
    return above_ground(_prism(edges, y0, y1))
