"""Builds the tree scene's Christmas tree in 3D in Blender and renders what make_art.py needs.

    blender -b -P tools/tree3d.py -- OUT [--size 512] [--samples 96]

Writes into OUT:
  base.png    moonlit, the fairy lights and star off, the sky transparent
  light.png   lit only by the fairy lights and the star, everything a plain grey: how much
              of the lights' colour falls on each pixel, the tree's light plane
  id.png      each bauble and present a flat colour of its own, all else black: exactly
              which pixels of each show past the branches
  tree3d.json where each fairy light, bauble, present and the star land on the screen, how
              much of each light the branches hide, and where the horizon is

Everything is made from code with a fixed seed: a trunk, whorls of flattened cones for
branches (snow on whatever faces up), a spiral of bulbs each with a small point light, glass
baubles, presents with ribbons, a star, and snow on the ground.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "art3d/tree"
SIZE = int(argv[argv.index("--size") + 1]) if "--size" in argv else 512
SAMPLES = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 96
os.makedirs(OUT, exist_ok=True)

rng = random.Random(25)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

TOP = 1.98  # the tree's tip
BOTTOM = 0.22  # its lowest branches


def reach(h):
    # how far the branches reach at height h: a cone, a little fuller low down
    f = max(0.0, (TOP - h) / (TOP - BOTTOM))
    return 0.07 + 0.95 * f ** 0.92


# --- materials ---------------------------------------------------------------------------

def principled(name, colour, rough=0.7, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*colour, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit is not None:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
    return m


def socket(node, ident, out=False):
    for s in (node.outputs if out else node.inputs):
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def snowy(name, low, high, snow, bump=0.35, scale=55.0, up_from=0.62, far=None):
    # colour from noise between low and high; snow where the surface faces up; with far,
    # darker away from the camera (from 8 to 20 units off, down to far)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.85
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 4.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*low, 1)
    ramp.color_ramp.elements[1].color = (*high, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    up = nt.nodes.new("ShaderNodeMapRange")
    up.inputs["From Min"].default_value = up_from
    up.inputs["From Max"].default_value = up_from + 0.3
    nt.links.new(sep.outputs["Z"], up.inputs["Value"])
    # patchy: the noise thins the snow
    patch = nt.nodes.new("ShaderNodeMath")
    patch.operation = "MULTIPLY"
    nt.links.new(up.outputs["Result"], patch.inputs[0])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 9.0
    r2 = nt.nodes.new("ShaderNodeMapRange")
    r2.inputs["From Min"].default_value = 0.35
    r2.inputs["From Max"].default_value = 0.6
    nt.links.new(n2.outputs["Fac"], r2.inputs["Value"])
    nt.links.new(r2.outputs["Result"], patch.inputs[1])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(patch.outputs["Value"], socket(mix, "Factor_Float"))
    nt.links.new(ramp.outputs["Color"], socket(mix, "A_Color"))
    socket(mix, "B_Color").default_value = (*snow, 1)
    if far is None:
        nt.links.new(socket(mix, "Result_Color", out=True), p.inputs["Base Color"])
    else:
        cd = nt.nodes.new("ShaderNodeCameraData")
        fade = nt.nodes.new("ShaderNodeMapRange")
        fade.inputs["From Min"].default_value = 8.0
        fade.inputs["From Max"].default_value = 20.0
        fade.inputs["To Min"].default_value = 1.0
        fade.inputs["To Max"].default_value = far
        nt.links.new(cd.outputs["View Distance"], fade.inputs["Value"])
        dark = nt.nodes.new("ShaderNodeMix")
        dark.data_type = "RGBA"
        dark.blend_type = "MULTIPLY"
        socket(dark, "Factor_Float").default_value = 1.0
        nt.links.new(socket(mix, "Result_Color", out=True), socket(dark, "A_Color"))
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        for k in ("X", "Y", "Z"):
            nt.links.new(fade.outputs["Result"], comb.inputs[k])
        nt.links.new(comb.outputs["Vector"], socket(dark, "B_Color"))
        nt.links.new(socket(dark, "Result_Color", out=True), p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    n3 = nt.nodes.new("ShaderNodeTexNoise")
    n3.inputs["Scale"].default_value = scale * 2.2
    nt.links.new(n3.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def emission(name, colour, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*colour, 1)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def srgb_to_linear(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


# each object's material in each pass: base, light, id
passes = {}


def add(obj, base, light, ident):
    obj.data.materials.clear()
    obj.data.materials.append(base)
    passes[obj.name] = (base, light, ident)


BLACK = emission("id-black", (0, 0, 0), 0)
GREY_NEEDLE = snowy("light-needles", (0.42, 0.42, 0.42), (0.5, 0.5, 0.5), (0.8, 0.8, 0.8), up_from=0.78)
GREY = principled("light-grey", (0.6, 0.6, 0.6), 0.8)


# --- the tree ------------------------------------------------------------------------------

def frond(bm, base, d, length, width, flat=0.42):
    # a flattened cone from base along d: a branch and its needles, seen from afar
    d = d.normalized()
    t = Vector((0, 0, 1)).cross(d)
    if t.length < 1e-4:
        t = Vector((1, 0, 0))
    t.normalize()
    n = d.cross(t).normalized()
    rot = Matrix((t, n, d)).transposed().to_4x4()
    m = Matrix.Translation(base + d * (length / 2)) @ rot @ Matrix.Diagonal((1, flat, 1, 1))
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=width,
                          radius2=width * 0.12, depth=length, matrix=m)


bm = bmesh.new()
h = BOTTOM
whorl = 0
while h < TOP - 0.1:
    hn = (h - BOTTOM) / (TOP - BOTTOM)
    n = int(round(9 - 3 * hn))
    a0 = rng.random() * math.tau
    for i in range(n):
        a = a0 + i * math.tau / n + rng.uniform(-0.25, 0.25)
        L = reach(h) * rng.uniform(0.9, 1.04)
        droop = -0.32 - 0.22 * (1 - hn) + rng.uniform(-0.08, 0.08)
        d = Vector((math.cos(a), math.sin(a), droop))
        base = Vector((0, 0, h + rng.uniform(-0.02, 0.02)))
        w = 0.07 + 0.11 * L
        frond(bm, base, d, L, w)
        # twigs off each side, so the tiers fill in
        for side in (-1, 1):
            for k in (0.45, 0.72):
                if L < 0.18 and k > 0.5:
                    continue
                aa = a + side * rng.uniform(0.45, 0.75)
                p = base + d.normalized() * (L * k)
                tl = L * rng.uniform(0.32, 0.45)
                frond(bm, p, Vector((math.cos(aa), math.sin(aa), droop - 0.05)), tl, w * 0.6)
    h += 0.072 + 0.02 * hn
    whorl += 1
# the leader at the very top
frond(bm, Vector((0, 0, TOP - 0.16)), Vector((0, 0, 1)), 0.2, 0.05, flat=1.0)
mesh = bpy.data.meshes.new("tree")
bm.to_mesh(mesh)
bm.free()
tree = bpy.data.objects.new("tree", mesh)
scene.collection.objects.link(tree)
for poly in mesh.polygons:
    poly.use_smooth = False
add(tree, snowy("needles", (0.012, 0.07, 0.03), (0.05, 0.2, 0.08), (0.78, 0.84, 0.95), up_from=0.78), GREY_NEEDLE, BLACK)

bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.075, depth=0.5, location=(0, 0, 0.2))
trunk = bpy.context.object
add(trunk, principled("bark", (0.09, 0.05, 0.03), 0.9), GREY, BLACK)

# snow on the ground: a big disc, gently uneven, drifted up round the trunk
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=14)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
for v in bm.verts:
    r = v.co.xy.length
    v.co.z = 0.06 * math.exp(-(r / 0.9) ** 2) + 0.015 * math.sin(v.co.x * 2.1) * math.sin(v.co.y * 1.7)
ground_mesh = bpy.data.meshes.new("ground")
bm.to_mesh(ground_mesh)
bm.free()
ground = bpy.data.objects.new("ground", ground_mesh)
scene.collection.objects.link(ground)
for poly in ground_mesh.polygons:
    poly.use_smooth = True
add(ground, snowy("snow", (0.62, 0.68, 0.82), (0.72, 0.78, 0.9), (0.8, 0.85, 0.95), bump=0.15, scale=18,
                  up_from=0.0, far=0.35), GREY, BLACK)

# the star: five points, thick enough to catch the moon at its edges
bm = bmesh.new()
pts = []
for k in range(10):
    a = math.pi / 2 + k * math.pi / 5
    r = 0.12 if k % 2 == 0 else 0.05
    pts.append(bm.verts.new((r * math.cos(a), 0, r * math.sin(a))))
face = bm.faces.new(pts)
ext = bmesh.ops.extrude_face_region(bm, geom=[face])
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    v.co.y += 0.035
star_mesh = bpy.data.meshes.new("star")
bm.to_mesh(star_mesh)
bm.free()
star = bpy.data.objects.new("star", star_mesh)
star.location = (0, -0.02, TOP + 0.07)
scene.collection.objects.link(star)
add(star, principled("gold", (0.5, 0.38, 0.12), 0.35, 1.0),
    emission("star-on", (1, 1, 1), 6.0), BLACK)

# --- camera ------------------------------------------------------------------------------

cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 95
cam = bpy.data.objects.new("cam", cam_data)
cam.location = (0, -7.0, 0.95)
target = Vector((0, 0, 1.05))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.resolution_x = scene.render.resolution_y = SIZE
bpy.context.view_layer.update()


def screen(p):
    c = world_to_camera_view(scene, cam, Vector(p))
    return c.x * 128, (1 - c.y) * 128, c.z


depsgraph = bpy.context.evaluated_depsgraph_get()


def seen(p, radius, n=9):
    # how much of a small ball at p shows past the tree, by rays from the camera
    p = Vector(p)
    hits = 0
    right = cam.matrix_world.to_quaternion() @ Vector((1, 0, 0))
    up = cam.matrix_world.to_quaternion() @ Vector((0, 1, 0))
    for k in range(n):
        if k == 0:
            q = p
        else:
            a = k * math.tau / (n - 1)
            q = p + (right * math.cos(a) + up * math.sin(a)) * radius * 0.8
        d = q - cam.location
        dist = d.length
        ok, loc, _n, _i, obj, _m = scene.ray_cast(depsgraph, cam.location, d.normalized(), distance=dist)
        if not ok or (loc - cam.location).length > dist - radius * 1.5:
            hits += 1
    return hits / n


# --- fairy lights, on a garland wound round the tree, from the top down --------------------

NL = 130
TURNS = 6.5
lights = []
for k in range(NL):
    s = k / (NL - 1)
    hh = TOP - 0.22 - s * (TOP - 0.22 - BOTTOM - 0.06)
    a = -math.pi / 2 + 0.6 + s * TURNS * math.tau
    r = reach(hh) * 0.86
    p = (r * math.cos(a), r * math.sin(a), hh + 0.02 * math.sin(k * 1.7))
    x, y, z = screen(p)
    lights.append({"x": x, "y": y, "depth": z, "seen": seen(p, 0.02), "p": p})

bulb_base = principled("bulb-glass", (0.25, 0.25, 0.28), 0.2)
bulb_on = emission("bulb-on", (1, 1, 1), 12.0)
for k, L in enumerate(lights):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=0.018, location=L["p"])
    add(bpy.context.object, bulb_base, bulb_on, BLACK)
    ld = bpy.data.lights.new("fairy%d" % k, "POINT")
    ld.energy = 0.0
    ld.shadow_soft_size = 0.012
    lo = bpy.data.objects.new("fairy%d" % k, ld)
    lo.location = L["p"]
    scene.collection.objects.link(lo)

# --- baubles: on the front of the tree, apart from each other ------------------------------

ID_COLOURS = []


def next_id(kind):
    # flat colours told apart after the render: red counts, green says which kind
    n = len(ID_COLOURS) + 1
    c = (n * 9 % 256, 255 if kind == "bauble" else 128, 40)
    ID_COLOURS.append(c)
    return c


baubles = []
tries = 0
while len(baubles) < 17 and tries < 5000:
    tries += 1
    hh = rng.uniform(BOTTOM + 0.12, TOP - 0.32)
    a = -math.pi / 2 + rng.uniform(-1.15, 1.15)
    r = reach(hh) * rng.uniform(0.84, 0.95)
    p = Vector((r * math.cos(a), r * math.sin(a), hh - 0.05))
    if any((p - b["p"]).length < 0.26 for b in baubles):
        continue
    if seen(p, 0.05) < 0.5:
        continue
    baubles.append({"p": p, "r": rng.uniform(0.045, 0.06)})
glass = principled("bauble", (0.8, 0.8, 0.8), 0.12, 0.35)
for b in baubles:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=b["r"], location=b["p"])
    o = bpy.context.object
    for poly in o.data.polygons:
        poly.use_smooth = True
    c = next_id("bauble")
    b["id"] = c
    add(o, glass, GREY, emission("id-b%d" % len(ID_COLOURS), tuple(srgb_to_linear(v * 255.0 / 255) for v in c)))
    # its cap, a grey that the id leaves out
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=b["r"] * 0.3, depth=b["r"] * 0.4,
                                        location=b["p"] + Vector((0, 0, b["r"] * 0.95)))
    add(bpy.context.object, principled("cap", (0.5, 0.45, 0.3), 0.3, 1.0), GREY, BLACK)

# --- presents under the tree ---------------------------------------------------------------

paper = principled("paper", (0.72, 0.72, 0.72), 0.55)
ribbon = principled("ribbon", (0.98, 0.95, 0.85), 0.3, 0.2)
presents = []
for (px, py, w, d, hgt, turn) in ((-0.5, -0.38, 0.36, 0.3, 0.24, 0.25), (0.32, -0.5, 0.28, 0.26, 0.2, -0.3),
                                  (-0.08, -0.7, 0.22, 0.2, 0.15, 0.1), (0.66, -0.18, 0.22, 0.22, 0.17, 0.5)):
    c = next_id("present")
    idm = emission("id-p%d" % len(ID_COLOURS), tuple(srgb_to_linear(v) for v in c))
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, hgt / 2))
    box = bpy.context.object
    box.scale = (w, d, hgt)
    parts.append((box, paper))
    for sx, sy in ((w * 1.02, 0.045), (0.045, d * 1.02)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, hgt / 2))
        rb = bpy.context.object
        rb.scale = (sx, sy, hgt * 1.02)
        parts.append((rb, ribbon))
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.04,
                                            location=(px + side * 0.035, py, hgt + 0.02))
        bow = bpy.context.object
        bow.scale = (1.0, 0.55, 0.6)
        parts.append((bow, ribbon))
    for o, m in parts:
        o.rotation_euler = (0, 0, turn)
        if o is not box:
            # turn about the box's middle, not its own
            off = Vector(o.location) - Vector((px, py, o.location.z))
            off.rotate(Matrix.Rotation(turn, 3, "Z"))
            o.location = (px + off.x, py + off.y, o.location.z)
        add(o, m, GREY, idm)
    presents.append({"id": c, "p": (px, py, hgt)})

# --- lights and world for each pass ------------------------------------------------------

world = bpy.data.worlds.new("night")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
scene.world = world

moon = bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN"))
moon.data.color = (0.62, 0.72, 1.0)
moon.data.angle = math.radians(1.5)
moon.rotation_euler = (math.radians(52), 0, math.radians(-145))
scene.collection.objects.link(moon)
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
fill.data.color = (0.55, 0.62, 0.9)
fill.rotation_euler = (math.radians(70), 0, math.radians(20))
scene.collection.objects.link(fill)

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.dither_intensity = 0.0
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def set_pass(k):
    for name, mats in passes.items():
        o = bpy.data.objects[name]
        o.data.materials[0] = mats[k]


def render(name, samples, denoise=True):
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = denoise
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


fairies = [o for o in bpy.data.objects if o.name.startswith("fairy")]

# base: moonlight and a dark sky's glow, lights off
set_pass(0)
bg.inputs["Color"].default_value = (0.02, 0.03, 0.07, 1)
bg.inputs["Strength"].default_value = 1.0
moon.data.energy = 0.55
fill.data.energy = 0.12
for o in fairies:
    o.data.energy = 0.0
scene.render.film_transparent = True
scene.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
scene.cycles.filter_width = 1.5
render("base", SAMPLES)

# light: only the fairy lights and the star, on plain grey
set_pass(1)
bg.inputs["Strength"].default_value = 0.0
moon.data.energy = 0.0
fill.data.energy = 0.0
for o in fairies:
    o.data.energy = 0.22
render("light", SAMPLES)

# id: flat colours, one sample a pixel and no filter, so every pixel is exactly one object
set_pass(2)
for o in fairies:
    o.data.energy = 0.0
scene.cycles.pixel_filter_type = "BOX"
scene.cycles.filter_width = 0.01
scene.cycles.seed = 3
render("id", 1, denoise=False)

hx, hy, _ = screen((0, 2000, 0))
sx, sy, _ = screen(star.location)
info = {
    "lights": [{k: L[k] for k in ("x", "y", "depth", "seen")} for L in lights],
    "baubles": [{"id": b["id"], "xy": screen(b["p"])[:2]} for b in baubles],
    "presents": presents and [{"id": p["id"]} for p in presents],
    "star": [sx, sy],
    "horizon": hy,
}
with open(os.path.join(OUT, "tree3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("TREE3D DONE", len(lights), "lights", sum(1 for L in lights if L["seen"] > 0), "showing")
