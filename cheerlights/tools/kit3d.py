"""What the Blender scene scripts share (tools/<scene>3d.py; the tree's tools/tree3d.py came
first and keeps its own copy). Import it from a script run as

    blender -b -P tools/<scene>3d.py -- OUT [--size 512] [--samples 96]

with
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import kit3d as K

A scene is rendered several times, each "pass" with its own material on every object:
usually 0 base (the picture, its CheerLights lights off), 1 light (lit only by the lights
that take the CheerLights colour, everything plain grey: the light plane), 2 id (flat
colours, one per thing the board colours or finds, all else black). K.add(obj, base,
light, ident) gives an object its three; K.use(k) puts pass k on; K.render(...) writes
OUT/<name>.png.

Screen positions from K.screen are in the board's 128 x 128 pixels, whatever SIZE is.
"""
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

OUT = "art3d/out"
SIZE = 512
SAMPLES = 96


def args(default_out):
    # OUT, SIZE, SAMPLES from the command line after --
    global OUT, SIZE, SAMPLES
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = argv[0] if argv and not argv[0].startswith("--") else default_out
    if "--size" in argv:
        SIZE = int(argv[argv.index("--size") + 1])
    if "--samples" in argv:
        SAMPLES = int(argv[argv.index("--samples") + 1])
    os.makedirs(OUT, exist_ok=True)
    return OUT, SIZE, SAMPLES


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    PASSES.clear()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.dither_intensity = 0.0
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    scene.world = world
    return scene


def world_colour(rgb, strength=1.0):
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*rgb, 1)
    bg.inputs["Strength"].default_value = strength


# --- materials ---------------------------------------------------------------------------

def principled(name, colour, rough=0.7, metal=0.0, emit=None, strength=0.0, transmission=0.0, ior=1.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*colour, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if transmission:
        p.inputs["Transmission Weight"].default_value = transmission
        p.inputs["IOR"].default_value = ior
    if emit is not None:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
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


def holdout(name="holdout"):
    # cuts a hole to transparent: for things that hide what is behind them in one pass
    # but should not show in it
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    h = nt.nodes.new("ShaderNodeHoldout")
    nt.links.new(h.outputs["Holdout"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def socket(node, ident, out=False):
    for s in (node.outputs if out else node.inputs):
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def snowy(name, low, high, snow, bump=0.35, scale=55.0, up_from=0.62):
    # colour from noise between low and high, snow (patchy) where the surface faces up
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
    nt.links.new(socket(mix, "Result_Color", out=True), p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    n3 = nt.nodes.new("ShaderNodeTexNoise")
    n3.inputs["Scale"].default_value = scale * 2.2
    nt.links.new(n3.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def srgb_to_linear(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def flat(name, rgb):
    # an id colour: rgb (0..255) comes out of the render exactly, with the Standard view
    return emission(name, tuple(srgb_to_linear(v) for v in rgb), 1.0)


BLACK = None  # id-pass black, made on first use
GREY = None  # light-pass grey


def black():
    global BLACK
    if BLACK is None or BLACK.name not in bpy.data.materials:
        BLACK = emission("id-black", (0, 0, 0), 0)
    return BLACK


def grey():
    global GREY
    if GREY is None or GREY.name not in bpy.data.materials:
        GREY = principled("light-grey", (0.6, 0.6, 0.6), 0.8)
    return GREY


# --- passes ------------------------------------------------------------------------------

PASSES = {}


def add(obj, *mats):
    # mats[k] is the object's material in pass k; a pass past the end uses the last
    obj.data.materials.clear()
    obj.data.materials.append(mats[0])
    PASSES[obj.name] = mats
    return obj


def use(k):
    for name, mats in PASSES.items():
        o = bpy.data.objects[name]
        o.data.materials[0] = mats[min(k, len(mats) - 1)]


def smooth(obj, on=True):
    for poly in obj.data.polygons:
        poly.use_smooth = on
    return obj


# --- camera and where things land on the screen --------------------------------------------

CAM = None


def camera(location, target, lens=50.0, ortho=None):
    # a camera at location looking at target; ortho = the width it sees, for orthographic
    global CAM
    scene = bpy.context.scene
    data = bpy.data.cameras.new("cam")
    if ortho:
        data.type = "ORTHO"
        data.ortho_scale = ortho
    else:
        data.lens = lens
    cam = bpy.data.objects.new("cam", data)
    cam.location = location
    cam.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    bpy.context.view_layer.update()
    CAM = cam
    return cam


def screen(p):
    # x, y in board pixels (0..128) and the distance along the view
    c = world_to_camera_view(bpy.context.scene, CAM, Vector(p))
    return c.x * 128, (1 - c.y) * 128, c.z


def seen(p, radius, n=9):
    # how much (0..1) of a small ball at p shows past everything else, by rays from the camera
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    p = Vector(p)
    q0 = CAM.matrix_world.to_quaternion()
    right, up = q0 @ Vector((1, 0, 0)), q0 @ Vector((0, 1, 0))
    origin = CAM.matrix_world.translation
    hits = 0
    for k in range(n):
        q = p if k == 0 else p + (right * math.cos(k * math.tau / (n - 1)) + up * math.sin(k * math.tau / (n - 1))) * radius * 0.8
        d = q - origin
        dist = d.length
        ok, loc, _n, _i, _o, _m = scene.ray_cast(dg, origin, d.normalized(), distance=dist)
        if not ok or (loc - origin).length > dist - radius * 1.5:
            hits += 1
    return hits / n


# --- rendering ---------------------------------------------------------------------------

def render(name, samples=None, denoise=True, ids=False, transparent=True):
    # OUT/<name>.png. ids: one sample a pixel, no filter, no denoise, so every pixel is
    # exactly one object's flat colour
    scene = bpy.context.scene
    scene.render.film_transparent = transparent
    scene.cycles.use_adaptive_sampling = False
    if ids:
        scene.cycles.samples = 1
        scene.cycles.use_denoising = False
        scene.cycles.pixel_filter_type = "BOX"
        scene.cycles.filter_width = 0.01
    else:
        scene.cycles.samples = samples or SAMPLES
        scene.cycles.use_denoising = denoise
        scene.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
        scene.cycles.filter_width = 1.5
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


def point(name, location, energy=0.0, radius=0.01, colour=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.shadow_soft_size = radius
    ld.color = colour
    o = bpy.data.objects.new(name, ld)
    o.location = location
    bpy.context.scene.collection.objects.link(o)
    return o


def sun(name, rotation, energy=0.0, colour=(1, 1, 1), angle=1.5):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    ld.color = colour
    ld.angle = math.radians(angle)
    o = bpy.data.objects.new(name, ld)
    o.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(o)
    return o
