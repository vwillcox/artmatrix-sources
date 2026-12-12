"""The bauble scene in 3D: a close-up of one glass Christmas bauble hanging from a fir branch
by its gold cap and a short ribbon, the tree's needles out of focus behind it, in a room with
a window and a fire.

    blender -b -P tools/bauble3d.py -- art3d/bauble [--size 512] [--samples 96]

The bauble's glass, its colour and its turning pattern are drawn on the board, so the bauble
is rendered here in parts the board puts back together (see kit3d.py for passes):
  base.png    the backdrop with the bauble left out (seen through): the branch, its cap and
              ribbon, the tree behind out of focus, lit by the window and the fire
  light.png   all grey, lit only by the bauble glowing (its colour cast on the cap and the
              nearest needles) and by a glow among the far branches (the tree's own lights),
              and a bauble far behind glowing: the light plane
  id.png      the bauble white, the branch, cap and ribbon red, the rest black
  shade.png   the bauble alone in white, matte: how much light falls on each pixel
  refl.png    the bauble alone in black glass: the room it reflects, the highlight
and bauble.json: the camera and the bauble, for tools/art_bauble.py to find each pixel's
place on the ball, and some points Blender put on the screen, to check it does.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit3d as K  # noqa: E402

OUT, SIZE, SAMPLES = K.args("art3d/bauble")
scene = K.reset()
rng = random.Random(1212)

RB = 0.04  # the bauble's radius, metres
LENS = 120.0
DIST = 0.416  # the camera from the bauble's centre: 41 px of radius on screen
UP = 0.06  # how much higher the camera is (it looks a little down)

WHITE, RED = (255, 255, 255), (255, 0, 0)
ID_BALL = K.flat("id-ball", WHITE)
ID_FRONT = K.flat("id-front", RED)
BLACK = K.black()
GREY = K.grey()

objs = []  # every object but the bauble, for the passes that show only the bauble
lamps = []  # (light, base energy)
glowing = []  # emitting meshes: seen in the glass, lighting nothing


def mesh_object(name, bm):
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    o = bpy.data.objects.new(name, m)
    scene.collection.objects.link(o)
    return o


def put(obj, *mats):
    K.add(obj, *mats)
    objs.append(obj)
    return obj


# --- the bauble ---------------------------------------------------------------------------------
bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=RB, location=(0, 0, 0))
ball = K.smooth(bpy.context.object)
ball.name = "bauble"

white = bpy.data.materials.new("matte-white")
white.use_nodes = True
_nt = white.node_tree
_nt.nodes.remove(_nt.nodes["Principled BSDF"])
_d = _nt.nodes.new("ShaderNodeBsdfDiffuse")
_d.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
_nt.links.new(_d.outputs["BSDF"], _nt.nodes["Material Output"].inputs["Surface"])

black_glass = K.principled("black-glass", (0.0, 0.0, 0.0), 0.035, ior=1.6)
black_glass.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.6
dark_ball = K.principled("dark-ball", (0.04, 0.04, 0.05), 0.08)
ball_glow = K.emission("ball-glow", (1, 1, 1), 0.5)
# passes: 0 base, 1 light, 2 id, 3 shade, 4 refl
K.add(ball, dark_ball, ball_glow, ID_BALL, white, black_glass)

# --- its cap: fluted gold, a rolled rim, a wire loop -------------------------------------------
GOLD = K.principled("cap-gold", (0.83, 0.62, 0.27), 0.27, 1.0)
z0 = RB - 0.0032
bm = bmesh.new()
ring0, ring1 = [], []
NF = 36
for i in range(NF):
    a = i * math.tau / NF
    r = 0.0089 if i % 2 == 0 else 0.0081
    ring0.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z0)))
    ring1.append(bm.verts.new((r * 0.97 * math.cos(a), r * 0.97 * math.sin(a), z0 + 0.0115)))
for i in range(NF):
    j = (i + 1) % NF
    bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
top = bm.verts.new((0, 0, z0 + 0.0135))
for i in range(NF):
    bm.faces.new((ring1[i], ring1[(i + 1) % NF], top))
bm.faces.new(list(reversed(ring0)))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
cap = K.smooth(mesh_object("cap", bm))
put(cap, GOLD, GREY, ID_FRONT, GOLD, GOLD)
bpy.ops.mesh.primitive_torus_add(major_radius=0.0088, minor_radius=0.0008, major_segments=48, minor_segments=8,
                                 location=(0, 0, z0 + 0.0006))
put(K.smooth(bpy.context.object), GOLD, GREY, ID_FRONT, GOLD, GOLD)
LOOP_Z = z0 + 0.0135 + 0.0026
bpy.ops.mesh.primitive_torus_add(major_radius=0.0030, minor_radius=0.00045, major_segments=24, minor_segments=6,
                                 location=(0, 0, LOOP_Z), rotation=(math.pi / 2, 0, 0.35))
WIRE = K.principled("wire", (0.75, 0.74, 0.72), 0.3, 1.0)
put(K.smooth(bpy.context.object), WIRE, GREY, ID_FRONT, WIRE, WIRE)

# --- a short satin ribbon through the loop, up to the branch ----------------------------------------
RIBBON = K.principled("ribbon", (0.72, 0.52, 0.22), 0.32, 0.35)
for side in (-1, 1):
    bm = bmesh.new()
    w, th = 0.0034, 0.0004
    p0 = Vector((side * 0.0012, 0.0, LOOP_Z + 0.0022))
    p1 = Vector((side * 0.0055, 0.004 * side, 0.098))
    d = (p1 - p0).normalized()
    across = d.cross(Vector((0, 1, 0))).normalized()
    out = d.cross(across).normalized()
    vs = []
    for p in (p0, p1):
        for sa, so in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vs.append(bm.verts.new(p + across * (sa * w / 2) + out * (so * th / 2)))
    for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    put(mesh_object("ribbon", bm), RIBBON, GREY, ID_FRONT, RIBBON, RIBBON)


# --- fir branches: twigs with needles all round, leaning along the twig and drooping ------------------
def needle_mat(name, dark, light):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.42
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 140.0
    noise.inputs["Detail"].default_value = 1.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].color = (*light, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return m


NEEDLE = needle_mat("needles", (0.02, 0.075, 0.032), (0.06, 0.17, 0.075))
NEEDLE_FAR = needle_mat("needles-far", (0.018, 0.07, 0.03), (0.05, 0.15, 0.065))
TWIG = K.principled("twig", (0.09, 0.05, 0.025), 0.7)


def bezier(pts, s):
    # a point and the direction along a polyline through pts, s 0..1 (smoothed by Catmull-Rom)
    n = len(pts) - 1
    f = min(s * n, n - 1e-6)
    i = int(f)
    t = f - i
    p0 = pts[max(0, i - 1)]
    p1, p2 = pts[i], pts[i + 1]
    p3 = pts[min(n, i + 2)]
    a = 2 * p1
    b = p2 - p0
    c = 2 * p0 - 5 * p1 + 4 * p2 - p3
    d = -p0 + 3 * p1 - 3 * p2 + p3
    pos = 0.5 * (a + b * t + c * t * t + d * t * t * t)
    tan = 0.5 * (b + 2 * c * t + 3 * d * t * t)
    return pos, tan.normalized()


def branch(name, pts, front, needle_mat, twig_r=0.0016, step=0.0011, length=(0.017, 0.027), droop=0.35,
           up_bias=0.0):
    pts = [Vector(p) for p in pts]
    # the twig: a tube along the line
    cd = bpy.data.curves.new(name + "-twig", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = twig_r
    cd.bevel_resolution = 2
    sp = cd.splines.new("POLY")
    sp.points.add(24)
    for k in range(25):
        p, _t = bezier(pts, k / 24)
        sp.points[k].co = (*p, 1)
        sp.points[k].radius = 1.0 - 0.55 * k / 24
    tw = bpy.data.objects.new(name + "-twig", cd)
    scene.collection.objects.link(tw)
    ident = ID_FRONT if front else BLACK
    put(tw, TWIG, GREY, ident, TWIG, TWIG)
    total = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    n = int(total / step)
    bm = bmesh.new()
    for k in range(n):
        s = (k + rng.random()) / n
        b, tan = bezier(pts, s)
        side = tan.cross(Vector((0, 0, 1)))
        if side.length < 1e-3:
            side = Vector((1, 0, 0))
        side.normalize()
        up = side.cross(tan).normalized()
        phi = rng.uniform(0, math.tau)
        lean = math.radians(rng.uniform(48, 78))
        d = tan * math.cos(lean) + (side * math.cos(phi) + up * math.sin(phi)) * math.sin(lean)
        d += Vector((0, 0, -droop + up_bias))
        d.normalize()
        taper = 1.0 - 0.45 * s
        L = rng.uniform(*length) * taper
        u1 = d.cross(Vector((0, 0, 1)))
        if u1.length < 1e-3:
            u1 = Vector((1, 0, 0))
        u1.normalize()
        u2 = d.cross(u1).normalized()
        w, th = 0.00085, 0.00032
        base = b + d * twig_r * 0.8
        rings = []
        for along, sc in ((0.0, 0.55), (0.18, 1.0), (0.85, 0.8)):
            c = base + d * (L * along)
            rings.append([bm.verts.new(c + u1 * (sa * w * sc) + u2 * (so * th * sc))
                          for sa, so in ((1, 0), (0, 1), (-1, 0), (0, -1))])
        tip = bm.verts.new(base + d * L)
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(4):
                j = (i + 1) % 4
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        for i in range(4):
            bm.faces.new((rings[-1][i], rings[-1][(i + 1) % 4], tip))
    o = mesh_object(name, bm)
    K.smooth(o)
    put(o, needle_mat, GREY, ident, needle_mat, needle_mat)


# the branch it hangs from, along the top just out of the picture, needles hanging into it
branch("main", [(-0.11, 0.012, 0.082), (-0.04, 0.004, 0.077), (0.03, -0.002, 0.076), (0.11, 0.008, 0.084)], True,
       NEEDLE, twig_r=0.0022, length=(0.024, 0.034), droop=0.75)
# side shoots in front, in the top corners
branch("left", [(-0.085, -0.03, 0.075), (-0.06, -0.04, 0.062), (-0.036, -0.05, 0.05)], True, NEEDLE,
       length=(0.018, 0.026), droop=0.45)
branch("right", [(0.09, -0.028, 0.072), (0.068, -0.038, 0.061), (0.046, -0.046, 0.052)], True, NEEDLE,
       length=(0.018, 0.026), droop=0.45)

# the tree behind, out of focus: more branches, darker, further back
for k in range(13):
    y = 0.16 + 0.5 * k / 12  # front to back, each somewhere in view
    d = y + 0.42
    x = rng.uniform(-0.55, 0.55) * 0.15 * d
    z = rng.uniform(-0.55, 0.55) * 0.15 * d
    a = rng.uniform(-0.8, 0.8)
    ln = rng.uniform(0.16, 0.3)
    dx, dz = math.cos(a) * ln / 2, math.sin(a) * ln / 2
    sag = -0.02
    branch("far%d" % k, [(x - dx, y, z - dz), (x, y + 0.01, z + sag), (x + dx, y + 0.02, z + dz)], False,
           NEEDLE_FAR, twig_r=0.0025, step=0.0016, length=(0.022, 0.034), droop=0.25, up_bias=0.1)

# the inside of the tree, far behind: dark
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 1.3, 0), rotation=(math.pi / 2, 0, 0))
inner = bpy.context.object
inner.scale = (3, 3, 1)
INNER = K.principled("tree-inside", (0.006, 0.02, 0.01), 0.9)
put(inner, INNER, BLACK, BLACK, INNER, INNER)

# other baubles on the tree, far behind: a gold one, and one in the colour (it glows in the light pass)
GOLD_BALL = K.principled("gold-ball", (0.45, 0.3, 0.1), 0.38, 1.0)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.042, location=(-0.085, 0.3, -0.075))
put(K.smooth(bpy.context.object), GOLD_BALL, BLACK, BLACK, GOLD_BALL, GOLD_BALL)


def facing_glow(name, strength):
    # brighter where it faces the camera, dark at its edge: a ball lit from the front
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.6
    nt.links.new(inv.outputs["Value"], pw.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (1, 1, 1, 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = strength
    nt.links.new(pw.outputs["Value"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], e.inputs["Strength"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.036, location=(0.095, 0.42, 0.06))
put(K.smooth(bpy.context.object), K.principled("far-ball", (0.03, 0.03, 0.035), 0.12), facing_glow("far-glow", 0.9),
    BLACK, K.principled("far-ball2", (0.3, 0.3, 0.3), 0.12), K.principled("far-ball3", (0.3, 0.3, 0.3), 0.12))

# --- the room: a window to the upper left, a lamp, the fire to the right ---------------------------------
K.world_colour((0.014, 0.010, 0.007), 1.0)
DARK = K.principled("frame", (0.03, 0.025, 0.02), 0.6)


def glow_mesh(obj, colour, strength):
    m = K.emission(obj.name + "-on", colour, strength)
    put(obj, m, BLACK, BLACK, m, m)
    obj.visible_diffuse = False  # the lights below do the lighting; these are what the glass shows
    obj.visible_camera = False
    glowing.append(obj)
    return obj


def facing(obj, at=(0, 0, 0), axis="Z"):
    # obj's axis (an area light shines down its -Z) towards at
    obj.rotation_euler = (Vector(at) - obj.location).to_track_quat(axis, "Y").to_euler()


# the window: four panes of snowy moonlight in a dark frame
WIN = Vector((-1.15, -1.25, 0.62))
WW, WH, BAR = 1.25, 1.45, 0.07
pivot = bpy.data.objects.new("window", None)
scene.collection.objects.link(pivot)
pivot.location = WIN
facing(pivot)
for i in (-1, 1):
    for j in (-1, 1):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(i * (WW / 4 + BAR / 4), j * (WH / 4 + BAR / 4), 0))
        pane = bpy.context.object
        pane.scale = ((WW - BAR) / 2, (WH - BAR) / 2, 1)
        pane.parent = pivot
        glow_mesh(pane, (0.78, 0.86, 1.0), 9.0)
bpy.ops.object.light_add(type="AREA", location=WIN)
win_light = bpy.context.object
win_light.data.shape = "RECTANGLE"
win_light.data.size, win_light.data.size_y = WW, WH
win_light.data.color = (0.78, 0.86, 1.0)
facing(win_light, axis="-Z")
win_light.visible_glossy = False
lamps.append((win_light, 22.0))

# a lamp, its bulb the highlight
LAMP = Vector((-0.2, -0.9, 0.95))
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.05, location=LAMP)
glow_mesh(bpy.context.object, (1.0, 0.92, 0.8), 160.0)
lamp = K.point("lamp", tuple(LAMP), radius=0.035, colour=(1.0, 0.9, 0.76))
lamp.visible_glossy = False
lamps.append((lamp, 14.0))

# the fire: a low glowing hearth to the right, flames brighter in the middle
FIRE = Vector((1.05, -0.5, -0.38))
fp = bpy.data.objects.new("fire", None)
scene.collection.objects.link(fp)
fp.location = FIRE
facing(fp)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.05, 0))
pl = bpy.context.object
pl.scale = (0.95, 0.5, 1)
pl.parent = fp
glow_mesh(pl, (1.0, 0.25, 0.05), 2.2)  # the hearth's glow
for k in range(9):  # flames: tongues, deeper orange outside, yellow in the middle
    fx = (k - 4) * 0.085 + rng.uniform(-0.02, 0.02)
    hh = 0.14 + 0.16 * (1 - abs(k - 4) / 5) + rng.uniform(-0.03, 0.05)
    bpy.ops.mesh.primitive_circle_add(vertices=20, radius=0.5, fill_type="NGON", location=(fx, -0.12 + hh / 2, 0.003 + 0.001 * k))
    fl = bpy.context.object
    fl.scale = (0.07 + rng.uniform(0, 0.03), hh, 1)
    fl.parent = fp
    mid = 1 - abs(k - 4) / 5
    glow_mesh(fl, (1.0, 0.38 + 0.3 * mid, 0.08 + 0.12 * mid), 6.0 + 8.0 * mid)
bpy.ops.object.light_add(type="AREA", location=FIRE)
fire_light = bpy.context.object
fire_light.data.shape = "RECTANGLE"
fire_light.data.size, fire_light.data.size_y = 0.75, 0.42
fire_light.data.color = (1.0, 0.42, 0.12)
facing(fire_light, axis="-Z")
fire_light.visible_glossy = False
lamps.append((fire_light, 30.0))

# a soft warm light from the room behind the camera on the tree (the backdrop only), and for the
# light plane, a glow among the far branches: the tree's own fairy lights, in the colour
bpy.ops.object.light_add(type="AREA", location=(0.35, -1.5, 0.45))
room = bpy.context.object
room.data.size = 1.6
room.data.color = (1.0, 0.84, 0.68)
facing(room, (0, 0.4, 0), axis="-Z")
room.visible_glossy = False
bpy.ops.object.light_add(type="AREA", location=(0.0, 0.08, -0.12))
inner_glow = bpy.context.object
inner_glow.data.size = 0.5
facing(inner_glow, (0, 0.6, 0.05), axis="-Z")
inner_glow.visible_glossy = False

# --- the camera ---------------------------------------------------------------------------------------
cam = K.camera((0, -math.sqrt(DIST * DIST - UP * UP), UP), (0, 0, 0.0042), lens=LENS)
cam.data.clip_start = 0.01
cam.data.dof.focus_distance = DIST - RB * 0.6
cam.data.dof.aperture_fstop = 3.2


def show_all(dof):
    for o in objs:
        if o not in glowing:
            o.visible_camera = True
    ball.visible_camera = True
    cam.data.dof.use_dof = dof


def lights(on, world=1.0, room_e=0.0, glow_e=0.0):
    for o, e in lamps:
        o.data.energy = e if on else 0.0
    K.world_colour((0.014, 0.010, 0.007), world if on else 0.0)
    room.data.energy = room_e
    inner_glow.data.energy = glow_e


# 0: the backdrop, the bauble seen through
K.use(0)
show_all(True)
ball.visible_camera = False
lights(True, room_e=26.0)
K.render("base", transparent=False)

# 1: the light plane: lit only by the bauble's glow, and the far bauble's own
K.use(1)
lights(False, glow_e=1.2)
K.render("light", samples=max(24, SAMPLES // 2), transparent=False)

# 2: ids, sharp
K.use(2)
show_all(False)
K.render("id", ids=True)

# 3, 4: the bauble alone, matte white and black glass, in the room's light
for o in objs:
    o.visible_camera = False
ball.visible_camera = True
lights(True, world=0.3)
K.use(3)
K.render("shade")
K.use(4)
K.render("refl")

# --- where things are, for the art step ------------------------------------------------------------------
checks = []
for lat in (-60, -30, 0, 30, 60):
    for lon in range(-180, 180, 30):
        a, b = math.radians(lat), math.radians(lon)
        q = Vector((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a))) * RB
        if (cam.location - q).dot(q) > 0:
            x, y, _z = K.screen(q)
            checks.append((lat, lon, round(x, 3), round(y, 3)))
cx, cy, _ = K.screen((0, 0, 0))
mw = cam.matrix_world
info = {
    "lens": LENS, "sensor": cam.data.sensor_width, "radius": RB,
    "cam": [list(r) for r in mw], "centre": [cx, cy],
    "radius_px": K.screen((RB, 0, 0))[0] - cx, "cap_px": K.screen((0, 0, z0))[1],
    "checks": checks,
}
with open(os.path.join(OUT, "bauble.json"), "w") as f:
    json.dump(info, f, indent=1)
print("BAUBLE3D DONE", round(cx, 2), round(cy, 2), round(info["radius_px"], 2), len(checks), "checks")
