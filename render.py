#!/usr/bin/env python3
"""render.py - photorealistic render of the EXPORTED CAD model (Blender/Cycles).  AI-assisted (Claude).

    python assemble_base.py                 # writes exports/cut0/
    python assemble_base.py --cutaway 2     # writes exports/cut2/
    pip install bpy numpy pillow            # use a separate Python if bpy will not install
    python render.py --view hero
    python render.py --view section
    python render.py --view entry
"""
import argparse, json, math, os, random

import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, noise as mnoise

ap = argparse.ArgumentParser()
ap.add_argument("--view", default="hero", choices=["hero", "section", "entry"])
ap.add_argument("--res", type=int, default=1920)
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--out", default=None)
args = ap.parse_args()
random.seed(7)
rng = np.random.default_rng(7)
CUT = "cut2" if args.view == "section" else "cut0"
SUN_AZ, SUN_EL = math.radians(-112), math.radians(14)
EARTH_AZ, EARTH_EL = math.radians(36), math.radians(10)

def direction(az, el):
    return Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))

# ----------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def link(o):
    scene.collection.objects.link(o)
    return o

# ----------------------------------------------------------------- materials
def _sock(sockets, ident):
    return next(s for s in sockets if s.identifier == ident)

def material(name, color, rough=0.5, metal=0.0, var=0.0, var_scale=3.0,
             bumps=(), dust=0.0, per_object=0.0, spec=0.5, coat=0.0):
    """Principled material with colour mottling, layered bump and lunar dust."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Specular IOR Level"].default_value = spec
    bsdf.inputs["Coat Weight"].default_value = coat
    geo = N.new("ShaderNodeNewGeometry")

    def noise_node(scale, detail=6.0):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.65
        L.new(geo.outputs["Position"], n.inputs["Vector"])
        return n.outputs[0]

    def math_node(op, a, b=None):
        n = N.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        return n.outputs[0]

    def mix(fac, a, b):
        n = N.new("ShaderNodeMix"); n.data_type = "RGBA"
        for ident, v in (("Factor_Float", fac), ("A_Color", a), ("B_Color", b)):
            s = _sock(n.inputs, ident)
            if isinstance(v, (int, float)): s.default_value = v
            elif isinstance(v, tuple): s.default_value = (*v, 1)
            else: L.new(v, s)
        return _sock(n.outputs, "Result_Color")

    col = color
    if var:
        f = math_node("MULTIPLY", math_node("SUBTRACT", noise_node(var_scale), 0.35), 3.0)
        n = N.new("ShaderNodeClamp"); L.new(f, n.inputs["Value"])
        col = mix(n.outputs[0], tuple(c * (1 - var) for c in color),
                  tuple(min(1, c * (1 + var)) for c in color))
    if per_object:
        info = N.new("ShaderNodeObjectInfo")
        k = math_node("ADD", math_node("MULTIPLY", info.outputs["Random"], 2 * per_object), 1 - per_object)
        hsv = N.new("ShaderNodeHueSaturation")
        L.new(k, hsv.inputs["Value"])
        if isinstance(col, tuple): hsv.inputs["Color"].default_value = (*col, 1)
        else: L.new(col, hsv.inputs["Color"])
        col = hsv.outputs["Color"]
    if dust:          # fine regolith clings to everything near the ground
        sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], sep.inputs[0])
        h = math_node("SUBTRACT", 1.6, sep.outputs["Z"])
        h = math_node("MULTIPLY", h, math_node("MULTIPLY", noise_node(2.2), dust * 1.3))
        c = N.new("ShaderNodeClamp"); L.new(h, c.inputs["Value"])
        col = mix(c.outputs[0], col, (0.16, 0.152, 0.14))
    if isinstance(col, tuple): bsdf.inputs["Base Color"].default_value = (*col, 1)
    else: L.new(col, bsdf.inputs["Base Color"])

    normal = None
    for kind, scale, distance in bumps:
        b = N.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = 1.0
        b.inputs["Distance"].default_value = distance
        if kind == "noise":
            L.new(noise_node(scale), b.inputs["Height"])
        elif kind in ("pits", "crinkle"):
            v = N.new("ShaderNodeTexVoronoi")
            v.inputs["Scale"].default_value = scale
            if kind == "crinkle":
                v.feature = "SMOOTH_F1"
            L.new(geo.outputs["Position"], v.inputs["Vector"])
            L.new(v.outputs["Distance"], b.inputs["Height"])
        if normal: L.new(normal, b.inputs["Normal"])
        normal = b.outputs["Normal"]
    if normal: L.new(normal, bsdf.inputs["Normal"])
    return m

REGOLITH = material("regolith", (0.145, 0.137, 0.127), 0.97, var=0.28, var_scale=0.22, spec=0.15,
                    bumps=[("noise", 1.3, 0.09), ("noise", 7, 0.035), ("noise", 34, 0.012)])
ROCK = material("rock", (0.15, 0.142, 0.133), 0.92, var=0.3, var_scale=5, spec=0.2, per_object=0.3,
                bumps=[("noise", 9, 0.04), ("noise", 40, 0.01)])
SINTER = material("sinter", (0.105, 0.088, 0.074), 0.82, var=0.35, var_scale=2.4, spec=0.3,
                  per_object=0.28, dust=0.6,
                  bumps=[("noise", 4, 0.035), ("pits", 17, 0.016), ("noise", 55, 0.006)])
SINTER_DK = material("sinter_dk", (0.085, 0.073, 0.064), 0.85, var=0.3, var_scale=1.8, spec=0.25,
                     per_object=0.2, dust=0.7, bumps=[("noise", 5, 0.03), ("pits", 20, 0.012)])
ALU = material("alu", (0.62, 0.63, 0.65), 0.34, 1.0, var=0.12, var_scale=2, dust=0.45,
               bumps=[("noise", 30, 0.002)])
BETA = material("beta_cloth", (0.74, 0.735, 0.71), 0.78, var=0.07, var_scale=2.5, dust=0.4, spec=0.3,
                bumps=[("noise", 3.5, 0.035), ("noise", 90, 0.002)])
SUIT = material("suit", (0.72, 0.71, 0.68), 0.82, var=0.12, var_scale=7, dust=0.75, spec=0.25,
                bumps=[("noise", 14, 0.014), ("noise", 130, 0.0015)])
PAINT = material("white_paint", (0.80, 0.80, 0.78), 0.42, var=0.05, dust=0.35,
                 bumps=[("noise", 60, 0.0008)])
MLI = material("mli_gold", (0.80, 0.50, 0.12), 0.26, 1.0, var=0.18, var_scale=4, dust=0.35,
               bumps=[("crinkle", 5, 0.09), ("crinkle", 17, 0.025)])
FOIL = material("mli_silver", (0.68, 0.69, 0.72), 0.27, 1.0, dust=0.35,
                bumps=[("crinkle", 4.5, 0.08), ("crinkle", 16, 0.022)])
BLACK = material("black", (0.018, 0.018, 0.02), 0.6, dust=0.35, bumps=[("noise", 40, 0.003)])
YELLOW = material("yellow", (0.75, 0.42, 0.015), 0.45, var=0.1, dust=0.4)
CELL = material("pv_cell", (0.012, 0.022, 0.075), 0.17, 0.55, var=0.25, var_scale=1.2, coat=1.0)
VISOR = material("visor", (0.85, 0.55, 0.16), 0.045, 1.0)
GREY = material("grey_paint", (0.20, 0.21, 0.23), 0.5, var=0.1, dust=0.5)

# ----------------------------------------------------------------- geometry
def mesh_obj(name, verts, faces, mat, bevel=0.0, smooth=True, angle=35, bevel_seg=2):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(angle))
    me.materials.append(mat)
    o = link(bpy.data.objects.new(name, me))
    if bevel:
        md = o.modifiers.new("bevel", "BEVEL")
        md.width, md.segments, md.limit_method = bevel, bevel_seg, "ANGLE"
        md.angle_limit = math.radians(40)
        md.harden_normals = False
    return o

def box(c, size, mat, rot=None, bevel=0.012):
    h = [s / 2 for s in size]
    R = rot or Matrix.Identity(3)
    V = [Vector(c) + R @ Vector((sx * h[0], sy * h[1], sz * h[2]))
         for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_obj("box", V, F, mat, min(bevel, min(size) * 0.3))

def frame_of(d):
    d = Vector(d).normalized()
    u = d.orthogonal().normalized()
    return u, d.cross(u), d

def cyl(p0, p1, r, mat, seg=32, bevel=0.008, r1=None):
    p0, p1 = Vector(p0), Vector(p1)
    u, v, _ = frame_of(p1 - p0)
    r1 = r if r1 is None else r1
    V = []
    for p, rr in ((p0, r), (p1, r1)):
        V += [p + (u * math.cos(a) + v * math.sin(a)) * rr
              for a in (2 * math.pi * i / seg for i in range(seg))]
    F = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    F += [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))]
    return mesh_obj("cyl", V, F, mat, bevel if min(r, r1) > bevel * 2 else 0)

def lathe(profile, mat, origin=(0, 0, 0), axis=(0, 0, 1), seg=96, bevel=0.0):
    """Revolve [(radius, height), ...] about an axis."""
    o = Vector(origin); u, v, d = frame_of(axis)
    n = len(profile); V = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        radial = u * math.cos(a) + v * math.sin(a)
        V += [o + radial * r + d * h for r, h in profile]
    F = []
    for i in range(seg):
        j = (i + 1) % seg
        F += [(i * n + k, j * n + k, j * n + k + 1, i * n + k + 1) for k in range(n - 1)]
    return mesh_obj("lathe", V, F, mat, bevel)

def torus(c, axis, R, r, mat, seg=72):
    prof = [(R + r * math.cos(t), r * math.sin(t)) for t in (2 * math.pi * k / 16 for k in range(17))]
    return lathe(prof, mat, c, axis, seg)

def sphere(c, r, mat, scale=(1, 1, 1), sub=5):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    me = bpy.data.meshes.new("sph"); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(mat)
    o = link(bpy.data.objects.new("sph", me))
    o.location, o.scale = c, scale
    return o

def tube(points, r, mat, smooth=False, res=6):
    """Pipe / cable / handrail along a list of points."""
    cu = bpy.data.curves.new("tube", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", r, res, True
    sp = cu.splines.new("BEZIER" if smooth else "POLY")
    if smooth:
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp.points.add(len(points) - 1)
        for pt, p in zip(sp.points, points):
            pt.co = (*p, 1)
    cu.materials.append(mat)
    return link(bpy.data.objects.new("tube", cu))

def prism_x(poly_yz, x0, x1, mat, bevel=0.025):
    """Extrude a (y,z) polygon from x0 to x1."""
    n = len(poly_yz)
    V = [(x0, y, z) for y, z in poly_yz] + [(x1, y, z) for y, z in poly_yz]
    F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    F += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    return mesh_obj("prism", V, F, mat, bevel, bevel_seg=3)

# ----------------------------------------------------------------- terrain
def value_noise(x, y, seed):
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - xi, y - yi
    def h(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return (n ^ (n >> 16)) / 0xFFFFFFFF * 2 - 1
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a = h(xi, yi) * (1 - sx) + h(xi + 1, yi) * sx
    b = h(xi, yi + 1) * (1 - sx) + h(xi + 1, yi + 1) * sx
    return a * (1 - sy) + b * sy

def fbm(x, y, freq, octaves, seed):
    out, amp = 0.0, 1.0
    for k in range(octaves):
        c, s = math.cos(k * 0.7), math.sin(k * 0.7)
        out = out + amp * value_noise((c * x - s * y) * freq, (s * x + c * y) * freq, seed + k)
        amp *= 0.5; freq *= 2.03
    return out

def smoothstep(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

radii = [0.0]
while radii[-1] < 3200:
    radii.append(radii[-1] + max(0.13, radii[-1] * 0.0052))
radii = np.array(radii)
NA = 1200
ang = np.linspace(0, 2 * math.pi, NA, endpoint=False)
RR, AA = np.meshgrid(radii, ang, indexing="ij")
X, Y = (RR * np.cos(AA)).ravel(), (RR * np.sin(AA)).ravel()
D = np.hypot(X, Y)
wild = smoothstep(26, 42, D)                      # 0 on the graded pad, 1 outside

Z = wild * (0.55 * fbm(X, Y, 0.06, 4, 1) + 0.12 * fbm(X, Y, 0.45, 3, 9))
Z += 0.025 * fbm(X, Y, 0.8, 4, 21) - 0.06
Z = np.where((np.abs(X) < 10.4) & (Y > -13.4) & (Y < 11.4), -0.7, Z)      # sintered apron sits here
Z += smoothstep(90, 500, D) * 11 * fbm(X, Y, 0.006, 5, 40)
Z += smoothstep(500, 1700, D) * np.clip(55 * fbm(X, Y, 0.0017, 5, 77) + 22, 0, None)
Z -= D ** 2 / (2 * 1_737_400)                     # the Moon is round

order = np.argsort(X); XS = X[order]

def local(cx, cy, reach):
    i0, i1 = np.searchsorted(XS, [cx - reach, cx + reach])
    idx = order[i0:i1]
    return idx[np.abs(Y[idx] - cy) < reach]

def crater(cx, cy, R, depth):
    idx = local(cx, cy, 2.2 * R)
    q = np.hypot(X[idx] - cx, Y[idx] - cy) / R
    rim = 0.28 * depth
    bowl = np.where(q < 1, -depth * (1 - q ** 2) + rim * q ** 4, 0)
    ejecta = np.where((q >= 1) & (q < 2.2), rim * ((2.2 - q) / 1.2) ** 3, 0)
    Z[idx] += bowl + ejecta

for count, rmin, rmax, span in ((2600, 0.18, 1.1, 75), (420, 0.8, 4.0, 170),
                                (90, 4, 18, 700), (30, 20, 90, 2200)):
    placed = 0
    while placed < count:
        r = rmin * (rmax / rmin) ** (rng.random() ** 1.8)
        a, d = rng.random() * 2 * math.pi, math.sqrt(rng.random()) * span
        cx, cy = d * math.cos(a), d * math.sin(a)
        if (d < 27 + r * 2.2 and r > 0.45) or d < 17:
            continue
        crater(cx, cy, r, r * rng.uniform(0.10, 0.30) * (0.3 if d < 20 else 1))
        placed += 1

def wheel_tracks(path, gauge=1.9, width=0.36):
    """Two compacted ruts with chevron tread marks."""
    along = 0.0
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy)
        idx = local((ax + bx) / 2, (ay + by) / 2, L / 2 + 1.6)
        t = ((X[idx] - ax) * dx + (Y[idx] - ay) * dy) / L
        s = ((X[idx] - ax) * -dy + (Y[idx] - ay) * dx) / L
        m = (t >= 0) & (t < L)
        for side in (-1, 1):
            e = np.abs(s - side * gauge / 2)
            rut = m & (e < width / 2)
            tread = 0.5 + 0.5 * np.sin((along + t + e * 0.8) * 2 * math.pi / 0.42)
            Z[idx] -= np.where(rut, 0.045 + 0.025 * tread, 0)
            Z[idx] += np.where(m & (e >= width / 2) & (e < width / 2 + 0.14), 0.018, 0)
        along += L

def bez(p0, p1, p2, n=24):
    return [tuple((1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t * t * np.array(p2))
            for t in np.linspace(0, 1, n)]

wheel_tracks(bez((-9, -14), (-18, -20), (-14, -44)) + bez((-14, -44), (-10, -60), (-30, -80))[1:])
wheel_tracks(bez((10.8, -11), (24, -14), (38, -2)))
for start, end in (((-6, -13.6), (-14, -16)), ((-5, -13.8), (1, -22))):
    p0, p1 = np.array(start), np.array(end)
    L = np.linalg.norm(p1 - p0); u = (p1 - p0) / L; nrm = np.array((-u[1], u[0]))
    for k in range(int(L / 0.42)):
        c = p0 + u * k * 0.42 + nrm * (0.15 if k % 2 else -0.15) + rng.normal(0, 0.03, 2)
        idx = local(c[0], c[1], 0.35)
        a = (X[idx] - c[0]) * u[0] + (Y[idx] - c[1]) * u[1]
        b = (X[idx] - c[0]) * nrm[0] + (Y[idx] - c[1]) * nrm[1]
        Z[idx] -= np.where((a / 0.18) ** 2 + (b / 0.10) ** 2 < 1, 0.045, 0)

NR = len(radii)
verts = np.stack([X, Y, Z], axis=1)
ids = np.arange(NR * NA).reshape(NR, NA)
a, b = ids[:-1, :], ids[1:, :]
quads = np.stack([a, b, np.roll(b, -1, 1), np.roll(a, -1, 1)], axis=2).reshape(-1, 4)
me = bpy.data.meshes.new("terrain")
me.vertices.add(len(verts)); me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
me.loops.add(quads.size); me.loops.foreach_set("vertex_index", quads.astype(np.int32).ravel())
me.polygons.add(len(quads))
me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
me.update(calc_edges=True)
me.polygons.foreach_set("use_smooth", np.ones(len(quads), dtype=bool))
me.materials.append(REGOLITH)
link(bpy.data.objects.new("terrain", me))

def ground(x, y):
    idx = local(x, y, 0.6)
    if len(idx) == 0:
        return 0.0
    return float(Z[idx[np.argmin((X[idx] - x) ** 2 + (Y[idx] - y) ** 2)]])

# ----------------------------------------------------------------- rocks
def rock_mesh(k):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    off = Vector((k * 7.3, k * 3.1, k * 5.9))
    cuts = [Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
            for _ in range(9)]
    for v in bm.verts:
        d = v.co.normalized()
        r = 1 + 0.38 * mnoise.noise(d * 1.4 + off) + 0.16 * mnoise.noise(d * 4.5 + off)
        for n in cuts:                       # flat fracture faces
            c = d.dot(n)
            if c > 0.25:
                r = min(r, 0.78 / c)
        v.co = d * r * 1.1
    me = bpy.data.meshes.new(f"rock{k}"); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(28))
    me.materials.append(ROCK)
    return me

ROCKS = [rock_mesh(k) for k in range(8)]

def scatter(n, cx, cy, span, smin, smax, power=3.0):
    placed = 0
    while placed < n:
        a, d = random.random() * 2 * math.pi, math.sqrt(random.random()) * span
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        s = smin * (smax / smin) ** (random.random() ** power)
        dist = math.hypot(x, y)
        if (dist < 24 and s > 0.07) or (abs(x) < 10.8 and -13.8 < y < 11.8) or (17 < x < 23 and -13 < y < 11):
            continue
        o = link(bpy.data.objects.new("rk", random.choice(ROCKS)))
        o.location = (x, y, ground(x, y) + s * 0.18)
        o.rotation_euler = (random.uniform(-.4, .4), random.uniform(-.4, .4), random.uniform(0, 6.28))
        o.scale = (s, s * random.uniform(.7, 1.2), s * random.uniform(.45, .85))
        placed += 1

scatter(5000, 0, 0, 70, 0.03, 0.9)
scatter(5000, -17, -24, 18, 0.012, 0.14, 2.0)       # pebbles near the camera
scatter(700, 0, 0, 320, 0.3, 3.5)

# ----------------------------------------------------------------- the CAD model
def printed(name, color, layer=0.09, **kw):
    """Sintered surface with horizontal print layers."""
    m = material(name, color, bumps=[("noise", 5, 0.03), ("pits", 17, 0.014), ("noise", 55, 0.005)], **kw)
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N["Principled BSDF"]
    old = bsdf.inputs["Normal"].links[0].from_socket
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], sep.inputs[0])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 2 * math.pi / layer
    L.new(sep.outputs["Z"], mul.inputs[0])
    sine = N.new("ShaderNodeMath"); sine.operation = "SINE"; L.new(mul.outputs[0], sine.inputs[0])
    b = N.new("ShaderNodeBump"); b.inputs["Distance"].default_value = 0.012
    L.new(sine.outputs[0], b.inputs["Height"]); L.new(old, b.inputs["Normal"])
    L.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def emissive(name, color, strength):
    m = material(name, color)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m

MATS = {
    "sinter": printed("p_sinter", (0.125, 0.100, 0.080), var=0.3, var_scale=1.4, rough=0.82, dust=0.55),
    "sinter_skin": printed("p_skin", (0.140, 0.115, 0.095), var=0.4, var_scale=0.7, rough=0.86, dust=0.5),
    "sinter_dark": printed("p_dark", (0.085, 0.072, 0.062), var=0.3, var_scale=1.5, rough=0.86, dust=0.7),
    "sinter_apron": material("p_apron", (0.095, 0.085, 0.076), 0.8, var=0.45, var_scale=0.6, dust=0.8,
                             bumps=[("pits", 2.2, 0.03), ("noise", 20, 0.012)]),
    "fill": REGOLITH, "regolith": REGOLITH, "mli": MLI, "hdpe": PAINT, "alu": ALU, "grey": GREY,
    "black": BLACK, "yellow": YELLOW, "white": PAINT, "pv": CELL, "ceramic": BETA,
    "orange": material("m_orange", (0.72, 0.17, 0.012), 0.45, var=0.1, dust=0.4),
    "water": material("m_water", (0.06, 0.22, 0.45), 0.35, var=0.1),
    "fabric_blue": material("m_fabric", (0.03, 0.06, 0.18), 0.85, bumps=[("noise", 12, 0.02)]),
    "plant": material("m_plant", (0.03, 0.20, 0.025), 0.6, var=0.5, var_scale=14, bumps=[("pits", 30, 0.05)]),
    "copper": material("m_copper", (0.65, 0.28, 0.10), 0.3, 1.0),
    "steel": material("m_steel", (0.26, 0.27, 0.29), 0.38, 1.0, var=0.2, dust=0.6),
    "laser": emissive("m_laser", (1.0, 0.16, 0.03), 35.0),
}
manifest = json.load(open(f"exports/{CUT}/manifest.json"))
for name, mat in manifest:
    if name == "terrain":
        continue                      # the render has its own high-resolution ground
    if CUT == "cut2" and name.startswith(("radiator_", "masts", "ballast", "comms", "solar", "blast",
                                          "sinterer_", "rail_", "gantry_", "regolith_hopper", "laser_head")):
        continue                      # keep the section view clear
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=os.path.abspath(f"exports/{CUT}/{name}.stl"), global_scale=0.001)
    for o in set(bpy.data.objects) - before:
        me = o.data
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(32))
        me.materials.clear(); me.materials.append(MATS[mat])

# loose clods stuck to the berm
for _ in range(1400 if CUT == "cut0" else 0):
    x, y = random.uniform(17.2, 22.4), random.uniform(-13, 11)
    z = float(np.interp(x, [17, 18.7, 19.6, 20.5, 22.6], [-.5, 1.5, 1.8, 1.5, -.5]))
    o = link(bpy.data.objects.new("clod", random.choice(ROCKS)))
    o.location, s = (x, y, z), random.uniform(.03, .14)
    o.scale, o.rotation_euler = (s, s, s * .6), (random.random(), random.random(), random.random() * 6)

# warm work light inside the vault so the shielded volume can be seen
for y, power in ((-4.0, 120), (0.5, 90), (4.2, 60)):
    la = bpy.data.lights.new("lamp", "AREA")
    la.energy, la.color, la.size = power if CUT == "cut2" else power * 0.5, (1.0, 0.86, 0.68), 1.2
    o = link(bpy.data.objects.new("lamp", la)); o.location = (0, y, 5.35)
for y in (-0.6, 2.4):
    la = bpy.data.lights.new("cabin", "AREA")
    la.energy, la.color, la.size = 55, (1.0, 0.92, 0.82), 0.9
    o = link(bpy.data.objects.new("cabin", la)); o.location = (0, y, 4.3)
laser = bpy.data.lights.new("spark", "POINT"); laser.energy, laser.color = 260, (1.0, 0.35, 0.1)
sp = next(o for o in bpy.data.objects if o.name.startswith("laser_beam"))
low = min((sp.matrix_world @ v.co for v in sp.data.vertices), key=lambda p: p.z)
o = link(bpy.data.objects.new("spark", laser)); o.location = low

# ----------------------------------------------------------------- space suit
def capsule(bm, p0, p1, r0, r1):
    p0, p1 = Vector(p0), Vector(p1)
    for p, r in ((p0, r0), (p1, r1)):
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r, matrix=Matrix.Translation(p))
    d = p1 - p0
    if d.length > 1e-4:
        M = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=r0, radius2=r1,
                              depth=d.length, matrix=M)

def astronaut(pos, yaw, walking=False):
    """About 1.9 m tall, faces local +X, origin at the soles."""
    before = set(scene.collection.objects)
    bm = bmesh.new()
    step = 0.17 if walking else 0.0
    for s in (-1, 1):
        hip, knee, foot = (0, s * .12, .96), (s * step * .6 + .02, s * .15, .55), (s * step, s * .17, .16)
        capsule(bm, hip, knee, .135, .105)
        capsule(bm, knee, foot, .112, .092)
        sh, el, ha = (0, s * .25, 1.45), (-s * step * .4, s * .39, 1.17), (.10 - s * step * .6, s * .41, .92)
        capsule(bm, sh, el, .115, .088)
        capsule(bm, el, ha, .093, .066)
    capsule(bm, (0, 0, .98), (0, 0, 1.16), .19, .17)
    capsule(bm, (0, 0, 1.14), (.01, 0, 1.40), .19, .235)
    capsule(bm, (0, -.17, 1.46), (0, .17, 1.46), .13, .13)
    me = bpy.data.meshes.new("suit"); bm.to_mesh(me); bm.free()
    me.materials.append(SUIT)
    body = link(bpy.data.objects.new("suit", me))
    md = body.modifiers.new("remesh", "REMESH"); md.mode, md.voxel_size = "VOXEL", 0.016
    md.use_smooth_shade = True
    sm = body.modifiers.new("smooth", "SMOOTH"); sm.iterations, sm.factor = 4, 0.6
    tex = bpy.data.textures.new("wrinkle", "CLOUDS"); tex.noise_scale, tex.noise_depth = 0.09, 2
    dp = body.modifiers.new("wrinkle", "DISPLACE"); dp.texture, dp.strength, dp.mid_level = tex, 0.024, 0.5
    for s in (-1, 1):
        foot = Vector((s * step, s * .17, 0))
        box(foot + Vector((.05, 0, .085)), (.34, .17, .15), SUIT, bevel=.065)
        box(foot + Vector((.06, 0, .022)), (.37, .19, .045), BLACK, bevel=.02)
        hand = Vector((.10 - s * step * .6, s * .41, .92))
        sphere(hand + Vector((.02, 0, -.07)), .068, GREY, (1.1, .8, 1.25), sub=3)
        torus(hand, (-.1, -s * .05, .25), .072, .018, ALU, seg=32)
        torus((0, s * .27, 1.44), (0, s * 1, -.5), .112, .016, ALU, seg=32)
        torus((s * step * .6 + .02, s * .15, .55), (0, 0, 1), .108, .010, GREY, seg=32)
    torus((.01, 0, 1.57), (0, 0, 1), .155, .028, ALU)
    sphere((.015, 0, 1.73), .175, PAINT)
    sphere((.062, 0, 1.73), .150, VISOR, (1.0, 1.04, .96))
    box((-.015, 0, 1.885), (.20, .27, .045), PAINT, bevel=.02)
    for s in (-1, 1):
        box((.04, s * .17, 1.78), (.09, .045, .07), BLACK)                # helmet lamps
        tube([(.23, s * .07, 1.30), (.25, s * .19, 1.18), (.05, s * .25, 1.15), (-.2, s * .21, 1.22)],
             .019, GREY, smooth=True)
    box((.23, 0, 1.33), (.11, .27, .19), PAINT, bevel=.025)               # chest controls
    box((.292, -.06, 1.35), (.012, .07, .05), BLACK)
    cyl((.28, .06, 1.34), (.315, .06, 1.34), .022, YELLOW, seg=16)
    box((.03, 0, 1.05), (.42, .38, .07), GREY, bevel=.03)                 # waist ring
    box((-.31, 0, 1.38), (.25, .50, .72), PAINT, bevel=.06)               # life-support pack
    box((-.445, 0, 1.45), (.03, .38, .42), BETA, bevel=.02)
    for s in (-1, 1):
        box((0, s * .385, 1.26), (.09, .012, .07), YELLOW)
    root = link(bpy.data.objects.new("astronaut", None))
    for o in set(scene.collection.objects) - before - {root}:
        o.parent = root
    root.location, root.rotation_euler = pos, (0, 0, yaw)

# ----------------------------------------------------------------- crew for scale
for s in (-0.85, 0.85):
    astronaut((s, -2.72, 1.45), math.radians(-90))        # docked on the suit ports
if CUT == "cut0":
    for (x, y), yaw in (((-6.9, -13.9), -150), ((-9.6, -15.3), 40)):
        astronaut((x, y, ground(x, y) if y < -13.5 else 0.0), math.radians(yaw), walking=True)

# ----------------------------------------------------------------- sky and light
world = bpy.data.worlds.new("sky"); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1)    # airless: black sky

def sun_lamp(name, d, energy, color, angle):
    la = bpy.data.lights.new(name, "SUN")
    la.energy, la.color, la.angle = energy, color, math.radians(angle)
    o = link(bpy.data.objects.new(name, la))
    o.rotation_euler = Vector(d).to_track_quat("Z", "Y").to_euler()
    return o

sun_lamp("sun", direction(SUN_AZ, SUN_EL), 7.5, (1.0, 0.965, 0.92), 0.53)
# soft fill standing in for Earthshine and light bounced off nearby ridges
sun_lamp("fill", direction(math.radians(-170), math.radians(35)), 0.45, (0.62, 0.72, 1.0), 40)

def earth_material():
    m = bpy.data.materials.new("earth"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    out = N["Material Output"]; N.remove(N["Principled BSDF"])
    geo = N.new("ShaderNodeTexCoord")
    def noise(scale, detail, distort=0.0):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        n.inputs["Distortion"].default_value = distort
        L.new(geo.outputs["Object"], n.inputs["Vector"])
        return n.outputs[0]
    def ramp(src, stops):
        r = N.new("ShaderNodeValToRGB")
        el = r.color_ramp.elements
        while len(el) < len(stops): el.new(0.5)
        for e, (p, c) in zip(el, stops):
            e.position, e.color = p, (*c, 1)
        L.new(src, r.inputs[0])
        return r.outputs[0]
    land = ramp(noise(1.7 / 41, 9, .3), [(.50, (.008, .035, .14)), (.54, (.05, .09, .03)), (.64, (.22, .15, .07))])
    cloud = ramp(noise(3.1 / 41, 11, 1.6), [(.47, (0, 0, 0)), (.68, (1, 1, 1))])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    L.new(cloud, _sock(mix.inputs, "Factor_Float")); L.new(land, _sock(mix.inputs, "A_Color"))
    _sock(mix.inputs, "B_Color").default_value = (.8, .82, .85, 1)
    dif = N.new("ShaderNodeBsdfDiffuse")
    L.new(_sock(mix.outputs, "Result_Color"), dif.inputs["Color"])
    L.new(dif.outputs[0], out.inputs["Surface"])
    return m

# ----------------------------------------------------------------- camera
VIEWS = {
    "hero":    ((-24.0, -31.0, 6.2), (-0.4, -1.0, 3.8), 32),
    "section": ((27.0, -8.5, 7.0), (0.0, -1.2, 3.2), 45),
    "entry":   ((-11.5, -19.5, 2.4), (-2.0, -8.5, 2.4), 30),
}
cam_pos, target, lens = VIEWS[args.view]
cam_pos, target = Vector(cam_pos), Vector(target)
cam = bpy.data.cameras.new("cam"); cam.lens, cam.sensor_width, cam.clip_end = lens, 36, 20000
co = link(bpy.data.objects.new("cam", cam)); co.location = cam_pos
co.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()
scene.camera = co
if args.view == "section":
    sun_lamp("section_key", direction(math.radians(-25), math.radians(30)), 2.2, (1.0, 0.97, 0.93), 3)

ed = 4000.0
sphere(cam_pos + direction(EARTH_AZ, EARTH_EL) * ed, ed * math.tan(math.radians(0.95)), earth_material(), sub=6)

# ----------------------------------------------------------------- render
scene.render.engine = "CYCLES"
cy = scene.cycles
cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = args.samples, True, 0.015
cy.use_denoising, cy.denoiser = True, "OPENIMAGEDENOISE"
cy.max_bounces, cy.diffuse_bounces = 8, 4
scene.render.resolution_x, scene.render.resolution_y = args.res, int(args.res * 9 / 16)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.15
out = args.out or f"render_{args.view}.png"
scene.render.filepath = bpy.path.abspath("//") + out if out.startswith("//") else out
import os
scene.render.filepath = os.path.abspath(out)
bpy.ops.render.render(write_still=True)

# visible AI label (Space Apps asks for one on AI-generated images)
from PIL import Image, ImageDraw, ImageFont
img = Image.open(scene.render.filepath).convert("RGB")
d = ImageDraw.Draw(img)
text = "AI-GENERATED CONCEPT RENDER  ·  not a photograph"
font = ImageFont.load_default(size=max(12, args.res // 90))
w = d.textlength(text, font=font)
pad = args.res // 120
d.text((img.width - w - pad, img.height - args.res // 90 - pad * 1.5), text, fill=(235, 235, 235),
       font=font, stroke_width=2, stroke_fill=(0, 0, 0))
img.save(scene.render.filepath)
print("saved", scene.render.filepath)
