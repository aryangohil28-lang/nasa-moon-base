"""site_systems.py - power, heat rejection and comms.  At the south pole the Sun
skims the horizon, so solar arrays and radiators stand VERTICAL."""
from common import *

SUN_AZ = -112.0          # degrees from +X
ARR_N, ARR_W = 3, 3600.0
RAD_N, RAD_W = 3, 3200.0
LOAD_KW = sum(C.LOADS_KW.values())
ARRAY_M2 = LOAD_KW * 1000 * 1.4 / (1361 * 0.29 * 0.85)
RAD_M2 = (LOAD_KW + C.CREW * 0.12) * 1000 * 1.3 / (2 * 0.85 * 5.67e-8 * (278 ** 4 - 150 ** 4))
ARR_H = ARRAY_M2 / ARR_N / ARR_W * 1e6
RAD_H = RAD_M2 / RAD_N / RAD_W * 1e6
ARRAY_XY = [(-15500, 1000), (-15500, 7500), (-15500, 14000)]
RAD_XY = [(13000, -7000), (13000, -1500), (13000, 4000)]

def lattice(x, y, h, r=220):
    legs = [(x + r * math.cos(a), y + r * math.sin(a)) for a in (0, 2.094, 4.189)]
    out = [rod((px, py, 0), (px, py, h), 32) for px, py in legs]
    for k in range(int(h // 700)):
        for i in range(3):
            a, b = legs[i], legs[(i + 1) % 3]
            out.append(rod((*a, k * 700), (*b, (k + 1) * 700), 14))
    return out

def build():
    cells, frames, masts, rads, ribs, bases = [], [], [], [], [], []
    for x, y in ARRAY_XY:
        masts += lattice(x, y, 3000 + ARR_H)
        bases.append(box(x - 850, x + 850, y - 850, y + 850, 0, 200))
        m = Pos(x, y, 3000) * Rot(0, 0, SUN_AZ)
        cw, ch = ARR_W / 6, ARR_H / 12
        for i in range(6):
            for j in range(12):
                cells.append(m * box(300, 320, -ARR_W / 2 + i * cw + 12, -ARR_W / 2 + (i + 1) * cw - 12,
                                     j * ch + 12, (j + 1) * ch - 12))
        frames.append(m * box(260, 299, -ARR_W / 2 - 40, ARR_W / 2 + 40, -40, ARR_H + 40))
    for x, y in RAD_XY:
        bases.append(box(x - 600, x + 600, y - 600, y + 600, 0, 200))
        masts.append(rod((x, y, 200), (x, y, 1200), 120))
        m = Pos(x, y, 1200) * Rot(0, 0, SUN_AZ)          # edge-on to the Sun
        rads.append(m * box(-RAD_W / 2, RAD_W / 2, -25, 25, 0, RAD_H))
        for i in range(9):
            for s in (-1, 1):
                a, b = sorted((s * 26, s * 44))
                ribs.append(m * box(-RAD_W / 2 + i * RAD_W / 8 - 18, -RAD_W / 2 + i * RAD_W / 8 + 18,
                                    a, b, 0, RAD_H))
    cx, cy = 11000, -12500
    masts += lattice(cx, cy, 6500)
    bases.append(box(cx - 850, cx + 850, cy - 850, cy + 850, 0, 200))
    prof = [Vector(r, 0, r * r / 3600) for r in range(0, 1401, 140)]
    back = [p + Vector(0, 0, -45) for p in prof]
    face = Face(Wire([Edge.make_spline(prof), Edge.make_line(prof[-1], back[-1]),
                      Edge.make_spline(back[::-1]), Edge.make_line(back[0], prof[0])]))
    dish = Solid.revolve(face, 360, Axis((0, 0, 0), (0, 0, 1)))
    dish = Pos(cx, cy, 6900) * Rot(0, 0, 36) * Rot(0, 80, 0) * dish      # toward Earth

    return {
        "solar_cells": (solids(cells), "pv"),
        "solar_frames": (solids(frames), "alu"),
        "masts": (solids(masts), "alu"),
        "radiator_panels": (solids(rads), "white"),
        "radiator_tubes": (solids(ribs), "alu"),
        "ballast_bases": (solids(bases), "sinter_dark"),
        "comms_dish": (solids(dish), "white"),
    }
