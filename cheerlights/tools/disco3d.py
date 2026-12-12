"""Builds the disco scene in 3D in Blender and renders what tools/art_disco.py needs.

    blender -b -P tools/disco3d.py -- art3d/disco [--size 512] [--samples 96]

A dark club room seen from the dance floor's edge: brick walls, a beamed ceiling, a light-up
floor of square glass tiles, speaker stacks either side, a DJ booth at the back, a mirror
ball hanging top middle on a short chain, and two spotlights hung in the top corners that
shine at the ball through haze. Writes into OUT:

  base.png    the room in dim house light, the ball as a chrome sphere, spotlights off
  light.png   only the spotlights, on plain grey, through haze: their beams, the glow round
              the ball and its reflection of them (the light plane: the CheerLights colour)
  id.png      each floor tile a flat colour of its own, the ball and its chain too, all else
              black
  tile.png    each tile top glowing from below, brightest in the middle (the tiles' shading)
  wall.npy    the ball hidden and a point light at its centre, everything plain white: how
              much of the ball's light reaches each subpixel (float, linear)
  pos.npy     each subpixel's world position (x, y, z floats)
  disco3d.json  the camera, the ball, the spotlights' beam directions, the tiles

Everything is made from code with fixed seeds.
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit3d as K  # noqa: E402

OUT, SIZE, SAMPLES = K.args("art3d/disco")
rng = random.Random(7)
scene = K.reset()

BASE, LIGHT, ID, TILE, WALL, POS = range(6)

# --- the camera and where things go ------------------------------------------------------
LENS = 20.0
TH = 18.0 / LENS  # tan of half the field of view (square, 36 mm sensor)
cam = K.camera((0, -0.9, 1.5), (0, 9.0, 2.1), lens=LENS)


def at_screen(px, py, depth):
    # the world point at board pixel px, py, depth units along the view
    q = cam.matrix_world.to_quaternion()
    v = Vector(((px / 64.0 - 1.0) * TH * depth, (1.0 - py / 64.0) * TH * depth, -depth))
    return cam.matrix_world.translation + q @ v


BALL_DEPTH = 2.45
BALL = at_screen(64, 25, BALL_DEPTH)
R = 13.0 / 64.0 * TH * BALL_DEPTH  # 13 px
CEIL = BALL.z + R + 0.36  # a short chain
HW = 3.2  # half the room's width
BACK = 7.0  # the back wall
FRONT = -2.5  # the wall behind the camera
TILE_N = (7, 9)  # tiles across, deep
TILE_S = 0.6
FLOOR_X0 = -TILE_N[0] * TILE_S / 2
FLOOR_Y0 = 0.55

# --- materials ---------------------------------------------------------------------------


def node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def brick(name, c1, c2, mortar, u, v, scale=1.0, rough=0.9, bw=0.42, rh=0.16):
    # bricks laid along world axes u, v (0 x, 1 y, 2 z)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    com = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["XYZ"[u]], com.inputs["X"])
    nt.links.new(sep.outputs["XYZ"[v]], com.inputs["Y"])
    b = node(nt, "ShaderNodeTexBrick", Color1=(*c1, 1), Color2=(*c2, 1), Mortar=(*mortar, 1),
             Scale=scale, **{"Mortar Size": 0.018, "Brick Width": bw, "Row Height": rh, "Bias": 0.0})
    b.offset = 0.5
    nt.links.new(com.outputs["Vector"], b.inputs["Vector"])
    # a little grime so no two bricks match
    nz = node(nt, "ShaderNodeTexNoise", Scale=6.0, Detail=3.0)
    nt.links.new(com.outputs["Vector"], nz.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    K.socket(mul, "Factor_Float").default_value = 0.5
    nt.links.new(b.outputs["Color"], K.socket(mul, "A_Color"))
    nt.links.new(nz.outputs["Color"], K.socket(mul, "B_Color"))
    nt.links.new(K.socket(mul, "Result_Color", out=True), p.inputs["Base Color"])
    bump = node(nt, "ShaderNodeBump", Strength=0.6)
    nt.links.new(b.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m


def tile_glow(name):
    # a tile top lit from below: brightest in the middle, a little less at the edges
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    com = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], com.inputs["X"])
    nt.links.new(sep.outputs["Y"], com.inputs["Y"])
    g = nt.nodes.new("ShaderNodeTexGradient")
    g.gradient_type = "SPHERICAL"
    nt.links.new(com.outputs["Vector"], g.inputs["Vector"])
    mr = node(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 1.0, "To Min": 0.4, "To Max": 1.6})
    nt.links.new(g.outputs["Fac"], mr.inputs["Value"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(mr.outputs["Result"], e.inputs["Strength"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


# every subpixel's world position, (P - LO) / SPAN, written out as float EXR
LO = Vector((-5.0, -4.0, -1.0))
SPAN = 16.0


def position_mat():
    m = bpy.data.materials.new("pos")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = LO
    nt.links.new(geo.outputs["Position"], sub.inputs[0])
    sc = nt.nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    sc.inputs["Scale"].default_value = 1.0 / SPAN
    nt.links.new(sub.outputs["Vector"], sc.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = 1.0
    nt.links.new(sc.outputs["Vector"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def seen_only(m, glossy=False):
    # m as it is to camera rays (and glossy ones if asked), black to all others: so in the
    # light pass the ball's and the lenses' glow shows, but lights nothing in the room
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    shader = out.inputs["Surface"].links[0].from_socket
    lp = nt.nodes.new("ShaderNodeLightPath")
    fac = lp.outputs["Is Camera Ray"]
    if glossy:
        mx = nt.nodes.new("ShaderNodeMath")
        mx.operation = "MAXIMUM"
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
        nt.links.new(lp.outputs["Is Glossy Ray"], mx.inputs[1])
        fac = mx.outputs["Value"]
    dark = nt.nodes.new("ShaderNodeEmission")
    dark.inputs["Strength"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fac, mix.inputs["Fac"])
    nt.links.new(dark.outputs["Emission"], mix.inputs[1])
    nt.links.new(shader, mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


POSM = position_mat()
GREY = K.grey()
BLACK = K.black()
WHITE = K.principled("wall-white", (0.8, 0.8, 0.8), 1.0)
GLOW = tile_glow("tile-glow")


def put(obj, base, light=None, ident=None, tile=None):
    # an object's material in each pass: light grey, id/tile black unless given
    return K.add(obj, base, light or GREY, ident or BLACK, tile or BLACK, WHITE, POSM)


def box(name, lo, hi, *mats, bevel=0.0):
    c = [(lo[k] + hi[k]) / 2 for k in range(3)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object
    o.name = name
    o.scale = [hi[k] - lo[k] for k in range(3)]
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return put(o, *mats)


def quad(name, pts, *mats):
    # a flat four-cornered face in world coordinates (so Object coordinates are world ones)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return put(o, *mats)


def cylinder(name, a, b, r, *mats, verts=16):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return put(o, *mats)


# --- the room ------------------------------------------------------------------------------
brick_back = brick("brick-back", (0.085, 0.066, 0.092), (0.058, 0.050, 0.075), (0.016, 0.016, 0.022), 0, 2, 1.0)
brick_side = brick("brick-side", (0.080, 0.064, 0.088), (0.052, 0.046, 0.070), (0.015, 0.015, 0.020), 1, 2, 1.0)
ceiling = K.principled("ceiling", (0.022, 0.022, 0.030), 0.9)
beam_m = K.principled("beam", (0.016, 0.016, 0.022), 0.8)
floor_m = K.principled("floor", (0.020, 0.018, 0.022), 0.5)
skirt = K.principled("skirt", (0.012, 0.012, 0.016), 0.4, 0.5)

quad("back", [(-HW, BACK, 0), (HW, BACK, 0), (HW, BACK, CEIL), (-HW, BACK, CEIL)], brick_back)
quad("left", [(-HW, FRONT, 0), (-HW, BACK, 0), (-HW, BACK, CEIL), (-HW, FRONT, CEIL)], brick_side)
quad("right", [(HW, BACK, 0), (HW, FRONT, 0), (HW, FRONT, CEIL), (HW, BACK, CEIL)], brick_side)
quad("front", [(HW, FRONT, 0), (-HW, FRONT, 0), (-HW, FRONT, CEIL), (HW, FRONT, CEIL)], ceiling)
quad("ceiling", [(-HW, FRONT, CEIL), (HW, FRONT, CEIL), (HW, BACK, CEIL), (-HW, BACK, CEIL)], ceiling)
quad("floor", [(-HW, FRONT, 0), (HW, FRONT, 0), (HW, BACK, 0), (-HW, BACK, 0)], floor_m)
for y in (1.6, 3.6, 5.6):
    box("beam%.0f" % y, (-HW, y - 0.13, CEIL - 0.22), (HW, y + 0.13, CEIL), beam_m)
for s in (-1, 1):
    box("skirt%d" % s, (s * HW - 0.03, FRONT, 0), (s * HW + 0.03, BACK, 0.14), skirt)
box("skirt-back", (-HW, BACK - 0.03, 0), (HW, BACK + 0.03, 0.14), skirt)

# --- the dance floor: glass tiles in a dark frame, raised a little ----------------------
glass = K.principled("glass-tile", (0.020, 0.020, 0.026), 0.32, emit=(0.008, 0.009, 0.013), strength=1.0)
frame_m = K.principled("frame", (0.010, 0.010, 0.012), 0.35, 0.8)
fx1 = FLOOR_X0 + TILE_N[0] * TILE_S
fy1 = FLOOR_Y0 + TILE_N[1] * TILE_S
box("dancefloor", (FLOOR_X0 - 0.08, FLOOR_Y0 - 0.08, 0), (fx1 + 0.08, fy1 + 0.08, 0.035), frame_m)
tiles = []
GAP = 0.05
for j in range(TILE_N[1]):
    for i in range(TILE_N[0]):
        c = (70 + i * 24, 60 + j * 20, 150)
        idm = K.flat("id-t%d-%d" % (i, j), c)
        x0 = FLOOR_X0 + i * TILE_S + GAP / 2
        y0 = FLOOR_Y0 + j * TILE_S + GAP / 2
        box("tile%d_%d" % (i, j), (x0, y0, 0.02), (x0 + TILE_S - GAP, y0 + TILE_S - GAP, 0.05), glass, GREY, idm, GLOW)
        ctr = (x0 + (TILE_S - GAP) / 2, y0 + (TILE_S - GAP) / 2, 0.05)
        tiles.append({"i": i, "j": j, "id": c, "xy": K.screen(ctr)[:2]})

# --- speaker stacks either side, a DJ booth at the back ------------------------------------
cab = K.principled("cabinet", (0.035, 0.035, 0.040), 0.45)
cone = K.principled("cone", (0.010, 0.010, 0.012), 0.45)
rim = K.principled("rim", (0.35, 0.35, 0.38), 0.3, 1.0)
for s in (-1, 1):
    cx, cy = s * 2.62, 4.7
    for k, (h0, h1, big) in enumerate(((0.0, 1.0, True), (1.0, 1.75, False))):
        box("cab%d_%d" % (s, k), (cx - 0.38, cy - 0.3, h0), (cx + 0.38, cy + 0.3, h1 - 0.01), cab, bevel=0.015)
        face = cy - 0.305
        if big:
            for z in (h0 + 0.3, h0 + 0.72):
                cylinder("woof%d_%d_%.1f" % (s, k, z), (cx, face, z), (cx, face - 0.02, z), 0.19, rim)
                cylinder("cone%d_%d_%.1f" % (s, k, z), (cx, face - 0.01, z), (cx, face - 0.025, z), 0.16, cone)
        else:
            cylinder("mid%d_%.1f" % (s, h0), (cx, face, h0 + 0.42), (cx, face - 0.02, h0 + 0.42), 0.14, rim)
            cylinder("midc%d_%.1f" % (s, h0), (cx, face - 0.01, h0 + 0.42), (cx, face - 0.025, h0 + 0.42), 0.115, cone)
            box("horn%d" % s, (cx - 0.2, face - 0.02, h0 + 0.12), (cx + 0.2, face, h0 + 0.24), rim)
booth = K.principled("booth", (0.04, 0.036, 0.046), 0.5)
slat = K.principled("slat", (0.25, 0.25, 0.28), 0.3, 1.0)
box("booth", (-0.95, 6.15, 0), (0.95, 6.85, 1.05), booth, bevel=0.02)
box("booth-top", (-1.0, 6.1, 1.05), (1.0, 6.9, 1.1), slat)
for k in range(5):
    z = 0.2 + k * 0.17
    box("booth-slat%d" % k, (-0.9, 6.12, z), (0.9, 6.15, z + 0.05), slat)
deck = K.principled("deck", (0.03, 0.03, 0.035), 0.3, 0.6)
for s in (-1, 1):
    cylinder("deck%d" % s, (s * 0.5, 6.5, 1.1), (s * 0.5, 6.5, 1.13), 0.2, deck, verts=20)

# --- the mirror ball, its chain and motor -------------------------------------------------
chrome = K.principled("chrome", (0.85, 0.86, 0.90), 0.3, 1.0)
chrome_lit = seen_only(K.principled("chrome-lit", (0.9, 0.9, 0.9), 0.3, 1.0))
steel = K.principled("steel", (0.25, 0.25, 0.27), 0.35, 1.0)
ball_id = (255, 40, 40)
chain_id = (40, 255, 40)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=R, location=BALL)
ball = K.smooth(bpy.context.object)
ball.name = "ball"
put(ball, chrome, chrome_lit, K.flat("id-ball", ball_id))
chain = cylinder("chain", BALL + Vector((0, 0, R - 0.02)), (BALL.x, BALL.y, CEIL - 0.08), 0.014, steel,
                 GREY, K.flat("id-chain", chain_id))
motor = box("motor", (BALL.x - 0.09, BALL.y - 0.09, CEIL - 0.12), (BALL.x + 0.09, BALL.y + 0.09, CEIL), steel)

# --- two spotlights hung high in the top corners, aimed at the ball -----------------------
body_m = K.principled("spot-body", (0.02, 0.02, 0.022), 0.4, 0.6)
lens_base = K.principled("lens-off", (0.03, 0.03, 0.035), 0.45, emit=(0.02, 0.02, 0.025), strength=1.0)
lens_lit = seen_only(K.emission("lens-on", (1, 1, 1), 30.0), glossy=True)
spots = []
for s in (-1, 1):
    p = at_screen(64 + s * 53, 8, 2.05)
    d = (BALL - p).normalized()
    # the body: a short drum behind the lens, hung by a yoke and a rod from the ceiling
    back = p - d * 0.36
    cylinder("spot-body%d" % s, back, p, 0.13, body_m, verts=20)
    cylinder("spot-lens%d" % s, p - d * 0.01, p + d * 0.012, 0.105, lens_base, lens_lit, verts=20)
    mid = p - d * 0.18
    cylinder("spot-rod%d" % s, (mid.x, mid.y, mid.z + 0.13), (mid.x, mid.y, CEIL), 0.022, body_m)
    box("spot-yoke%d" % s, (mid.x - 0.17, mid.y - 0.03, mid.z + 0.12), (mid.x + 0.17, mid.y + 0.03, mid.z + 0.16), body_m)
    ld = bpy.data.lights.new("spot%d" % s, "SPOT")
    dist = (BALL - p).length
    ld.spot_size = 2 * math.atan(R * 0.92 / dist)
    ld.spot_blend = 0.35
    ld.shadow_soft_size = 0.05
    lo = bpy.data.objects.new("spot%d" % s, ld)
    lo.location = p + d * 0.03
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)
    spots.append({"obj": lo, "p": tuple(p), "d": tuple(d), "xy": K.screen(p)[:2]})

# haze, only for the light pass
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, (FRONT + BACK) / 2, CEIL / 2))
haze = bpy.context.object
haze.name = "haze"
haze.scale = (2 * HW - 0.02, BACK - FRONT - 0.02, CEIL - 0.02)
hm = bpy.data.materials.new("haze")
hm.use_nodes = True
hnt = hm.node_tree
hnt.nodes.remove(hnt.nodes["Principled BSDF"])
vol = node(hnt, "ShaderNodeVolumePrincipled", Density=0.18, Anisotropy=0.25)
hnt.links.new(vol.outputs["Volume"], hnt.nodes["Material Output"].inputs["Volume"])
haze.data.materials.append(hm)

# house lights for the base pass: a dim cool wash from above and a soft key on the ball
K.world_colour((0.010, 0.012, 0.024), 1.0)
wash = bpy.data.lights.new("wash", "AREA")
wash.shape = "RECTANGLE"
wash.size, wash.size_y = 3.0, 5.0
wash.color = (0.62, 0.68, 1.0)
wash_o = bpy.data.objects.new("wash", wash)
wash_o.location = (0, 3.5, CEIL - 0.25)
scene.collection.objects.link(wash_o)
key = bpy.data.lights.new("key", "AREA")
key.size = 1.2
key.color = (0.85, 0.88, 1.0)
key_o = bpy.data.objects.new("key", key)
key_o.location = (0.6, -1.6, 3.2)
key_o.rotation_euler = (BALL - key_o.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(key_o)
ball_lamp = K.point("ball-lamp", BALL, 0.0, 0.02)
# two cool uplights at the back wall's foot, for depth
ups = []
for s in (-1, 1):
    u = bpy.data.lights.new("up%d" % s, "SPOT")
    u.spot_size = math.radians(100)
    u.spot_blend = 0.8
    u.color = (0.6, 0.66, 1.0)
    uo = bpy.data.objects.new("up%d" % s, u)
    uo.location = (s * 1.9, BACK - 0.7, 0.1)
    uo.rotation_euler = (Vector((s * 2.0, BACK + 0.4, 3.0)) - uo.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(uo)
    ups.append(u)


def lights(wash_e=0.0, key_e=0.0, spot_e=0.0, lamp_e=0.0, world=0.0, up_e=0.0):
    wash.energy = wash_e
    for u in ups:
        u.energy = up_e
    key.energy = key_e
    for sp in spots:
        sp["obj"].data.energy = spot_e
    ball_lamp.data.energy = lamp_e
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = world


def render_float(name, samples, ids=False, channels=3):
    # OUT/<name>.npy: the render as linear floats, top row first, (SIZE, SIZE, channels)
    st = scene.render.image_settings
    st.file_format = "OPEN_EXR"
    st.color_depth = "32"
    st.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.samples = samples
    scene.cycles.use_denoising = not ids
    scene.cycles.pixel_filter_type = "BOX" if ids else "BLACKMAN_HARRIS"
    scene.cycles.filter_width = 0.01 if ids else 1.5
    path = os.path.join(OUT, name + ".exr")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    px = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(px)
    w, h = img.size
    a = px.reshape(h, w, 4)[::-1, :, :channels].copy()
    np.save(os.path.join(OUT, name + ".npy"), a)
    bpy.data.images.remove(img)
    os.remove(path)
    st.file_format = "PNG"
    st.color_depth = "8"
    st.color_mode = "RGBA"


haze.hide_render = True

# base: house lights, the spotlights off
K.use(BASE)
lights(wash_e=55.0, key_e=40.0, world=1.0, up_e=55.0)
K.render("base", transparent=False)

# light: only the spotlights, through haze
K.use(LIGHT)
haze.hide_render = False
lights(spot_e=420.0)
K.render("light", transparent=False)
haze.hide_render = True

# id and the tiles' glow: flat colours, one sample a pixel
lights()
K.use(ID)
K.render("id", ids=True, transparent=False)
K.use(TILE)
K.render("tile", ids=True, transparent=False)

# position of every subpixel
K.use(POS)
render_float("pos", 1, ids=True)

# wall: a point light at the ball's centre, the ball and chain hidden, all plain white
K.use(WALL)
ball.hide_render = chain.hide_render = True
lights(lamp_e=40.0)
render_float("wall", max(16, SAMPLES // 2), channels=1)
ball.hide_render = chain.hide_render = False

bx, by, bz = K.screen(BALL)
info = {
    "size": SIZE,
    "ball": {"c": tuple(BALL), "r": R, "xy": (bx, by), "r_px": 13.0, "id": ball_id},
    "chain_id": chain_id,
    "spots": [{"p": sp["p"], "d": sp["d"], "xy": sp["xy"]} for sp in spots],
    "tiles": tiles,
    "grid": TILE_N,
    "lo": tuple(LO),
    "span": SPAN,
    "camera": tuple(cam.matrix_world.translation),
}
with open(os.path.join(OUT, "disco3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("DISCO3D DONE ball at %.1f, %.1f r %.2f m; spots at %s" % (bx, by, R, [tuple(round(v) for v in sp["xy"]) for sp in spots]))
