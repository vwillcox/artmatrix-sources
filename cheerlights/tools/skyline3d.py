"""The skyline scene in 3D: a city across a wide river at night, seen from the opposite bank a
little above the water. Towers of every kind, glass and stone, one or two with spires and
crowns; the tallest, a stepped stone landmark with a lantern and a spire, is floodlit.

    blender -b -P tools/skyline3d.py -- OUT [--size 512] [--samples 96]

Renders into OUT (see kit3d.py for passes):
  base.png       the city by night: the sky's glow, the moon, scattered dim windows, lamps
                 along the far quay, all reflected in the rippled river; the floodlights and
                 the lit crowns off
  light.png      lit only by the landmark's floodlights and its lantern, everything else
                 grey: the light plane (its reflection in the river included)
  id.png         the city red, the river blue, the moon yellow, the sky transparent
  crown_N.png    one for each of the three other lit crowns, only it lit, everything grey
  boat.png       a small river cruiser alone, everything else cut away
  skyline3d.json where the warning lights, their reflections, the boat and the horizon land
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit3d as K  # noqa: E402

OUT, SIZE, SAMPLES = K.args("art3d/skyline")
scene = K.reset()
rng = random.Random(5)

# units are about 10 m. The city's bank is y = 0, the river runs to the camera.
CAM = (0.0, -42.0, 1.2)
PITCH = math.radians(2.0)
LENS = 32.0
BOAT_Y = -26.0
QUAY_Z = 0.35

BASE, LIGHT, ID, CROWN, BOAT = 0, 1, 2, 3, 6  # CROWN + 0, 1, 2

# --- materials ---------------------------------------------------------------------------


def maths(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def combine(nt, x, y, z=0.0):
    n = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def mixrgb(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    nt.links.new(fac, K.socket(n, "Factor_Float"))
    for ident, v in (("A_Color", a), ("B_Color", b)):
        if isinstance(v, tuple):
            K.socket(n, ident).default_value = (*v, 1)
        else:
            nt.links.new(v, K.socket(n, ident))
    return K.socket(n, "Result_Color", out=True)


def facade(name, wall, pane, lit=0.1, floor=0.36, bay=0.3, rough=0.55, metal=0.0, glow=1.1, grey=False):
    # a wall with a grid of windows, a floor and a bay each; with grey, the light passes'
    # version (no lights, the panes darker than the wall). Otherwise a share lit of the
    # windows glow warm or cool white, whole floors more often than not, each building
    # its own pattern.
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    u = maths(nt, "DIVIDE", maths(nt, "ADD", sep.outputs["X"], sep.outputs["Y"]), bay)
    v = maths(nt, "DIVIDE", sep.outputs["Z"], floor)
    fu, fv = maths(nt, "FRACT", u), maths(nt, "FRACT", v)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sn = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sn.inputs["Vector"])
    side = maths(nt, "LESS_THAN", maths(nt, "ABSOLUTE", sn.outputs["Z"]), 0.5)
    mu = maths(nt, "MULTIPLY", maths(nt, "GREATER_THAN", fu, 0.2), maths(nt, "LESS_THAN", fu, 0.8))
    mv = maths(nt, "MULTIPLY", maths(nt, "GREATER_THAN", fv, 0.25), maths(nt, "LESS_THAN", fv, 0.8))
    mask = maths(nt, "MULTIPLY", maths(nt, "MULTIPLY", mu, mv), side)
    nt.links.new(mixrgb(nt, mask, wall, pane), p.inputs["Base Color"])
    if grey:
        return m
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    seed = maths(nt, "MULTIPLY", oi.outputs["Random"], 100.0)
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "4D"
    nt.links.new(combine(nt, maths(nt, "FLOOR", u), maths(nt, "FLOOR", v)), wn.inputs["Vector"])
    nt.links.new(seed, wn.inputs["W"])
    wf = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wf.noise_dimensions = "4D"
    nt.links.new(combine(nt, 0.0, maths(nt, "FLOOR", v)), wf.inputs["Vector"])
    nt.links.new(maths(nt, "ADD", seed, 7.0), wf.inputs["W"])
    busy = maths(nt, "LESS_THAN", wf.outputs["Value"], 0.3)
    prob = maths(nt, "MULTIPLY", maths(nt, "ADD", maths(nt, "MULTIPLY", busy, 1.0), 0.15), lit)
    on = maths(nt, "LESS_THAN", wn.outputs["Value"], prob)
    sc = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(wn.outputs["Color"], sc.inputs["Color"])
    warm = maths(nt, "GREATER_THAN", sc.outputs["Red"], 0.42)
    nt.links.new(mixrgb(nt, warm, (0.7, 0.8, 1.0), (1.0, 0.62, 0.3)), p.inputs["Emission Color"])
    s = maths(nt, "MULTIPLY", maths(nt, "MULTIPLY", on, mask), maths(nt, "ADD", sc.outputs["Green"], 0.3))
    nt.links.new(maths(nt, "MULTIPLY", s, glow), p.inputs["Emission Strength"])
    return m


def stripes(name, strength, n=7.0, axis="Z"):
    # emission in bands (louvres, a lit grille)
    m = K.emission(name, (1, 1, 1), strength)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    band = maths(nt, "GREATER_THAN", maths(nt, "FRACT", maths(nt, "MULTIPLY", sep.outputs[axis], n)), 0.35)
    em = [x for x in nt.nodes if x.type == "EMISSION"][0]
    nt.links.new(maths(nt, "MULTIPLY", maths(nt, "ADD", band, 0.25), strength), em.inputs["Strength"])
    return m


def water_mat():
    # dark, glossy water, its ripples long across the view so reflections run down in streaks
    m = K.principled("water", (0.004, 0.006, 0.01), 0.02, ior=1.33)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["IOR"].default_value = 1.33
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.5, 16.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.6
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.14
    b.inputs["Distance"].default_value = 0.02
    nt.links.new(nz.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def moon_mat():
    m = K.emission("moon", (1, 1, 1), 2.2)
    nt = m.node_tree
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.09
    nz.inputs["Detail"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[0].color = (0.62, 0.62, 0.6, 1)
    ramp.color_ramp.elements[1].position = 0.58
    ramp.color_ramp.elements[1].color = (1.0, 0.97, 0.9, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    em = [x for x in nt.nodes if x.type == "EMISSION"][0]
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    return m


ID_CITY = K.flat("id-city", (255, 0, 0))
ID_WATER = K.flat("id-water", (0, 0, 255))
ID_MOON = K.flat("id-moon", (255, 255, 0))
HOLD = K.holdout()
OFF = K.emission("off", (0, 0, 0), 0.0)
G_FAC = facade("g-facade", (0.5, 0.5, 0.5), (0.16, 0.16, 0.16), grey=True)
G_STONE = facade("g-stone", (0.62, 0.62, 0.62), (0.2, 0.2, 0.2), grey=True)
G_PLAIN = K.principled("g-plain", (0.5, 0.5, 0.5), 0.8)
WATER = water_mat()

GLASS = [facade("glass-blue", (0.03, 0.035, 0.04), (0.012, 0.02, 0.035), 0.09, bay=0.26, rough=0.18, metal=0.5),
         facade("glass-green", (0.035, 0.04, 0.04), (0.012, 0.03, 0.028), 0.08, bay=0.3, rough=0.2, metal=0.5),
         facade("glass-bronze", (0.04, 0.03, 0.022), (0.025, 0.018, 0.012), 0.1, bay=0.28, rough=0.22, metal=0.5),
         facade("glass-black", (0.02, 0.02, 0.022), (0.008, 0.009, 0.012), 0.07, bay=0.24, rough=0.15, metal=0.6)]
STONE = [facade("stone-beige", (0.16, 0.13, 0.1), (0.02, 0.018, 0.016), 0.13, floor=0.4, bay=0.36),
         facade("stone-grey", (0.11, 0.11, 0.11), (0.018, 0.018, 0.02), 0.11, floor=0.4, bay=0.34),
         facade("brick", (0.12, 0.05, 0.035), (0.02, 0.014, 0.012), 0.14, floor=0.38, bay=0.4)]
LANDMARK = facade("landmark", (0.17, 0.15, 0.13), (0.03, 0.028, 0.026), 0.06, floor=0.4, bay=0.34)
ROOF = K.principled("roof", (0.025, 0.025, 0.028), 0.6)
COPPER = K.principled("copper", (0.05, 0.08, 0.065), 0.5, 0.3)
METAL = K.principled("metal", (0.06, 0.06, 0.065), 0.35, 0.8)
QUAY = K.principled("quay", (0.07, 0.065, 0.06), 0.85)
GROUND = K.principled("ground", (0.03, 0.03, 0.032), 0.8)
LAMP_ON = K.emission("lamp-on", (1.0, 0.72, 0.4), 6.0)
TREE = K.principled("tree", (0.01, 0.018, 0.01), 0.9)


def passes(base, light=G_FAC, ident=ID_CITY, crowns=(None, None, None), boat=HOLD):
    # an object's material in each pass: base, light, id, the three crowns, the boat
    return [base, light, ident] + [c or light for c in crowns] + [boat]


# --- geometry ----------------------------------------------------------------------------

def mesh(name, b, loc=(0, 0, 0), rot=0.0, mats=None):
    me = bpy.data.meshes.new(name)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, rot)
    if mats:
        K.add(o, *mats)
    return o


def box(b, w, d, z0, z1, cx=0.0, cy=0.0, turn=0.0):
    m = Matrix.Translation((cx, cy, (z0 + z1) / 2)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((w, d, z1 - z0, 1))
    bmesh.ops.create_cube(b, size=1.0, matrix=m)


def cone(b, r0, r1, z0, z1, segs=16, cx=0.0, cy=0.0, turn=0.0):
    m = Matrix.Translation((cx, cy, (z0 + z1) / 2)) @ Matrix.Rotation(turn, 4, "Z")
    bmesh.ops.create_cone(b, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=z1 - z0, matrix=m)


def pyramid(b, w, z0, z1):
    cone(b, w / math.sqrt(2), 0.0, z0, z1, 4, turn=math.pi / 4)


def world(p, x, y, rot):
    c, s = math.cos(rot), math.sin(rot)
    return (x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c, p[2])


LIGHTS = []  # (object, pass, energy)


def spot(loc, aim, energy, pas, angle=100.0, blend=0.7, colour=(1, 1, 1)):
    ld = bpy.data.lights.new("spot", "SPOT")
    ld.spot_size = math.radians(angle)
    ld.spot_blend = blend
    ld.shadow_soft_size = 0.05
    ld.color = colour
    o = bpy.data.objects.new("spot", ld)
    o.location = loc
    o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)
    LIGHTS.append((o, pas, energy))


def point(loc, energy, pas, radius=0.05, colour=(1, 1, 1)):
    o = K.point("pt", loc, 0.0, radius, colour)
    LIGHTS.append((o, pas, energy))


cam = K.camera(CAM, (0.0, 0.0, CAM[2] + -CAM[1] * math.tan(PITCH)), lens=LENS)
cam.data.clip_end = 3000.0

KEYS = []  # the crowns that must stand clear against the sky: (x0, x1 on screen, top of body)
TOPS = []  # roofs that could carry a warning light: (screen y, world point)


def screen_box(x, y, rot, w, d, z0, z1):
    pts = [K.screen(world((sx * w / 2, sy * d / 2, z), x, y, rot)) for sx in (-1, 1) for sy in (-1, 1) for z in (z0, z1)]
    return min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts)


def clear(x, y, rot, w, d, h):
    # a tower may not stand in front of or behind a lit crown, nor across the moon
    x0, x1, top = screen_box(x, y, rot, w, d, 0, h)
    for kx0, kx1, ky in KEYS:
        if x1 > kx0 - 1.5 and x0 < kx1 + 1.5 and top < ky:
            return False
    return True


# --- the landmark: a stepped stone tower, a lantern, a spire ---------------------------------

LX, LY, LROT = -5.0, 10.0, 0.52
TIERS = ((3.4, 0.0, 10.5), (2.8, 10.5, 16.5), (2.2, 16.5, 21.0), (1.6, 21.0, 23.5))
b = bmesh.new()
for w, z0, z1 in TIERS:
    box(b, w, w, z0, z1)
for (w, z0, z1), (w2, _, _) in zip(TIERS[:3], TIERS[1:]):
    for sx in (-1, 1):  # pinnacles at the setbacks' corners
        for sy in (-1, 1):
            box(b, 0.28, 0.28, z1, z1 + 0.9, sx * (w2 / 2 + 0.12), sy * (w2 / 2 + 0.12))
mesh("landmark", b, (LX, LY, 0), LROT, passes(LANDMARK, G_STONE))
b = bmesh.new()
cone(b, 0.72, 0.72, 23.5, 25.0, 8)
mesh("lantern", b, (LX, LY, 0), LROT, passes(stripes("lantern-dim", 0.6, 5.0), K.emission("lantern-on", (1, 1, 1), 6.0)))
b = bmesh.new()
cone(b, 0.8, 0.45, 25.0, 25.6, 8)
cone(b, 0.22, 0.0, 25.6, 29.0, 8)
mesh("spire", b, (LX, LY, 0), LROT, passes(METAL, G_STONE))
for w, z0, z1 in TIERS:
    h = z1 - z0
    for n in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        at = (n[0] * (w / 2 + 0.7), n[1] * (w / 2 + 0.7), z0 + (QUAY_Z + 0.05 if z0 == 0 else 0.05))
        aim = (n[0] * w / 2, n[1] * w / 2, z0 + 0.72 * h)
        spot(world(at, LX, LY, LROT), world(aim, LX, LY, LROT), 30.0 * h * h, LIGHT, 110.0)
for k in range(4):
    a = LROT + math.pi / 4 + k * math.pi / 2
    spot((LX + 0.75 * math.cos(a), LY + 0.75 * math.sin(a), 25.7), (LX, LY, 28.0), 60.0, LIGHT, 40.0, 0.5)
x0, x1, _ = screen_box(LX, LY, LROT, 2.8, 2.8, 0, 29)
KEYS.append((x0, x1, K.screen((LX, LY, 10.5))[1] - 2))
TOPS.append((K.screen((LX, LY, 29.0))[1], (LX, LY, 29.05)))

# --- crown 0: an older stone tower under a copper pyramid, floodlit -------------------------

AX, AY, AROT = 9.5, 9.0, -0.35
b = bmesh.new()
box(b, 2.4, 2.4, 0.0, 15.5)
box(b, 2.0, 2.0, 15.5, 16.6)
mesh("crown0", b, (AX, AY, 0), AROT, passes(STONE[0], G_STONE))
b = bmesh.new()
pyramid(b, 2.15, 16.6, 19.6)
cone(b, 0.07, 0.0, 19.4, 20.8, 6)
mesh("crown0-roof", b, (AX, AY, 0), AROT, passes(COPPER, G_STONE))
b = bmesh.new()
box(b, 2.04, 2.04, 16.0, 16.3)
mesh("crown0-band", b, (AX, AY, 0), AROT, passes(STONE[0], G_STONE, crowns=(K.emission("band-on", (1, 1, 1), 5.0), None, None)))
for n in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    spot(world((n[0] * 1.7, n[1] * 1.7, 16.65), AX, AY, AROT), world((n[0] * 0.5, n[1] * 0.5, 18.3), AX, AY, AROT), 220.0, CROWN, 90.0)
x0, x1, _ = screen_box(AX, AY, AROT, 2.4, 2.4, 0, 21)
KEYS.append((x0, x1, K.screen((AX, AY, 15.5))[1] - 2))
TOPS.append((K.screen((AX, AY, 20.8))[1], (AX, AY, 20.85)))

# --- crown 1: a glass tower with a top sloping sideways, its louvred gable lit ----------------

BX, BY, BROT = -16.0, 7.0, 0.12
BW, BD, BH = 2.6, 1.9, 14.0
b = bmesh.new()
box(b, BW, BD, 0.0, BH)
mesh("crown1", b, (BX, BY, 0), BROT, passes(GLASS[0]))
lo, hi = BH + 0.5, BH + 3.6  # the slope: low on the left, high on the right
b = bmesh.new()
vs = [b.verts.new(p) for p in ((-BW / 2, -BD / 2, BH), (BW / 2, -BD / 2, BH), (BW / 2, BD / 2, BH), (-BW / 2, BD / 2, BH),
                                (-BW / 2, -BD / 2, lo), (BW / 2, -BD / 2, hi), (BW / 2, BD / 2, hi), (-BW / 2, BD / 2, lo))]
for f in ((1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
    b.faces.new([vs[i] for i in f])
mesh("crown1-wedge", b, (BX, BY, 0), BROT, passes(GLASS[0]))
b = bmesh.new()  # the gable facing the river: a grille of louvres
vs = [b.verts.new(p) for p in ((-BW / 2, -BD / 2, BH), (BW / 2, -BD / 2, BH), (BW / 2, -BD / 2, hi), (-BW / 2, -BD / 2, lo))]
b.faces.new(vs)
mesh("crown1-face", b, (BX, BY, 0), BROT, passes(METAL, G_PLAIN, crowns=(None, stripes("louvres", 3.0, 3.2, "X"), None)))
b = bmesh.new()  # a lit strip along the slope's edge
slope = math.atan2(hi - lo, BW)
m = Matrix.Translation((0, -BD / 2 + 0.05, (lo + hi) / 2 + 0.04)) @ Matrix.Rotation(-slope, 4, "Y") @ \
    Matrix.Diagonal((math.hypot(BW, hi - lo) + 0.1, BD * 0.3, 0.1, 1))
bmesh.ops.create_cube(b, size=1.0, matrix=m)
mesh("crown1-edge", b, (BX, BY, 0), BROT, passes(METAL, G_PLAIN, crowns=(None, K.emission("edge-on", (1, 1, 1), 8.0), None)))
x0, x1, _ = screen_box(BX, BY, BROT, BW, BD, 0, hi)
KEYS.append((x0, x1, K.screen((BX, BY, BH))[1] - 2))

# --- crown 2: a round glass tower, a cage of fins at the top lit from within ------------------

CX, CY = 18.5, 15.0
b = bmesh.new()
cone(b, 1.25, 1.25, 0.0, 18.0, 28)
mesh("crown2", b, (CX, CY, 0), 0.0, passes(GLASS[1]))
b = bmesh.new()
for k in range(16):  # alternately tall and short: a crown
    a = k * math.tau / 16
    box(b, 0.3, 0.12, 18.0, 21.2 if k % 2 else 20.0, 1.18 * math.cos(a), 1.18 * math.sin(a), a)
cone(b, 0.07, 0.0, 19.6, 23.0, 6)
mesh("crown2-fins", b, (CX, CY, 0), 0.0, passes(METAL, G_PLAIN))
b = bmesh.new()
cone(b, 0.6, 0.6, 18.0, 19.6, 16)
mesh("crown2-core", b, (CX, CY, 0), 0.0, passes(ROOF, G_PLAIN, crowns=(None, None, K.emission("core-on", (1, 1, 1), 6.0))))
b = bmesh.new()
cone(b, 1.29, 1.29, 17.75, 17.95, 28)
mesh("crown2-ring", b, (CX, CY, 0), 0.0, passes(METAL, G_PLAIN, crowns=(None, None, K.emission("ring-on", (1, 1, 1), 5.0))))
point((CX, CY, 20.3), 260.0, CROWN + 2, 0.3)
x0, x1, _ = screen_box(CX, CY, 0, 2.6, 2.6, 0, 23)
KEYS.append((x0, x1, K.screen((CX, CY, 18.0))[1] - 2))
TOPS.append((K.screen((CX, CY, 23.0))[1], (CX, CY, 23.05)))

# the moon's patch of sky
MOON_AT = (18.0, 10.0)
KEYS.append((MOON_AT[0] - 7, MOON_AT[0] + 7, MOON_AT[1] + 9))

# --- the rest of the city --------------------------------------------------------------------

FOOT = [(LX, LY, 2.6), (AX, AY, 1.9), (BX, BY, 1.8), (CX, CY, 1.6)]


def room(x, y, r):
    return all(math.hypot(x - fx, y - fy) > r + fr + 0.25 for fx, fy, fr in FOOT)


def tower(n, x, y, w, d, h, rot, kind):
    mat = rng.choice(GLASS if kind in ("glass", "round", "step") else STONE)
    b = bmesh.new()
    top = h
    if kind == "round":
        cone(b, w / 2, w / 2, 0, h, 24)
    elif kind == "step":  # a modern setback: a narrower block on top
        box(b, w, d, 0, h * 0.7)
        box(b, w * 0.7, d * 0.75, h * 0.7, h, w * 0.1, d * 0.06)
    elif kind == "stone":  # an older tower: setbacks
        box(b, w, d, 0, h * 0.62)
        box(b, w * 0.82, d * 0.82, h * 0.62, h * 0.86)
        box(b, w * 0.62, d * 0.62, h * 0.86, h)
    else:
        box(b, w, d, 0, h)
    mesh("t%d" % n, b, (x, y, 0), rot, passes(mat, G_STONE if mat in STONE else G_FAC))
    b = bmesh.new()  # the roof: plant rooms, a cornice, a pyramid cap, a spire or a mast
    roofk = rng.random()
    if kind == "stone" and roofk < 0.35:
        pyramid(b, w * 0.64, h, h + w * 0.45)
        top = h + w * 0.45
        if roofk < 0.18:
            cone(b, 0.06, 0.0, top - 0.1, top + 1.6, 6)
            top += 1.6
    elif kind == "round":
        cone(b, w / 2 + 0.04, w / 2 - 0.1, h, h + 0.25, 24)
    else:
        box(b, w * 0.5, d * 0.45, h, h + 0.5, w * 0.08)
        top = h + 0.5
        if rng.random() < 0.35:
            cone(b, 0.05, 0.03, top, top + 1.8, 6)
            top += 1.8
    mesh("r%d" % n, b, (x, y, 0), rot, passes(ROOF, G_PLAIN))
    TOPS.append((K.screen((x, y, top))[1], (x, y, top + 0.05)))
    FOOT.append((x, y, max(w, d) * 0.6))


n = 0
# the near blocks along the quay: low and mostly old
x = -36.0
while x < 36.0:
    w = rng.uniform(1.6, 3.4)
    d = rng.uniform(1.6, 2.6)
    y = rng.uniform(2.0, 3.6)
    h = rng.uniform(1.4, 4.6)
    if room(x + w / 2, y, max(w, d) * 0.5) and clear(x + w / 2, y, 0.0, w, d, h):
        kind = rng.choice(("flat", "stone", "flat", "glass"))
        tower(n, x + w / 2, y, w, d, h, rng.uniform(-0.05, 0.05), kind)
        n += 1
    x += w + rng.uniform(0.1, 0.8)
# the towers behind, middle then back
for count, (ylo, yhi), (hlo, hhi), spread in ((22, (5.0, 17.0), (5.0, 14.0), 30.0), (26, (17.0, 34.0), (8.0, 21.0), 44.0)):
    tries = 0
    made = 0
    while made < count and tries < 600:
        tries += 1
        x, y = rng.uniform(-spread, spread), rng.uniform(ylo, yhi)
        kind = rng.choice(("glass", "glass", "step", "round", "stone", "stone"))
        w = rng.uniform(1.5, 3.0) if kind != "round" else rng.uniform(1.6, 2.4)
        d = rng.uniform(1.4, 2.6) if kind != "round" else w
        h = rng.uniform(hlo, hhi)
        rot = rng.uniform(-0.5, 0.5)
        if not room(x, y, max(w, d) * 0.55) or not clear(x, y, rot, w, d, h + 2.0):
            continue
        tower(n, x, y, w, d, h, rot, kind)
        n += 1
        made += 1

# --- the quay, its lamps and trees, the ground, the river, the moon --------------------------

b = bmesh.new()
box(b, 240.0, 1.6, -0.6, QUAY_Z, 0.0, 0.8)
mesh("quay", b, mats=passes(QUAY, G_PLAIN))
b = bmesh.new()
box(b, 240.0, 120.0, QUAY_Z - 0.05, QUAY_Z, 0.0, 61.0)
mesh("ground", b, mats=passes(GROUND, G_PLAIN))
b = bmesh.new()
lamps = bmesh.new()
x = -44.0
while x < 44.0:
    box(b, 0.04, 0.04, QUAY_Z, QUAY_Z + 0.5, x, 0.35)
    cone(lamps, 0.07, 0.07, QUAY_Z + 0.48, QUAY_Z + 0.6, 8, x, 0.35)
    point((x, 0.1, QUAY_Z + 0.7), 1.0, BASE, 0.05, (1.0, 0.72, 0.42))
    x += 2.4
mesh("posts", b, mats=passes(METAL, G_PLAIN))
mesh("lamps", lamps, mats=passes(LAMP_ON, G_PLAIN))
b = bmesh.new()
x = -43.0
while x < 43.0:
    bmesh.ops.create_icosphere(b, subdivisions=2, radius=1.0,
                               matrix=Matrix.Translation((x + rng.uniform(-0.3, 0.3), 1.3, QUAY_Z + 0.75)) @ Matrix.Diagonal((0.55, 0.5, 0.6, 1)))
    box(b, 0.08, 0.08, QUAY_Z, QUAY_Z + 0.4, x, 1.3)
    x += 2.4
mesh("trees", b, mats=passes(TREE, G_PLAIN))

b = bmesh.new()
box(b, 400.0, 80.0, -0.01, 0.0, 0.0, -40.0)
mesh("water", b, mats=[WATER, WATER, ID_WATER, WATER, WATER, WATER, HOLD])

q = cam.matrix_world.to_3x3()
FPX = 128 * LENS / 36  # the focal length in board pixels
mdir = (q @ Vector(((MOON_AT[0] - 64) / FPX, (64 - MOON_AT[1]) / FPX, -1))).normalized()
MOON_R = 21.0
moon_at = Vector(CAM) + mdir * 1000.0
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=MOON_R, location=moon_at)
moon = K.smooth(bpy.context.object)
moon.visible_glossy = False  # its reflection would fall as a blur on the near water
K.add(moon, moon_mat(), OFF, ID_MOON, OFF, OFF, OFF, HOLD)

# --- the boat: a river cruiser, its cabin lit, only in its own pass -------------------------

boat_parts = []
b = bmesh.new()
L, BWD = 2.4, 0.42
vs = [b.verts.new(p) for p in ((-L / 2, -BWD / 2, -0.12), (L / 2 - 0.4, -BWD / 2, -0.12), (L / 2, 0, 0.0), (L / 2 - 0.4, BWD / 2, -0.12),
                                (-L / 2, BWD / 2, -0.12), (-L / 2, -BWD / 2, 0.22), (L / 2 - 0.4, -BWD / 2, 0.22),
                                (L / 2 + 0.08, 0, 0.26), (L / 2 - 0.4, BWD / 2, 0.22), (-L / 2, BWD / 2, 0.22))]
for f in ((0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9), (4, 3, 2, 1, 0), (5, 6, 7, 8, 9)):
    b.faces.new([vs[i] for i in f])
boat_parts.append(mesh("hull", b, (0, BOAT_Y, 0), 0.0, [OFF] * 6 + [K.principled("hull", (0.02, 0.025, 0.035), 0.4)]))
b = bmesh.new()
box(b, 0.07, 0.07, 0.22, 0.9, 0.72, 0.0)
box(b, 1.65, 0.4, 0.6, 0.64, -0.2, 0.0)
boat_parts.append(mesh("cabin-top", b, (0, BOAT_Y, 0), 0.0, [OFF] * 6 + [K.principled("white", (0.35, 0.36, 0.38), 0.5)]))
b = bmesh.new()
box(b, 1.55, 0.36, 0.22, 0.6, -0.2, 0.0)
CABIN = stripes("cabin-lit", 0.5, 7.0, "X")  # a row of warm windows in a dark side
cn = CABIN.node_tree
ce = [x for x in cn.nodes if x.type == "EMISSION"][0]
ce.inputs["Color"].default_value = (1.0, 0.6, 0.28, 1)
csep = [x for x in cn.nodes if x.type == "SEPRGB" or x.bl_idname == "ShaderNodeSeparateXYZ"][0]
row = maths(cn, "MULTIPLY", maths(cn, "GREATER_THAN", csep.outputs["Z"], 0.33), maths(cn, "LESS_THAN", csep.outputs["Z"], 0.5))
cn.links.new(maths(cn, "MULTIPLY", ce.inputs["Strength"].links[0].from_socket, row), ce.inputs["Strength"])
boat_parts.append(mesh("cabin", b, (0, BOAT_Y, 0), 0.0, [OFF] * 6 + [CABIN]))
b = bmesh.new()
cone(b, 0.05, 0.05, 0.9, 0.98, 8, 0.72, 0.0)
boat_parts.append(mesh("masthead", b, (0, BOAT_Y, 0), 0.0, [OFF] * 6 + [K.emission("masthead", (1, 1, 1), 30.0)]))

# --- lights and renders --------------------------------------------------------------------

moonlight = K.sun("moonlight", (0, 0, 0), 0.0, (0.6, 0.7, 1.0), 2.0)
moonlight.rotation_euler = (-mdir).to_track_quat("-Z", "Y").to_euler()
moonlight.visible_glossy = False  # no glint of it on the near water
LIGHTS.append((moonlight, BASE, 0.18))
fill = K.sun("fill", (0, 0, 0), 0.0, (0.55, 0.62, 0.95), 4.0)
fill.rotation_euler = Vector((0.3, 1.0, -0.35)).to_track_quat("-Z", "Y").to_euler()
LIGHTS.append((fill, BASE, 0.09))

wn = scene.world.node_tree
bg = wn.nodes["Background"]
tc = wn.nodes.new("ShaderNodeTexCoord")
sep = wn.nodes.new("ShaderNodeSeparateXYZ")
wn.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
ramp = wn.nodes.new("ShaderNodeValToRGB")
el = ramp.color_ramp.elements
el[0].position, el[0].color = 0.5, (0.06, 0.035, 0.03, 1)  # the city's glow at the horizon
el[1].position, el[1].color = 0.75, (0.0015, 0.0025, 0.009, 1)
e = el.new(0.535)
e.color = (0.022, 0.016, 0.026, 1)
e = el.new(0.58)
e.color = (0.006, 0.007, 0.018, 1)
mr = wn.nodes.new("ShaderNodeMapRange")  # direction z -1..1 to 0..1
mr.inputs["From Min"].default_value = -1.0
mr.inputs["From Max"].default_value = 1.0
wn.links.new(sep.outputs["Z"], mr.inputs["Value"])
wn.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
wn.links.new(ramp.outputs["Color"], bg.inputs["Color"])


def set_pass(k):
    K.use(k)
    for o, pas, e in LIGHTS:
        o.data.energy = e if pas == k or (k == BOAT and pas == BASE) else 0.0
    bg.inputs["Strength"].default_value = 1.0 if k in (BASE, BOAT) else 0.0
    for o in boat_parts:
        o.hide_render = k != BOAT


def border(bx):
    r = scene.render
    if bx is None:
        r.use_border = False
        return
    x0, y0, x1, y1 = bx
    r.use_border = True
    r.use_crop_to_border = False
    r.border_min_x, r.border_max_x = max(0.0, x0 / 128), min(1.0, x1 / 128)
    r.border_min_y, r.border_max_y = max(0.0, 1 - y1 / 128), min(1.0, 1 - y0 / 128)


set_pass(BASE)
K.render("base", transparent=False)
set_pass(LIGHT)
K.render("light")
set_pass(ID)
K.render("id", ids=True)
for k in range(3):
    set_pass(CROWN + k)
    K.render("crown_%d" % k, samples=max(16, SAMPLES // 2))
bpts = [K.screen((sx * 1.7, BOAT_Y + sy * 0.3, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (-0.15, 1.1)]
bbox = [min(p[0] for p in bpts) - 2, min(p[1] for p in bpts) - 2, max(p[0] for p in bpts) + 2, max(p[1] for p in bpts) + 2]
set_pass(BOAT)
border(bbox)
K.render("boat")
border(None)

# warning lights: the landmark's spire, crown 2's mast and the two highest other roofs that show
TOPS.sort()
warn = []
for sy, p in TOPS:
    if len(warn) >= 5:
        break
    a = K.screen(p)
    if K.seen(p, 0.12) < 0.5 or not 2 < a[0] < 126:
        continue
    r = K.screen((p[0], p[1], -p[2]))
    warn.append([a[0], a[1], r[0], r[1]])
info = {
    "horizon": K.screen((0.0, 5000.0, CAM[2]))[1],
    "bank": K.screen((0.0, 0.0, 0.0))[1],
    "warn": warn,
    "boat": {"box": bbox, "water": K.screen((0.0, BOAT_Y, 0.0))[1], "length": K.screen((1.5, BOAT_Y, 0))[0] - K.screen((-1.5, BOAT_Y, 0))[0]},
    "moon": K.screen(tuple(moon_at))[:2],
    "landmark": K.screen((LX, LY, 29.0))[:2],
    "keys": KEYS,
}
with open(os.path.join(OUT, "skyline3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("SKYLINE3D DONE", n, "towers", json.dumps(info))
