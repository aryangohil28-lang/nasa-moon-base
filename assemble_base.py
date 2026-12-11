"""assemble_base.py - build, TEST and export the whole habitat.

    pip install build123d
    python assemble_base.py                 # intact
    python assemble_base.py --cutaway 2     # half section
    python assemble_base.py --no-tests      # faster while you experiment
"""
import argparse, itertools, json, math, os, time
from build123d import Compound, Color, export_step, export_stl, Pos

import config as C
from common import *
import terrain_foundation, regolith_vault, shielding_thermal_layers
import eds_dust_entry, autonomous_laser_sinterer, site_systems

MODULES = [terrain_foundation, regolith_vault, shielding_thermal_layers,
           eds_dust_entry, autonomous_laser_sinterer, site_systems]
COLORS = {"sinter": (0.36, 0.31, 0.27), "sinter_skin": (0.42, 0.37, 0.32), "sinter_dark": (0.28, 0.25, 0.22),
          "sinter_apron": (0.33, 0.30, 0.27), "fill": (0.55, 0.52, 0.47), "regolith": (0.45, 0.43, 0.40),
          "mli": (0.85, 0.65, 0.2), "hdpe": (0.95, 0.95, 0.9), "alu": (0.75, 0.77, 0.8), "grey": (0.3, 0.32, 0.35),
          "black": (0.08, 0.08, 0.09), "yellow": (0.95, 0.7, 0.05), "orange": (0.95, 0.4, 0.05),
          "water": (0.3, 0.55, 0.85), "fabric_blue": (0.2, 0.3, 0.55), "plant": (0.2, 0.6, 0.2),
          "ceramic": (0.85, 0.83, 0.78), "copper": (0.75, 0.45, 0.2), "steel": (0.42, 0.44, 0.48),
          "white": (0.92, 0.92, 0.9), "pv": (0.08, 0.12, 0.35), "laser": (1.0, 0.25, 0.1)}
SECTIONED = ("vault_", "endwall_", "module_", "entry_", "suit_port", "storm_", "air_ducts")
EXPLODE = {"regolith_vault": (0, 0, 9000), "shielding_thermal_layers": (0, 0, 0),
           "eds_dust_entry": (0, -4000, 0), "autonomous_laser_sinterer": (0, 0, 14000),
           "site_systems": (0, 0, 0), "terrain_foundation": (0, 0, 0)}

def collect():
    parts, owner = {}, {}
    for m in MODULES:
        t = time.time()
        for name, value in m.build().items():
            assert name not in parts, f"duplicate part name {name}"
            assert value[0], f"{name} is empty"
            parts[name], owner[name] = value, m.__name__
        print(f"built {m.__name__:28s} {time.time() - t:5.1f} s", flush=True)
    return parts, owner

# ------------------------------------------------------------------ tests
def volume_overlap(a, b):
    total = 0.0
    boxes_b = [(s, s.bounding_box()) for s in b]
    for s in a:
        p = s.bounding_box()
        for t, q in boxes_b:
            if (p.max.X <= q.min.X + 1 or q.max.X <= p.min.X + 1 or p.max.Y <= q.min.Y + 1 or
                    q.max.Y <= p.min.Y + 1 or p.max.Z <= q.min.Z + 1 or q.max.Z <= p.min.Z + 1):
                continue
            hit = s & t
            if hit is not None:
                total += sum(h.volume for h in solids(hit))
    return total / 1e9          # m^3

def run_tests(parts):
    failures = []
    def check(ok, text):
        print(("  PASS " if ok else "  FAIL ") + text, flush=True)
        if not ok:
            failures.append(text)
    bad = [n for n, (ss, _) in parts.items() if not all(s.is_valid and s.volume > 0 for s in ss)]
    check(not bad, f"every solid valid and non-zero {bad if bad else ''}")

    def bounds(name):
        bb = [s.bounding_box() for s in parts[name][0]]
        return (min(v.min.X for v in bb), max(v.max.X for v in bb),
                min(v.min.Z for v in bb), max(v.max.Z for v in bb))
    # placement tests: these catch the .locate() bug in the first version
    x0, x1, _, _ = bounds("sinterer_rails")
    check(x1 - x0 > 2 * C.RAIL_X, "the two rails are apart, not stacked")
    check(bounds("gantry_bridge")[2] > bounds("vault_outer_skin")[3] + 500, "gantry bridge clears the vault crown")
    check(bounds("blast_berm")[0] > C.RAIL_X + 2000, "berm is outside the work area")

    pts = [arch_xz(X_BELOW * (i / 1000 - 1), -C.SHIELD_T / 2) for i in range(2001)]
    clear = min(math.hypot(x, z - C.MOD_AXIS_Z) for x, z in pts if z > 0) - C.MOD_R - 25
    check(clear >= 400, f"module to vault clearance {clear / 1000:.2f} m (need 0.40)")
    slide = 1 / math.sinh(CL_W / CAT_A)
    check(slide < C.FRICTION, f"arch foot thrust ratio {slide:.2f} (slides above {C.FRICTION})")

    # collision tests between every pair of parts
    skip = {"terrain"}
    names = [n for n in parts if n not in skip]
    # parts that are meant to join or pass into each other
    joined = [("masts", "ballast_bases"), ("masts", "radiator_panels"), ("masts", "comms_dish"),
              ("gantry_", "gantry_"), ("regolith_hopper", "gantry_"), ("laser_", "gantry_"), ("laser_", "laser_"),
              ("eds_", "eds_"), ("radiator_", "radiator_"), ("solar_", "masts"), ("module_straps", "module_saddles"),
              ("suit_port", "suit_port"), ("suit_port", "module_")]
    allowed = lambda a, b: any((a.startswith(p) and b.startswith(q)) or (b.startswith(p) and a.startswith(q))
                               for p, q in joined)
    hits = []
    for a, b in itertools.combinations(names, 2):
        if not allowed(a, b):
            v = volume_overlap(parts[a][0], parts[b][0])
            if v > 0.002:
                hits.append((a, b, round(v, 3)))
    for h in hits:
        print("       overlap", h)
    check(not hits, f"no unintended collisions among {len(names)} parts")
    return failures

