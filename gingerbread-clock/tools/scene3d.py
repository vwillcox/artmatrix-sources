"""Gingerbread Clock's art, made in Blender:

    blender -b -P tools/scene3d.py -- OUT [bg|bead|bag|knife|man|all] [--samples 64]

One Blender unit is one board pixel. The biscuit scene is seen from straight above by an
orthographic camera 128 units wide, so the render lines up with the screen: board pixel
(px, py) is world (px - 64, 64 - py). Sprites are rendered under the same light, each in
its own small scene with a shadow catcher under it, so their soft shadows fall the same
way as the biscuit's (the sun is up and to the left).

Writes OUT/bg.png (512 px), OUT/bead.png, OUT/bag.png, OUT/knife.png, OUT/man0..4.png and
OUT/anchors.json (where the bag's nozzle tip and the knife's blade land in their pictures).
tools/pack.py turns them into the plugin's art.bin.
"""
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "art3d/out"
WHAT = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else "all"
SAMPLES = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 64
os.makedirs(OUT, exist_ok=True)
ANCHORS = os.path.join(OUT, "anchors.json")
anchors = json.load(open(ANCHORS)) if os.path.exists(ANCHORS) else {}

# the biscuit: a squircle (|x|^4 + |y|^4 = A^4) with a fluted cutter edge
A = 63.0
FLUTES = 32
FLUTE = 0.022
EDGE_T = 4.5  # height of the top at the rim
DOME = 3.4  # and how much higher the middle is
ROUND = 2.2  # radius of the rounded rim
SUN_DIR = Vector((0.9, -1.0, -1.5)).normalized()  # light travels from up-left toward down-right


# --- scene, light, materials ----------------------------------------------------------
def reset(size_x, size_y=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.dither_intensity = 0.0
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.resolution_x = size_x
    sc.render.resolution_y = size_y or size_x
    w = bpy.data.worlds.new("world")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.95, 0.88, 0.80, 1)
    bg.inputs["Strength"].default_value = 0.55
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy = 3.6
    ld.angle = math.radians(10)
    ld.color = (1.0, 0.96, 0.9)
    sun = bpy.data.objects.new("sun", ld)
    sun.rotation_euler = SUN_DIR.to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    return sc


def camera(cx, cy, width, height=None):
    # orthographic, straight down, centred on world (cx, cy), seeing width x height units
    sc = bpy.context.scene
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    data.ortho_scale = max(width, height or width)
    cam = bpy.data.objects.new("cam", data)
    cam.location = (cx, cy, 200)
    data.clip_end = 400
    sc.collection.objects.link(cam)
    sc.camera = cam
    bpy.context.view_layer.update()
    return cam


def to_px(cam, p, size_x, size_y):
    c = world_to_camera_view(bpy.context.scene, cam, Vector(p))
    return c.x * size_x, (1 - c.y) * size_y


