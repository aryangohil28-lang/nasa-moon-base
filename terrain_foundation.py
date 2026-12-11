"""terrain_foundation.py - smooth ground, sintered apron and a smooth blast berm."""
from common import *

def height(x, y):
    d = math.hypot(x, y) / 1000
    t = min(1.0, max(0.0, (d - 22) / 12))
    return -520 + t * t * (3 - 2 * t) * (520 + 500 * math.sin(x / 6100) * math.cos(y / 4700)
                                         + 220 * math.sin((x + y) / 2300))

def build():
    n, half = 30, 36000
    pts = [[(x, y, height(x, y)) for y in (-half + 2 * half * j / n for j in range(n + 1))]
           for x in (-half + 2 * half * i / n for i in range(n + 1))]
    ground = Solid.extrude(Face.make_surface_from_array_of_points(pts), Vector(0, 0, -1500))

    apron = box(-10500, 10500, -13500, 11500, -520, 0)
    xo = arch_xz(CL_W, C.SHIELD_T / 2)[0] + 250          # outer edge of the footings
    apron -= box(-xo, xo, -C.VAULT_L / 2 - C.END_WALL_T, C.VAULT_L / 2 + C.END_WALL_T, -C.FOOTING_D, 1)
    # the vault footings sit in that pocket; floor slab fills between them
    inner = arch_xz(CL_W, -C.SHIELD_T / 2)[0] - 260
    floor = box(-inner, inner, -C.VAULT_L / 2 - C.END_WALL_T, C.VAULT_L / 2 + C.END_WALL_T, -C.FOOTING_D, 0)
    ground = ground - box(-10500, 10500, -13500, 11500, -520, 3000)

    prof = [Vector(x, 0, z) for x, z in ((17000, -520), (18700, 1500), (19600, 1800), (20500, 1500), (22600, -520))]
    face = Face(Wire([Edge.make_spline(prof), Edge.make_line(prof[-1], prof[0])]))
    berm = extrude(face, amount=24000, dir=(0, 1, 0)).moved(Pos(0, -13000, 0))
    ground = ground - berm

    return {
        "terrain": (solids(ground), "regolith"),
        "sintered_apron": (solids(apron, floor), "sinter_apron"),
        "blast_berm": (solids(berm), "regolith"),
    }
