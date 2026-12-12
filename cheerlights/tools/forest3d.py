"""The forest scene in 3D: a wood at night. Tall dark trunks, pines and broadleaf mixed,
stand in depth with low mist between them; a mossy fallen log runs into the picture from
the left, ferns on the floor, a stump on the right. Clusters of glowing mushrooms grow on
the log, on the stump and at the roots of trees. Pale moonbeams slant down through a gap
in the canopy.

    blender -b -P tools/forest3d.py -- art3d/forest [--size 512] [--samples 96]

Renders into OUT (see kit3d.py for passes):
  base.png    the moon and the night sky's light, the mushrooms not glowing
  light.png   lit only by the mushrooms, all grey: the light plane (caps, gills, and the
              light they cast on the moss, bark, ferns, ground and mist)
  depth.png   every surface's distance from the camera, as an emission of distance / 64 m
              (sRGB), the sky transparent: hides fireflies behind trunks, the log, ferns
and forest.json: the camera, each mushroom cluster (where, how bright), and the rows of
the ground and of 2.2 m above it, straight ahead at a range of distances.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit3d as K  # noqa: E402

OUT, SIZE, SAMPLES = K.args("art3d/forest")
scene = K.reset()
rng = random.Random(23)

CAM_Z = 1.0
LENS = 32.0
DEPTH_M = 64.0  # depth.png holds distance / DEPTH_M
MOON_DIR = Vector((0.6, -0.12, -0.79)).normalized()  # the way the moonlight goes: across the view and down
CANOPY_Z = 13.0
UP = Vector((0, 0, 1))
# passes: 0 base, 1 light, 2 depth


def gz(x, y):
    # the forest floor's height
    return (0.07 * math.sin(0.8 * x + 0.3) * math.sin(0.6 * y) + 0.04 * math.sin(2.1 * x + 1.0) * math.cos(1.7 * y)
            + 0.05 * noise.noise(Vector((x * 0.35, y * 0.35, 0.5))))


def depth_material():
    m = bpy.data.materials.new("depth")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    cd = nt.nodes.new("ShaderNodeCameraData")
    dv = nt.nodes.new("ShaderNodeMath")
    dv.operation = "DIVIDE"
    dv.inputs[1].default_value = DEPTH_M
    nt.links.new(cd.outputs["View Distance"], dv.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = 1.0
    nt.links.new(dv.outputs["Value"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


DEPTH = depth_material()
GREY = K.grey()


def put(obj, base, light=None):
    K.add(obj, base, light or GREY, DEPTH)
    return obj


def mesh_obj(name, bm, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    if smooth:
        K.smooth(o)
    return o


def tube(name, pts, rad, segs=12, ref=Vector((1, 0, 0)), caps=True):
    # rings round the centres pts, ring i at angle a of radius rad(i, a), joined up
    bm = bmesh.new()
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        u = ref - t * ref.dot(t)
        if u.length < 1e-4:
            u = Vector((0, 1, 0)) - t * t.y
        u.normalize()
        v = t.cross(u)
        ring = []
        for s in range(segs):
            a = s * math.tau / segs
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * rad(i, a)))
        rings.append(ring)
    for i in range(n - 1):
        for s in range(segs):
            s2 = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s]))
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm)


def bark(name, low, high, moss=None, up_from=5.0, scale=30.0, bump=0.5):
    return K.snowy(name, low, high, moss or (0, 0, 0), bump=bump, scale=scale, up_from=up_from)


# --- materials ------------------------------------------------------------------------------

FLOOR = bark("floor", (0.035, 0.025, 0.018), (0.075, 0.055, 0.035), (0.05, 0.095, 0.03), up_from=0.95, scale=120.0,
             bump=0.4)
PINE_BARK = bark("pine-bark", (0.035, 0.024, 0.02), (0.085, 0.06, 0.045), scale=24)
LEAF_BARK = bark("leaf-bark", (0.05, 0.05, 0.045), (0.11, 0.105, 0.095), (0.05, 0.1, 0.035), up_from=0.55, scale=18)
LOG_BARK = bark("log", (0.045, 0.03, 0.022), (0.095, 0.07, 0.045), (0.07, 0.16, 0.035), up_from=-0.25, scale=22,
                bump=0.7)
NEEDLES = K.principled("needles", (0.005, 0.011, 0.008), 0.9)
LEAVES = K.principled("leaves", (0.005, 0.009, 0.005), 0.9)
FERN = K.principled("fern", (0.025, 0.075, 0.025), 0.65)
STEM = K.principled("stem", (0.42, 0.4, 0.34), 0.6)
CAP = K.principled("cap", (0.5, 0.46, 0.38), 0.45, emit=(0.9, 0.86, 0.76), strength=0.05)


def cap_light():
    # the light pass's cap: a glow, brightest underneath (the gills) and round the rim
    m = bpy.data.materials.new("cap-on")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    under = nt.nodes.new("ShaderNodeMapRange")
    under.inputs["From Min"].default_value = 0.1
    under.inputs["From Max"].default_value = -0.4
    under.inputs["To Min"].default_value = 0.0
    under.inputs["To Max"].default_value = 0.9
    nt.links.new(sep.outputs["Z"], under.inputs["Value"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    rim = nt.nodes.new("ShaderNodeMath")
    rim.operation = "MULTIPLY_ADD"
    nt.links.new(lw.outputs["Facing"], rim.inputs[0])
    rim.inputs[1].default_value = 0.25
    rim.inputs[2].default_value = 0.12
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(rim.outputs["Value"], add.inputs[0])
    nt.links.new(under.outputs["Result"], add.inputs[1])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(add.outputs["Value"], e.inputs["Strength"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


CAP_ON = cap_light()
STEM_ON = K.emission("stem-on", (1, 1, 1), 0.22)

# --- the floor ----------------------------------------------------------------------------

bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=150, y_segments=150, size=1)
k = 40 / max(abs(v.co.x) for v in bm.verts)  # 80 m across, from just behind the camera
for v in bm.verts:
    v.co.x *= k
    v.co.y = v.co.y * k + 38
    v.co.z = gz(v.co.x, v.co.y)
put(mesh_obj("floor", bm), FLOOR)

# --- trees --------------------------------------------------------------------------------


def trunk(x, y, r, h, flare, mat, lean=(0.0, 0.0), lobes=4):
    z0 = gz(x, y) - 0.25
    n = 14
    ph = rng.uniform(0, math.tau)
    pts = []
    for i in range(n):
        s = i / (n - 1)
        z = z0 + h * s * s * 0.9 + h * s * 0.1  # rings close together low down, where the flare is
        bend = 0.04 * math.sin(s * 5 + ph) * h * 0.05
        pts.append(Vector((x + lean[0] * (z - z0) + bend, y + lean[1] * (z - z0), z)))

    def rad(i, a):
        z = pts[i].z - z0 - 0.25
        base = r * (1 - 0.5 * max(0.0, z) / h)
        f = flare * math.exp(-max(0.0, z) / 0.45)
        lobe = max(0.0, math.cos(lobes * a + ph)) ** 2
        return base * (1 + f * (0.45 + 0.9 * lobe)) * (1 + 0.04 * noise.noise(Vector((a * 2, z * 3, ph))))
    return put(tube("trunk", pts, rad, segs=16), mat)


def pine(x, y, r, h=None):
    h = h or rng.uniform(17, 23)
    trunk(x, y, r, min(h, 13.0), 0.45, PINE_BARK, (rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01)), lobes=3)
    # dead twigs low down, then the crown in tiers
    for k in range(rng.randint(3, 6)):
        z = rng.uniform(2.5, 7.0)
        a = rng.uniform(0, math.tau)
        d = Vector((math.cos(a), math.sin(a), rng.uniform(-0.35, 0.1))).normalized()
        p0 = Vector((x, y, gz(x, y) + z))
        ln = rng.uniform(0.5, 1.3)
        pts = [p0 + d * ln * s for s in (0, 0.5, 1)]
        put(tube("twig", pts, lambda i, a, rr=r * 0.09: rr * (1 - 0.4 * i), segs=5, caps=False), PINE_BARK)
    z = rng.uniform(5.5, 7.5)
    w = rng.uniform(1.5, 2.0)
    while True:  # all under the canopy, so only its gaps let the moon on it
        hh = rng.uniform(1.4, 2.0)
        if gz(x, y) + z + hh * 1.6 > CANOPY_Z - 0.2:
            break
        if in_beam(Vector((x, y, gz(x, y) + z + hh * 0.8)), w):
            z += hh * 0.8
            w *= 0.82
            continue
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=w, radius2=0.0, depth=hh * 1.6,
                                        location=(x + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.1, 0.1), gz(x, y) + z + hh * 0.8))
        c = bpy.context.object
        c.rotation_euler = (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(0, math.tau))
        c.visible_shadow = False  # the canopy alone shapes the moonlight
        put(c, NEEDLES)
        z += hh * 0.8
        w *= 0.82


# the moonbeams: where each lands on the floor and how wide it is; the canopy has a gap
# above each, and no leaves are left in their way
BEAMS = (((-2.0, 9.0), 0.4), ((-0.8, 8.6), 0.5), ((0.5, 8.8), 0.36), ((2.6, 12.5), 0.45), ((-3.4, 6.8), 0.3),
         ((1.0, 18.0), 0.55), ((-1.4, 15.5), 0.4))
gaps = []
for (gx, gy), gr in BEAMS:
    t = (CANOPY_Z - gz(gx, gy)) / -MOON_DIR.z
    q = Vector((gx, gy, gz(gx, gy))) - MOON_DIR * t
    gaps.append((q.x, q.y, gr))


def in_beam(p, r):
    # does a ball at p of radius r get in a moonbeam's way
    for (gx, gy), gr in BEAMS:
        g = Vector((gx, gy, gz(gx, gy)))
        v = p - g
        if v.dot(MOON_DIR) < 0 and (v - MOON_DIR * v.dot(MOON_DIR)).length < r + gr * 1.4 + 0.4:
            return True
    return False


CLOUDS = bpy.data.textures.new("crown", "CLOUDS")
CLOUDS.noise_scale = 0.6


def broadleaf(x, y, r, h=None):
    h = h or rng.uniform(13, 17)
    trunk(x, y, r, h * 0.55, 0.8, LEAF_BARK, (rng.uniform(-0.03, 0.03), rng.uniform(-0.02, 0.02)), lobes=5)
    g = gz(x, y)
    top = Vector((x, y, g + h * 0.5))
    for k in range(3):
        a = rng.uniform(0, math.tau)
        d = Vector((math.cos(a) * 0.6, math.sin(a) * 0.6, 1)).normalized()
        p0 = top - Vector((0, 0, rng.uniform(0.5, 2.0)))
        ln = rng.uniform(2.5, 3.5)
        pts = [p0 + d * ln * s for s in (0, 0.33, 0.66, 1)]
        put(tube("limb", pts, lambda i, a, rr=r * 0.5: rr * (1 - 0.22 * i), segs=8, caps=False), LEAF_BARK)
        cr = rng.uniform(1.8, 2.6)
        cp = pts[-1] + Vector((0, 0, 0.8))
        cp.z = min(cp.z, CANOPY_Z - 0.3 - cr * 0.7 - 1.0)
        if in_beam(cp, cr):
            continue
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=cr, location=cp)
        c = bpy.context.object
        c.scale = (1, 1, 0.7)
        m = c.modifiers.new("lumpy", "DISPLACE")
        m.texture = CLOUDS
        m.strength = 1.3
        c.visible_shadow = False
        put(K.smooth(c), LEAVES)


# the trees that matter, placed by hand: x, y, radius, kind
KEY = [(-2.45, 6.0, 0.42, "b"), (2.05, 6.3, 0.21, "p"), (1.9, 10.5, 0.45, "b"), (-2.6, 12.0, 0.3, "p"),
       (-5.2, 16.0, 0.34, "p"), (4.6, 9.0, 0.4, "b"), (0.3, 13.5, 0.3, "p")]
trees = list(KEY)
tries = 0
while len(trees) < 52 and tries < 5000:
    tries += 1
    y = rng.uniform(6.5, 50)
    x = rng.uniform(-1, 1) * (y * 0.62 + 2.5)
    if math.hypot(x + 0.6, y - 8.6) < 2.4:  # the moonlit clearing
        continue
    if any(math.hypot(x - tx, y - ty) < 1.2 + 0.05 * y for tx, ty, _r, _k in trees):
        continue
    trees.append((x, y, rng.uniform(0.18, 0.4), "p" if rng.random() < 0.55 else "b"))
for x, y, r, kind in trees:
    (pine if kind == "p" else broadleaf)(x, y, r)

# --- the fallen log and the stump -----------------------------------------------------------

L0 = Vector((-1.95, 2.0, 0))
L1 = Vector((0.95, 7.1, 0))
LR = 0.25
log_pts = []
for i in range(16):
    s = i / 15
    p = L0.lerp(L1, s)
    p.z = gz(p.x, p.y) + LR * (0.72 - 0.12 * s) + 0.03 * math.sin(s * 7)
    log_pts.append(p)


def log_rad(i, a):
    s = i / 15
    knot = 0.08 * math.exp(-((s - 0.38) / 0.04) ** 2) * max(0.0, math.cos(a - 1.2))
    return LR * (1 - 0.18 * s) * (1 + 0.05 * noise.noise(Vector((a * 1.5, s * 9, 3.0))) + knot)


put(tube("log", log_pts, log_rad, segs=20, ref=Vector((0, 0, 1))), LOG_BARK)
# a broken branch stub off its side
sb = log_pts[6] + Vector((-0.05, 0.12, 0.12))
put(tube("stub", [sb, sb + Vector((-0.12, 0.25, 0.32)), sb + Vector((-0.18, 0.35, 0.52))],
         lambda i, a: 0.06 * (1 - 0.3 * i), segs=7), LOG_BARK)

ST = Vector((1.25, 3.2, 0))
ST_R, ST_H = 0.28, 0.42
sz = gz(ST.x, ST.y)
st_pts = [Vector((ST.x, ST.y, sz - 0.2 + (ST_H + 0.2) * s)) for s in (0, 0.15, 0.35, 0.7, 1.0)]
put(tube("stump", st_pts, lambda i, a: ST_R * (1 + 0.55 * math.exp(-i * 1.4) * (0.5 + max(0.0, math.cos(4 * a)) ** 2))
         * (1 + 0.06 * math.sin(7 * a + i)), segs=18), LOG_BARK)

# --- ferns ----------------------------------------------------------------------------------


def fern(x, y, size, n=None):
    bm = bmesh.new()
    g = gz(x, y)
    n = n or rng.randint(8, 13)
    for f in range(n):
        a = f * math.tau / n + rng.uniform(-0.3, 0.3)
        ln = size * rng.uniform(0.7, 1.1)
        hh = size * rng.uniform(0.45, 0.7)
        steps = 11
        pts = []
        for i in range(steps + 1):
            s = i / steps
            hz = hh * (2.0 * s - 1.75 * s * s)
            pts.append(Vector((x + math.cos(a) * ln * s, y + math.sin(a) * ln * s, g + hz)))
        for i in range(1, steps):
            s = i / steps
            t = (pts[i + 1] - pts[i - 1])
            seg = t.length / 2
            t.normalize()
            side = t.cross(UP).normalized()
            w = size * 0.2 * math.sin(math.pi * s) ** 0.8 * (1 - 0.3 * s)
            for sg in (-1, 1):
                tip = pts[i] + side * sg * w + t * seg * 0.6 - UP * w * 0.25
                bm.faces.new((bm.verts.new(pts[i] - t * seg * 0.5), bm.verts.new(tip), bm.verts.new(pts[i] + t * seg * 0.5)))
    return put(mesh_obj("fern", bm, smooth=False), FERN)


for x, y, s in ((-0.55, 2.0, 0.55), (0.55, 1.9, 0.45), (1.85, 2.9, 0.6), (-0.95, 5.6, 0.5), (1.6, 8.4, 0.6),
                (-2.2, 4.6, 0.55), (0.9, 4.3, 0.4)):
    fern(x, y, s)
for k in range(16):
    y = rng.uniform(7, 24)
    x = rng.uniform(-1, 1) * y * 0.6
    if math.hypot(x + 0.6, y - 8.6) > 1.8:
        fern(x, y, rng.uniform(0.5, 0.8))

# --- the glowing mushrooms --------------------------------------------------------------------

clusters = []  # where each cluster's light is and how bright


def mushroom(base, d, size, tall):
    d = d.normalized()
    rot = UP.rotation_difference(d).to_euler()
    h = size * tall
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=size * 0.17, depth=h, location=base + d * (h / 2 - 0.01), rotation=rot)
    put(K.smooth(bpy.context.object), STEM, STEM_ON)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=size, location=base + d * h, rotation=rot)
    c = bpy.context.object
    c.scale = (1, 1, rng.uniform(0.4, 0.62))
    put(K.smooth(c), CAP, CAP_ON)


def cluster(spots, energy, lift=0.03):
    # spots: (base, direction, size, tall); a light in the middle of them
    for base, d, size, tall in spots:
        mushroom(base, d, size, tall)
    c = Vector((0, 0, 0))
    for base, d, size, tall in spots:
        c += base + d.normalized() * size * tall * 0.6
    c /= len(spots)
    c += UP * lift
    clusters.append((c, energy))


def on_log(s, n, energy, big=1.0):
    p0 = L0.lerp(L1, s)
    axis = (L1 - L0).normalized()
    side = axis.cross(UP).normalized()
    if side.y > 0:
        side = -side  # towards the camera
    spots = []
    for k in range(n):
        ss = s + rng.uniform(-0.05, 0.05)
        i = min(14, int(ss * 15))
        c = log_pts[i].lerp(log_pts[i + 1], ss * 15 - i)
        th = rng.uniform(-0.6, 1.3)  # round the log from the top, more on the camera's side
        nrm = (UP * math.cos(th) + side * math.sin(th)).normalized()
        base = c + nrm * LR * (1 - 0.18 * ss) * 0.92
        d = nrm * 0.45 + UP * 0.75 + Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0))
        spots.append((base, d, rng.uniform(0.026, 0.06) * big, rng.uniform(1.1, 2.4)))
    cluster(spots, energy)


def on_ground(cx, cy, r0, r1, a0, a1, n, energy, big=1.0):
    spots = []
    for k in range(n):
        a = rng.uniform(a0, a1)
        rr = rng.uniform(r0, r1)
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        base = Vector((x, y, gz(x, y) - 0.01))
        out = Vector((math.cos(a), math.sin(a), 0))
        d = UP + out * rng.uniform(0.05, 0.4)
        spots.append((base, d, rng.uniform(0.03, 0.065) * big, rng.uniform(1.2, 2.8)))
    cluster(spots, energy)


FRONT = -math.pi / 2  # the side of a tree facing the camera
on_log(0.27, 8, 4.5)
on_log(0.55, 7, 4.5)
on_log(0.84, 6, 5.0)
# the stump: on its top, at its foot
spots = []
for k in range(6):
    a = FRONT + rng.uniform(-1.3, 1.1)
    rr = ST_R * rng.uniform(0.55, 0.9)
    base = Vector((ST.x + rr * math.cos(a), ST.y + rr * math.sin(a), sz + ST_H - 0.01))
    spots.append((base, UP + Vector((math.cos(a), math.sin(a), 0)) * 0.35, rng.uniform(0.028, 0.06), rng.uniform(1.0, 2.2)))
cluster(spots, 2.0)
on_ground(ST.x, ST.y, ST_R * 1.7, ST_R * 2.6, FRONT - 1.9, FRONT - 0.5, 6, 0.8)
# the roots of trees
for (x, y, r, kind), n, e, big in ((KEY[2], 8, 14.0, 1.6), (KEY[3], 6, 12.0, 1.8), (KEY[4], 6, 20.0, 2.1),
                                   (KEY[5], 7, 10.0, 1.4)):
    on_ground(x, y, r * 1.25, r * 2.2, FRONT - 1.1, FRONT + 1.1, n, e, big)

GLOW = [K.point("glow%d" % i, p, radius=0.05) for i, (p, e) in enumerate(clusters)]

# --- the canopy (unseen: it shapes the moonlight), the mist, the moon -------------------------

bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=220, y_segments=220, size=1)
k = 45 / max(abs(v.co.x) for v in bm.verts)
for v in bm.verts:
    v.co.x *= k
    v.co.y = v.co.y * k + 25
cut = []
for f in bm.faces:
    c = f.calc_center_median()
    wx, wy = c.x, c.y
    hole = noise.noise(Vector((wx * 0.45, wy * 0.45, 7.0))) + 0.5 * noise.noise(Vector((wx * 1.3, wy * 1.3, 2.0))) > 0.75
    for gx, gy, gr in gaps:
        if math.hypot(wx - gx, wy - gy) < gr * (1 + 0.35 * noise.noise(Vector((wx * 1.7, wy * 1.7, 4.0)))):
            hole = True
    if hole:
        cut.append(f)
bmesh.ops.delete(bm, geom=cut, context="FACES")
for v in bm.verts:
    v.co.z = CANOPY_Z
canopy = put(mesh_obj("canopy", bm, smooth=False), LEAVES)
canopy.visible_camera = False


def mist_material():
    m = bpy.data.materials.new("mist")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
    low = nt.nodes.new("ShaderNodeMapRange")  # 1 on the ground, 0 from 1.3 m up
    low.inputs["From Min"].default_value = 0.2
    low.inputs["From Max"].default_value = 1.3
    low.inputs["To Min"].default_value = 1.0
    low.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], low.inputs["Value"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.18
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    patchy = nt.nodes.new("ShaderNodeMapRange")
    patchy.inputs["From Min"].default_value = 0.35
    patchy.inputs["From Max"].default_value = 0.65
    patchy.inputs["To Min"].default_value = 0.15
    patchy.inputs["To Max"].default_value = 1.0
    nt.links.new(nz.outputs["Fac"], patchy.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(low.outputs["Result"], mul.inputs[0])
    nt.links.new(patchy.outputs["Result"], mul.inputs[1])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY_ADD"
    nt.links.new(mul.outputs["Value"], dens.inputs[0])
    dens.inputs[1].default_value = 0.16
    dens.inputs[2].default_value = 0.024
    sc = nt.nodes.new("ShaderNodeVolumeScatter")
    sc.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1)
    if "Anisotropy" in sc.inputs:
        sc.inputs["Anisotropy"].default_value = 0.3
    nt.links.new(dens.outputs["Value"], sc.inputs["Density"])
    nt.links.new(sc.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    return m


bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 25, 6.4))
mist = bpy.context.object
mist.name = "mist"
mist.scale = (32, 28, 6.4)
mist.data.materials.append(mist_material())

moon = K.sun("moon", MOON_DIR.to_track_quat("-Z", "Y").to_euler(), colour=(0.62, 0.74, 1.0), angle=2.5)
# a faint cold light from a clearing behind the camera, so the floor in front has some shape
bpy.ops.object.light_add(type="AREA", location=(-2.5, -5.0, 5.5))
fill = bpy.context.object
fill.data.shape = "DISK"
fill.data.size = 5.0
fill.data.color = (0.6, 0.72, 1.0)
fill.rotation_euler = (Vector((0.3, 4.0, 0)) - fill.location).to_track_quat("-Z", "Y").to_euler()
cam = K.camera((0, 0, CAM_Z), (0.15, 10, CAM_Z - 10 * math.tan(math.radians(1.0))), lens=LENS)

SKY = (0.012, 0.018, 0.04)
SKY_K, MOON_K, FILL_K, EXPOSURE = 2.5, 18.0, 120.0, 0.5


def pass_base():
    K.use(0)
    K.world_colour(SKY, SKY_K)
    moon.data.energy = MOON_K
    fill.data.energy = FILL_K
    scene.view_settings.exposure = EXPOSURE
    mist.hide_render = False
    for o in GLOW:
        o.data.energy = 0.0


def pass_light():
    K.use(1)
    K.world_colour((0, 0, 0), 0.0)
    moon.data.energy = 0.0
    fill.data.energy = 0.0
    scene.view_settings.exposure = 0.0
    for o, (_p, e) in zip(GLOW, clusters):
        o.data.energy = e


pass_base()
K.render("base", transparent=False)
pass_light()
K.render("light", transparent=False)
K.use(2)
mist.hide_render = True
for o in GLOW:
    o.data.energy = 0.0
K.render("depth", ids=True)

# rows of the ground, and of 2.2 m and 0.15 m above it, straight ahead, by distance
rows = []
for k in range(60):
    h = 1.2 * 1.055 ** k
    x, y = 0.15 * h / 10, h
    g = gz(x, y)
    p = Vector((x, y, g))
    d = (p - cam.location).length
    rows.append([round(d, 3), round(K.screen((x, y, g + 0.15))[1], 2), round(K.screen((x, y, g + 2.2))[1], 2),
                 round(K.screen((x, y, g))[1], 2)])
info = {
    "camera": [list(r) for r in cam.matrix_world],
    "tan_half": 18.0 / LENS,
    "depth_m": DEPTH_M,
    "clusters": [{"at": list(p), "energy": e, "screen": list(K.screen(p))} for p, e in clusters],
    "rows": rows,
}
with open(os.path.join(OUT, "forest.json"), "w") as f:
    json.dump(info, f, indent=1)
print("FOREST3D DONE", len(clusters), "clusters", len(trees), "trees")