def node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def sock(n, ident, out=False):
    for s in (n.outputs if out else n.inputs):
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def principled(name, colour, rough=0.5, metal=0.0, coat=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*colour, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.08
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = (0.6, 0.6, 0.6)
        p.inputs["Subsurface Scale"].default_value = 0.4
    return m


def icing_material(name="icing"):
    # royal icing: bright, a little translucent, glossy with a soft sheen
    return principled(name, (0.93, 0.92, 0.88), rough=0.32, coat=0.35, sss=0.15)


def gingerbread_material(name="ginger", rim_attr=True, scale=1.0):
    # baked biscuit: browns from a noise, darker toward the rim, spice flecks and fine pores
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.5
    p.inputs["Coat Weight"].default_value = 0.18
    p.inputs["Coat Roughness"].default_value = 0.25
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = node(nt, "ShaderNodeTexNoise", Scale=0.16 / scale, Detail=8.0, Roughness=0.62)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.25, 0.085, 0.022, 1)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.46, 0.18, 0.05, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    colour = ramp.outputs["Color"]
    if rim_attr:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "rim"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        sock(mix, "B_Color").default_value = (0.55, 0.38, 0.28, 1)
        nt.links.new(attr.outputs["Fac"], sock(mix, "Factor_Float"))
        nt.links.new(colour, sock(mix, "A_Color"))
        colour = sock(mix, "Result_Color", True)
    # dark spice flecks
    vor = node(nt, "ShaderNodeTexVoronoi", Scale=0.55 / scale, Randomness=1.0)
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    fleck = nt.nodes.new("ShaderNodeMath")
    fleck.operation = "LESS_THAN"
    fleck.inputs[1].default_value = 0.09
    nt.links.new(vor.outputs["Distance"], fleck.inputs[0])
    mix2 = nt.nodes.new("ShaderNodeMix")
    mix2.data_type = "RGBA"
    sock(mix2, "B_Color").default_value = (0.14, 0.05, 0.02, 1)
    nt.links.new(fleck.outputs["Value"], sock(mix2, "Factor_Float"))
    nt.links.new(colour, sock(mix2, "A_Color"))
    nt.links.new(sock(mix2, "Result_Color", True), p.inputs["Base Color"])
    # pores and a gentle bumpy bake
    pores = node(nt, "ShaderNodeTexNoise", Scale=0.9 / scale, Detail=8.0, Roughness=0.7)
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"])
    bump = node(nt, "ShaderNodeBump", Strength=0.6, Distance=0.8)
    nt.links.new(pores.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    obj = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    return obj


def shadow_catcher(size=200):
    obj = mesh_object("catcher", [(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [(0, 1, 2, 3)],
                      principled("catch", (0.5, 0.4, 0.3)), smooth=False)
    obj.is_shadow_catcher = True
    return obj


def tube(name, points, radius, mat, closed=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
    sp.use_cyclic_u = closed
    obj = link(bpy.data.objects.new(name, cu))
    cu.materials.append(mat)
    return obj


def render(name):
    sc = bpy.context.scene
    sc.render.film_transparent = True
    sc.render.filepath = os.path.join(os.path.abspath(OUT), name + ".png")
    bpy.ops.render.render(write_still=True)


# --- the biscuit ---------------------------------------------------------------------
def outline(t):
    c, s = math.cos(t), math.sin(t)
    r = A / (abs(c) ** 4 + abs(s) ** 4) ** 0.25
    r *= 1 + FLUTE * math.cos(FLUTES * t)
    return r * c, r * s


def frac(x, y):
    # 0 at the middle of the biscuit, 1 at its rim (flutes ignored)
    return ((abs(x) / A) ** 4 + (abs(y) / A) ** 4) ** 0.25


def surface(x, y):
    s = min(1.0, frac(x, y))
    return EDGE_T + DOME * (1 - s * s)


def biscuit():
    n = 256
    tops = [i / 12 for i in range(1, 12)] + [0.95]
    verts, faces, rim = [(0, 0, EDGE_T + DOME)], [], [0.0]
    rings = []
    for s in tops:
        ring = []
        for i in range(n):
            x, y = outline(i / n * math.tau)
            ring.append(len(verts))
            verts.append((x * s, y * s, EDGE_T + DOME * (1 - s * s)))
            rim.append(max(0.0, (s - 0.55) / 0.45) ** 2 * 0.7)
        rings.append(ring)
    # the rounded rim: a quarter circle out and down, then the side
    s0 = tops[-1]
    top_z = EDGE_T + DOME * (1 - s0 * s0)
    for k in range(1, 7):
        phi = k / 6 * math.pi / 2
        out = ROUND * math.sin(phi)
        down = ROUND * (1 - math.cos(phi))
        ring = []
        for i in range(n):
            x, y = outline(i / n * math.tau)
            r = math.hypot(x, y)
            g = s0 + (out + (1 - s0) * r - ROUND) / r
            ring.append(len(verts))
            verts.append((x * g, y * g, top_z - down))
            rim.append(0.75 + 0.25 * k / 6)
        rings.append(ring)
    ring = []
    for i in range(n):
        x, y = verts[rings[-1][i]][:2]
        ring.append(len(verts))
        verts.append((x, y, 0.0))
        rim.append(1.0)
    rings.append(ring)
    for i in range(n):
        faces.append((0, rings[0][i], rings[0][(i + 1) % n]))
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append((a[i], b[i], b[j], a[j]))
    obj = mesh_object("biscuit", verts, faces, gingerbread_material())
    attr = obj.data.attributes.new("rim", "FLOAT", "POINT")
    attr.data.foreach_set("value", rim)
    return obj


def board():
    # floured wooden board under the biscuit, seen at the corners
    m = bpy.data.materials.new("wood")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.7
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = node(nt, "ShaderNodeTexWave", Scale=0.035, Distortion=6.0, Detail=3.0)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.36, 0.22, 0.11, 1)
    ramp.color_ramp.elements[1].color = (0.55, 0.37, 0.2, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    flour = node(nt, "ShaderNodeTexNoise", Scale=0.12, Detail=8.0, Roughness=0.7)
    nt.links.new(tc.outputs["Object"], flour.inputs["Vector"])
    fr = nt.nodes.new("ShaderNodeValToRGB")
    fr.color_ramp.elements[0].position = 0.5
    fr.color_ramp.elements[1].position = 0.68
    nt.links.new(flour.outputs["Fac"], fr.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    sock(mix, "B_Color").default_value = (0.85, 0.82, 0.76, 1)
    nt.links.new(fr.outputs["Color"], sock(mix, "Factor_Float"))
    nt.links.new(ramp.outputs["Color"], sock(mix, "A_Color"))
    nt.links.new(sock(mix, "Result_Color", True), p.inputs["Base Color"])
    mesh_object("board", [(-150, -150, -0.5), (150, -150, -0.5), (150, 150, -0.5), (-150, 150, -0.5)], [(0, 1, 2, 3)], m, smooth=False)


def scallops(mat):
    # a piped border of little arcs, 5 px in from the cutter edge
    pts = []
    k = 30
    for i in range(720):
        t = i / 720 * math.tau
        x, y = outline(t)
        r = math.hypot(x, y)
        bulge = 1.4 * abs(math.sin(k * t / 2))
        g = (r - 5.6 + bulge) / r
        px, py = x * g, y * g
        pts.append((px, py, surface(px, py) + 0.55))
    tube("border", pts, 0.95, mat, closed=True)


def gumdrop(x, y, colour, r=5.8):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=32, ring_count=16, location=(x, y, surface(x, y) - 0.6))
    o = bpy.context.active_object
    o.scale = (1, 1, 0.78)
    for poly in o.data.polygons:
        poly.use_smooth = True
    m = principled("gum%.2f%.2f" % (colour[0], colour[1]), colour, rough=0.42, coat=0.6, sss=0.25)
    # sugar crystals: a fine sparkly bump
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = node(nt, "ShaderNodeTexVoronoi", Scale=1.6)
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    bump = node(nt, "ShaderNodeBump", Strength=0.5, Distance=0.3)
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    o.data.materials.append(m)


SPRINKLE_COLOURS = [(1.0, 0.25, 0.45), (1.0, 0.85, 0.15), (0.2, 0.55, 1.0), (0.25, 0.85, 0.35), (1.0, 0.5, 0.1), (0.95, 0.95, 0.95)]
GUMDROPS = [(36, 22, (0.85, 0.05, 0.08)), (64, 19, (0.1, 0.62, 0.15)), (92, 22, (0.95, 0.6, 0.03)),
            (26, 106, (0.95, 0.6, 0.03)), (102, 106, (0.85, 0.05, 0.08))]
DIGIT_BAND = (8, 41, 120, 89)  # px box kept clear for the piped time


def sprinkles():
    rnd = random.Random(7)
    mats = [principled("spr%d" % i, c, rough=0.35, coat=0.5) for i, c in enumerate(SPRINKLE_COLOURS)]
    placed = 0
    tries = 0
    while placed < 34 and tries < 5000:
        tries += 1
        px, py = rnd.uniform(14, 114), rnd.uniform(11, 117)
        if DIGIT_BAND[0] < px < DIGIT_BAND[2] and DIGIT_BAND[1] < py < DIGIT_BAND[3]:
            continue
        if any((px - gx) ** 2 + (py - gy) ** 2 < 9 ** 2 for gx, gy, _c in GUMDROPS):
            continue
        if frac(px - 64, 64 - py) > 0.82:
            continue
        if 46 < px < 82 and py > 92:
            continue  # where the gingerbread man stops to throw his sprinkles
        x, y = px - 64, 64 - py
        bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=3.4, vertices=10, location=(x, y, surface(x, y) + 0.3),
                                            rotation=(math.pi / 2, 0, rnd.uniform(0, math.pi)))
        o = bpy.context.active_object
        o.data.materials.append(mats[rnd.randrange(len(mats))])
        placed += 1


def make_bg():
    reset(512)
    camera(0, 0, 128)
    board()
    biscuit()
    icing = icing_material()
    scallops(icing)
    for gx, gy, c in GUMDROPS:
        gumdrop(gx - 64, 64 - gy, c)
    sprinkles()
    render("bg")


# --- sprites -------------------------------------------------------------------------
def sprite_scene(w, h, scale, cx, cy):
    # a w x h sprite, rendered scale times bigger, centred on world (cx, cy)
    sc = reset(w * scale, h * scale)
    cam = camera(cx, cy, w, h)
    shadow_catcher()
    return sc, cam


def make_bead():
    # one bead of icing: a squashed blob, its centre over the middle of a 7x7 sprite
    sprite_scene(7, 7, 12, 0, 0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=2.35, segments=48, ring_count=24, location=(0, 0, 1.15))
    o = bpy.context.active_object
    o.scale = (1, 1, 0.62)
    for poly in o.data.polygons:
        poly.use_smooth = True
    o.data.materials.append(icing_material())
    render("bead")


def make_bag():
    # a parchment piping bag full of icing, its metal nozzle's tip at world (0, 0), the bag
    # rising up and to the right toward us
    w, h, scale = 36, 40, 8
    cx, cy = 14, 16
    sc, cam = sprite_scene(w, h, scale, cx, cy)
    axis = Vector((0.5, 0.62, 0.6)).normalized()
    tip = Vector((0, 0, 1.6))
    rot = axis.to_track_quat("Z", "Y")
    # nozzle
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.45, radius2=1.6, depth=3.6)
    noz = bpy.context.active_object
    noz.rotation_mode = "QUATERNION"
    noz.rotation_quaternion = rot
    noz.location = tip + axis * 1.8
    noz.data.materials.append(principled("steel", (0.85, 0.86, 0.88), rough=0.22, metal=1.0))
    # bag: a cone, wrinkled
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=1.5, radius2=7.2, depth=22, end_fill_type="NOTHING")
    bag = bpy.context.active_object
    bag.rotation_mode = "QUATERNION"
    bag.rotation_quaternion = rot
    bag.location = tip + axis * (3.2 + 11)
    sub = bag.modifiers.new("sub", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    for poly in bag.data.polygons:
        poly.use_smooth = True
    m = principled("parchment", (0.93, 0.9, 0.84), rough=0.45, sss=0.3)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wav = node(nt, "ShaderNodeTexWave", Scale=0.12, Distortion=3.0, Detail=2.0)
    nt.links.new(tc.outputs["Object"], wav.inputs["Vector"])
    bump = node(nt, "ShaderNodeBump", Strength=0.5, Distance=0.5)
    nt.links.new(wav.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    bag.data.materials.append(m)
    # the twisted top
    bpy.ops.mesh.primitive_uv_sphere_add(radius=4.6, segments=32, ring_count=16)
    top = bpy.context.active_object
    top.rotation_mode = "QUATERNION"
    top.rotation_quaternion = rot
    top.scale = (1, 1, 0.55)
    top.location = tip + axis * 25.5
    for poly in top.data.polygons:
        poly.use_smooth = True
    top.data.materials.append(m)
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=2.2, radius2=0.6, depth=5)
    twist = bpy.context.active_object
    twist.rotation_mode = "QUATERNION"
    twist.rotation_quaternion = rot
    twist.location = tip + axis * 29.5
    twist.data.materials.append(m)
    # a bead of icing at the nozzle
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.9, location=tip + Vector((0, 0, -0.5)))
    bpy.context.active_object.data.materials.append(icing_material())
    render("bag")
    anchors["bag_tip"] = to_px(cam, (0, 0, 0), w, h)


def make_knife():
    # an offset palette knife from above: a long rounded steel blade pointing down, the
    # scraping edge on its right, a wooden handle up top. blade centre at world x = 0, its
    # end at world y = 0
    w, h, scale = 12, 72, 6
    sc, cam = sprite_scene(w, h, scale, 0, 34)
    bw, bl = 5.6, 46.0
    pts = []
    for i in range(13):
        a = math.pi + i / 12 * math.pi
        pts.append((bw / 2 * math.cos(a), bw / 2 + bw / 2 * math.sin(a)))
    pts += [(bw / 2, bl), (-bw / 2, bl)]
    verts = [(x, y, 0.9) for x, y in pts]
    blade = mesh_object("blade", verts, [list(range(len(verts)))], principled("steel", (0.78, 0.8, 0.84), rough=0.3, metal=1.0), smooth=False)
    sol = blade.modifiers.new("sol", "SOLIDIFY")
    sol.thickness = 0.4
    bev = blade.modifiers.new("bev", "BEVEL")
    bev.width = 0.15
    # a smear of icing along the blade's working edge
    bpy.ops.mesh.primitive_cylinder_add(radius=0.55, depth=30, location=(bw / 2 - 0.9, 20, 1.4), rotation=(math.pi / 2, 0, 0))
    bpy.context.active_object.data.materials.append(icing_material())
    # the bent neck and the handle
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, bl + 1.5, 2.2))
    neck = bpy.context.active_object
    neck.scale = (2.4, 3.5, 0.8)
    neck.data.materials.append(principled("steel2", (0.7, 0.72, 0.76), rough=0.35, metal=1.0))
    bpy.ops.mesh.primitive_cylinder_add(radius=2.5, depth=20, vertices=32, location=(0, bl + 12.5, 4.0), rotation=(math.pi / 2, 0, 0))
    handle = bpy.context.active_object
    bev = handle.modifiers.new("bev", "BEVEL")
    bev.width = 1.2
    bev.segments = 4
    for poly in handle.data.polygons:
        poly.use_smooth = True
    handle.data.materials.append(principled("handle", (0.42, 0.2, 0.08), rough=0.4, coat=0.5))
    render("knife")
    anchors["knife_end"] = to_px(cam, (0, 0, 0), w, h)