# ------------------------------------------------------------------ report
def report(parts):
    vol = {n: sum(s.volume for s in ss) / 1e9 for n, (ss, _) in parts.items()}
    sintered = sum(vol[n] for n in ("vault_liner", "vault_cell_ribs", "vault_outer_skin", "endwall_faces",
                                    "vault_footings", "entry_tunnel"))
    loose = vol["vault_regolith_fill"] + vol["endwall_fill"]
    areal = ((C.LINER_T + C.SKIN_T) * C.RHO_SINTERED + (C.SHIELD_T - C.LINER_T - C.SKIN_T) * C.RHO_FILL) / 1000 / 10
    days = sintered * C.RHO_SINTERED * C.SINTER_MJ_KG * 1e6 / (C.SINTER_KW * 1000 * C.SINTER_EFF) / 86400
    ri = (C.MOD_R - C.MLI_T - C.HDPE_T - C.WALL_T) / 1000
    S = site_systems
    out = {
        "shield thickness (m)": C.SHIELD_T / 1000,
        "shield areal density (g/cm^2)": round(areal),
        "sintered regolith (t)": round(sintered * C.RHO_SINTERED / 1000),
        "loose fill regolith (t)": round(loose * C.RHO_FILL / 1000),
        f"print time at {C.SINTER_KW:.0f} kW (days)": round(days),
        "pressurised volume, gross (m^3)": round(math.pi * ri ** 2 * (C.MOD_Y1 - C.MOD_Y0) / 1000),
        "pressure wall hoop stress (MPa)": round(C.CABIN_KPA / 1000 * ri / (C.WALL_T / 1000), 1),
        "storm shelter water (t)": round(vol["storm_shelter_water"], 1),
        "electrical load (kW)": S.LOAD_KW,
        "solar array area (m^2)": round(S.ARRAY_M2),
        "radiator area, two-sided (m^2)": round(S.RAD_M2),
        f"battery for {C.DARK_HOURS} h dark (t)": round(C.SURVIVAL_KW * C.DARK_HOURS / 0.8 / 150, 1),
    }
    print("\n--- engineering report (first-order estimates) ---")
    for k, v in out.items():
        print(f"  {k:36s} {v}")
    return out

# ------------------------------------------------------------------ export
def cutter(mode):
    if mode == 1:
        return box(0, 30000, 0, 30000, -3000, 20000)
    if mode == 2:
        return box(0, 30000, -30000, 30000, -3000, 20000)

def export(parts, owner, mode, explode, tag):
    os.makedirs(f"{C.EXPORT_DIR}/{tag}", exist_ok=True)
    cut = cutter(mode)
    children, manifest = [], []
    for name, (ss, mat) in parts.items():
        off = [v * explode for v in EXPLODE[owner[name]]]
        out = []
        for s in ss:
            s = Pos(*off) * s                       # relative move
            if cut is not None and name.startswith(SECTIONED) and name != "vault_footings":
                out += solids(s - cut)
            else:
                out.append(s)
        if not out:
            continue
        comp = Compound(children=out)
        comp.label, comp.color = name, Color(*COLORS[mat])
        children.append(comp)
        export_stl(Compound(out), f"{C.EXPORT_DIR}/{tag}/{name}.stl", tolerance=4, angular_tolerance=0.12)
        manifest.append([name, mat])
    json.dump(manifest, open(f"{C.EXPORT_DIR}/{tag}/manifest.json", "w"))
    export_step(Compound(label="moon_base", children=children), f"{C.EXPORT_DIR}/moon_base_{tag}.step")
    print(f"exported {len(manifest)} parts to {C.EXPORT_DIR}/{tag}/ and moon_base_{tag}.step")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutaway", type=int, default=C.CUTAWAY_MODE, choices=[0, 1, 2])
    ap.add_argument("--explode", type=float, default=C.EXPLODED_FACTOR)
    ap.add_argument("--no-tests", action="store_true")
    a = ap.parse_args()
    parts, owner = collect()
    failures = [] if a.no_tests else run_tests(parts)
    report(parts)
    export(parts, owner, a.cutaway, a.explode, f"cut{a.cutaway}")
    if failures:
        raise SystemExit(f"{len(failures)} test(s) failed: {failures}")
    print("done" + ("" if a.no_tests else ": all tests passed"))
