"""Builds the stained-glass scene in 3D in Blender: inside a dim stone chapel at night, a tall
pointed gothic window of two lancets under a round light, with moonlight streaming through
it in shafts through dusty air onto the flagstones and a pillar. A stand of candles burns
to the left. Renders what art_stained.py needs.

    blender -b -P tools/stained3d.py -- OUT [--size 512] [--samples 96] [--quick] [--look]

Writes into OUT:
  base.png        the chapel by a dim cool fill, the glass dark, the candles out
  light.png       lit only by the candles (in dusty air), everything grey: the light plane
  id.png          each pane of glass a flat colour of its own, all else black
  pane_NN.png     one for each pane: only that pane lets the moon in and glows, everything
                  grey, rendered in a box round its light: the glass, its shaft through the
                  dust and the patch it throws on the floor or the pillar (--quick: only the first)
  stained3d.json  where each pane, its light and each candle flame land on the screen
  (--look: only look.png, everything lit in white at once, to judge the composition)

Everything is made from code: ashlar walls with a string course and plinth, a splayed
pointed window opening cut through the wall, plate tracery with two lancets of five panes
and a round light of four, lead cames, a round pillar on a plinth with a capital and an arch
to the wall, flagstones, and an iron stand of candles in two tiers.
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

OUT, SIZE, SAMPLES = K.args("art3d/stained")
QUICK = "--quick" in sys.argv
LOOK = "--look" in sys.argv
rng = random.Random(5)
scene = K.reset()
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 1
scene.cycles.transmission_bounces = 2
scene.cycles.volume_bounces = 0
scene.cycles.transparent_max_bounces = 8

XW = -1.4  # the window's middle
YG = 0.3  # the glass, in from the wall's inside face at y = 0
WT = 0.45  # the wall's thickness
WG = 2.0  # the opening's width at the glass
SILL = 2.6
SPRING = 5.7
LW = 0.84  # each lancet's width
LSILL = 2.65
LSPRING = 5.29
ROSE = (XW, 6.65)
ROSE_R = 0.52
MOON = Vector((0.615, -0.354, -0.707)).normalized()  # the way the moonlight goes, into the room
PILLAR = (XW + 4.45, -2.0)
PILLAR_R = 0.42
STAND = (XW - 2.2, -2.2)


# --- materials ---------------------------------------------------------------------------

def stone(name, axes, c1, c2, mortar, bw, rh, msize=0.022, bump=0.35, rough=0.88):
    # dressed stone in courses: blocks bw x rh (m) in the plane of axes, each a shade between
    # c1 and c2, weathered by noise, the joints sunk
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, a in enumerate(axes):
        nt.links.new(sep.outputs[a.upper()], comb.inputs[i])
    br = nt.nodes.new("ShaderNodeTexBrick")
    nt.links.new(comb.outputs["Vector"], br.inputs["Vector"])
    br.inputs["Color1"].default_value = (*c1, 1)
    br.inputs["Color2"].default_value = (*c2, 1)
    br.inputs["Mortar"].default_value = (*mortar, 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = msize
    br.inputs["Mortar Smooth"].default_value = 0.3
    br.inputs["Brick Width"].default_value = bw
    br.inputs["Row Height"].default_value = rh
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.5
    noise.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    rng_ = nt.nodes.new("ShaderNodeMapRange")
    rng_.inputs["From Min"].default_value = 0.3
    rng_.inputs["From Max"].default_value = 0.7
    rng_.inputs["To Min"].default_value = 0.7
    rng_.inputs["To Max"].default_value = 1.2
    nt.links.new(noise.outputs["Fac"], rng_.inputs["Value"])
    sc = nt.nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    nt.links.new(br.outputs["Color"], sc.inputs[0])
    nt.links.new(rng_.outputs["Result"], K.socket(sc, "Scale"))
    nt.links.new(sc.outputs["Vector"], p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.invert = True
    b.inputs["Strength"].default_value = bump
    b.inputs["Distance"].default_value = 0.02
    nt.links.new(br.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def pair(name, axes, c1, c2, mortar, bw, rh, **kw):
    # the stone in its colours (base) and in greys (the light passes), the same pattern
    g = 0.46
    return (stone(name, axes, c1, c2, mortar, bw, rh, **kw),
            stone("g-" + name, axes, (g * 0.85,) * 3, (g * 1.1,) * 3, (g * 0.45,) * 3, bw, rh, **kw))


WALL, G_WALL = pair("wall", "xz", (0.15, 0.14, 0.125), (0.2, 0.185, 0.16), (0.1, 0.094, 0.085), 0.92, 0.46)
SIDE, G_SIDE = pair("side", "yz", (0.15, 0.14, 0.125), (0.2, 0.185, 0.16), (0.1, 0.094, 0.085), 0.92, 0.46)
FLOOR, G_FLOOR = pair("floor", "xy", (0.13, 0.125, 0.12), (0.19, 0.18, 0.165), (0.05, 0.05, 0.05), 0.95, 0.78,
                      msize=0.03, bump=0.5)
DRUM, G_DRUM = pair("drum", "xz", (0.17, 0.16, 0.14), (0.21, 0.195, 0.17), (0.08, 0.075, 0.07), 9.0, 0.44)
DRESSED = K.principled("dressed", (0.2, 0.19, 0.17), 0.8)
G_DRESSED = K.principled("g-dressed", (0.5, 0.5, 0.5), 0.8)
IRON = K.principled("iron", (0.02, 0.02, 0.022), 0.45, 0.8)
G_IRON = K.principled("g-iron", (0.12, 0.12, 0.12), 0.45, 0.6)
WAX = K.principled("wax", (0.62, 0.58, 0.48), 0.5)
G_WAX = K.principled("g-wax", (0.75, 0.75, 0.75), 0.5)
WICK = K.principled("wick", (0.03, 0.025, 0.02), 0.9)
FLAME = K.emission("flame", (1, 1, 1), 40.0)
LEAD = K.principled("lead", (0.03, 0.03, 0.035), 0.5, 0.5)
GLASS_DARK = K.principled("glass-dark", (0.012, 0.014, 0.02), 0.12)
G_GLASS = K.principled("g-glass", (0.02, 0.02, 0.02), 0.3)
BLACK = K.black()


def glass_on(name):
    # a pane lit from behind: to the eye it glows, mottled by its pieces of glass and the
    # lead between them; to the light it is clear, with the same pattern in it
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    cells = nt.nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 3.4
    nt.links.new(tc.outputs["Object"], cells.inputs["Vector"])
    edge = nt.nodes.new("ShaderNodeTexVoronoi")
    edge.feature = "DISTANCE_TO_EDGE"
    edge.inputs["Scale"].default_value = 3.4
    nt.links.new(tc.outputs["Object"], edge.inputs["Vector"])
    sepc = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(cells.outputs["Color"], sepc.inputs["Color"])
    shade = nt.nodes.new("ShaderNodeMapRange")
    shade.inputs["To Min"].default_value = 0.55
    shade.inputs["To Max"].default_value = 1.0
    nt.links.new(sepc.outputs["Red"], shade.inputs["Value"])
    line = nt.nodes.new("ShaderNodeMapRange")
    line.inputs["From Min"].default_value = 0.0
    line.inputs["From Max"].default_value = 0.06
    line.inputs["To Min"].default_value = 0.15
    line.inputs["To Max"].default_value = 1.0
    nt.links.new(edge.outputs["Distance"], line.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(shade.outputs["Result"], mul.inputs[0])
    nt.links.new(line.outputs["Result"], mul.inputs[1])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.2
    nt.links.new(mul.outputs["Value"], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(mul.outputs["Value"], tr.inputs["Color"])
    # glowing only to the eye, so it lights nothing itself: the moon does that
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], nt.nodes["Material Output"].inputs["Surface"])
    for host in (m, getattr(m, "cycles", None)):
        if host is not None and hasattr(host, "emission_sampling"):
            host.emission_sampling = "NONE"
    return m


GLASS_ON = glass_on("glass-on")

# --- building in groups: everything with the same materials is one mesh ---------------------
# materials by pass: 0 base, 1 light (candles), 2 id, 3 pane

GROUPS = {}


def group(key, base, light, ident=BLACK, pane=None, bevel=0.0):
    GROUPS[key] = [bmesh.new(), (base, light, ident, pane or light), bevel]


def bm(key):
    return GROUPS[key][0]


def mat4(c, s=(1, 1, 1), rot=None):
    m = Matrix.Translation(Vector(c))
    if rot is not None:
        m = m @ rot
    return m @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))


def cube(key, x0, x1, y0, y1, z0, z1, rot=None):
    bmesh.ops.create_cube(bm(key), size=1.0,
                          matrix=mat4(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), rot))


def cyl(key, x, y, z0, z1, r0, r1=None, segs=24, rot=None):
    bmesh.ops.create_cone(bm(key), cap_ends=True, cap_tris=False, segments=segs, radius1=r0,
                          radius2=r0 if r1 is None else r1, depth=z1 - z0,
                          matrix=mat4((x, y, (z0 + z1) / 2), (1, 1, 1), rot))


def build(key):
    b, mats, bevel = GROUPS.pop(key)
    me = bpy.data.meshes.new(key)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(key, me)
    scene.collection.objects.link(o)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
    K.add(o, *mats)
    return o


def mesh_obj(name, b):
    me = bpy.data.meshes.new(name)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


# --- outlines (x, z) and solids from them ----------------------------------------------------

def arch(xc, w, zb, zs, n=14):
    # a pointed (equilateral) arch, anticlockwise from the bottom left: straight sides from zb
    # up to the springing zs, then two arcs of radius w meeting at the apex
    x0, x1 = xc - w / 2, xc + w / 2
    pts = [(x0, zb), (x1, zb)]
    for i in range(n + 1):
        a = math.radians(60) * i / n
        pts.append((x0 + w * math.cos(a), zs + w * math.sin(a)))
    for i in range(1, n + 1):
        a = math.radians(120) + math.radians(60) * i / n
        pts.append((x1 + w * math.cos(a), zs + w * math.sin(a)))
    return pts


def circle(xc, zc, r, n=40, a0=0.0, a1=math.tau):
    return [(xc + r * math.cos(a0 + (a1 - a0) * i / n), zc + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n)]


def loft(b, rings):
    # a closed solid through rings of (y, [(x, z)...]), all the same length
    vs = [[b.verts.new((x, y, z)) for x, z in pts] for y, pts in rings]
    n = len(vs[0])
    b.faces.new(vs[0])
    b.faces.new(list(reversed(vs[-1])))
    for a, c in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            b.faces.new((a[i], a[j], c[j], c[i]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)


def cut(obj, cutter):
    cutter.hide_render = True
    cutter.hide_viewport = True
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter


# --- the window wall, cut through by the splayed opening -------------------------------------

b = bmesh.new()
bmesh.ops.create_cube(b, size=1.0, matrix=mat4((0, WT / 2, 6), (18, WT, 12)))
wall = mesh_obj("wall", b)
K.add(wall, WALL, G_WALL, BLACK, G_WALL)
b = bmesh.new()
# splayed in, to the right and down (a sloping sill) the way the moonlight goes, and a
# little out, so the stone hides none of the glass from it
loft(b, [(-0.1, arch(XW + 0.45, WG + 1.35, SILL - 1.05, SPRING - 0.25)), (0.0, arch(XW + 0.45, WG + 1.3, SILL - 1.0, SPRING - 0.25)),
         (YG, arch(XW, WG, SILL, SPRING)), (WT + 0.1, arch(XW - 0.35, WG + 0.5, SILL - 0.3, SPRING + 0.1))])
cut(wall, mesh_obj("opening", b))

# plate tracery: a slab of stone across the opening at the glass, with the two lancets and
# the round light cut through it
b = bmesh.new()
bmesh.ops.create_cube(b, size=1.0, matrix=mat4((XW, YG, 5.05), (WG + 0.4, 0.12, 5.1)))
plate = mesh_obj("tracery", b)
K.add(plate, WALL, G_WALL, BLACK, G_WALL)
b = bmesh.new()
LANCETS = [XW - 0.08 - LW / 2, XW + 0.08 + LW / 2]
for xc in LANCETS:
    loft(b, [(YG - 0.3, arch(xc, LW, LSILL, LSPRING)), (YG + 0.3, arch(xc, LW, LSILL, LSPRING))])
loft(b, [(YG - 0.3, circle(*ROSE, ROSE_R)), (YG + 0.3, circle(*ROSE, ROSE_R))])
cut(plate, mesh_obj("lights", b))

# the panes: each lancet four below and its pointed head, the round light in quarters; each
# reaches a little into the stone round it, so no light gets past its edge
E = 0.03
PANES = []


def pane(pts):
    n = len(PANES)
    b = bmesh.new()
    b.faces.new([b.verts.new((x, YG, z)) for x, z in pts])
    o = mesh_obj("pane%d" % n, b)
    ident = (30 + n * 14, 220, 70)
    K.add(o, GLASS_DARK, G_GLASS, K.flat("id-p%d" % n, ident), G_GLASS)
    o.visible_shadow = True
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    PANES.append({"obj": o, "id": ident, "pts": pts, "mid": (cx, YG, cz)})


ROWS = [LSILL + (LSPRING - LSILL) * k / 4 for k in range(5)]
for xc in LANCETS:
    x0, x1 = xc - LW / 2 - E, xc + LW / 2 + E
    for k in range(4):
        pane([(x0, ROWS[k] - (E if k == 0 else 0)), (x1, ROWS[k] - (E if k == 0 else 0)), (x1, ROWS[k + 1]), (x0, ROWS[k + 1])])
    pane(arch(xc, LW + 2 * E, LSPRING, LSPRING)[2:])
for q in range(4):
    a0 = math.pi / 4 + q * math.pi / 2
    pane([ROSE] + circle(*ROSE, ROSE_R + E, 10, a0, a0 + math.pi / 2) + [(ROSE[0] + (ROSE_R + E) * math.cos(a0 + math.pi / 2),
                                                                         ROSE[1] + (ROSE_R + E) * math.sin(a0 + math.pi / 2))])

group("lead", LEAD, G_IRON, BLACK, G_IRON)
for xc in LANCETS:
    for z in ROWS[1:]:
        cube("lead", xc - LW / 2, xc + LW / 2, YG - 0.08, YG - 0.02, z - 0.025, z + 0.025)
for a in (math.pi / 4, 3 * math.pi / 4):
    rot = Matrix.Rotation(-a, 4, "Y")
    bmesh.ops.create_cube(bm("lead"), size=1.0, matrix=mat4((ROSE[0], YG - 0.05, ROSE[1]), (2 * ROSE_R, 0.06, 0.05), rot))

# --- the rest of the chapel ------------------------------------------------------------------

group("floor", FLOOR, G_FLOOR)
group("side", SIDE, G_SIDE)
group("ceiling", DRESSED, G_DRESSED)
group("dressed", DRESSED, G_DRESSED, bevel=0.02)
group("drum", DRUM, G_DRUM)
group("iron", IRON, G_IRON)
group("wax", WAX, G_WAX)
group("wick", WICK, WICK)

cube("floor", -9, 9, -26, YG, -0.2, 0.0)
cube("side", -9.5, -6.5, -26, WT, 0, 12)
cube("side", 7.5, 10.5, -26, WT, 0, 12)
cube("ceiling", -9, 9, -26, WT, 10.6, 11.0)
cube("dressed", -9, 9, -0.12, 0.0, 0.0, 0.32)  # plinth along the wall
cube("dressed", -9, 9, -0.14, 0.0, SILL - 1.2, SILL - 1.06)  # string course under the window
cube("dressed", -9, 9, -0.12, 0.0, 9.0, 9.14)  # and high up

# the pillar: a plinth, a moulded base, the shaft in drums, a capital, and an arch from it to
# a half-column on the wall
px, py = PILLAR
cube("dressed", px - 0.62, px + 0.62, py - 0.62, py + 0.62, 0.0, 0.38)
cyl("dressed", px, py, 0.38, 0.5, PILLAR_R + 0.13, PILLAR_R + 0.08, segs=32)
cyl("dressed", px, py, 0.5, 0.62, PILLAR_R + 0.06, PILLAR_R, segs=32)
cyl("drum", px, py, 0.62, 6.3, PILLAR_R, segs=40)
cyl("dressed", px, py, 6.3, 6.42, PILLAR_R + 0.04, segs=32)
cyl("dressed", px, py, 6.42, 6.85, PILLAR_R + 0.04, PILLAR_R + 0.3, segs=8)
cube("dressed", px - 0.75, px + 0.75, py - 0.75, py + 0.75, 6.85, 7.05)
span = 5.0
for i in range(28):
    # a pointed arch from the capital towards the nave, out of the picture, as voussoirs
    def pt(s):
        a = math.radians(60) * (s / 0.5 if s < 0.5 else (1 - s) / 0.5)
        y = py - span * (1 - math.cos(a)) if s < 0.5 else py - span + span * (1 - math.cos(a))
        return Vector((y, 7.05 + span * 0.62 * math.sin(a)))

    p0, p1 = pt(i / 28), pt((i + 1) / 28)
    mid = (p0 + p1) / 2
    d = p1 - p0
    rot = Matrix.Rotation(math.atan2(d.y, d.x), 4, "X")
    bmesh.ops.create_cube(bm("dressed"), size=1.0, matrix=mat4((px, mid.x, mid.y), (0.55, d.length + 0.03, 0.5), rot))

# the candle stand: legs, a tray of sand, a raised back tier, seven candles of all heights
sx, sy = STAND
for dx in (-0.55, 0.55):
    for dy in (-0.2, 0.2):
        cyl("iron", sx + dx, sy + dy, 0.0, 0.88, 0.025, segs=8)
cube("iron", sx - 0.62, sx + 0.62, sy - 0.25, sy + 0.25, 0.86, 0.9)
cube("iron", sx - 0.64, sx + 0.64, sy - 0.27, sy - 0.23, 0.86, 0.95)
cube("iron", sx - 0.62, sx + 0.62, sy + 0.05, sy + 0.25, 0.9, 1.14)
cube("iron", sx - 0.62, sx + 0.62, sy - 0.03, sy + 0.25, 0.25, 0.28)
FLAMES = []
CANDLES = [(-0.45, -0.12, 0.9, 0.32), (-0.15, -0.12, 0.9, 0.2), (0.15, -0.12, 0.9, 0.42), (0.45, -0.12, 0.9, 0.26),
           (-0.3, 0.15, 1.14, 0.45), (0.0, 0.15, 1.14, 0.3), (0.3, 0.15, 1.14, 0.38)]
for dx, dy, z0, h in CANDLES:
    x, y = sx + dx, sy + dy
    cyl("wax", x, y, z0, z0 + h, 0.055, segs=12)
    cyl("wick", x, y, z0 + h, z0 + h + 0.03, 0.008, segs=6)
    FLAMES.append((x, y, z0 + h + 0.09))

for key in list(GROUPS):
    build(key)

flames = []
for n, (x, y, z) in enumerate(FLAMES):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0, location=(x, y, z))
    o = bpy.context.object
    o.scale = (0.03, 0.03, 0.075)
    K.add(o, WICK, FLAME, BLACK, BLACK)
    o.visible_shadow = False
    flames.append(K.point("candle%d" % n, (x, y, z), 0.0, 0.03, (1, 1, 1)))

# --- camera, lights, the dusty air ----------------------------------------------------------

YAW = math.radians(30)  # the camera looks at the wall from the left, so the shafts cross the view
K.camera((XW + 1.9 - 11 * math.sin(YAW), -11 * math.cos(YAW), 4.6), (XW + 1.95, 0.0, 2.75), lens=33.0)
dg = bpy.context.evaluated_depsgraph_get()


def beam(p):
    # where the moonlight entering the room at p lands
    o = Vector(p) + Vector((0, -0.12, 0))
    ok, loc, *_ = scene.ray_cast(dg, o, MOON, distance=40.0)
    return loc if ok else o + MOON * 15


for pn in PANES:
    ends = [beam((x, YG, z)) for x, z in pn["pts"]]
    pts = [K.screen((x, YG, z)) for x, z in pn["pts"]] + [K.screen(e) for e in ends]
    pn["box"] = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    pn["centre"] = K.screen(pn["mid"])[:2]
    pn["land"] = K.screen(beam(pn["mid"]))[:2]

moon = K.sun("moon", MOON.to_track_quat("-Z", "Y").to_euler(), 0.0, (1, 1, 1), angle=0.8)
fill = bpy.data.lights.new("fill", "AREA")
fill.size = 9.0
fill.energy = 0.0
fill.color = (0.72, 0.8, 1.0)
fo = bpy.data.objects.new("fill", fill)
fo.location = (XW - 4.0, -9.0, 9.0)
fo.rotation_euler = (Vector((-0.6, 0, 3.0)) - fo.location).to_track_quat("-Z", "Y").to_euler()
fo.visible_volume_scatter = False
scene.collection.objects.link(fo)
low = bpy.data.lights.new("low", "AREA")  # a little cold light up from the floor's far end
low.size = 6.0
low.energy = 0.0
low.color = (0.6, 0.7, 1.0)
lo = bpy.data.objects.new("low", low)
lo.location = (XW - 3.0, -8.0, 0.8)
lo.rotation_euler = (Vector((-1.0, 0, 4.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()
lo.visible_volume_scatter = False
scene.collection.objects.link(lo)

b = bmesh.new()
bmesh.ops.create_cube(b, size=1.0, matrix=mat4((XW + 1.75, -1.9, 5.3), (11.5, 3.8, 10.5)))
air = mesh_obj("air", b)
dust = bpy.data.materials.new("dust")
dust.use_nodes = True
nt = dust.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
sc = nt.nodes.new("ShaderNodeVolumeScatter")
sc.inputs["Density"].default_value = 0.08
sc.inputs["Anisotropy"].default_value = 0.35
nt.links.new(sc.outputs["Volume"], nt.nodes["Material Output"].inputs["Volume"])
air.data.materials.append(dust)

SUN = 30.0
DUST = 0.15  # the dust in the moonlight; the candles' is 0.08
CANDLE_W = 2.2
FILL_W = 420.0
LOW_W = 60.0


def lights_off():
    moon.data.energy = fill.energy = low.energy = 0.0
    for f in flames:
        f.data.energy = 0.0


def border(bx):
    r = scene.render
    if bx is None:
        r.use_border = False
        return
    x0, y0, x1, y1 = bx
    r.use_border = True
    r.use_crop_to_border = False
    r.border_min_x = max(0.0, x0 / 128)
    r.border_max_x = min(1.0, x1 / 128)
    r.border_min_y = max(0.0, 1 - y1 / 128)
    r.border_max_y = min(1.0, 1 - y0 / 128)


if LOOK:
    # everything at once, the moon in white, to see how it sits
    K.use(0)
    for pn in PANES:
        pn["obj"].data.materials[0] = GLASS_ON
    for o in bpy.data.objects:
        if o.name.startswith("Sphere"):
            o.data.materials[0] = FLAME
    fill.energy, low.energy, moon.data.energy = FILL_W, LOW_W, SUN
    sc.inputs["Density"].default_value = DUST
    for f in flames:
        f.data.energy = CANDLE_W
    K.render("look", transparent=False)
    fill.energy = low.energy = 0.0
    for f in flames:
        f.data.energy = 0.0
    K.use(3)
    for pn in PANES:
        pn["obj"].data.materials[0] = GLASS_ON
    K.render("look_sun", transparent=False)
    print("STAINED3D LOOK DONE")
    sys.exit(0)

# base: the dim fill, no dust, glass dark, candles out
K.use(0)
lights_off()
air.hide_render = True
fill.energy, low.energy = FILL_W, LOW_W
K.render("base", transparent=False)

# light: only the candles, in the dusty air
K.use(1)
lights_off()
air.hide_render = False
for f in flames:
    f.data.energy = CANDLE_W
K.render("light", transparent=False)

# id
K.use(2)
lights_off()
air.hide_render = True
K.render("id", ids=True, transparent=False)

# each pane alone: the moon through it
air.hide_render = False
for n, pn in enumerate(PANES):
    if QUICK and n:
        continue
    K.use(3)
    lights_off()
    pn["obj"].data.materials[0] = GLASS_ON
    moon.data.energy = SUN
    sc.inputs["Density"].default_value = DUST
    bx = pn["box"]
    border((bx[0] - 7, bx[1] - 6, bx[2] + 7, bx[3] + 7))
    K.render("pane_%02d" % n, samples=max(16, SAMPLES // 2))
    border(None)

info = {
    "panes": [{"id": pn["id"], "box": pn["box"], "centre": pn["centre"], "land": pn["land"]} for pn in PANES],
    "flames": [K.screen(p)[:2] for p in FLAMES],
    "stand": K.screen((STAND[0], STAND[1], 1.0))[:2],
}
with open(os.path.join(OUT, "stained3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("STAINED3D DONE", len(PANES), "panes", ["%.0f,%.0f" % tuple(p["centre"]) for p in PANES])