# the gingerbread man: a metaball body, flattened, with icing details
MAN_POSES = [
    # (left arm, right arm, left leg, right leg) in degrees from hanging straight down,
    # outward positive; lean and lift
    ((70, 20, 35, 5), -8, 0.0),
    ((45, 45, 18, 18), -8, 1.0),
    ((20, 70, 5, 35), -8, 0.0),
    ((45, 45, 18, 18), -8, 1.0),
    ((150, 150, 25, 25), 0, 0.0),  # cheer: arms up
]


def make_man(k):
    w, h, scale = 32, 36, 8
    sc, cam = sprite_scene(w, h, scale, 0, 0)
    (la, ra, ll, rl), lean, lift = MAN_POSES[k]
    root = link(bpy.data.objects.new("root", None))
    root.rotation_euler = (0, 0, math.radians(lean))
    root.location = (0, -1 + lift, 0)
    mb = bpy.data.metaballs.new("man")
    mb.resolution = 0.22
    mb.render_resolution = 0.22
    mb.threshold = 0.6
    man = link(bpy.data.objects.new("man", mb))
    man.parent = root
    man.scale = (1, 1, 0.42)
    man.location = (0, 0, 2.2)
    head = mb.elements.new()
    head.co = (0, 9.6, 0)
    head.radius = 5.6
    body = mb.elements.new()
    body.type = "ELLIPSOID"
    body.co = (0, -0.8, 0)
    body.radius = 6.4
    body.size_x, body.size_y, body.size_z = 0.86, 1.15, 1.0
    limbs = []

    def limb(px, py, angle, side, length, radius):
        # a capsule hanging from (px, py), swung outward by angle
        a = math.radians(angle) * side
        dx, dy = math.sin(a), -math.cos(a)
        e = mb.elements.new()
        e.type = "CAPSULE"
        e.radius = radius
        e.size_x = length / 2
        e.co = (px + dx * length / 2, py + dy * length / 2, 0)
        e.rotation = Euler((0, 0, math.atan2(dy, dx))).to_quaternion()
        limbs.append((px + dx * (length - 0.6), py + dy * (length - 0.6), dx, dy, radius))

    limb(-4.6, 3.2, la, -1, 6.6, 2.5)
    limb(4.6, 3.2, ra, 1, 6.6, 2.5)
    limb(-2.9, -7.0, ll, -1, 7.0, 2.8)
    limb(2.9, -7.0, rl, 1, 7.0, 2.8)
    man.data.materials.append(gingerbread_material("ginger_man", rim_attr=False, scale=0.6))
    icing = icing_material()
    z = 2.2 + 0.42 * 6.0
    # icing squiggles across wrists and ankles
    for (ex, ey, dx, dy, r) in limbs:
        nx, ny = -dy, dx
        pts = []
        for i in range(9):
            u = (i / 8 - 0.5) * 2 * (r + 0.2)
            wob = 0.55 * math.sin(i / 8 * math.tau * 1.5)
            pts.append((ex + nx * u + dx * wob, ey + ny * u + dy * wob, 2.2 + 0.42 * r * 0.95 + 0.25))
        t = tube("squiggle", pts, 0.42, icing)
        t.parent = root
    # eyes, smile and two gumdrop buttons
    for ex in (-1.9, 1.9):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, location=(ex, 10.8, z + 0.4))
        o = bpy.context.active_object
        o.data.materials.append(icing)
        o.parent = root
    pts = [(2.4 * math.cos(a), 8.6 + 2.0 * math.sin(a), z + 0.2) for a in [math.pi + 0.5 + i / 8 * (math.pi - 1.0) for i in range(9)]]
    sm = tube("smile", pts, 0.42, icing)
    sm.parent = root
    for by, col in ((1.2, (0.85, 0.05, 0.08)), (-3.4, (0.1, 0.62, 0.15))):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.3, location=(0, by, z - 0.2))
        o = bpy.context.active_object
        o.scale = (1, 1, 0.7)
        o.data.materials.append(principled("btn%.1f" % by, col, rough=0.35, coat=0.6))
        o.parent = root
    render("man%d" % k)


if WHAT in ("bg", "all"):
    make_bg()
if WHAT in ("bead", "all"):
    make_bead()
if WHAT in ("bag", "all"):
    make_bag()
if WHAT in ("knife", "all"):
    make_knife()
if WHAT in ("man", "all"):
    for k in range(len(MAN_POSES)):
        make_man(k)
json.dump(anchors, open(ANCHORS, "w"), indent=1)
print("ANCHORS", anchors)
