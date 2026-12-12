"""The lighthouse scene in 3D: a white lighthouse and its keeper's cottage on a rocky headland
at night, in light sea mist, the moon low over the sea. Seen from out at sea.

    blender -b -P tools/lighthouse3d.py -- art3d/lighthouse [--size 512] [--samples 96]
                                            [--frames 96] [--dry] [--beam-only]

Renders into OUT (see kit3d.py for passes):
  base.png      moonlight in the mist; the lantern dark, the cottage's windows dark; the sky
                transparent, so tools/art_lighthouse.py can paint it there
  light.png     lit only by the lantern (its glazing and a light inside), all grey: the
                lantern's steady glow, in the mist too
  windows.png   lit only by the cottage's three windows, all grey, window k in channel k
                (red, green, blue): each window's light, apart
  beam_NN.png   the turning beam alone, all grey, at FRAMES angles round the turn: 16-bit,
                linear light, BEAM px square. Frame 0 points straight at the camera and the
                beam turns anticlockwise seen from above
and lighthouse.json (screen positions), rays.json (what each board pixel's centre sees: 0 sky,
1 sea, 2 land or rock, 3 lighthouse, 4 cottage, and where), shore.json (points along the
waterline). --dry only writes the json files.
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

OUT, SIZE, SAMPLES = K.args("art3d/lighthouse")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FRAMES = int(argv[argv.index("--frames") + 1]) if "--frames" in argv else 96
DRY = "--dry" in argv
BEAM_ONLY = "--beam-only" in argv
BEAM = 128  # the beam frames' size
scene = K.reset()
rng = random.Random(5)

GREY = K.grey()
CLEAR = bpy.data.materials.new("see-through")
CLEAR.use_nodes = True
_nt = CLEAR.node_tree
_nt.nodes.remove(_nt.nodes["Principled BSDF"])
_t = _nt.nodes.new("ShaderNodeBsdfTransparent")
_nt.links.new(_t.outputs["BSDF"], _nt.nodes["Material Output"].inputs["Surface"])

# passes: 0 base, 1 light (the lantern), 2 windows, 3 beam


def put(obj, base, light=None, windows=None, beam=None):
    light = light or GREY
    return K.add(obj, base, light, windows or GREY, beam or windows or GREY)


# --- the headland ---------------------------------------------------------------------------
# a height field: a rounded point of land reaching out into the sea, the coast running on off
# to the right behind it; cliffs round its edge, rocks at their foot, a grassy top

TOP = 12.0  # the headland's top above the sea
TX, TY = 0.0, 0.0  # the tower
HX, HY = 14.5, -1.0  # the cottage


def smin(a, b, k):
    h = max(0.0, min(1.0, 0.5 + 0.5 * (b - a) / k))
    return b + (a - b) * h - k * h * (1 - h)


def coast(x, y):
    # signed distance to the coast in metres, negative on land
    dx, dy = (x - 6) / 34.0, (y - 14) / 25.0
    e = (math.sqrt(dx * dx + dy * dy) - 1) * 25.0
    right = max(-14 + 0.22 * (x - 30) - y, 24 - x)
    sd = smin(e, right, 10.0)
    return sd + 4.0 * noise.fractal(Vector((x / 14.0, y / 14.0, 0.3)), 1.0, 2.0, 3)


def smooth01(a, b, v):
    t = max(0.0, min(1.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def height(x, y):
    inside = -coast(x, y)
    h = TOP * smooth01(-1.0, 9.0, inside) - 2.0
    rough = 1.0 - smooth01(7.0, 13.0, inside)
    h += (2.2 * rough + 0.35) * noise.fractal(Vector((x / 5.0, y / 5.0, 1.7)), 1.0, 2.0, 4)
    # flat ground for the tower and the cottage
    for cx, cy, r in ((TX, TY, 7.0), (HX, HY, 9.0)):
        d = math.hypot(x - cx, y - cy)
        if d < r * 1.6:
            k = smooth01(r * 1.6, r, d)
            h = h + (TOP - h) * k
    return h


X0, X1, Y0, Y1, STEP = -60, 100, -45, 80, 1.0
nx = int((X1 - X0) / STEP) + 1
ny = int((Y1 - Y0) / STEP) + 1
H = [[height(X0 + i * STEP, Y0 + j * STEP) for i in range(nx)] for j in range(ny)]
bm = bmesh.new()
verts = [[bm.verts.new((X0 + i * STEP, Y0 + j * STEP, H[j][i])) for i in range(nx)] for j in range(ny)]
for j in range(ny - 1):
    for i in range(nx - 1):
        if max(H[j][i], H[j][i + 1], H[j + 1][i], H[j + 1][i + 1]) > -1.9:
            bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
mesh = bpy.data.meshes.new("land")
bm.to_mesh(mesh)
bm.free()
land = bpy.data.objects.new("land", mesh)
scene.collection.objects.link(land)
K.smooth(land)
ROCK = K.snowy("rock", (0.035, 0.032, 0.03), (0.075, 0.068, 0.06), (0.03, 0.04, 0.018), bump=0.5, scale=1.2,
               up_from=0.72)
put(land, ROCK)

# the waterline: where the height field crosses the sea
shore = []
for j in range(ny):
    for i in range(nx):
        for di, dj in ((1, 0), (0, 1)):
            if i + di < nx and j + dj < ny:
                a, b = H[j][i], H[j + dj][i + di]
                if (a > 0) != (b > 0):
                    t = a / (a - b)
                    shore.append((X0 + (i + di * t) * STEP, Y0 + (j + dj * t) * STEP))

# rocks at the foot of the cliffs, on the side towards the sea and the camera
BOULDER = K.snowy("boulder", (0.03, 0.028, 0.027), (0.07, 0.064, 0.058), (0.05, 0.05, 0.05), bump=0.6, scale=2.0,
                  up_from=0.9)
tex = bpy.data.textures.new("lumps", "CLOUDS")
tex.noise_scale = 0.6
near = [p for p in shore if p[1] < 30 and -40 < p[0] < 70]
rng.shuffle(near)
for k, (sx, sy) in enumerate(near[:46]):
    # pushed out a little to sea
    gx = (coast(sx + 0.5, sy) - coast(sx - 0.5, sy))
    gy = (coast(sx, sy + 0.5) - coast(sx, sy - 0.5))
    g = math.hypot(gx, gy) or 1
    r = rng.uniform(0.8, 2.3)
    off = rng.uniform(0.0, 2.2)
    bx, by = sx + gx / g * off, sy + gy / g * off
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=(bx, by, rng.uniform(-0.5, 0.3) * r))
    b = bpy.context.object
    b.name = "boulder%d" % k
    b.scale = (rng.uniform(0.9, 1.5), rng.uniform(0.9, 1.5), rng.uniform(0.6, 1.0))
    b.rotation_euler = (0, 0, rng.uniform(0, math.tau))
    m = b.modifiers.new("lumps", "DISPLACE")
    m.texture = tex
    m.strength = r * 0.35
    K.smooth(b)
    put(b, BOULDER)
    for a in range(8):
        shore.append((bx + r * math.cos(a * math.tau / 8), by + r * math.sin(a * math.tau / 8)))

# --- the sea ------------------------------------------------------------------------------


def sea_material():
    m = bpy.data.materials.new("sea")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.003, 0.006, 0.009, 1)
    p.inputs["Roughness"].default_value = 0.1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.35, 0.9, 0.35)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = 6.0
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.35
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
sea = bpy.context.object
sea.name = "sea"
sea.scale = (4000, 4000, 1)
SEA_GREY = K.principled("sea-grey", (0.22, 0.22, 0.22), 0.35)
put(sea, sea_material(), SEA_GREY, SEA_GREY, SEA_GREY)

# --- the lighthouse -------------------------------------------------------------------------

GZ = TOP
TOWER_H = 21.0
WHITE = K.principled("whitewash", (0.62, 0.62, 0.6), 0.7)
RED = K.principled("red-band", (0.28, 0.03, 0.025), 0.6)
IRON = K.principled("iron", (0.02, 0.022, 0.025), 0.4, 0.7)
COPPER = K.principled("dome", (0.03, 0.05, 0.045), 0.35, 0.8)
DARK_GLASS = K.principled("dark-glass", (0.01, 0.012, 0.015), 0.08)


def lit_glass(strength):
    # glows, and lets the lamp's light through
    m = bpy.data.materials.new("lantern-on")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    t = nt.nodes.new("ShaderNodeBsdfTransparent")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = strength
    a = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(t.outputs["BSDF"], a.inputs[0])
    nt.links.new(e.outputs["Emission"], a.inputs[1])
    nt.links.new(a.outputs["Shader"], nt.nodes["Material Output"].inputs["Surface"])
    return m


LANTERN_ON = lit_glass(2.5)


def part(obj, base, light=None, windows=None, beam=None):
    obj.name = "tower-" + obj.name
    K.smooth(obj)
    return put(obj, base, light, windows, beam)


bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=3.3, radius2=2.35, depth=TOWER_H, location=(TX, TY, GZ + TOWER_H / 2 - 0.5))
part(bpy.context.object, WHITE)
# a red band under the gallery
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=2.52, radius2=2.37, depth=3.0, location=(TX, TY, GZ + TOWER_H - 2.0))
part(bpy.context.object, RED)
# a plinth
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=4.0, depth=1.4, location=(TX, TY, GZ + 0.2))
part(bpy.context.object, WHITE)
# the door and small windows up the tower, on the side towards the camera
cam_loc = Vector((-52.0, -150.0, 6.0))
to_cam = math.atan2(cam_loc.y - TY, cam_loc.x - TX)
for z, w, h in ((1.9, 1.1, 2.1), (8.0, 0.55, 0.9), (13.5, 0.5, 0.85)):
    r = 3.3 - (3.3 - 2.35) * (z / TOWER_H) + 0.02
    a = to_cam + (0.35 if z > 2 else 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(TX + r * math.cos(a), TY + r * math.sin(a), GZ + z))
    o = bpy.context.object
    o.scale = (0.25, w, h)
    o.rotation_euler = (0, 0, a)
    part(o, IRON if z < 2 else DARK_GLASS)
# the gallery and its rail
GAL = GZ + TOWER_H - 0.3
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=3.25, depth=0.45, location=(TX, TY, GAL))
part(bpy.context.object, IRON)
bpy.ops.mesh.primitive_torus_add(major_radius=3.15, minor_radius=0.06, major_segments=64, minor_segments=8, location=(TX, TY, GAL + 1.05))
part(bpy.context.object, IRON)
for k in range(20):
    a = k * math.tau / 20
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.04, depth=1.05, location=(TX + 3.15 * math.cos(a), TY + 3.15 * math.sin(a), GAL + 0.55))
    part(bpy.context.object, IRON)
# the lantern: a low wall, the glazing in a frame, a dome with a vent on top
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=2.0, depth=1.0, location=(TX, TY, GAL + 0.7))
part(bpy.context.object, IRON)
LAMP = Vector((TX, TY, GAL + 2.75))
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1.85, depth=3.0, location=(TX, TY, GAL + 2.7))
glazing = part(bpy.context.object, DARK_GLASS, LANTERN_ON, GREY, CLEAR)
for k in range(10):
    a = k * math.tau / 10 + 0.15
    bpy.ops.mesh.primitive_cube_add(size=1, location=(TX + 1.88 * math.cos(a), TY + 1.88 * math.sin(a), GAL + 2.7))
    o = bpy.context.object
    o.scale = (0.08, 0.08, 3.0)
    part(o, IRON)
bpy.ops.mesh.primitive_torus_add(major_radius=1.9, minor_radius=0.08, major_segments=48, minor_segments=6, location=(TX, TY, GAL + 4.2))
part(bpy.context.object, IRON)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=2.15, location=(TX, TY, GAL + 4.2))
dome = bpy.context.object
dome.scale = (1, 1, 0.62)
bm = bmesh.new()
bm.from_mesh(dome.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.01], context="VERTS")
bm.to_mesh(dome.data)
bm.free()
part(dome, COPPER)
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.35, location=(TX, TY, GAL + 5.75))
part(bpy.context.object, COPPER)
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.04, depth=1.4, location=(TX, TY, GAL + 6.6))
part(bpy.context.object, IRON)

# --- the keeper's cottage -------------------------------------------------------------------

CW, CD, CH = 12.0, 5.6, 3.8  # long, deep, to the eaves
turn = to_cam + math.pi / 2 - 0.55  # its front turned a little away, to show a gable end
WALL = K.principled("cottage-wall", (0.55, 0.55, 0.52), 0.85)
SLATE = K.principled("slate", (0.03, 0.035, 0.045), 0.45)
FRAME = K.principled("frame", (0.6, 0.6, 0.58), 0.6)
DOOR = K.principled("door", (0.05, 0.08, 0.12), 0.6)
WIN_ON = [K.emission("win-on-%d" % k, c, 8.0) for k, c in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1)))]
parts = []
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, CH / 2))
o = bpy.context.object
o.scale = (CW, CD, CH)
parts.append((o, (WALL,)))
bm = bmesh.new()
RH = 2.2
for sx in (-1, 1):
    bm.verts.new((sx * (CW / 2 + 0.25), -CD / 2 - 0.35, CH - 0.15))
    bm.verts.new((sx * (CW / 2 + 0.25), CD / 2 + 0.35, CH - 0.15))
    bm.verts.new((sx * (CW / 2 + 0.25), 0, CH + RH))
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
parts.append((roof, (SLATE,)))
# gables: the walls' triangles under the roof's ends
bm = bmesh.new()
for sx in (-1, 1):
    a = bm.verts.new((sx * CW / 2, -CD / 2, CH))
    b = bm.verts.new((sx * CW / 2, CD / 2, CH))
    c = bm.verts.new((sx * CW / 2, 0, CH + RH * 0.9))
    bm.faces.new((a, b, c))
m = bpy.data.meshes.new("gables")
bm.to_mesh(m)
bm.free()
gab = bpy.data.objects.new("gables", m)
scene.collection.objects.link(gab)
parts.append((gab, (WALL,)))
for sx in (-1, 1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(sx * (CW / 2 - 0.4), 0, CH + RH + 0.2))
    o = bpy.context.object
    o.scale = (0.7, 0.9, 1.6)
    parts.append((o, (WALL,)))
win_at = []
for k, wx in enumerate((-3.9, 1.0, 4.0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(wx, -CD / 2 - 0.03, 1.9))
    o = bpy.context.object
    o.scale = (1.85, 0.08, 2.05)
    parts.append((o, (FRAME,)))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(wx, -CD / 2 - 0.06, 1.9))
    o = bpy.context.object
    o.scale = (1.5, 0.08, 1.7)
    parts.append((o, (DARK_GLASS, GREY, WIN_ON[k], GREY)))
    win_at.append((wx, -CD / 2 - 0.6, 1.8))
bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.45, -CD / 2 - 0.04, 1.05))
o = bpy.context.object
o.scale = (1.0, 0.08, 2.1)
parts.append((o, (DOOR,)))
pivot = bpy.data.objects.new("cottage", None)
scene.collection.objects.link(pivot)
pivot.location = (HX, HY, TOP - 0.1)
pivot.rotation_euler = (0, 0, turn)
for o, mats in parts:
    o.name = "cottage-" + o.name
    o.parent = pivot
    put(o, *mats)
bpy.context.view_layer.update()
win_lights = []
for k, p in enumerate(win_at):
    c = [(1, 0, 0), (0, 1, 0), (0, 0, 1)][k]
    win_lights.append(K.point("win%d" % k, pivot.matrix_world @ Vector(p), 0.0, 0.3, c))

# --- camera, moon, mist -------------------------------------------------------------------

cam = K.camera(tuple(cam_loc), (-6.0, 0.0, 12.2), lens=85)
cam.data.clip_end = 20000.0  # the mist goes on past the default 1 km
q = cam.matrix_world.to_quaternion()
fwd, right, up = q @ Vector((0, 0, -1)), q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
SPAN = 36.0 / 85
win_screen = [K.screen(pivot.matrix_world @ Vector((wx, -CD / 2, 1.9)))[:2] for wx, _y, _z in win_at]


def ray(px, py):
    return (fwd + right * ((px / 128 - 0.5) * SPAN) + up * ((0.5 - py / 128) * SPAN)).normalized()


MOON_AT = (22.0, 17.0)
moon_dir = ray(*MOON_AT)
moon = K.sun("moon", (0, 0, 0), colour=(0.62, 0.72, 1.0), angle=1.0)
moon.rotation_euler = (-moon_dir).to_track_quat("-Z", "Y").to_euler()

# what each board pixel's centre sees
dg = bpy.context.evaluated_depsgraph_get()
rays = []
for py in range(128):
    for px in range(128):
        ok, loc, _n, _i, obj, _m = scene.ray_cast(dg, cam_loc, ray(px + 0.5, py + 0.5), distance=6000)
        if not ok:
            rays.append([0, 0, 0, 0])
            continue
        nm = obj.name
        c = 1 if nm == "sea" else 3 if nm.startswith("tower") else 4 if nm.startswith("cottage") else 2
        rays.append([c, round(loc.x, 2), round(loc.y, 2), round(loc.z, 2)])
with open(os.path.join(OUT, "rays.json"), "w") as f:
    json.dump(rays, f, separators=(",", ":"))
with open(os.path.join(OUT, "shore.json"), "w") as f:
    json.dump([(round(x, 2), round(y, 2)) for x, y in shore], f, separators=(",", ":"))

lx, ly, _ = K.screen(LAMP)
bx, by, _ = K.screen((TX, TY, GZ))
info = {"lamp": [lx, ly], "tower_foot": [bx, by], "moon": list(MOON_AT), "windows": win_screen,
        "frames": FRAMES, "beam": BEAM, "horizon": K.screen(cam_loc + Vector((fwd.x, fwd.y, 0)).normalized() * 5000)[1]}
with open(os.path.join(OUT, "lighthouse.json"), "w") as f:
    json.dump(info, f, indent=1)
print("info", info)
if DRY:
    print("LIGHTHOUSE3D DONE (dry)")
    sys.exit(0)

# the mist: a layer over the sea and a thicker one low down, each even and starting just in
# front of the camera (Principled Volume's density is looked up as an attribute, so Cycles
# ray-marches it and gives up on the long rays near the horizon; Volume Scatter doesn't)


def mist(name, density, top, inset):
    # boxes' faces must not meet: a ray through two at once enters only one
    vol = bpy.data.materials.new(name)
    vol.use_nodes = True
    nt = vol.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    pv = nt.nodes.new("ShaderNodeVolumeScatter")
    pv.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1)
    pv.inputs["Anisotropy"].default_value = 0.45
    pv.inputs["Density"].default_value = density
    nt.links.new(pv.outputs["Volume"], nt.nodes["Material Output"].inputs["Volume"])
    y0, y1, z0 = cam_loc.y + 8 + inset, 1100 - 30 * inset, -0.5 + 0.1 * inset
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, (y0 + y1) / 2, (top + z0) / 2))
    box = bpy.context.object
    box.name = name
    box.scale = (1800 - 60 * inset, y1 - y0, top - z0)
    put(box, vol, vol, vol, vol)


mist("mist", 0.0014, 65, 0)
mist("mist-low", 0.0018, 10.5, 3)

# the beam: a narrow spot, and a wide dim one a little outside the lantern that throws its
# light down on the gallery, the cottage, the rocks and the sea as it passes
beam = bpy.data.lights.new("beam", "SPOT")
beam.spot_size = math.radians(9)
beam.spot_blend = 0.5
beam.shadow_soft_size = 0.5
beam_o = bpy.data.objects.new("beam", beam)
scene.collection.objects.link(beam_o)
spill = bpy.data.lights.new("spill", "SPOT")
spill.spot_size = math.radians(50)
spill.spot_blend = 0.8
spill.shadow_soft_size = 1.0
spill_o = bpy.data.objects.new("spill", spill)
scene.collection.objects.link(spill_o)
glow = K.point("lantern", LAMP, 0.0, 1.2)
# a faint fill from the sky behind the camera, so the cliffs have some shape
fill = K.sun("fill", (0, 0, 0), colour=(0.6, 0.66, 0.85), angle=20)
fill.rotation_euler = (fwd + right * 0.5 + Vector((0, 0, -0.6))).to_track_quat("-Z", "Y").to_euler()

scene.cycles.max_bounces = 3
scene.cycles.volume_bounces = 0
scene.cycles.transparent_max_bounces = 8


def lights(moon_e=0.0, world=0.0, glow_e=0.0, win_e=0.0, beam_e=0.0, spill_e=0.0):
    moon.data.energy = moon_e
    K.world_colour((0.012, 0.016, 0.03), world)
    glow.data.energy = glow_e
    for o in win_lights:
        o.data.energy = win_e
    beam.energy = beam_e
    spill.energy = spill_e


if not BEAM_ONLY:
    K.use(0)
    lights(moon_e=0.55, world=1.0)
    fill.data.energy = 0.12
    K.render("base")
    fill.data.energy = 0.0
    K.use(1)
    lights(glow_e=6000)
    K.render("light")
    K.use(2)
    lights(win_e=60)
    K.render("windows")

# the beam's turn: 16-bit grey, linear, small
K.use(3)
lights(beam_e=2.5e6, spill_e=2.0e4)
scene.render.resolution_x = scene.render.resolution_y = BEAM
scene.render.image_settings.color_mode = "BW"
scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "Raw"
for k in range(FRAMES):
    a = to_cam + k * math.tau / FRAMES
    d = Vector((math.cos(a), math.sin(a), -0.044))
    beam_o.location = LAMP
    beam_o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    beam_o.scale = (1, 1.35, 1)  # taller than wide: it reaches down to the sea
    s = Vector((math.cos(a), math.sin(a), -1.5))
    spill_o.location = LAMP + Vector((math.cos(a), math.sin(a), 0)) * 2.6 + Vector((0, 0, 0.4))
    spill_o.rotation_euler = s.to_track_quat("-Z", "Y").to_euler()
    K.render("beam_%02d" % k, samples=max(16, SAMPLES // 3), transparent=False)
print("LIGHTHOUSE3D DONE", info)
