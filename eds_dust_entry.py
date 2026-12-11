"""eds_dust_entry.py - bent, unpressurised entry tunnel with electrodynamic dust
shield (EDS) panels and a floor grate.  The bend blocks any straight path in."""
from common import *

W, T, H = C.DOOR_W, C.TUNNEL_WALL, C.DOOR_H
FACE = -C.VAULT_L / 2 - C.END_WALL_T            # outer face of the -Y end wall
END = FACE - C.TUNNEL_LEG1                      # far inner end of leg 1
XEND = -C.TUNNEL_LEG2

def eds_panel():
    """Local frame: panel faces +X, centred on the origin."""
    base = box(-20, 20, -450, 450, -600, 600)
    bezel = box(-20, 35, -450, 450, -600, 600) - box(-21, 36, -390, 390, -540, 540)
    traces = [box(20, 24, -380, 380, z, z + 8) for z in range(-510, 511, 60)]
    return base.fuse(bezel).solids(), traces

def build():
    outer = box(-W / 2 - T, W / 2 + T, END - T, FACE, 0, H + T) + \
            box(XEND, W / 2 + T, END - T, END + W + T, 0, H + T)
    inner = box(-W / 2, W / 2, END, FACE + 1, -1, H) + \
            box(XEND - 1, W / 2, END, END + W, -1, H)
    tunnel = outer - inner

    bases, traces = [], []
    places = [((-W / 2 + 25, FACE - 800, 1150), 0), ((W / 2 - 25, FACE - 800, 1150), 180),
              ((W / 2 - 25, END + 900, 1150), 180),
              ((-2000, END + 25, 1150), 90), ((-2000, END + W - 25, 1150), -90),
              ((-3300, END + 25, 1150), 90)]
    for pos, rz in places:
        b, tr = eds_panel()
        m = Pos(*pos) * Rot(0, 0, rz)
        bases += [m * s for s in b]
        traces += [m * s for s in tr]

    grate = []
    for i in range(24):
        x = XEND + 300 + i * 60
        grate.append(box(x, x + 24, END + 150, END + W - 150, 0, 60))

    return {
        "entry_tunnel": (solids(tunnel), "sinter"),
        "eds_panels": (solids(bases), "ceramic"),
        "eds_electrodes": (solids(traces), "copper"),
        "dust_grate": (solids(grate), "steel"),
    }
