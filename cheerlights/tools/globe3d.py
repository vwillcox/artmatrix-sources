"""The snow globe scene in 3D: a glass globe on a wooden base on a table, a little snowy
village inside (three houses, a pine hung with tiny lights, a lamp post).

    blender -b -P tools/globe3d.py -- art3d/globe [--size 512] [--samples 96]

Renders into OUT (see kit3d.py for passes):
  base.png    the room's dim light; the village's lights off; behind the globe transparent
              (glass included), so tools/art_globe.py can put the room's far wall there
  light.png   lit only by the windows, the lamp and the tree's lights, all grey: the light plane
  id.png      the village and its ground red, the base and the table blue, the glass
              see-through: where in the globe snow has open water to fly through
  shell.png   the globe green, the base and table blue: the inside of the globe on screen
and globe.json: the globe's centre and radius on screen.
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

OUT, SIZE, SAMPLES = K.args("art3d/globe")
scene = K.reset()
rng = random.Random(7)

R = 1.0  # the globe
CZ = 1.14  # its centre's height: it sits in the base's top, 0.72 across
INNER = R - 0.025
BASE_H = 0.45

RED, BLUE, GREEN = (255, 0, 0), (0, 0, 255), (0, 255, 0)
ID_IN = K.flat("id-inside", RED)
ID_BASE = K.flat("id-base", BLUE)
ID_SHELL = K.flat("id-shell", GREEN)
BLACK = K.black()
GREY = K.grey()


def transparent():
    m = bpy.data.materials.new("see-through")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    t = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(t.outputs["BSDF"], nt.nodes["Material Output"].inputs["Surface"])
    return m


CLEAR = transparent()

# passes: 0 base, 1 light, 2 id, 3 shell


def inside(obj, base_mat, light_mat=None):
    # something in the globe
    return K.add(obj, base_mat, light_mat or GREY, ID_IN, BLACK)


# --- the globe, its base, the table ---------------------------------------------------------

bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=R, location=(0, 0, CZ))
shell = bpy.context.object
shell.name = "shell"
mod = shell.modifiers.new("thin", "SOLIDIFY")
mod.thickness = 0.02
mod.use_even_offset = True
K.smooth(shell)
glass = K.principled("glass", (1, 1, 1), 0.02, transmission=1.0, ior=1.45)
K.add(shell, glass, glass, CLEAR, ID_SHELL)

wood = K.principled("wood", (0.12, 0.05, 0.025), 0.45)
bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=0.9, radius2=0.74, depth=BASE_H, location=(0, 0, BASE_H / 2))
base = K.smooth(bpy.context.object)
K.add(base, wood, GREY, ID_BASE, ID_BASE)
bpy.ops.mesh.primitive_torus_add(major_radius=0.745, minor_radius=0.03, major_segments=96, minor_segments=12,
                                 location=(0, 0, BASE_H - 0.01))
trim = K.smooth(bpy.context.object)
gold = K.principled("gold", (0.75, 0.52, 0.2), 0.25, 1.0)
K.add(trim, gold, GREY, ID_BASE, ID_BASE)
bpy.ops.mesh.primitive_torus_add(major_radius=0.9, minor_radius=0.025, major_segments=96, minor_segments=12,
                                 location=(0, 0, 0.03))
foot = K.smooth(bpy.context.object)
K.add(foot, gold, GREY, ID_BASE, ID_BASE)

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 1.0, 0))
table = bpy.context.object
table.scale = (14, 9, 1)
K.add(table, K.principled("table", (0.05, 0.035, 0.025), 0.35), GREY, ID_BASE, ID_BASE)

# --- inside: snowy ground, houses, a pine, a lamp ---------------------------------------------

GZ = 0.64  # the ground's rim
rim = math.sqrt(INNER * INNER - (CZ - GZ) ** 2) - 0.01
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=rim)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
for v in bm.verts:
    r = v.co.xy.length / rim
    v.co.z = GZ + 0.13 * (1 - r * r) + 0.012 * math.sin(v.co.x * 9) * math.sin(v.co.y * 7)
mesh = bpy.data.meshes.new("ground")
bm.to_mesh(mesh)
bm.free()
ground = bpy.data.objects.new("ground", mesh)
scene.collection.objects.link(ground)
K.smooth(ground)
SNOW = K.principled("snow", (0.78, 0.83, 0.95), 0.8)
inside(ground, SNOW)


def ground_z(x, y):
    r = math.hypot(x, y) / rim
    return GZ + 0.13 * (1 - r * r)


WALLS = [K.principled("wall-%d" % i, c, 0.85) for i, c in enumerate(((0.42, 0.16, 0.1), (0.55, 0.48, 0.38), (0.2, 0.26, 0.36)))]
ROOF_SNOW = K.principled("roof-snow", (0.8, 0.85, 0.96), 0.75)
DARK_GLASS = K.principled("dark-window", (0.02, 0.02, 0.03), 0.2)
WINDOW_ON = K.emission("window-on", (1.0, 1.0, 1.0), 5.0)
FRAME = K.principled("frame", (0.6, 0.58, 0.52), 0.6)
lamps = []  # light-pass lights


def house(x, y, w, d, h, turn, wall):
    zb = ground_z(x, y) - 0.03
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h / 2))
    body = bpy.context.object
    body.scale = (w, d, h)
    parts.append((body, wall, None))
    # a roof: a prism along x, its snow a little proud of it
    bm = bmesh.new()
    rh = h * 0.6
    for sx in (-1, 1):
        bm.verts.new((sx * (w / 2 + 0.03), -d / 2 - 0.03, h))
        bm.verts.new((sx * (w / 2 + 0.03), d / 2 + 0.03, h))
        bm.verts.new((sx * (w / 2 + 0.03), 0, h + rh))
    bm.verts.ensure_lookup_table()
    v = bm.verts
    for f in ((0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1), (0, 1, 2), (3, 5, 4)):
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new("roof")
    bm.to_mesh(m)
    bm.free()
    roof = bpy.data.objects.new("roof", m)
    scene.collection.objects.link(roof)
    parts.append((roof, ROOF_SNOW, None))
    # a chimney
    bpy.ops.mesh.primitive_cube_add(size=1, location=(w * 0.25, d * 0.15, h + rh * 0.75))
    ch = bpy.context.object
    ch.scale = (0.05, 0.05, rh * 0.8)
    parts.append((ch, wall, None))
    # windows on the front (-y) and a door
    wins = []
    cols = 2 if w > 0.22 else 1
    for c in range(cols):
        wx = (c - (cols - 1) / 2) * w * 0.48
        for wz in ((h * 0.66,) if h < 0.2 else (h * 0.3, h * 0.72)):
            if wz < h * 0.5 and c == 0 and cols == 2:
                continue  # the door goes here
            wins.append((wx, wz))
    for wx, wz in wins:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(wx, -d / 2 - 0.004, wz))
        fr = bpy.context.object
        fr.scale = (0.064, 0.01, 0.07)
        parts.append((fr, FRAME, None))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(wx, -d / 2 - 0.01, wz))
        pane = bpy.context.object
        pane.scale = (0.05, 0.01, 0.056)
        parts.append((pane, DARK_GLASS, WINDOW_ON))
        lamps.append(((wx, -d / 2 - 0.09, wz - 0.02), 0.006))
    if cols == 2:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-w * 0.24, -d / 2 - 0.006, 0.06))
        door = bpy.context.object
        door.scale = (0.055, 0.012, 0.12)
        parts.append((door, K.principled("door", (0.08, 0.18, 0.1), 0.6), None))
    rot = bpy.data.objects.new("pivot", None)
    scene.collection.objects.link(rot)
    rot.location = (x, y, zb)
    rot.rotation_euler = (0, 0, turn)
    for o, mat, lit in parts:
        o.parent = rot
        inside(o, mat, lit)
    bpy.context.view_layer.update()
    # the lights just outside the windows, moved with the house
    mw = rot.matrix_world
    for i in range(len(lamps) - len(wins), len(lamps)):
        p, e = lamps[i]
        lamps[i] = (tuple(mw @ Vector(p)), e)


house(-0.42, 0.1, 0.36, 0.27, 0.29, 0.34, WALLS[0])
house(0.05, 0.36, 0.33, 0.25, 0.25, -0.05, WALLS[1])
house(0.46, 0.04, 0.3, 0.24, 0.22, -0.42, WALLS[2])

# a pine with tiny lights
NEEDLES = K.principled("needles", (0.03, 0.12, 0.05), 0.8)
px, py = -0.1, -0.28
pz = ground_z(px, py) - 0.02
for k, (zr, rad, hh) in enumerate(((0.07, 0.19, 0.25), (0.21, 0.15, 0.23), (0.35, 0.11, 0.2), (0.47, 0.065, 0.16))):
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=rad, radius2=0.0, depth=hh, location=(px, py, pz + zr + hh / 2))
    cone = bpy.context.object
    inside(cone, K.snowy("pine-%d" % k, (0.02, 0.09, 0.04), (0.05, 0.17, 0.07), (0.82, 0.87, 0.96), bump=0.2, scale=40, up_from=0.7))
BULB_ON = K.emission("bulb-on", (1, 1, 1), 9.0)
BULB_OFF = K.principled("bulb-off", (0.3, 0.3, 0.32), 0.3)
for k in range(26):
    s = k / 25
    a = -math.pi / 2 + s * 4.2 * math.tau
    zz = pz + 0.56 - s * 0.47
    rr = 0.035 + 0.15 * s
    p = (px + rr * math.cos(a), py + rr * math.sin(a), zz)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=0.011, location=p)
    inside(bpy.context.object, BULB_OFF, BULB_ON)
    lamps.append((p, 0.0025))
# the star
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.03, location=(px, py, pz + 0.62))
inside(bpy.context.object, K.principled("star", (0.7, 0.55, 0.2), 0.3, 1.0), K.emission("star-on", (1, 1, 1), 10.0))

# a lamp post
lx, ly = 0.34, -0.38
lz = ground_z(lx, ly) - 0.02
bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.01, depth=0.38, location=(lx, ly, lz + 0.19))
IRON = K.principled("iron", (0.05, 0.05, 0.06), 0.5, 0.6)
inside(bpy.context.object, IRON)
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.034, location=(lx, ly, lz + 0.4))
inside(bpy.context.object, K.principled("lamp-glass", (0.6, 0.6, 0.6), 0.2), K.emission("lamp-on", (1, 1, 1), 8.0))
lamps.append(((lx, ly, lz + 0.4), 0.03))

lights = [K.point("glow%d" % i, p) for i, (p, e) in enumerate(lamps)]

# --- the room's light ---------------------------------------------------------------------

K.world_colour((0.03, 0.035, 0.06), 1.0)
moon = K.sun("moon", (math.radians(55), 0, math.radians(-140)), colour=(0.65, 0.74, 1.0), angle=4)
bpy.ops.object.light_add(type="AREA", location=(-4.5, -1.2, 4.2))
window = bpy.context.object
window.data.shape = "RECTANGLE"
window.data.size, window.data.size_y = 2.2, 3.0
window.data.color = (0.7, 0.78, 1.0)
window.rotation_euler = (Vector((0, 0, CZ)) - window.location).to_track_quat("-Z", "Y").to_euler()

cam = K.camera((0, -7.4, 3.3), (0, 0, 1.0), lens=98)
scene.cycles.film_transparent_glass = True


def pass_base():
    K.use(0)
    K.world_colour((0.03, 0.035, 0.06), 1.0)
    moon.data.energy = 0.45
    window.data.energy = 160
    for o, (_p, e) in zip(lights, lamps):
        o.data.energy = 0.0


def pass_light():
    K.use(1)
    K.world_colour((0, 0, 0), 0.0)
    moon.data.energy = 0.0
    window.data.energy = 0.0
    for o, (_p, e) in zip(lights, lamps):
        o.data.energy = e * 14


pass_base()
K.render("base")
pass_light()
K.render("light")
K.use(2)
for o in lights:
    o.data.energy = 0.0
K.render("id", ids=True)
K.use(3)
K.render("shell", ids=True)

cx, cy, _ = K.screen((0, 0, CZ))
ex, ey, _ = K.screen((R, 0, CZ))
info = {"centre": [cx, cy], "radius": ex - cx}
with open(os.path.join(OUT, "globe.json"), "w") as f:
    json.dump(info, f, indent=1)
print("GLOBE3D DONE", info)
