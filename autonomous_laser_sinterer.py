"""autonomous_laser_sinterer.py - rail gantry that prints the vault layer by layer.
It straddles the finished shield: rails outside the footings, bridge above the crown."""
from common import *

X, L, Z, Y = C.RAIL_X, C.RAIL_LEN, C.GANTRY_Z, C.GANTRY_Y

def build():
    rails, pads, boots = [], [], []
    for s in (-1, 1):
        x = s * X
        rails.append(box(x - 200, x + 200, -L / 2, L / 2, 120, 180))
        rails.append(box(x - 40, x + 40, -L / 2, L / 2, 180, 380))
        rails.append(box(x - 90, x + 90, -L / 2, L / 2, 380, 460))
        for y in range(int(-L / 2) + 500, int(L / 2), 2000):
            pads.append(box(x - 400, x + 400, y - 400, y + 400, 0, 120))
        for i in range(30):                     # corrugated dust boot ahead of the bogie
            y = Y + 900 + i * 90
            boots.append(box(x - 130, x + 130, y, y + 55, 460, 560))

    bogies, legs, braces = [], [], []
    for s in (-1, 1):
        x = s * X
        bogies.append(box(x - 260, x + 260, Y - 900, Y + 900, 620, 950))
        for dy in (-600, 600):
            bogies.append(rod((x - 140, Y + dy, 620), (x + 140, Y + dy, 620), 160))
        for dy in (-650, 650):
            top = (x, Y + dy * 0.45, Z)
            foot = (x, Y + dy, 950)
            legs.append(rod(foot, top, 130))
        for k in range(6):                      # zig-zag bracing
            z0, z1 = 950 + k * (Z - 950) / 6, 950 + (k + 1) * (Z - 950) / 6
            f = lambda z: 650 - 357.5 * (z - 950) / (Z - 950)
            a = 1 if k % 2 else -1
            braces.append(rod((x, Y + a * f(z0), z0), (x, Y - a * f(z1), z1), 55))

    bridge = []
    for dy in (-300, 300):
        for z in (Z, Z + 600):
            bridge.append(box(-X - 250, X + 250, Y + dy - 70, Y + dy + 70, z, z + 140))
        n = 18
        for i in range(n):
            x0, x1 = -X + i * 2 * X / n, -X + (i + 1) * 2 * X / n
            za, zb = (Z + 140, Z + 600) if i % 2 == 0 else (Z + 600, Z + 140)
            bridge.append(rod((x0, Y + dy, za), (x1, Y + dy, zb), 45))

    tx = C.TOOL_X
    surf = arch_xz(tx + 450, C.SHIELD_T / 2)[1] + 80   # highest roof point under the head
    carriage = [box(tx - 500, tx + 500, Y - 520, Y + 520, Z + 740, Z + 960)]
    hopper = [rod((tx, Y, Z + 960), (tx, Y, Z + 1800), 380, 620),
              rod((tx, Y, Z + 1800), (tx, Y, Z + 1880), 660)]
    mast = [rod((tx, Y - 440, surf + 950), (tx, Y - 440, Z + 740), 110),
            box(tx - 130, tx + 130, Y - 580, Y - 340, Z + 700, Z + 960)]
    head = [box(tx - 300, tx + 300, Y - 700, Y - 180, surf + 550, surf + 950),
            rod((tx, Y - 440, surf + 550), (tx, Y - 440, surf + 330), 200, 90)]
    beam = [rod((tx, Y - 440, surf + 330), (tx, Y - 440, surf + 60), 18)]

    return {
        "sinterer_rails": (solids(rails), "steel"),
        "rail_anchor_pads": (solids(pads), "sinter_dark"),
        "rail_dust_boots": (solids(boots), "orange"),
        "gantry_bogies": (solids(bogies), "grey"),
        "gantry_legs": (solids(legs), "white"),
        "gantry_bracing": (solids(braces), "alu"),
        "gantry_bridge": (solids(bridge), "white"),
        "gantry_carriage": (solids(carriage, mast), "grey"),
        "regolith_hopper": (solids(hopper), "mli"),
        "laser_head": (solids(head), "orange"),
        "laser_beam": (solids(beam), "laser"),
    }
