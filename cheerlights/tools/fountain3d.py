"""The fountain scene in 3D: a stone fountain in a cobbled town square at night. A round
basin with a carved rim, a column with two bowls, eight jets round the basin and one at
the top; old houses round the square, a few windows lit, lamps, the night sky.

    blender -b -P tools/fountain3d.py -- art3d/fountain [--size 512] [--samples 96]

Renders into OUT (see kit3d.py for passes):
  base.png    moonlight, the lamps and a few windows warm; the fountain's lights off; the
              sky transparent, so tools/art_fountain.py can paint the night sky there
  light.png   lit only by the lights under the water and round the jets (and the spray's
              glow on the rim and the cobbles), everything plain grey: the light plane
  depth.png   16-bit grey: how far each pixel is along the view, (d - D0) / (D1 - D0) in
              linear light, the water see-through; the sky white. The board hides droplets
              behind the rim, the column and the bowls with it
  id.png      the basin's water green, the lower bowl's blue, the upper bowl's red
and fountain3d.json: the camera, so the board can place its droplets in 3D, and the
fountain's sizes and jets.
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

OUT, SIZE, SAMPLES = K.args("art3d/fountain")
scene = K.reset()
rng = random.Random(5)

# --- the fountain's sizes (the board's droplets use these too) ------------------------------
R_IN, R_OUT, Z_RIM = 2.03, 2.4, 0.7  # the basin: inside, outside, the rim's top
ZW = 0.52  # the basin's water
R_LB, Z_LB, Z_LB_RIM = 0.93, 1.68, 1.74  # the lower bowl: its water, the lip
R_UB, Z_UB, Z_UB_RIM = 0.51, 2.5, 2.55  # the upper bowl
Z_TOP = 2.9  # the spout on top
RING_R, RING_N = 1.6, 8  # the jets round the basin
D0, D1 = 4.0, 40.0  # depth.png's range

GREEN, BLUE, RED = (0, 255, 0), (0, 0, 255), (255, 0, 0)
BLACK = K.black()
GREY = K.grey()
ID_POOL = K.flat("id-pool", GREEN)
ID_LOWER = K.flat("id-lower", BLUE)
ID_UPPER = K.flat("id-upper", RED)
LAMP_ON = K.emission("lamp-on", (1, 1, 1), 6.0)


def depth_mat():
    # view distance along the camera's axis, D0..D1 as 0..1, as emission
    m = bpy.data.materials.new("depth")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    cam = nt.nodes.new("ShaderNodeCameraData")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = D0
    mr.inputs["From Max"].default_value = D1
    mr.clamp = True
    nt.links.new(cam.outputs["View Z Depth"], mr.inputs["Value"])
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(mr.outputs["Result"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def see_through():
    m = bpy.data.materials.new("see-through")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    t = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(t.outputs["BSDF"], nt.nodes["Material Output"].inputs["Surface"])
    return m


DEPTH = depth_mat()
CLEAR = see_through()

# passes: 0 base, 1 light, 2 depth, 3 id


def thing(obj, base, light=None, ident=None, depth=None):
    return K.add(obj, base, light or GREY, depth or DEPTH, ident or BLACK)


def stone(name, low, high, scale=14.0, bump=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.8
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*low, 1)
    ramp.color_ramp.elements[1].color = (*high, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    nt.links.new(noise.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def cobbles():
    # setts: a Voronoi pattern, each stone its own shade, dark joints, a damp sheen
    m = bpy.data.materials.new("cobbles")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    edge = nt.nodes.new("ShaderNodeTexVoronoi")
    edge.feature = "DISTANCE_TO_EDGE"
    edge.inputs["Scale"].default_value = 3.2
    nt.links.new(tc.outputs["Object"], edge.inputs["Vector"])
    cell = nt.nodes.new("ShaderNodeTexVoronoi")
    cell.inputs["Scale"].default_value = 3.2
    nt.links.new(tc.outputs["Object"], cell.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(cell.outputs["Color"], sep.inputs["Color"])
    shade = nt.nodes.new("ShaderNodeValToRGB")
    shade.color_ramp.elements[0].color = (0.05, 0.05, 0.055, 1)
    shade.color_ramp.elements[1].color = (0.16, 0.145, 0.13, 1)
    nt.links.new(sep.outputs["Red"], shade.inputs["Fac"])
    joint = nt.nodes.new("ShaderNodeMapRange")
    joint.inputs["From Min"].default_value = 0.0
    joint.inputs["From Max"].default_value = 0.08
    nt.links.new(edge.outputs["Distance"], joint.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(joint.outputs["Result"], K.socket(mix, "Factor_Float"))
    K.socket(mix, "A_Color").default_value = (0.015, 0.015, 0.018, 1)
    nt.links.new(shade.outputs["Color"], K.socket(mix, "B_Color"))
    nt.links.new(K.socket(mix, "Result_Color", out=True), p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.42
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.5
    nt.links.new(joint.outputs["Result"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def mesh_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def lathe(name, prof, segs=128, lobes=0):
    # a surface of revolution round z: prof is (r, z, carve), carve the depth of lobes
    # (flutes, gadroons) cut round it there
    bm = bmesh.new()
    rings = []
    for r, z, c in prof:
        if r == 0:
            rings.append([bm.verts.new((0, 0, z))])
            continue
        ring = []
        for i in range(segs):
            a = i * math.tau / segs
            rr = r + (c * (abs(math.cos(lobes * a / 2)) - 0.5) * 2 if lobes and c else 0)
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for i in range(segs):
            i2 = (i + 1) % segs
            if len(A) == 1:
                bm.faces.new((A[0], B[i], B[i2]))
            elif len(B) == 1:
                bm.faces.new((A[i], A[i2], B[0]))
            else:
                bm.faces.new((A[i], A[i2], B[i2], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return K.smooth(mesh_obj(name, bm))


def disc(name, r, z, segs=96):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=segs, radius=r)
    for v in bm.verts:
        v.co.z = z
    return mesh_obj(name, bm)


def box(name, x0, x1, y0, y1, z0, z1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.name = name
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    return o


def extrude_y(name, poly, y0, y1):
    # a prism: poly is (x, z) points, from y0 back to y1
    bm = bmesh.new()
    f = [bm.verts.new((x, y0, z)) for x, z in poly]
    b = [bm.verts.new((x, y1, z)) for x, z in poly]
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], f[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm)


def extrude_x(name, poly, x0, x1):
    # a prism: poly is (y, z) points, from x0 to x1
    bm = bmesh.new()
    f = [bm.verts.new((x0, y, z)) for y, z in poly]
    b = [bm.verts.new((x1, y, z)) for y, z in poly]
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], f[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm)


# --- the square ------------------------------------------------------------------------------

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 8, 0))
ground = bpy.context.object
ground.scale = (70, 60, 1)
thing(ground, cobbles())

# --- the fountain ----------------------------------------------------------------------------

LIME = stone("limestone", (0.3, 0.28, 0.24), (0.46, 0.42, 0.35))
LIME_DARK = stone("limestone-dark", (0.2, 0.19, 0.17), (0.32, 0.3, 0.26), scale=20)
BRONZE = K.principled("bronze", (0.22, 0.14, 0.07), 0.35, 0.9)

# the basin: a plinth, a fluted wall, a rolled and moulded rim, the inside down to the floor
basin = lathe("basin", [
    (2.5, 0.0, 0), (2.5, 0.1, 0), (2.44, 0.13, 0), (2.38, 0.17, 0), (2.33, 0.2, 0),
    (2.33, 0.24, 0.035), (2.33, 0.52, 0.035), (2.33, 0.55, 0), (2.4, 0.58, 0), (2.44, 0.63, 0),
    (2.42, 0.68, 0), (2.33, Z_RIM, 0), (2.12, Z_RIM, 0), (2.06, 0.68, 0), (R_IN, 0.63, 0),
    (R_IN, 0.3, 0), (1.95, 0.14, 0), (0, 0.14, 0)], segs=192, lobes=36)
thing(basin, LIME)
# a bead round the rim's outer edge
bpy.ops.mesh.primitive_torus_add(major_radius=2.33, minor_radius=0.03, major_segments=192, minor_segments=10,
                                 location=(0, 0, 0.55))
thing(K.smooth(bpy.context.object), LIME_DARK)

WATER = K.principled("water", (0.004, 0.008, 0.012), 0.06)
WATER_LIT = K.principled("water-lit", (0.8, 0.8, 0.8), 0.9)
pool = disc("pool", R_IN + 0.01, ZW)
K.add(pool, WATER, WATER_LIT, CLEAR, ID_POOL)

# the column: a plinth in the water, a shaft, the lower bowl with gadroons underneath
column = lathe("column", [
    (0.62, 0.14, 0), (0.62, 0.62, 0), (0.56, 0.66, 0), (0.44, 0.7, 0), (0.36, 0.76, 0), (0.28, 0.86, 0),
    (0.22, 0.98, 0), (0.2, 1.1, 0), (0.19, 1.24, 0), (0.25, 1.28, 0), (0.25, 1.34, 0), (0.2, 1.37, 0)], segs=96)
thing(column, LIME)
lower = lathe("lower-bowl", [
    (0.2, 1.37, 0), (0.34, 1.42, 0.02), (0.56, 1.5, 0.035), (0.78, 1.6, 0.035), (0.95, 1.68, 0.02),
    (1.0, 1.72, 0), (0.99, Z_LB_RIM, 0), (0.96, 1.75, 0), (R_LB, 1.72, 0), (0.75, 1.6, 0), (0.3, 1.55, 0),
    (0, 1.55, 0)], segs=128, lobes=24)
thing(lower, LIME)
lower_water = disc("lower-water", R_LB + 0.01, Z_LB, 64)
K.add(lower_water, WATER, WATER_LIT, CLEAR, ID_LOWER)
upper = lathe("upper", [
    (0.17, 1.55, 0), (0.17, 1.62, 0), (0.13, 1.68, 0), (0.12, 1.84, 0), (0.18, 1.9, 0), (0.18, 1.97, 0),
    (0.12, 2.03, 0), (0.1, 2.25, 0), (0.15, 2.29, 0.015), (0.32, 2.35, 0.025), (0.48, 2.44, 0.02),
    (0.54, 2.5, 0), (0.54, Z_UB_RIM, 0), (0.52, 2.56, 0), (R_UB, 2.53, 0), (0.3, 2.44, 0), (0, 2.44, 0)],
    segs=96, lobes=16)
thing(upper, LIME)
upper_water = disc("upper-water", R_UB + 0.01, Z_UB, 48)
K.add(upper_water, WATER, WATER_LIT, CLEAR, ID_UPPER)
finial = lathe("finial", [
    (0.1, 2.44, 0), (0.12, 2.56, 0), (0.09, 2.62, 0), (0.07, 2.66, 0), (0.11, 2.72, 0), (0.12, 2.77, 0),
    (0.09, 2.83, 0), (0.05, 2.87, 0), (0.035, Z_TOP, 0), (0, Z_TOP, 0)], segs=48)
thing(finial, BRONZE)

# the jets round the basin: bronze nozzles in a ring of lamps just under the water
jets = []
GLASS = K.principled("lamp-glass", (0.08, 0.09, 0.1), 0.2)
for k in range(RING_N):
    a = (k + 0.5) * math.tau / RING_N
    x, y = RING_R * math.cos(a), RING_R * math.sin(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=0.14, location=(x, y, ZW + 0.03))
    thing(K.smooth(bpy.context.object), BRONZE)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.025, major_segments=24, minor_segments=6,
                                     location=(x, y, ZW + 0.005))
    thing(bpy.context.object, GLASS, LAMP_ON)
    jets.append((x, y, ZW + 0.1))

# --- the houses round the square --------------------------------------------------------------

WALLS = [stone("wall-%d" % i, tuple(v * 0.75 for v in c), c, scale=6.0, bump=0.1) for i, c in enumerate((
    (0.42, 0.36, 0.28), (0.36, 0.2, 0.15), (0.45, 0.42, 0.36), (0.26, 0.28, 0.3), (0.46, 0.36, 0.18),
    (0.33, 0.3, 0.26), (0.4, 0.28, 0.24)))]
SLATE = K.principled("slate", (0.035, 0.038, 0.045), 0.55)
TRIM = K.principled("trim", (0.5, 0.48, 0.43), 0.7)
DARK_GLASS = K.principled("dark-glass", (0.01, 0.012, 0.018), 0.15)
WARM = K.emission("window-warm", (1.0, 0.6, 0.28), 3.2)
WARM_DIM = K.emission("window-warm-dim", (1.0, 0.5, 0.22), 1.6)
DOOR = K.principled("door", (0.06, 0.035, 0.025), 0.6)
IRON = K.principled("iron", (0.03, 0.03, 0.035), 0.5, 0.6)
LANTERN = K.emission("lantern", (1.0, 0.72, 0.4), 9.0)
warm_lights = []  # base-pass lights: (location, energy, radius)


def window(x, y, z, w, h, lit):
    box("frame", x - w / 2 - 0.08, x + w / 2 + 0.08, y - 0.06, y + 0.02, z - 0.1, z + h + 0.1)
    thing(bpy.context.object, TRIM)
    box("glass", x - w / 2, x + w / 2, y - 0.08, y + 0.02, z, z + h)
    thing(bpy.context.object, (WARM if lit == 2 else WARM_DIM) if lit else DARK_GLASS)
    box("sill", x - w / 2 - 0.14, x + w / 2 + 0.14, y - 0.16, y, z - 0.16, z - 0.06)
    thing(bpy.context.object, TRIM)
    if lit:
        warm_lights.append(((x, y - 0.5, z + h * 0.5), 6.0 if lit == 2 else 3.0, 0.3))


def house(x0, x1, y, eaves, storeys, roof, wall, lit_p=0.16):
    w = x1 - x0
    body = box("house", x0, x1, y, y + 4, 0, eaves)
    thing(body, wall)
    # a cornice and string courses
    box("cornice", x0 - 0.12, x1 + 0.12, y - 0.22, y + 0.1, eaves - 0.22, eaves)
    thing(bpy.context.object, TRIM)
    ground_h = 2.8  # the ground floor's height
    floor_h = (eaves - ground_h - 0.3) / max(1, storeys - 1)
    for s in range(1, storeys):
        zc = ground_h + (s - 1) * floor_h
        box("course", x0 - 0.04, x1 + 0.04, y - 0.1, y + 0.1, zc - 0.12, zc)
        thing(bpy.context.object, TRIM)
    cols = max(2, int(w / 1.15))
    for s in range(storeys):
        if s == 0:
            # the ground floor: a door and a window or a shop window
            dx = x0 + w * (0.25 if rng.random() < 0.5 else 0.75)
            box("door", dx - 0.42, dx + 0.42, y - 0.08, y + 0.05, 0, 2.1)
            thing(bpy.context.object, DOOR)
            wx = x0 + x1 - dx
            window(wx, y, 0.75, 1.1, 1.4, 2 if rng.random() < 0.25 else 0)
            continue
        z = ground_h + (s - 1) * floor_h + 0.4
        h = floor_h - 0.85
        for c in range(cols):
            wx = x0 + w * (c + 0.5) / cols
            r = rng.random()
            window(wx, y, z, 0.78, h, 2 if r < lit_p * 0.5 else (1 if r < lit_p else 0))
    if roof == "pitch":
        rh = 1.7
        o = extrude_x("roof", [(y - 0.3, eaves), (y + 2.0, eaves + rh), (y + 4.3, eaves)], x0 - 0.1, x1 + 0.1)
        thing(o, SLATE)
        for cx in (x0 + w * 0.2, x1 - w * 0.18):
            box("chimney", cx - 0.25, cx + 0.25, y + 1.2, y + 1.8, eaves, eaves + rh + 0.8)
            thing(bpy.context.object, wall)
            box("pot", cx - 0.1, cx + 0.1, y + 1.4, y + 1.6, eaves + rh + 0.8, eaves + rh + 1.1)
            thing(bpy.context.object, IRON)
        # a dormer
        dx = (x0 + x1) / 2
        box("dormer", dx - 0.55, dx + 0.55, y + 0.4, y + 1.6, eaves, eaves + 1.25)
        thing(bpy.context.object, wall)
        o = extrude_x("dormer-roof", [(y + 0.3, eaves + 1.2), (y + 1.0, eaves + 1.6), (y + 1.7, eaves + 1.2)],
                      dx - 0.65, dx + 0.65)
        thing(o, SLATE)
        window(dx, y + 0.4, eaves + 0.25, 0.6, 0.75, 1 if rng.random() < 0.3 else 0)
    elif roof == "step":
        # a stepped gable facing the square
        steps = 5
        sh = 0.55
        for k in range(steps):
            inset = w * 0.5 * k / steps
            box("step", x0 + inset, x1 - inset, y, y + 4, eaves + k * sh, eaves + (k + 1) * sh)
            thing(bpy.context.object, wall)
            box("cap", x0 + inset - 0.06, x0 + inset + 0.3, y - 0.06, y + 4, eaves + (k + 1) * sh,
                eaves + (k + 1) * sh + 0.1)
            thing(bpy.context.object, TRIM)
            box("cap", x1 - inset - 0.3, x1 - inset + 0.06, y - 0.06, y + 4, eaves + (k + 1) * sh,
                eaves + (k + 1) * sh + 0.1)
            thing(bpy.context.object, TRIM)
        window((x0 + x1) / 2, y, eaves + 0.5, 0.6, 1.1, 1 if rng.random() < 0.5 else 0)
    else:
        # a plain gable with an overhanging roof
        rh = w * 0.42
        o = extrude_y("gable", [(x0, eaves), (x1, eaves), ((x0 + x1) / 2, eaves + rh)], y, y + 4)
        thing(o, wall)
        for side in (-1, 1):
            xa = x0 - 0.2 if side < 0 else x1 + 0.2
            o = extrude_y("roof", [(xa, eaves - 0.15), ((x0 + x1) / 2, eaves + rh + 0.12),
                                   ((x0 + x1) / 2, eaves + rh + 0.3), (xa, eaves + 0.03)], y - 0.25, y + 4)
            thing(o, SLATE)
        window((x0 + x1) / 2, y, eaves + 0.4, 0.55, 0.9, 1 if rng.random() < 0.5 else 0)


# eaves = ground floor + 2.1 a storey + 0.3
x = -12.4
row = [(3.4, 5.2, 2, "pitch"), (2.9, 7.3, 3, "step"), (3.2, 5.2, 2, "gable"), (3.6, 5.2, 2, "pitch"),
       (2.8, 7.3, 3, "step"), (3.3, 5.2, 2, "gable"), (3.5, 7.3, 3, "pitch"), (3.0, 5.2, 2, "step")]
for i, (w, eaves, storeys, roof) in enumerate(row):
    y = 18.0 + (0.35 if i % 2 else 0.0) + rng.uniform(-0.15, 0.15)
    house(x, x + w, y, eaves, storeys, roof, WALLS[i % len(WALLS)])
    x += w

# lamps: two on posts at the square's sides, lanterns on the houses


def lamppost(x, y):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.16, depth=0.5, location=(x, y, 0.25))
    thing(bpy.context.object, IRON)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.06, depth=3.4, location=(x, y, 2.0))
    thing(bpy.context.object, IRON)
    box("arm", x - 0.3, x + 0.3, y - 0.04, y + 0.04, 3.65, 3.72)
    thing(bpy.context.object, IRON)
    lantern(x, y, 3.95)


def lantern(x, y, z):
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.15, radius2=0.22, depth=0.42, location=(x, y, z))
    thing(bpy.context.object, LANTERN)
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.28, radius2=0.03, depth=0.22, location=(x, y, z + 0.32))
    thing(bpy.context.object, IRON)
    warm_lights.append(((x, y - 0.25, z), 70.0, 0.15))


lamppost(-4.7, 7.0)
lamppost(4.9, 7.6)
for lx, ly in ((-7.4, 17.85), (2.3, 17.85), (8.7, 18.2)):
    box("bracket", lx - 0.04, lx + 0.04, ly - 0.5, ly, 3.3, 3.38)
    thing(bpy.context.object, IRON)
    lantern(lx, ly - 0.5, 3.05)

warm = [K.point("warm%d" % i, p, 0.0, r, (1.0, 0.62, 0.32)) for i, (p, e, r) in enumerate(warm_lights)]

# --- the fountain's lights: under the water at each jet, round the column's foot, in the
# bowls, and the glow of the spray over everything near ------------------------------------------

cl = []  # (location, energy, radius)
for x, y, _z in jets:
    cl.append(((x, y, ZW + 0.12), 3.2, 0.05))
for k in range(5):
    a = -math.pi / 2 + k * math.tau / 5
    cl.append(((0.8 * math.cos(a), 0.8 * math.sin(a), ZW + 0.1), 2.6, 0.05))
for k in range(3):
    a = -math.pi / 2 + k * math.tau / 3
    cl.append(((0.5 * math.cos(a), 0.5 * math.sin(a), Z_LB + 0.08), 1.3, 0.04))
    cl.append(((0.28 * math.cos(a), 0.28 * math.sin(a), Z_UB + 0.07), 0.6, 0.03))
cl.append(((0, 0, 3.3), 320.0, 1.5))
cheer = [K.point("cheer%d" % i, p, 0.0, r) for i, (p, e, r) in enumerate(cl)]
# the spray's glow falls on the stone and the cobbles, not the water (which has its own)
gets = bpy.data.collections.new("glow-gets")
for o in scene.objects:
    if o.type == "MESH" and o.name not in ("pool", "lower-water", "upper-water"):
        gets.objects.link(o)
cheer[-1].light_linking.receiver_collection = gets

K.world_colour((0.02, 0.026, 0.05), 1.0)
moon = K.sun("moon", (0, 0, 0), 0.0, (0.62, 0.72, 1.0), angle=2)
moon.rotation_euler = Vector((0.35, -0.8, -0.5)).to_track_quat("-Z", "Y").to_euler()

K.camera((0, -9.0, 2.9), (0, 0, 2.0), lens=50)


def lights(base, light):
    for o, (_p, e, _r) in zip(warm, warm_lights):
        o.data.energy = e * base
    for o, (_p, e, _r) in zip(cheer, cl):
        o.data.energy = e * light
    moon.data.energy = 0.35 * base


K.use(0)
lights(1, 0)
K.world_colour((0.02, 0.026, 0.05), 1.0)
K.render("base")

K.use(1)
lights(0, 1)
K.world_colour((0, 0, 0), 0.0)
K.render("light")

# depth: 16-bit grey, the sky white (far)
K.use(2)
lights(0, 0)
K.world_colour((1, 1, 1), 1.0)
st = scene.render.image_settings
st.color_mode, st.color_depth = "BW", "16"
K.render("depth", ids=True, transparent=False)
st.color_mode, st.color_depth = "RGBA", "8"

K.use(3)
K.world_colour((0, 0, 0), 0.0)
K.render("id", ids=True)

# the camera for the board: world to view (rows: right, up, back), its place, and pixels a
# unit at a unit's distance
cam = K.CAM
rot = cam.matrix_world.to_3x3().transposed()
lens = cam.data.lens
F = 128 * lens / cam.data.sensor_width
test = Vector((1.3, -0.7, 2.2))
v = rot @ (test - cam.matrix_world.translation)
mine = (64 + F * v.x / -v.z, 64 - F * v.y / -v.z)
info = {
    "rot": [list(r) for r in rot], "cam": list(cam.matrix_world.translation), "F": F,
    "check": [list(mine), list(K.screen(test))[:2]],
    "D0": D0, "D1": D1, "ZW": ZW, "R_IN": R_IN, "R_OUT": R_OUT, "Z_RIM": Z_RIM,
    "R_LB": R_LB, "Z_LB": Z_LB, "Z_LB_RIM": Z_LB_RIM, "R_UB": R_UB, "Z_UB": Z_UB, "Z_UB_RIM": Z_UB_RIM,
    "Z_TOP": Z_TOP, "R_COL": 0.62, "jets": jets, "lamps": [list(K.screen(p))[:2] for p, e, r in warm_lights if e > 50],
    "centre": list(K.screen((0, 0, ZW)))[:2],
}
with open(os.path.join(OUT, "fountain3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("FOUNTAIN3D DONE", info["check"])
