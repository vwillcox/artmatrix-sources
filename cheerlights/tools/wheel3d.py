"""The fairground wheel scene in 3D: a Ferris wheel on a wet night, a carousel to its left,
two stalls to its right, pines behind.

    blender -b -P tools/wheel3d.py -- art3d/wheel [--size 512] [--samples 96] [--only backdrop]

The wheel's turning part (its rims, spokes and hub, which turn, and its twelve gondolas,
which hang upright) looks the same every 30 degrees, so it is rendered at F angles across
30 degrees and the board loops them. Renders into OUT (see kit3d.py for passes):
  base.png, light.png   the fairground without the turning part: the picture, its own
                        lights on and the wheel's off, and the light plane, lit only by the
                        wheel's bulbs (all grey)
  disc.png              where the wheel's front bulbs can be seen: a disc in their plane red,
                        whatever stands in front of it black
  wet.png               the wet ground: how much it shines, where it can be seen
  fNN_base.png, fNN_light.png, fNN_id.png
                        the whole scene with the turning part at angle NN * 30 / F degrees,
                        and the turning part's pixels (red) for the board to take from them
and wheel3d.json: where every bulb is on the screen (and its reflection in the ground) at
M + 1 steps across those 30 degrees, the carousel's and the stalls' bulbs, the hub.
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

OUT, SIZE, SAMPLES = K.args("art3d/wheel")
scene = K.reset()
rng = random.Random(5)

F = 24  # frames of the turning part across 30 degrees
M = 24  # steps of the bulbs' positions across 30 degrees
H = 6.5  # the hub's height
R = 5.0  # the outer rim, where the bulbs are
RIN = 4.45  # the inner rim
RP = 4.75  # where the gondolas hang from
YR = 0.6  # the rims each side of the wheel's middle
YH = 0.95  # the hub's flanges
BULB_Y = -(YR + 0.11)
SPOKE_AT = (1.75, 2.7, 3.65)  # the bulbs on each spoke, out from the hub
NRIM = 36
LIGHT_W = 9.0  # each wheel bulb, in the light pass

ID_RED = K.flat("id-red", (255, 0, 0))
BLACK = K.black()
GREY = K.grey()
WHITE_GREY = K.principled("light-white", (0.85, 0.85, 0.85), 0.6)
DIM_GREY = K.principled("light-dim", (0.3, 0.3, 0.3), 0.6)  # gondolas keep more of their own colour


def wet_id():
    # the ground's wetness as a flat colour: the same noise as the ground's shine
    m = bpy.data.materials.new("id-wet")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(puddles(nt), e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def puddles(nt):
    # 0 dry .. 1 a puddle, from noise on the ground's own coordinates
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.22
    n.inputs["Detail"].default_value = 3.0
    nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.42
    mr.inputs["From Max"].default_value = 0.58
    mr.inputs["To Min"].default_value = 0.25
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
    return mr.outputs["Result"]


def wet_ground():
    m = bpy.data.materials.new("wet-ground")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.03, 0.03, 0.033, 1)
    wet = puddles(nt)
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.42
    rough.inputs["To Max"].default_value = 0.04
    nt.links.new(wet, rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], p.inputs["Roughness"])
    return m


# --- building meshes ----------------------------------------------------------------------

def mesh_obj(name, bm, smooth=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    if smooth:
        K.smooth(o)
    return o


def axes(d):
    z = d.normalized()
    x = z.orthogonal().normalized()
    return x, z.cross(x)


def tube(bm, a, b, r, seg=6):
    a, b = Vector(a), Vector(b)
    x, y = axes(b - a)
    ra, rb = [], []
    for i in range(seg):
        t = i * math.tau / seg
        off = (x * math.cos(t) + y * math.sin(t)) * r
        ra.append(bm.verts.new(a + off))
        rb.append(bm.verts.new(b + off))
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    bm.faces.new(ra[::-1])
    bm.faces.new(rb)


def ring(bm, centre, u, v, rad, r, n=96, seg=6):
    # a torus round centre in the plane of u and v
    c, u, v = Vector(centre), Vector(u), Vector(v)
    w = u.cross(v)
    rings = []
    for i in range(n):
        t = i * math.tau / n
        radial = u * math.cos(t) + v * math.sin(t)
        p = c + radial * rad
        rings.append([bm.verts.new(p + (radial * math.cos(s * math.tau / seg) + w * math.sin(s * math.tau / seg)) * r)
                      for s in range(seg)])
    for i in range(n):
        A, B = rings[i], rings[(i + 1) % n]
        for k in range(seg):
            j = (k + 1) % seg
            bm.faces.new((A[k], A[j], B[j], B[k]))


def box(bm, centre, size, turn=0.0):
    m = Matrix.Translation(Vector(centre)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def cyl(bm, centre, r1, r2, depth, segs=24, axis="Z"):
    rot = {"Z": Matrix.Identity(4), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "X": Matrix.Rotation(math.pi / 2, 4, "Y")}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth,
                          matrix=Matrix.Translation(Vector(centre)) @ rot)


def thing(name, build, *mats, smooth=False):
    bm = bmesh.new()
    build(bm)
    return K.add(mesh_obj(name, bm, smooth), *mats)


# passes: 0 base, 1 light, 2 disc, 3 wet, 4 the turning part's pixels


def static(name, build, mat, smooth=False):
    return thing(name, build, mat, GREY, BLACK, BLACK, BLACK, smooth=smooth)


ROTOR = []  # the turning part: hidden in the backdrop, the disc and wet passes


def turning(name, build, mat, light=None, smooth=False):
    o = thing(name, build, mat, light or WHITE_GREY, BLACK, BLACK, ID_RED, smooth=smooth)
    o.visible_shadow = False  # so the backdrop, rendered without it, matches every frame
    o.visible_glossy = False
    ROTOR.append(o)
    return o


# --- the ground ---------------------------------------------------------------------------

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 60, 0))
ground = bpy.context.object
ground.scale = (400, 300, 1)
K.add(ground, wet_ground(), GREY, BLACK, wet_id(), BLACK)

# --- the wheel ----------------------------------------------------------------------------

STEEL = K.principled("white-steel", (0.7, 0.7, 0.68), 0.35, 0.3)


def rotor_steel(bm):
    for y in (-YR, YR):
        ring(bm, (0, y, 0), (0, 0, 1), (1, 0, 0), R, 0.08, n=120)
        ring(bm, (0, y, 0), (0, 0, 1), (1, 0, 0), RIN, 0.06, n=120)
        for i in range(72):  # the truss between the rims
            a0, a1 = math.radians(i * 5), math.radians(i * 5 + 5)
            r0, r1 = (R, RIN) if i % 2 else (RIN, R)
            tube(bm, (r0 * math.sin(a0), y, r0 * math.cos(a0)), (r1 * math.sin(a1), y, r1 * math.cos(a1)), 0.03, 4)
        for s in range(12):  # spokes, from the hub's flange to the inner rim
            a = math.radians(s * 30)
            fy = -YH if y < 0 else YH
            tube(bm, (0.5 * math.sin(a), fy, 0.5 * math.cos(a)), (RIN * math.sin(a), y, RIN * math.cos(a)), 0.065, 6)
            for d in (-11, 11):  # and thin rods beside them
                b = math.radians(s * 30 + d)
                tube(bm, (0.45 * math.sin(a), fy, 0.45 * math.cos(a)), (RIN * math.sin(b), y, RIN * math.cos(b)), 0.022, 4)
    for i in range(24):  # across between the rims
        a = math.radians(i * 15 + 7.5)
        tube(bm, (R * math.sin(a), -YR, R * math.cos(a)), (R * math.sin(a), YR, R * math.cos(a)), 0.035, 4)
    for s in range(12):  # the gondolas' axles
        a = math.radians(s * 30)
        tube(bm, (RP * math.sin(a), -YR - 0.05, RP * math.cos(a)), (RP * math.sin(a), YR + 0.05, RP * math.cos(a)), 0.05, 6)
    cyl(bm, (0, 0, 0), 0.5, 0.5, 2 * YH, 24, "Y")


wheel = turning("rotor", rotor_steel, STEEL, smooth=False)
wheel.location = (0, 0, H)
HUBCAP = K.principled("hub-cap", (0.55, 0.06, 0.05), 0.3, 0.4)
cap = turning("hubcap", lambda bm: cyl(bm, (0, -YH - 0.06, 0), 0.62, 0.42, 0.14, 24, "Y"), HUBCAP)
cap.location = (0, 0, H)

GONDOLA_COLOURS = ((0.78, 0.06, 0.05), (0.08, 0.24, 0.72), (0.88, 0.62, 0.06), (0.06, 0.52, 0.2),
                   (0.88, 0.32, 0.04), (0.05, 0.52, 0.58))
CANOPY = K.principled("canopy", (0.82, 0.8, 0.72), 0.45)
gondolas = []


def tub(bm):
    box(bm, (0, 0, -0.98), (0.86, 0.98, 0.46))
    box(bm, (0, 0, -1.22), (0.7, 0.8, 0.04))


def canopy(bm):
    cyl(bm, (0, 0, -0.3), 0.62, 0.3, 0.2, 12)


def hangers(bm):
    for y in (-0.5, 0.5):
        tube(bm, (0, y, 0), (0, y * 0.8, -0.3), 0.03, 4)
    for x in (-0.38, 0.38):
        for y in (-0.42, 0.42):
            tube(bm, (x, y, -0.32), (x, y, -0.76), 0.022, 4)


for i in range(12):
    col = K.principled("gondola-%d" % i, GONDOLA_COLOURS[i % len(GONDOLA_COLOURS)], 0.35)
    parts = (turning("tub%d" % i, tub, col, DIM_GREY), turning("canopy%d" % i, canopy, CANOPY, DIM_GREY, smooth=True),
             turning("hang%d" % i, hangers, STEEL))
    gondolas.append(parts)

# the legs: an A-frame each side, the axle through the hub, a platform underneath


def legs(bm):
    for y in (-1.7, 1.7):
        top = Vector((0, y, H))
        for x in (-1, 1):
            foot = Vector((x * 3.9, y * 1.25, 0.3))
            tube(bm, top, foot, 0.15, 8)
            mid = top.lerp(foot, 0.62)
            tube(bm, mid, Vector((0, y * 1.15, mid.z)), 0.07, 6)
        tube(bm, top.lerp(Vector((-3.9, y * 1.25, 0.3)), 0.62), top.lerp(Vector((3.9, y * 1.25, 0.3)), 0.62), 0.07, 6)
    cyl(bm, (0, 0, H), 0.2, 0.2, 3.7, 16, "Y")


static("legs", legs, STEEL, smooth=False)
DECK = K.principled("deck", (0.12, 0.1, 0.09), 0.6)


def deck(bm):
    box(bm, (0, -0.2, 0.17), (8.6, 4.4, 0.34))
    for k in range(3):
        box(bm, (0, -2.6 - 0.3 * k, 0.11 - 0.035 * k), (3.0, 0.3, 0.22 - 0.07 * k))


static("deck", deck, DECK)
RAIL = K.principled("rail", (0.55, 0.5, 0.2), 0.4, 0.7)


def rails(bm):
    for x0, x1 in ((-4.2, -1.6), (1.6, 4.2)):
        tube(bm, (x0, -2.35, 1.2), (x1, -2.35, 1.2), 0.03, 4)
        for k in range(6):
            x = x0 + (x1 - x0) * k / 5
            tube(bm, (x, -2.35, 0.34), (x, -2.35, 1.2), 0.025, 4)


static("rails", rails, RAIL)
BOOTH = K.principled("booth", (0.5, 0.08, 0.06), 0.5)
static("booth", lambda bm: box(bm, (5.2, -3.2, 1.15), (1.5, 1.3, 2.3)), BOOTH)
static("booth-roof", lambda bm: box(bm, (5.2, -3.2, 2.38), (1.9, 1.7, 0.16)), CANOPY)
WARM = K.emission("warm-glass", (1.0, 0.72, 0.42), 6.0)
static("booth-window", lambda bm: box(bm, (5.2, -3.86, 1.45), (0.9, 0.04, 0.6)), WARM)
booth_lamp = K.point("booth-lamp", (5.2, -4.4, 1.6), 0, 0.2, (1.0, 0.72, 0.45))

# --- the camera, and somewhere on the ground for a thing to sit at a place on the screen ---

YAW = math.radians(20)
CAM_D = 30.0
LENS = 64.0
cam_at = Vector((CAM_D * math.sin(YAW), -CAM_D * math.cos(YAW), 1.7))
cam = K.camera(cam_at, (0, 0, 3.7), lens=LENS)
FPX = LENS / 36.0 * 128
fwd = Vector((-math.sin(YAW), math.cos(YAW), 0))
right = Vector((math.cos(YAW), math.sin(YAW), 0))


def at_screen(sx, depth):
    # the ground point depth m in front of the camera that is at sx on the screen
    p = cam_at + fwd * depth + right * ((sx - 64) / FPX * depth)
    return Vector((p.x, p.y, 0))


# --- the carousel -------------------------------------------------------------------------

CX = at_screen(16, 23)
CR = 2.9
ROOF_Z = 3.25
APEX_Z = 4.75
STRIPE_A = K.principled("stripe-red", (0.55, 0.035, 0.04), 0.5)
STRIPE_B = K.principled("stripe-cream", (0.8, 0.7, 0.5), 0.5)
GOLD = K.principled("gold", (0.75, 0.52, 0.18), 0.3, 0.9)
BRASS = K.principled("brass", (0.8, 0.6, 0.25), 0.25, 1.0)
HORSE = K.principled("horse", (0.82, 0.8, 0.76), 0.4)
WOOD = K.principled("dark-wood", (0.16, 0.05, 0.035), 0.55)


def roof(odd):
    def build(bm):
        n = 16
        apex = bm.verts.new(CX + Vector((0, 0, APEX_Z)))
        for i in range(n):
            if i % 2 != odd:
                continue
            a0, a1 = i * math.tau / n, (i + 1) * math.tau / n
            v0 = bm.verts.new(CX + Vector((CR * math.cos(a0), CR * math.sin(a0), ROOF_Z)))
            v1 = bm.verts.new(CX + Vector((CR * math.cos(a1), CR * math.sin(a1), ROOF_Z)))
            bm.faces.new((apex, v0, v1))
    return build


static("roof-a", roof(0), STRIPE_A)
static("roof-b", roof(1), STRIPE_B)


def carousel_body(bm):
    cyl(bm, CX + Vector((0, 0, 0.18)), CR - 0.2, CR - 0.2, 0.36, 32)
    cyl(bm, CX + Vector((0, 0, 1.6)), 0.4, 0.4, 3.2, 16)


static("carousel-base", carousel_body, WOOD)
static("valance", lambda bm: cyl(bm, CX + Vector((0, 0, ROOF_Z - 0.2)), CR + 0.02, CR + 0.02, 0.42, 32), GOLD)
static("finial", lambda bm: (cyl(bm, CX + Vector((0, 0, APEX_Z + 0.25)), 0.05, 0.05, 0.5, 6),
                             cyl(bm, CX + Vector((0, 0, APEX_Z + 0.55)), 0.14, 0.0, 0.28, 8)), GOLD)


def poles(bm):
    for ring_r, n in ((CR - 0.6, 12), (CR - 1.4, 8)):
        for i in range(n):
            a = (i + 0.5 * (n == 8)) * math.tau / n
            p = CX + Vector((ring_r * math.cos(a), ring_r * math.sin(a), 0))
            tube(bm, p + Vector((0, 0, 0.36)), p + Vector((0, 0, ROOF_Z - 0.4)), 0.035, 6)


def horses(bm):
    for ring_r, n in ((CR - 0.6, 12), (CR - 1.4, 8)):
        for i in range(n):
            a = (i + 0.5 * (n == 8)) * math.tau / n
            p = CX + Vector((ring_r * math.cos(a), ring_r * math.sin(a), 1.0 + 0.35 * math.sin(i * 2.1)))
            box(bm, p, (0.75, 0.2, 0.32), a + math.pi / 2)
            box(bm, p + Vector((0.32 * math.cos(a + math.pi / 2), 0.32 * math.sin(a + math.pi / 2), 0.25)), (0.14, 0.14, 0.34),
                a + math.pi / 2)


static("poles", poles, BRASS)
static("horses", horses, HORSE)
carousel_lamp = K.point("carousel-lamp", CX + Vector((0, 0, 2.6)), 0, 0.5, (1.0, 0.75, 0.5))

# --- two stalls, facing the camera ----------------------------------------------------------

STALL_WALL = K.principled("stall-wall", (0.22, 0.06, 0.05), 0.6)
STALL_WALL2 = K.principled("stall-wall-2", (0.05, 0.1, 0.22), 0.6)
COUNTER = K.principled("counter", (0.3, 0.16, 0.07), 0.5)
BLUE_A = K.principled("stripe-blue", (0.04, 0.12, 0.5), 0.5)
stall_lamps = []
festoon = []  # bulbs strung along the stalls' fronts: (position, string)


def stall(n, sx, depth, wall, stripe):
    c = at_screen(sx, depth)
    face = YAW  # its front (-y) towards the camera
    W, D, Hs = 2.9, 2.0, 2.5
    rot = Matrix.Rotation(face, 4, "Z")

    def P(x, y, z):
        return c + (rot @ Vector((x, y, z)))

    def body(bm):
        box(bm, P(0, D / 2, Hs / 2), (W, 0.1, Hs), face)  # back
        for x in (-W / 2, W / 2):
            box(bm, P(x, D / 2 - 0.5, Hs / 2), (0.1, 1.0, Hs), face)
            box(bm, P(x, -D / 2 + 0.1, Hs / 2 + 0.2), (0.12, 0.12, Hs + 0.4), face)  # front posts
        box(bm, P(0, 0.2, Hs + 0.05), (W, D, 0.1), face)  # top
        box(bm, P(0, -D / 2 + 0.95, Hs + 0.45), (W * 0.8, 0.08, 0.6), face)  # the board above

    static("stall%d" % n, body, wall)
    static("counter%d" % n, lambda bm: box(bm, P(0, -D / 2 + 0.35, 0.55), (W - 0.2, 0.5, 1.1), face), COUNTER)

    def awning(odd):
        def build(bm):
            k = 9
            for i in range(k):
                if i % 2 != odd:
                    continue
                x0 = -W / 2 - 0.1 + (W + 0.2) * i / k
                x1 = -W / 2 - 0.1 + (W + 0.2) * (i + 1) / k
                vs = [bm.verts.new(P(x, y, z)) for x, y, z in
                      ((x0, -D / 2 + 0.3, Hs + 0.1), (x1, -D / 2 + 0.3, Hs + 0.1), (x1, -D / 2 - 0.65, Hs - 0.35),
                       (x0, -D / 2 - 0.65, Hs - 0.35))]
                bm.faces.new(vs)
                # a scalloped flap hanging off the front edge
                xm = (x0 + x1) / 2
                f = [bm.verts.new(P(x, -D / 2 - 0.65, z)) for x, z in ((x0, Hs - 0.35), (x1, Hs - 0.35), (xm, Hs - 0.6))]
                bm.faces.new(f)
        return build

    static("awning%d-a" % n, awning(0), stripe)
    static("awning%d-b" % n, awning(1), STRIPE_B)

    def prizes(which):
        def build(bm):
            for row, z in enumerate((1.35, 1.85)):
                for i in range(7):
                    if (i + row + n) % 3 != which:
                        continue
                    x = -W / 2 + 0.35 + (W - 0.7) * i / 6
                    bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.17 + 0.05 * ((i * 7 + row) % 3) / 2,
                                              matrix=Matrix.Translation(P(x, D / 2 - 0.25, z)))
        return build

    for k, col in enumerate(((0.7, 0.1, 0.4), (0.1, 0.5, 0.7), (0.8, 0.6, 0.1))):
        static("prizes%d-%d" % (n, k), prizes(k), K.principled("prize%d-%d" % (n, k), col, 0.6))
    lamp = K.point("stall-lamp%d" % n, P(0, -0.1, Hs - 0.25), 0, 0.3, (1.0, 0.7, 0.42))
    stall_lamps.append(lamp)
    static("strip%d" % n, lambda bm: box(bm, P(0, -D / 2 + 0.15, Hs - 0.08), (W - 0.3, 0.06, 0.06), face), WARM)
    # bulbs along the awning's front edge, sagging between the posts
    for i in range(9):
        u = i / 8
        festoon.append((tuple(P(-W / 2 + W * u, -D / 2 - 0.72, Hs - 0.4 - 0.22 * 4 * u * (1 - u))), n))


stall(0, 101, 19.0, STALL_WALL, STRIPE_A)
stall(1, 125, 18.0, STALL_WALL2, BLUE_A)

# --- pines ----------------------------------------------------------------------------------

PINE = K.principled("pine", (0.012, 0.04, 0.022), 0.8)
TRUNK = K.principled("trunk", (0.05, 0.03, 0.02), 0.8)


def pine(n, p, h):
    def build(bm):
        tiers = 5
        for k in range(tiers):
            z0 = h * (0.15 + 0.16 * k)
            rad = h * 0.27 * (1 - k / (tiers + 0.6))
            cyl(bm, p + Vector((0, 0, z0 + h * 0.13)), rad, 0.0, h * 0.3, 10)
    static("pine%d" % n, build, PINE)
    static("trunk%d" % n, lambda bm: cyl(bm, p + Vector((0, 0, h * 0.1)), h * 0.03, h * 0.03, h * 0.2, 6), TRUNK)


for n, (sx, depth, h) in enumerate(((4, 46, 10.5), (13, 52, 8.5), (-2, 40, 9.0), (114, 47, 11.0), (124, 42, 9.5),
                                    (106, 56, 8.0), (40, 62, 7.5), (88, 64, 8.5), (60, 70, 7.0))):
    pine(n, at_screen(sx, depth), h)

# --- lights -------------------------------------------------------------------------------

BULBS = []  # the wheel's bulbs: (base angle in degrees, radius, y); rim first, then spokes
for j in range(NRIM):
    BULBS.append((j * 10.0, R, BULB_Y))
for s in range(12):
    for rho in SPOKE_AT:
        y = -YH + (rho - 0.5) / (RIN - 0.5) * (YH - YR)
        BULBS.append((s * 30.0, rho, y - 0.1))


def bulb_at(b, theta):
    a = math.radians(b[0] + theta)
    return Vector((b[1] * math.sin(a), b[2], H + b[1] * math.cos(a)))


wheel_lights = [K.point("bulb%d" % i, (0, 0, 0), 0, 0.06) for i in range(len(BULBS))]
moon = K.sun("moon", (math.radians(60), 0, math.radians(215)), colour=(0.6, 0.7, 1.0), angle=2)
bpy.ops.object.light_add(type="AREA", location=(4, -24, 9))
fill = bpy.context.object
fill.data.shape = "RECTANGLE"
fill.data.size, fill.data.size_y = 12, 6
fill.data.color = (0.55, 0.62, 1.0)
fill.rotation_euler = (Vector((0, 0, 5)) - fill.location).to_track_quat("-Z", "Y").to_euler()



def set_angle(theta):
    for o in (wheel, cap):
        o.rotation_euler = (0, math.radians(theta), 0)
    for i, parts in enumerate(gondolas):
        a = math.radians(i * 30 + theta)
        for o in parts:
            o.location = (RP * math.sin(a), 0, H + RP * math.cos(a))
    for o, b in zip(wheel_lights, BULBS):
        o.location = bulb_at(b, theta) + Vector((0, -0.06, 0))
    bpy.context.view_layer.update()


def show(rotor, disc_on=False):
    for o in ROTOR:
        o.hide_render = not rotor
    disc.hide_render = not disc_on


def lights_base():
    K.use(0)
    K.world_colour((0.006, 0.009, 0.024), 1.0)
    moon.data.energy = 0.12
    fill.data.energy = 600
    carousel_lamp.data.energy = 420
    booth_lamp.data.energy = 30
    for o in stall_lamps:
        o.data.energy = 140
    for o in wheel_lights:
        o.data.energy = 0.0


def lights_off():
    K.world_colour((0, 0, 0), 0.0)
    for o in [moon, fill, carousel_lamp, booth_lamp] + stall_lamps + wheel_lights:
        o.data.energy = 0.0


def lights_wheel():
    K.use(1)
    lights_off()
    for o in wheel_lights:
        o.data.energy = LIGHT_W


# --- where things are on the screen ---------------------------------------------------------

set_angle(0)
info = {"F": F, "M": M, "nrim": NRIM, "nb": len(BULBS)}
info["hub"] = K.screen((0, -YH - 0.14, H))[:2]
info["horizon"] = K.screen(cam_at + fwd * 5000)[1]
pos = []
for m in range(M + 1):
    th = m * 30.0 / M
    row = []
    for b in BULBS:
        p = bulb_at(b, th)
        x, y, _ = K.screen(p)
        mx, my, _ = K.screen((p.x, p.y, -p.z))
        row.append([round(x, 3), round(y, 3), round(mx, 3), round(my, 3)])
    pos.append(row)
info["pos"] = pos
info["angles"] = [b[0] for b in BULBS]
static_bulbs = []
roof_n = 24
for i in range(roof_n):  # round the carousel's roof edge
    a = i * math.tau / roof_n
    static_bulbs.append((CX + Vector(((CR + 0.06) * math.cos(a), (CR + 0.06) * math.sin(a), ROOF_Z - 0.02)), "ring", i))
for i in range(8):  # strings up the roof
    a = (i + 0.5) * math.tau / 8
    for k in (0.3, 0.55, 0.8):
        rr = CR * (1 - k) + 0.05
        static_bulbs.append((CX + Vector((rr * math.cos(a), rr * math.sin(a), ROOF_Z + (APEX_Z - ROOF_Z) * k + 0.05)), "roof", i))
for p, n in festoon:
    static_bulbs.append((Vector(p), "stall%d" % n, 0))
sb = []
for p, kind, i in static_bulbs:
    v = K.seen(p, 0.07)
    if v < 0.35:
        continue
    x, y, _ = K.screen(p)
    mx, my, _ = K.screen((p.x, p.y, -p.z))
    sb.append({"x": x, "y": y, "mx": mx, "my": my, "seen": v, "kind": kind, "i": i})
info["static"] = sb
# a disc where the front bulbs are, for the disc pass only
disc = thing("disc", lambda bm: cyl(bm, (0, BULB_Y, H), R + 0.25, R + 0.25, 0.02, 64, "Y"), ID_RED, ID_RED, ID_RED)
disc.hide_render = True
# the turning part's box on the screen, for rendering only that much of each frame
xs, ys = [], []
for th in range(0, 360, 5):
    for rad, dz in ((R + 0.2, 0), (RP, -1.3), (RP + 0.6, -0.4), (RP - 0.6, -0.4)):
        a = math.radians(th)
        for yy in (-YR - 0.3, YR + 0.3):
            x, y, _ = K.screen((rad * math.sin(a), yy, H + rad * math.cos(a) + dz))
            xs.append(x)
            ys.append(y)
box_px = [max(0, int(min(xs)) - 4), max(0, int(min(ys)) - 4), min(128, int(max(xs)) + 5), min(128, int(max(ys)) + 5)]
info["box"] = box_px
info["top"] = K.screen((0, 0, H + R))[1]
info["base"] = K.screen((0, 0, 0))[1]
info["carousel"] = [K.screen(CX)[:2], K.screen(CX + Vector((0, 0, APEX_Z)))[:2]]
with open(os.path.join(OUT, "wheel3d.json"), "w") as f:
    json.dump(info, f)
print("WHEEL3D INFO", {k: info[k] for k in ("hub", "horizon", "box", "top", "base", "carousel")}, "static", len(sb))

# --- renders ------------------------------------------------------------------------------

only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
set_angle(0)
show(False)
lights_base()
K.render("base")
lights_wheel()
K.render("light", samples=max(8, SAMPLES // 2))
if only == "backdrop":
    print("WHEEL3D DONE (backdrop only)")
    sys.exit(0)
lights_off()
show(False, True)
K.use(2)
K.render("disc", ids=True)
show(False)
K.use(3)
K.render("wet", ids=True)
show(True)
r = scene.render
r.use_border = True
r.use_crop_to_border = False
x0, y0, x1, y1 = box_px
r.border_min_x, r.border_max_x = x0 / 128, x1 / 128
r.border_min_y, r.border_max_y = 1 - y1 / 128, 1 - y0 / 128
for k in range(F):
    set_angle(k * 30.0 / F)
    lights_base()
    K.render("f%02d_base" % k)
    lights_wheel()
    K.render("f%02d_light" % k, samples=max(8, SAMPLES // 2))
    lights_off()
    K.use(4)
    K.render("f%02d_id" % k, ids=True)
    print("WHEEL3D frame", k)
print("WHEEL3D DONE")
