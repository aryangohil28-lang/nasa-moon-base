"""shielding_thermal_layers.py - the pressurised module and what is inside it.
Layers from outside: MLI -> HDPE -> aluminium pressure wall.  Suit ports at -Y."""
from common import *

R, ZA, Y0, Y1 = C.MOD_R, C.MOD_AXIS_Z, C.MOD_Y0, C.MOD_Y1

def capsule(r, d, y0):
    """Cylinder with flat -Y end and elliptical +Y dome."""
    body = rod((0, y0, ZA), (0, Y1, ZA), r)
    pts = [Vector(r * math.cos(t), Y1 + d * math.sin(t), ZA) for t in
           (math.pi / 2 * i / 16 for i in range(17))]
    face = Face(Wire([Edge.make_spline(pts), Edge.make_line(pts[-1], Vector(0, Y1, ZA)),
                      Edge.make_line(Vector(0, Y1, ZA), pts[0])]))
    dome = Solid.revolve(face, 360, Axis((0, Y1, ZA), (0, 1, 0)))
    return body.fuse(dome)

def shell(r_out, t, inset):
    return capsule(r_out, C.DOME_D - inset, Y0 + inset) - capsule(r_out - t, C.DOME_D - inset - t, Y0 + inset + t)

def build():
    mli = shell(R, C.MLI_T, 0)
    hdpe = shell(R - C.MLI_T, C.HDPE_T, C.MLI_T)
    inset = C.MLI_T + C.HDPE_T
    wall = shell(R - inset, C.WALL_T, inset)
    ri = R - inset - C.WALL_T                       # inside radius

    frames = []
    for y in range(int(Y0) + 700, int(Y1), 1200):   # MLI retaining straps
        frames.append(tube((0, y - 40, ZA), (0, y + 40, ZA), R + 25, 25))
    bulk = Y0
    ports, hatches = [], []
    for sx in (-850, 850):
        ports.append(box(sx - 480, sx + 480, bulk - 120, bulk, ZA - 620, ZA + 620) -
                     box(sx - 300, sx + 300, bulk - 200, bulk, ZA - 420, ZA + 420))
        hatches.append(box(sx - 296, sx + 296, bulk - 90, bulk - 20, ZA - 416, ZA + 416))
    hatches.append(tube((0, bulk - 100, ZA - 100), (0, bulk, ZA - 100), 330, 60))

    saddles = []
    for y in (Y0 + 1300, Y1 - 900):
        s = box(-1700, 1700, y - 150, y + 150, 0, 1300) - rod((0, y - 300, ZA), (0, y + 300, ZA), R + 25)
        saddles.append(s)

    # vestibule platform and steps up to the suit ports
    plat = [box(-1900, 1900, -3750, Y0 - 130, C.DECK_Z - 110, C.DECK_Z - 50)]
    for sx in (-1850, -950, 950, 1850):
        plat.append(rod((sx, -3650, 0), (sx, -3650, C.DECK_Z - 110), 50))
        plat.append(rod((sx, Y0 - 230, 0), (sx, Y0 - 230, C.DECK_Z - 110), 50))
    for i in range(1, 7):
        z = (C.DECK_Z - 50) - i * 207
        y = -3750 - i * 270
        plat.append(box(-700, 700, y, y + 250, z - 40, z))
    for sx in (-730, 730):
        plat.append(rod((sx, -5370, 60), (sx, -3750, C.DECK_Z - 80), 40))

    # ---- inside the pressure wall ----
    def hw(z):
        return math.sqrt((ri - 20) ** 2 - (z - ZA) ** 2)
    deck = [box(-hw(C.DECK_Z - 60), hw(C.DECK_Z - 60), Y0 + 150, Y1, C.DECK_Z - 60, C.DECK_Z)]

    racks, fronts = [], []
    z = C.DECK_Z
    for y in (-1750, -1050, -350):
        for s in (-1, 1):
            xa, xb = sorted((s * 1100, s * 1650))
            racks.append(box(xa, xb, y, y + 650, z, z + 1850))
            fa, fb = sorted((s * 1085, s * 1099))
            for k in range(4):
                fronts.append(box(fa, fb, y + 60, y + 590, z + 120 + k * 430, z + 480 + k * 430))

    W, t = 1300, C.SHELTER_WATER                    # storm shelter around 4 bunks
    sy0, sy1 = 500, 2900
    water = box(-W, W, sy0, sy1, z, z + 2100) - box(-W + t, W - t, sy0 + t, sy1 - t, z - 1, z + 2100 - t)
    water = water - box(-450, 450, sy0 - 1, sy1 + 1, z - 1, z + 1900)
    bunks = [box(s * 560 - 420 * (s < 0), s * 560 + 420 * (s > 0), sy0 + 220, sy1 - 220, z + h, z + h + 120)
             for s in (-1, 1) for h in (300, 1150)]

    plants, shelves = [], []
    for s in (-1, 1):
        for k, h in enumerate((300, 900, 1500)):
            xa, xb = sorted((s * 900, s * 1500))
            shelves.append(box(xa, xb, 3050, 3950, z + h, z + h + 60))
            for i in range(5):
                plants.append(Pos(s * 1200, 3130 + i * 185, z + h + 140) * Sphere(90))
    tanks = [rod((s * 700, -900, 1020), (s * 700, 2500, 1020), 340) for s in (-1, 1)]
    ducts = [rod((s * 900, Y0 + 200, ZA + 1750), (s * 900, Y1, ZA + 1750), 110) for s in (-1, 1)]

    return {
        "module_mli": (solids(mli), "mli"),
        "module_hdpe": (solids(hdpe), "hdpe"),
        "module_pressure_wall": (solids(wall), "alu"),
        "module_straps": (solids(frames), "alu"),
        "suit_port_frames": (solids(ports), "alu"),
        "suit_port_hatches": (solids(hatches), "yellow"),
        "module_saddles": (solids(saddles), "grey"),
        "vestibule_platform": (solids(plat), "alu"),
        "interior_deck": (solids(deck), "alu"),
        "equipment_racks": (solids(racks), "grey"),
        "rack_fronts": (solids(fronts), "black"),
        "storm_shelter_water": (solids(water), "water"),
        "crew_bunks": (solids(bunks), "fabric_blue"),
        "plant_shelves": (solids(shelves), "grey"),
        "plants": (solids(plants), "plant"),
        "water_tanks": (solids(tanks), "water"),
        "air_ducts": (solids(ducts), "alu"),
    }
