"""Builds the earth scene in 3D in Blender and renders what tools/art_earth.py needs.

    blender -b -P tools/earth3d.py -- OUT [--size 512] [--samples 96]

The Earth from space at night: a ball of radius 1 seen by an orthographic camera from 20
degrees above its equator, so the north is tipped towards us, with the sun behind it and to
the left, so only a thin crescent on the left limb is in daylight. The surface itself turns
on the board (it is a texture the board looks up each frame), so the renders here are what
stays still while it turns:

  base.png    black space, a few stars, the night side as a dark ball darkening to its
              edge, and the atmosphere: a thin shell of blue haze lit by the sun on the left
              limb, with a faint glow all round
  light.png   the atmosphere's faint glow on its own, everything else black: the part of
              the backdrop that takes the CheerLights colour (art_earth.py keeps it to the
              night side)
  day.png     a plain white ball lit only by the sun, the rest transparent: how much
              daylight falls on each pixel (the board's day factor), and in its alpha how
              much of each pixel the ball covers
  earth3d.json the camera and sun, for art_earth.py to work out latitude and longitude
              for each pixel the same way, and some points on the globe as Blender puts
              them on the screen, to check it does
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit3d as K  # noqa: E402

OUT, SIZE, SAMPLES = K.args("art3d/earth")
rng = random.Random(1225)

RADIUS_PX = 50.0  # the disc's radius in board pixels
CENTRE = (64.0, 62.0)  # and its centre
TILT = 20.0  # degrees the camera sits above the equator
PHASE = 134.0  # degrees between the sun and the camera, seen from the Earth's centre
ATMOS = 1.075  # the haze shell's outer radius
SCALE_H = 0.011  # how fast the haze thins with height (in Earth radii)

scene = K.reset()
K.world_colour((0, 0, 0), 0.0)
for _k, _v in (("volume_step_rate", 0.25), ("volume_max_steps", 512)):
    if hasattr(scene.cycles, _k):  # gone from newer Blenders, which step volumes their own way
        setattr(scene.cycles, _k, _v)

# --- the camera -----------------------------------------------------------------------------
t = math.radians(TILT)
toward = Vector((0.0, -math.cos(t), math.sin(t)))  # from the Earth's centre to the camera
up = Vector((0.0, math.sin(t), math.cos(t)))
right = Vector((1.0, 0.0, 0.0))
ortho = 128.0 / RADIUS_PX  # the width the camera sees, in Earth radii
px = ortho / 128.0  # one board pixel in Earth radii
# the centre of the screen is the point CENTRE puts the Earth's centre off it
shift = right * ((64.0 - CENTRE[0]) * px) + up * ((CENTRE[1] - 64.0) * px)
K.camera(tuple(toward * 20 + shift), tuple(shift), ortho=ortho)
K.CAM.data.clip_end = 100.0

# --- the sun: behind the Earth and to the left ----------------------------------------------
p = math.radians(PHASE)
to_sun = (toward * math.cos(p) - right * math.sin(p)).normalized()
sun = K.sun("sun", (0, 0, 0), energy=4.0, angle=10.0)
sun.rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()

# --- the Earth ---------------------------------------------------------------------------------
bpy.ops.mesh.primitive_uv_sphere_add(segments=192, ring_count=96, radius=1.0, location=(0, 0, 0))
earth = K.smooth(bpy.context.active_object)
earth.name = "earth"


def night_ball():
    # the night side: a very dark blue, darker towards the limb, lit by nothing
    m = bpy.data.materials.new("night")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    nt.links.new(inv.outputs["Value"], pw.inputs[0])
    pw.inputs[1].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.0002, 0.0004, 0.0012, 1)
    ramp.color_ramp.elements[1].color = (0.0009, 0.0018, 0.0050, 1)
    nt.links.new(pw.outputs["Value"], ramp.inputs["Fac"])
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(ramp.outputs["Color"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


white = bpy.data.materials.new("white")
white.use_nodes = True
_nt = white.node_tree
_nt.nodes.remove(_nt.nodes["Principled BSDF"])
_d = _nt.nodes.new("ShaderNodeBsdfDiffuse")
_d.inputs["Color"].default_value = (1, 1, 1, 1)
_nt.links.new(_d.outputs["BSDF"], _nt.nodes["Material Output"].inputs["Surface"])

K.add(earth, night_ball(), K.emission("earth-black", (0, 0, 0), 0), white)


# --- the atmosphere: a thin shell of haze, thinning with height --------------------------------
def haze(scatter, glow):
    # a volume whose density falls off exponentially above the surface; scatter sunlight
    # (blue, mostly forward) and glow faintly on its own (airglow)
    m = bpy.data.materials.new("haze")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(geo.outputs["Position"], ln.inputs[0])
    h = nt.nodes.new("ShaderNodeMath")
    h.operation = "SUBTRACT"
    nt.links.new(ln.outputs["Value"], h.inputs[0])
    h.inputs[1].default_value = 1.0
    sc = nt.nodes.new("ShaderNodeMath")
    sc.operation = "MULTIPLY"
    nt.links.new(h.outputs["Value"], sc.inputs[0])
    sc.inputs[1].default_value = -1.0 / SCALE_H
    ex = nt.nodes.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    nt.links.new(sc.outputs["Value"], ex.inputs[0])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.22, 0.48, 1.0, 1)
    vol.inputs["Anisotropy"].default_value = 0.25
    vol.inputs["Emission Color"].default_value = (0.35, 0.55, 1.0, 1)
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    nt.links.new(ex.outputs["Value"], dens.inputs[0])
    dens.inputs[1].default_value = scatter
    nt.links.new(dens.outputs["Value"], vol.inputs["Density"])
    em = nt.nodes.new("ShaderNodeMath")
    em.operation = "MULTIPLY"
    nt.links.new(ex.outputs["Value"], em.inputs[0])
    em.inputs[1].default_value = glow
    nt.links.new(em.outputs["Value"], vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], nt.nodes["Material Output"].inputs["Volume"])
    # no surface: the shell's skin is see-through
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(tr.outputs["BSDF"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def clear():
    m = bpy.data.materials.new("clear")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(tr.outputs["BSDF"], nt.nodes["Material Output"].inputs["Surface"])
    return m


bpy.ops.mesh.primitive_uv_sphere_add(segments=192, ring_count=96, radius=ATMOS, location=(0, 0, 0))
shell = K.smooth(bpy.context.active_object)
shell.name = "atmosphere"
CLEAR = clear()
STAR_BLACK = K.emission("star-black", (0, 0, 0), 0)
K.add(shell, haze(2.4, 0.05), haze(0.0, 1.0), CLEAR)

# --- stars, far behind ---------------------------------------------------------------------------
stars = []
back = -toward * 8.0
n = 0
while n < 46:
    sx, sy = rng.uniform(1, 127), rng.uniform(1, 127)
    d = math.hypot(sx - CENTRE[0], sy - CENTRE[1])
    if d < RADIUS_PX + 3:
        continue  # behind the Earth: no use
    pos = back + shift + right * ((sx - 64) * px) + up * ((64 - sy) * px)
    bright = rng.random() ** 2.2
    size = (0.28 + 0.32 * bright) * px
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=size, location=tuple(pos))
    s = bpy.context.active_object
    s.name = "star%d" % n
    warm = rng.random()
    colour = (1.0, 0.86 + 0.1 * warm, 0.72 + 0.2 * warm) if warm < 0.35 else (0.78 + 0.2 * warm, 0.86 + 0.1 * warm, 1.0)
    K.add(s, K.emission("star%d" % n, colour, 1.2 + 14.0 * bright), STAR_BLACK, CLEAR)
    stars.append((round(sx, 2), round(sy, 2), round(bright, 3)))
    n += 1

# --- renders ---------------------------------------------------------------------------------
K.use(0)
sun.data.energy = 4.0
K.render("base", transparent=False)
K.use(1)
sun.data.energy = 0.0
K.render("light", samples=max(16, SAMPLES // 3), transparent=False)
K.use(2)
sun.data.energy = 1.0
K.render("day", samples=SAMPLES, denoise=False)

# --- for the art step: the geometry, and Blender's own projection of some places ----------------
checks = []
for lat in (-60, -30, 0, 30, 60, 80):
    for az in range(-180, 180, 30):
        a, b = math.radians(lat), math.radians(az)
        q = Vector((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)))
        if q.dot(toward) > 0.05:
            x, y, _z = K.screen(q)
            checks.append((lat, az, round(x, 3), round(y, 3)))
info = {
    "radius_px": RADIUS_PX, "centre": CENTRE, "tilt": TILT, "phase": PHASE,
    "toward": tuple(toward), "up": tuple(up), "right": tuple(right), "to_sun": tuple(to_sun),
    "atmos": ATMOS, "stars": stars, "checks": checks,
}
with open(os.path.join(OUT, "earth3d.json"), "w") as f:
    json.dump(info, f, indent=1)
print("EARTH3D DONE", len(stars), "stars", len(checks), "checks")
