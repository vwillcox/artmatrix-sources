"""Builds the street scene in 3D in Blender: a short terrace of four old houses in the snow at
night, seen from across the road and a little above, and renders what art_street.py needs.

    blender -b -P tools/street3d.py -- OUT [--size 512] [--samples 96] [--quick]

Writes into OUT:
  base.png       moonlit, every window dark and the lamps off, the sky transparent
  light.png      lit only by the two lampposts, everything grey: the light plane
  id.png         each window's glass a flat colour of its own, all else black
  win_NN.png     one for each window: only that window lit, everything grey, rendered in a
                 box round it (the rest transparent): its glass and the light it spills on
                 the frame, the sill and the snow (--quick: only the first)
  street3d.json  where each window, lamp and the horizon land on the screen

Everything is made from code: brick and rendered houses with slate roofs under thick snow,
chimney stacks and pots, sash windows with frames, glazing bars, sills and lintels, flat
roofed dormers, panelled doors on snowy steps (one with a wreath), garden walls, a pavement
and kerb, a road with tyre tracks, two Victorian lampposts and two small pines. A lit
window is its glass glowing plus an area light just in front of it, so the glazing bars
stand dark against it and cast their shadows on the snow.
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

OUT, SIZE, SAMPLES = K.args("art3d/street")
QUICK = "--quick" in sys.argv
rng = random.Random(12)
scene = K.reset()

W = 4.4  # each house's width
D = 8.0  # depth, front to back
H = 6.0  # eaves
RISE = 2.7  # eaves to ridge
OV = 0.35  # how far the roof overhangs the front
SLOPE = math.atan2(RISE, D / 2 + OV)
NH = 4
X1 = NH * W
GARDEN = -2.0  # the front garden wall's back face
KERB = -4.8
LEVEL = 0.15  # gardens and pavement above the road


def roof_z(y):
    # the top of the slates on the front slope, y behind the facade
    return H + (y + OV) * math.tan(SLOPE) + 0.06


# --- materials: one for each pass, base, light (the lamps only), id, win (one window) -------

def grey(name, v, rough=0.85):
    return K.principled("g-" + name, (v, v, v), rough)


G_SNOW = grey("snow", 0.75)
G_WALL = grey("wall", 0.42)
G_DARK = grey("dark", 0.16)
G_FRAME = grey("frame", 0.6)
G_GLASS = K.principled("g-glass", (0.03, 0.03, 0.03), 0.15)
G_NEEDLE = K.snowy("g-needles", (0.2, 0.2, 0.2), (0.27, 0.27, 0.27), (0.75, 0.75, 0.75), up_from=0.78)
BLACK = K.black()


def snow_mat(name, scale=18.0, bump=0.15):
    return K.snowy(name, (0.6, 0.66, 0.8), (0.7, 0.76, 0.9), (0.78, 0.83, 0.95), bump=bump, scale=scale, up_from=0.0)


def walled(name, low, high, scale=30.0):
    # a wall's colour, with snow on anything that faces up
    return K.snowy(name, low, high, (0.78, 0.83, 0.95), bump=0.25, scale=scale, up_from=0.7)


SNOW = snow_mat("snow")
TRODDEN = K.snowy("trodden", (0.36, 0.4, 0.5), (0.5, 0.55, 0.66), (0.62, 0.67, 0.8), bump=0.3, scale=25, up_from=0.0)
SLUSH = K.principled("slush", (0.12, 0.13, 0.17), 0.35)
STONE = walled("stone", (0.3, 0.28, 0.25), (0.4, 0.37, 0.33), scale=40)
FRAME = K.principled("frame", (0.66, 0.66, 0.63), 0.5)
SLATE = K.principled("slate", (0.035, 0.04, 0.05), 0.45)
IRON = K.principled("iron", (0.015, 0.015, 0.018), 0.45, 0.7)
GLASS = K.principled("glass-dark", (0.015, 0.02, 0.03), 0.06)
POT = K.principled("pot", (0.3, 0.12, 0.06), 0.7)
NEEDLES = K.snowy("needles", (0.012, 0.07, 0.03), (0.05, 0.2, 0.08), (0.78, 0.84, 0.95), up_from=0.78)
BARK = K.principled("bark", (0.09, 0.05, 0.03), 0.9)
LAMP_GLASS = K.principled("lamp-glass", (0.1, 0.1, 0.09), 0.2)
LAMP_ON = K.emission("lamp-on", (1, 1, 1), 1.6)
WREATH = K.snowy("wreath", (0.01, 0.06, 0.02), (0.03, 0.14, 0.05), (0.78, 0.84, 0.95), bump=0.6, scale=60, up_from=0.75)
BERRY = K.principled("berry", (0.5, 0.01, 0.01), 0.3)

WALLS = [walled("brick-a", (0.13, 0.045, 0.03), (0.22, 0.08, 0.05)),
         walled("render-b", (0.42, 0.39, 0.32), (0.5, 0.47, 0.4), scale=12),
         walled("brick-c", (0.09, 0.055, 0.04), (0.16, 0.09, 0.06)),
         walled("paint-d", (0.2, 0.25, 0.3), (0.26, 0.31, 0.36), scale=12)]
DOORS = [K.principled("door-a", (0.01, 0.09, 0.04), 0.35),
         K.principled("door-b", (0.32, 0.015, 0.02), 0.35),
         K.principled("door-c", (0.015, 0.025, 0.12), 0.35),
         K.principled("door-d", (0.012, 0.012, 0.014), 0.35)]


def glass_on(name, kind):
    # a lit window's glass: plain, curtains drawn back to the sides, or a blind half down
    m = K.emission(name, (1, 1, 1), 1.0)
    if kind == "plain":
        return m
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    if kind == "curtains":
        nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
        el[0].position, el[0].color = 0.0, (0.35, 0.35, 0.35, 1)
        el[1].position, el[1].color = 1.0, (0.35, 0.35, 0.35, 1)
        for p in (0.2, 0.8):
            e = el.new(p)
            e.color = (1, 1, 1, 1)
        ramp.color_ramp.interpolation = "EASE"
    else:
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        el[0].position, el[0].color = 0.0, (1, 1, 1, 1)
        el[1].position, el[1].color = 1.0, (0.45, 0.45, 0.45, 1)
        e = el.new(0.62)
        e.color = (1, 1, 1, 1)
        e = el.new(0.66)
        e.color = (0.5, 0.5, 0.5, 1)
        ramp.color_ramp.interpolation = "LINEAR"
    em = [n for n in nt.nodes if n.type == "EMISSION"][0]
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    return m


# --- building in groups: everything with the same materials is one mesh ---------------------

GROUPS = {}


def group(key, base, light=G_DARK, ident=BLACK, win=None, bevel=0.0):
    GROUPS[key] = [bmesh.new(), (base, light, ident, win or light), bevel]


def bm(key):
    return GROUPS[key][0]


def mat4(c, s=(1, 1, 1), rot=None):
    m = Matrix.Translation(Vector(c))
    if rot is not None:
        m = m @ rot
    return m @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))


def cube(key, x0, x1, y0, y1, z0, z1, rot=None):
    bmesh.ops.create_cube(bm(key), size=1.0,
                          matrix=mat4(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0)))


def slab(key, c, sx, sy, sz, rot):
    bmesh.ops.create_cube(bm(key), size=1.0, matrix=mat4(c, (sx, sy, sz), rot))


def cyl(key, x, y, z0, z1, r0, r1=None, segs=12, rot=None):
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
        mod.segments = 3
        mod.limit_method = "ANGLE"
    K.add(o, *mats)
    return o


group("snow", SNOW, G_SNOW, bevel=0.06)
group("snowcap", SNOW, G_SNOW, bevel=0.035)
group("ground", SNOW, G_SNOW)
group("trodden", TRODDEN, G_SNOW)
group("slush", SLUSH, G_DARK)
group("stone", STONE, G_WALL)
group("frame", FRAME, G_FRAME)
group("slate", SLATE, G_DARK)
group("iron", IRON, G_DARK)
group("pot", POT, G_WALL)
group("fan", GLASS, G_GLASS)
group("lampglass", LAMP_GLASS, LAMP_ON, BLACK, G_GLASS)
group("needles", NEEDLES, G_NEEDLE)
group("bark", BARK, G_DARK)
group("wreath", WREATH, G_DARK)
group("berry", BERRY, G_DARK)
for i in range(NH):
    group("wall%d" % i, WALLS[i], G_WALL)
    group("door%d" % i, DOORS[i], G_DARK)

# --- windows -------------------------------------------------------------------------------

WINDOWS = []
KINDS = ["plain", "curtains", "blind"]


def window(xc, zb, w, h, y=0.0, bars=(1, 1), sill=True):
    # a sash window on a wall whose face is at y, facing the street: frame, glazing bars,
    # sill and lintel, and its glass as an object of its own, with an area light just in
    # front of the glass and behind the bars
    f = 0.09
    x0, x1 = xc - w / 2, xc + w / 2
    cube("frame", x0 - f, x0, y - 0.1, y + 0.02, zb - f, zb + h + f)
    cube("frame", x1, x1 + f, y - 0.1, y + 0.02, zb - f, zb + h + f)
    cube("frame", x0, x1, y - 0.1, y + 0.02, zb + h, zb + h + f)
    cube("frame", x0, x1, y - 0.1, y + 0.02, zb - f, zb)
    nv, nh = bars
    for k in range(1, nv + 1):
        x = x0 + w * k / (nv + 1)
        cube("frame", x - 0.04, x + 0.04, y - 0.09, y - 0.04, zb, zb + h)
    for k in range(1, nh + 1):
        z = zb + h * k / (nh + 1)
        cube("frame", x0, x1, y - 0.09, y - 0.04, z - 0.045, z + 0.045)
    if sill:
        cube("stone", x0 - 0.17, x1 + 0.17, y - 0.2, y + 0.02, zb - f - 0.09, zb - f)
        cube("snowcap", x0 - 0.15, x1 + 0.15, y - 0.19, y - 0.0, zb - f - 0.02, zb - f + 0.07)
        cube("stone", x0 - 0.15, x1 + 0.15, y - 0.06, y + 0.02, zb + h + f, zb + h + f + 0.17)
    n = len(WINDOWS)
    ident = (24 + n * 13, 230, 60)
    kind = KINDS[rng.randrange(3)] if n else "plain"
    me = bpy.data.meshes.new("glass%d" % n)
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0, matrix=mat4((xc, y - 0.015, zb + h / 2), (w, 0.01, h)))
    b.to_mesh(me)
    b.free()
    g = bpy.data.objects.new("glass%d" % n, me)
    scene.collection.objects.link(g)
    K.add(g, GLASS, G_GLASS, K.flat("id-w%d" % n, ident), G_GLASS)
    ld = bpy.data.lights.new("winlight%d" % n, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = w
    ld.size_y = h
    ld.energy = 0.0
    lo = bpy.data.objects.new("winlight%d" % n, ld)
    lo.location = (xc, y - 0.03, zb + h / 2)
    lo.rotation_euler = (math.radians(-90), 0, 0)
    try:
        lo.visible_camera = False
    except AttributeError:
        pass
    scene.collection.objects.link(lo)
    WINDOWS.append({"id": ident, "glass": g, "light": lo, "on": glass_on("on%d" % n, kind), "kind": kind,
                    "corners": [(x0, y - 0.02, zb), (x1, y - 0.02, zb), (x0, y - 0.02, zb + h), (x1, y - 0.02, zb + h)],
                    "area": w * h})


# --- the terrace ---------------------------------------------------------------------------

HOUSES = [dict(door="left", ups=2, dormer=True), dict(door="right", ups=3, dormer=False, wreath=True),
          dict(door="left", ups=2, dormer=True), dict(door="right", ups=2, dormer=True)]
DOOR_XS = []

for i, hs in enumerate(HOUSES):
    x0 = i * W
    wall = "wall%d" % i
    cube(wall, x0, x0 + W, 0, D, 0, H)
    # the attic under the roof, its ends the gables
    b = bm(wall)
    vs = [b.verts.new(p) for p in ((x0, -0.01, H), (x0, D, H), (x0, D / 2, H + RISE),
                                  (x0 + W, -0.01, H), (x0 + W, D, H), (x0 + W, D / 2, H + RISE))]
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        b.faces.new([vs[k] for k in f])
    # a band of stone between the floors
    cube("stone", x0, x0 + W, -0.05, 0.01, 3.05, 3.2)

    def mx(x):
        return x0 + (x if hs["door"] == "left" else W - x)

    # the door: frame, panelled door, a fanlight over it, a step with snow on it
    dc = mx(1.05)
    DOOR_XS.append(dc)
    cube("frame", dc - 0.6, dc - 0.5, -0.1, 0.02, 0.3, 2.95)
    cube("frame", dc + 0.5, dc + 0.6, -0.1, 0.02, 0.3, 2.95)
    cube("frame", dc - 0.6, dc + 0.6, -0.1, 0.02, 2.55, 2.65)
    cube("frame", dc - 0.6, dc + 0.6, -0.12, 0.02, 2.95, 3.05)
    cube("fan", dc - 0.5, dc + 0.5, -0.03, 0.0, 2.65, 2.95)
    cube("door%d" % i, dc - 0.5, dc + 0.5, -0.05, 0.0, 0.3, 2.55)
    for zz in (0.55, 1.55):
        for sx in (-1, 1):
            cube("door%d" % i, dc + sx * 0.22 - 0.15, dc + sx * 0.22 + 0.15, -0.08, -0.04, zz, zz + 0.8)
    cube("stone", dc - 0.75, dc + 0.75, -0.55, 0.0, 0.0, 0.3)
    cube("snowcap", dc - 0.72, dc + 0.72, -0.52, -0.02, 0.27, 0.34)
    if hs.get("wreath"):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.25, minor_radius=0.085, major_segments=20, minor_segments=8,
                                         location=(dc, -0.15, 1.85), rotation=(math.pi / 2, 0, 0))
        K.add(bpy.context.object, WREATH, G_DARK, BLACK, G_DARK)
        for k in range(7):
            a = k * math.tau / 7 + 0.3
            cyl("berry", dc + 0.25 * math.cos(a), -0.24, 1.85 + 0.25 * math.sin(a) - 0.03,
                1.85 + 0.25 * math.sin(a) + 0.03, 0.04, segs=6, rot=Matrix.Rotation(math.pi / 2, 4, "X"))
        for sx in (-1, 1):
            slab("berry", (dc + sx * 0.08, -0.25, 1.58), 0.16, 0.05, 0.11, Matrix.Rotation(sx * 0.4, 4, "Y"))
    # the windows: one beside the door, two or three upstairs
    window(mx(2.95), 0.85, 1.5, 1.55, bars=(2, 1))
    if hs["ups"] == 2:
        for x in (1.05, 2.95):
            window(mx(x), 3.6, 1.0, 1.5)
    else:
        for x in (0.85, 2.2, 3.55):
            window(mx(x), 3.6, 0.8, 1.45)
    if hs["dormer"]:
        xc = x0 + W / 2
        yd = 0.95
        zb = roof_z(yd) + 0.38
        cube(wall, xc - 0.72, xc + 0.72, yd, yd + 2.4, roof_z(yd) - 0.5, zb + 1.15)
        cube("slate", xc - 0.85, xc + 0.85, yd - 0.2, yd + 2.4, zb + 1.15, zb + 1.27)
        cube("snow", xc - 0.83, xc + 0.83, yd - 0.18, yd + 2.4, zb + 1.27, zb + 1.5)
        window(xc, zb, 0.8, 0.95, y=yd, bars=(1, 1))

# the roof: slates, and thick snow on them, along the whole terrace; chimney stacks on the
# party walls and at the ends, each with a cap of snow and its pots
L = math.hypot(D / 2 + OV, RISE)
for side in (1, -1):
    rot = Matrix.Rotation(side * SLOPE, 4, "X")
    u = Vector((0, math.cos(SLOPE) * side, math.sin(SLOPE)))
    nrm = Vector((0, -math.sin(SLOPE) * side, math.cos(SLOPE)))
    eave = Vector((X1 / 2, -OV if side == 1 else D + OV, H))
    mid = eave + u * (L / 2)
    slab("slate", mid + nrm * 0.03, X1 + 0.5, L + 0.05, 0.12, rot)
    slab("snow", mid + nrm * 0.17 - u * 0.04, X1 + 0.56, L + 0.08, 0.2, rot)
for i in range(NH + 1):
    xc = min(max(i * W, 0.5), X1 - 0.5)
    cube("wall%d" % min(i, NH - 1), xc - 0.45, xc + 0.45, D / 2 - 0.4, D / 2 + 0.4, H + RISE - 0.8, H + RISE + 1.05)
    cube("stone", xc - 0.52, xc + 0.52, D / 2 - 0.47, D / 2 + 0.47, H + RISE + 1.05, H + RISE + 1.17)
    cube("snowcap", xc - 0.5, xc + 0.5, D / 2 - 0.45, D / 2 + 0.45, H + RISE + 1.17, H + RISE + 1.3)
    pots = 2 + (i % 2)
    for k in range(pots):
        px = xc + (k - (pots - 1) / 2) * 0.27
        hp = 0.38 + 0.12 * rng.random()
        cyl("pot", px, D / 2, H + RISE + 1.2, H + RISE + 1.2 + hp, 0.1, 0.085)
        cyl("snowcap", px, D / 2, H + RISE + 1.2 + hp, H + RISE + 1.24 + hp, 0.09, 0.07)

# --- the street: gardens behind low walls, pavement, kerb, road ------------------------------

cube("ground", -100, 120, -80, KERB, -0.05, 0.0)
cube("ground", -100, 120, KERB, 300, 0.0, LEVEL)
cube("stone", -60, 80, KERB - 0.1, KERB + 0.12, 0.0, LEVEL + 0.01)
cube("snowcap", -60, 80, KERB - 0.08, KERB + 0.1, LEVEL + 0.01, LEVEL + 0.05)
cube("trodden", -60, 80, -3.95, -3.05, LEVEL, LEVEL + 0.012)
for y in (-6.0, -6.75, -9.2, -9.95):
    cube("slush", -60, 80, y - 0.17 - 0.03 * rng.random(), y + 0.17, 0.0, 0.004)
gaps = sorted(DOOR_XS)
xs = [-0.6] + [g for d in gaps for g in (d - 0.55, d + 0.55)] + [X1 + 0.6]
for k in range(0, len(xs), 2):
    a, b2 = xs[k], xs[k + 1]
    cube("stone", a, b2, GARDEN - 0.3, GARDEN, LEVEL, 0.75)
    cube("snow", a - 0.02, b2 + 0.02, GARDEN - 0.32, GARDEN + 0.02, 0.75, 0.88)
    for x in (a, b2):
        cube("stone", x - 0.18, x + 0.18, GARDEN - 0.33, GARDEN + 0.03, LEVEL, 0.92)
        cube("snowcap", x - 0.17, x + 0.17, GARDEN - 0.32, GARDEN + 0.02, 0.92, 1.03)
for d in gaps:
    cube("trodden", d - 0.38, d + 0.38, GARDEN, -0.5, LEVEL, LEVEL + 0.012)
    cube("trodden", d - 0.38, d + 0.38, -3.05, GARDEN - 0.3, LEVEL, LEVEL + 0.012)


# --- pines ---------------------------------------------------------------------------------

def frond(b, base, d, length, width, flat=0.42):
    # a flattened cone from base along d: a branch and its needles, seen from afar
    d = d.normalized()
    t = Vector((0, 0, 1)).cross(d)
    if t.length < 1e-4:
        t = Vector((1, 0, 0))
    t.normalize()
    n = d.cross(t).normalized()
    rot = Matrix((t, n, d)).transposed().to_4x4()
    m = Matrix.Translation(base + d * (length / 2)) @ rot @ Matrix.Diagonal((1, flat, 1, 1))
    bmesh.ops.create_cone(b, cap_ends=True, cap_tris=False, segments=7, radius1=width,
                          radius2=width * 0.12, depth=length, matrix=m)


def pine(x, y, top, spread):
    b = bm("needles")
    cyl("bark", x, y, LEVEL, LEVEL + top * 0.3, 0.07 * spread)
    h = LEVEL + top * 0.14
    while h < top - 0.12:
        f = (top - h) / top
        n = 7
        a0 = rng.random() * math.tau
        for k in range(n):
            a = a0 + k * math.tau / n + rng.uniform(-0.25, 0.25)
            ln = spread * (0.1 + 0.95 * f) * rng.uniform(0.9, 1.05)
            dv = Vector((math.cos(a), math.sin(a), -0.45 + rng.uniform(-0.08, 0.08)))
            frond(b, Vector((x, y, h)), dv, ln, 0.07 + 0.16 * ln)
        h += 0.1 + 0.05 * top * 0.1
    frond(b, Vector((x, y, top - 0.25)), Vector((0, 0, 1)), 0.3, 0.06, flat=1.0)


pine(-0.45, -1.45, 2.5, 0.85)
pine(X1 + 0.75, -1.1, 2.9, 0.95)


# --- the camera, and the lampposts placed where they hide no window -------------------------

K.camera((0.4, -19.5, 6.6), (8.3, 0.0, 3.8), lens=40.5)


def lamppost(x, y):
    cyl("iron", x, y, LEVEL, LEVEL + 0.5, 0.2, 0.15, segs=10)
    cyl("iron", x, y, LEVEL + 0.5, LEVEL + 0.65, 0.13, 0.09, segs=10)
    cyl("iron", x, y, LEVEL + 0.65, 3.55, 0.075, 0.06, segs=10)
    cube("iron", x - 0.33, x + 0.33, y - 0.03, y + 0.03, 3.3, 3.36)
    cyl("iron", x, y, 3.5, 3.7, 0.06, 0.07, segs=8)
    zl = 3.7
    r45 = Matrix.Rotation(math.pi / 4, 4, "Z")
    cyl("lampglass", x, y, zl, zl + 0.55, 0.14, 0.24, segs=4, rot=r45)
    cyl("iron", x, y, zl + 0.55, zl + 0.6, 0.27, 0.27, segs=4, rot=r45)
    cyl("iron", x, y, zl + 0.6, zl + 0.9, 0.3, 0.05, segs=4, rot=r45)
    cyl("snowcap", x, y, zl + 0.62, zl + 0.86, 0.26, 0.03, segs=4, rot=r45)
    cyl("iron", x, y, zl + 0.9, zl + 1.05, 0.03, 0.01, segs=6)
    # a mantle high in the lantern: a point light, and a spot for what its reflector sends
    # down on the pavement
    p = K.point("lamp", (x, y, zl + 0.38), 0.0, 0.04)
    sd = bpy.data.lights.new("lampspot", "SPOT")
    sd.energy = 0.0
    sd.spot_size = math.radians(105)
    sd.spot_blend = 1.0
    sd.shadow_soft_size = 0.04
    so = bpy.data.objects.new("lampspot", sd)
    so.location = (x, y, zl + 0.38)
    scene.collection.objects.link(so)
    return (p, so), (x, y, zl + 0.3)


LAMP_Y = -4.35
lamps = []
for wall_x in (W, 3 * W):
    want = K.screen((wall_x, 0.0, 3.3))[0]
    best = min((abs(K.screen((wall_x + dx * 0.02, LAMP_Y, 4.0))[0] - want), wall_x + dx * 0.02) for dx in range(-150, 151))
    lamps.append(lamppost(best[1], LAMP_Y))

for key in list(GROUPS):
    o = build(key)
    if key in ("lampglass",):
        o.visible_shadow = False
for w in WINDOWS:
    w["glass"].visible_shadow = False

# --- lights and renders --------------------------------------------------------------------

moon = K.sun("moon", (0, 0, 0), 0.0, (0.62, 0.72, 1.0))
moon.rotation_euler = Vector((0.55, 0.62, -0.62)).to_track_quat("-Z", "Y").to_euler()
fill = K.sun("fill", (0, 0, 0), 0.0, (0.55, 0.62, 0.9))
fill.rotation_euler = Vector((-0.4, 0.8, -0.45)).to_track_quat("-Z", "Y").to_euler()
LAMP_W = 20.0  # all round
LAMP_DOWN = 110.0  # down on the pavement
WIN_W = 40.0


def border(b):
    r = scene.render
    if b is None:
        r.use_border = False
        return
    x0, y0, x1, y1 = b
    r.use_border = True
    r.use_crop_to_border = False
    r.border_min_x = max(0.0, x0 / 128)
    r.border_max_x = min(1.0, x1 / 128)
    r.border_min_y = max(0.0, 1 - y1 / 128)
    r.border_max_y = min(1.0, 1 - y0 / 128)


def lights_off():
    moon.data.energy = fill.data.energy = 0.0
    for (p, so), _ in lamps:
        p.data.energy = so.data.energy = 0.0
    for w in WINDOWS:
        w["light"].data.energy = 0.0


# base: moon and the night sky's glow, nothing lit
K.use(0)
lights_off()
K.world_colour((0.02, 0.03, 0.07), 1.0)
moon.data.energy = 0.32
fill.data.energy = 0.08
K.render("base")

# light: only the lamps
K.use(1)
lights_off()
K.world_colour((0, 0, 0), 0.0)
for (p, so), _ in lamps:
    p.data.energy = LAMP_W
    so.data.energy = LAMP_DOWN
K.render("light")

# id
K.use(2)
lights_off()
K.render("id", ids=True)

# each window alone
for n, w in enumerate(WINDOWS):
    pts = [K.screen(c) for c in w["corners"]]
    w["box"] = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    w["centre"] = K.screen(((w["corners"][0][0] + w["corners"][1][0]) / 2, w["corners"][0][1],
                            (w["corners"][0][2] + w["corners"][2][2]) / 2))[:2]
    c = w["corners"]
    w["seen"] = K.seen(((c[0][0] + c[1][0]) / 2, c[0][1] - 0.1, (c[0][2] + c[2][2]) / 2), 0.3)
    if QUICK and n:
        continue
    K.use(3)
    lights_off()
    w["glass"].data.materials[0] = w["on"]
    w["light"].data.energy = WIN_W * w["area"] / 1.5
    bx = w["box"]
    border((bx[0] - 14, bx[1] - 10, bx[2] + 14, bx[3] + 40))
    K.render("win_%02d" % n, samples=max(16, SAMPLES // 3))
    border(None)

info = {
    "windows": [{"id": w["id"], "box": w["box"], "centre": w["centre"], "seen": w["seen"], "kind": w["kind"]}
                for w in WINDOWS],
    "lamps": [K.screen(p)[:2] for _, p in lamps],
    "horizon": K.screen((0.6, 3000.0, 0.0))[1],
    "ends": [K.screen((-1.55, -1.0, 3.3))[:2], K.screen((0, 0, 0))[:2], K.screen((X1, 0, H))[:2], K.screen((X1 + 1.3, -0.9, 0))[:2],
             K.screen((0.5, D / 2, H + RISE + 1.6))[:2], K.screen((X1, KERB, 0))[:2]],
}
with open(os.path.join(OUT, "street3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("STREET3D DONE", len(WINDOWS), "windows", ["%.0f,%.0f" % tuple(w["centre"]) for w in WINDOWS])
