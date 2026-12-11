"""regolith_vault.py - catenary radiation shield: sintered liner + printed cells
filled with loose regolith + sacrificial sintered skin, closed at BOTH ends."""
from common import *

H = C.SHIELD_T / 2
Y = C.VAULT_L / 2

def build():
    liner = arch_band(-H, -H + C.LINER_T, -Y, Y)
    skin = arch_band(H - C.SKIN_T, H, -Y, Y)
    cell_zone = arch_band(-H + C.LINER_T, H - C.SKIN_T, -Y, Y)
    n = int(C.VAULT_L // C.RIB_PITCH)
    cutters = [box(-12000, 12000, y - C.RIB_T / 2, y + C.RIB_T / 2, -100, 12000)
               for y in (-Y + (i + 0.5) * C.VAULT_L / n for i in range(n))]
    ribs = [s for c in cutters for s in solids(cell_zone & c)]
    fill = cell_zone
    for c in cutters:
        fill = fill - c

    faces, core = [], []
    door = box(-C.DOOR_W / 2, C.DOOR_W / 2, -20000, 0, -100, C.DOOR_H)
    for y0, y1, has_door in ((Y, Y + C.END_WALL_T, False), (-Y - C.END_WALL_T, -Y, True)):
        rim = arch_band(H - C.SKIN_T, H, y0 + 200, y1 - 200)     # skin over the loose fill
        faces.append(rim - door if has_door else rim)
        for a, b, off, bucket in ((y0, y0 + 200, H, faces), (y0 + 200, y1 - 200, H - C.SKIN_T, core),
                                  (y1 - 200, y1, H, faces)):
            slab = arch_fill(off, a, b)
            bucket.append(slab - door if has_door else slab)
    # sintered lining around the doorway so the loose fill cannot spill
    jamb = box(-C.DOOR_W / 2 - 150, C.DOOR_W / 2 + 150, -Y - C.END_WALL_T + 200, -Y - 200, 0, C.DOOR_H + 150) - door
    core = [c - jamb for c in core]
    faces.append(jamb)

    footings = []
    x_in = arch_xz(CL_W, -H)[0] - 250
    x_out = arch_xz(CL_W, H)[0] + 250
    for s in (-1, 1):
        xa, xb = sorted((s * x_in, s * x_out))
        footings.append(box(xa, xb, -Y - C.END_WALL_T, Y + C.END_WALL_T, -C.FOOTING_D, 0))

    return {
        "vault_liner": (solids(liner), "sinter"),
        "vault_cell_ribs": (solids(ribs), "sinter"),
        "vault_regolith_fill": (solids(fill), "fill"),
        "vault_outer_skin": (solids(skin), "sinter_skin"),
        "endwall_faces": (solids(faces), "sinter"),
        "endwall_fill": (solids(core), "fill"),
        "vault_footings": (solids(footings), "sinter_dark"),
    }
