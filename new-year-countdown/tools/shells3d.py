"""Renders one kind of firework shell in Blender (Cycles), as light only: green is the shell's
colour, red a second colour (its middle, or its ring). Saves OUT/KIND.npy, frames x 96 x 96 x 2.

    blender -b --factory-startup -P tools/shells3d.py -- KIND OUT     (tools/shells.sh does all)

Each star flies from the burst with air drag and gravity, in 3D, and leaves a trail along the
way it really came; trails are ribbons of added light, so where they cross they are brighter.
One unit is a board pixel at the burst's distance.
"""
import math
import os
import sys

import bpy
import numpy as np

KIND, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
SIZE, FRAMES = 96, 32
KINDS = ("peony", "chrysanthemum", "willow", "palm", "saturn", "crossette", "strobe")
LENGTH = {"peony": 1.9, "chrysanthemum": 2.3, "willow": 3.2, "palm": 2.6, "saturn": 1.9, "crossette": 2.0, "strobe": 2.6}[KIND]
TIMES = [LENGTH * ((i + 1) / FRAMES) ** 1.45 for i in range(FRAMES)]  # close together at first
rng = np.random.default_rng(KINDS.index(KIND) + 5)


def sphere(n, jitter=0.0):
    # n directions spread evenly
    i = np.arange(n) + 0.5
    phi, th = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** 0.5) * i
    d = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)
    d += rng.normal(0, jitter, d.shape)
    return d / np.linalg.norm(d, axis=1)[:, None]


class Stars:
    def __init__(self, v, drag, g, trail, life, width, power, second=False, t0=None, p0=None, end=9.0, twinkle=0.0):
        n = len(v)
        self.v, self.k, self.g, self.trail, self.width, self.power = v, drag, g, trail, width, power
        self.life = life * (1 + rng.uniform(-0.16, 0.16, n))
        self.second, self.end, self.twinkle = second, end, twinkle
        self.t0 = np.zeros(n) if t0 is None else t0
        self.p0 = np.zeros((n, 3)) if p0 is None else p0
        self.phase = rng.uniform(0, 100, n)

    def at(self, t):
        # where each is t seconds after it was lit
        t = np.maximum(t, 0)
        e = (1 - np.exp(-self.k * t)) / self.k
        p = self.p0 + self.v * e[:, None]
        p[:, 2] -= self.g / self.k * (t - e)
        return p

    def light(self, t):
        f = np.clip(1 - (t / self.life) ** 3, 0, 1) * (t > 0)
        if self.twinkle:
            on = np.sin(self.phase + t * 41) > 0.35
            f = np.where(t > self.twinkle, f * on * 2.4, f)
        return f


def shells():
    if KIND == "peony":
        d = sphere(120, 0.03)
        return [Stars(d * rng.uniform(74, 80, (120, 1)), 1.9, 14, 0.10, 1.7, 1.25, 1.0),
                Stars(sphere(42, 0.05) * 36, 1.9, 14, 0.10, 1.4, 1.2, 1.0, True)]
    if KIND == "chrysanthemum":
        return [Stars(sphere(96, 0.05) * rng.uniform(70, 78, (96, 1)), 1.7, 16, 0.55, 2.1, 1.0, 0.75)]
    if KIND == "willow":
        d = sphere(74, 0.08)
        d[:, 2] = d[:, 2] * 0.8 + 0.25
        return [Stars(d * rng.uniform(44, 60, (74, 1)), 1.45, 32, 1.05, 3.0, 0.95, 0.7)]
    if KIND == "palm":
        a = np.arange(13) * 2 * math.pi / 13 + rng.uniform(-0.12, 0.12, 13)
        up = np.tile([0.15, 1.1, 0.55], 5)[:13] + rng.uniform(-0.1, 0.1, 13)
        d = np.stack([np.cos(a), np.sin(a), up], 1)
        d /= np.linalg.norm(d, axis=1)[:, None]
        out = [Stars(d * 78, 1.5, 34, 1.5, 2.5, 2.6, 0.8)]
        return out + [Stars(sphere(26, 0.1) * 24, 1.8, 14, 0.12, 1.3, 1.2, 0.9, True)]
    if KIND == "saturn":
        a = np.arange(56) * 2 * math.pi / 56
        ring = np.stack([np.cos(a), np.sin(a), np.zeros(56)], 1)
        c, s = math.cos(0.42), math.sin(0.42)
        ring = ring @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])  # towards us
        c, s = math.cos(0.3), math.sin(0.3)
        ring = ring @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])  # and tipped
        return [Stars(sphere(84, 0.04) * 44, 1.9, 12, 0.12, 1.7, 1.2, 1.0),
                Stars(ring * 84, 1.9, 12, 0.10, 1.7, 1.3, 1.1, True)]
    if KIND == "crossette":
        first = Stars(sphere(17, 0.08) * 66, 1.7, 14, 0.35, 9, 1.5, 0.9, end=0.62)
        p = first.at(np.full(17, 0.62))
        q = np.repeat(p, 4, 0)
        a = np.tile(np.arange(4) * math.pi / 2, 17) + np.repeat(rng.uniform(0, 1.5, 17), 4)
        v = np.stack([np.cos(a), rng.uniform(-0.3, 0.3, 68), np.sin(a)], 1) * 34
        return [first, Stars(v, 2.0, 14, 0.24, 1.2, 1.15, 1.0, True, np.full(68, 0.62), q)]
    d = sphere(120, 0.12)  # strobe
    return [Stars(d * rng.uniform(52, 80, (120, 1)), 2.0, 13, 0.07, 2.4, 1.5, 0.9, twinkle=0.75),
            Stars(sphere(30, 0.1) * 30, 1.9, 13, 0.1, 1.2, 1.2, 0.9, True)]


scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = False
scene.cycles.max_bounces = 0
scene.cycles.transparent_max_bounces = 160
scene.render.threads_mode = "FIXED"
scene.render.threads = 2
scene.render.use_persistent_data = True
scene.render.resolution_x = scene.render.resolution_y = SIZE * 2
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_depth = "32"
scene.view_settings.view_transform = "Raw"
world = bpy.data.worlds.new("night")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
scene.world = world
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
DIST = 170
cam.location = (0, -DIST, -8)  # the burst a little above the middle: they all fall
cam.rotation_euler = (math.pi / 2, 0, 0)
cam.data.sensor_width = SIZE
cam.data.lens = DIST
cam.data.clip_end = 1000
mat = bpy.data.materials.new("light")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
attr = nt.nodes.new("ShaderNodeAttribute")
attr.attribute_name = "light"
em = nt.nodes.new("ShaderNodeEmission")
clear = nt.nodes.new("ShaderNodeBsdfTransparent")
add = nt.nodes.new("ShaderNodeAddShader")
end = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(attr.outputs["Color"], em.inputs["Color"])
nt.links.new(em.outputs[0], add.inputs[0])
nt.links.new(clear.outputs[0], add.inputs[1])
nt.links.new(add.outputs[0], end.inputs["Surface"])
obj = None
STEPS = 14
groups = shells()
frames = np.zeros((FRAMES, SIZE, SIZE, 2), np.float32)
os.makedirs(OUT, exist_ok=True)
path = os.path.join(OUT, KIND + ".exr")
for f, t in enumerate(TIMES):
    verts, faces, cols = [], [], []
    base = 0
    for s in groups:
        n = len(s.v)
        now = t - s.t0
        alive = (now > 0) & (t < s.end)
        if t >= s.end and t < s.end + s.trail:
            alive = now > 0  # its trail lingers
        lit = s.light(now) * alive
        line, width, glow = [], [], []
        for j in range(STEPS + 1):
            back = s.trail * (j / STEPS) ** 1.3
            when = np.minimum(t - back, s.end) - s.t0
            line.append(s.at(when))
            q = 1 - j / STEPS
            width.append(s.width * (0.35 + 0.65 * q))
            g = 2.0 if j == 0 else 1.15 * q ** 1.6
            # a trail is as bright as its star was, dying away; nothing before the burst
            glow.append(lit * g * s.power * np.where(t - back - s.t0 > 0, 1, 0.0 if j else 1))
        line = np.array(line)
        for i in np.nonzero(lit > 0.01)[0]:
            p = line[:, i]
            d = np.gradient(p, axis=0)[:, [0, 2]]
            m = np.linalg.norm(d, axis=1)
            d = np.where(m[:, None] > 1e-4, d / np.maximum(m, 1e-4)[:, None], [[1, 0]])
            # a round head: the ribbon runs a little past the star
            p = np.vstack([p[0] + np.array([d[0, 0], 0, d[0, 1]]) * s.width * -0.6, p])
            d = np.vstack([d[0], d])
            w = np.array([width[0] * 0.6] + width) * 0.5
            side = np.stack([-d[:, 1], np.zeros(len(d)), d[:, 0]], 1) * w[:, None]
            k = len(p)
            verts.append(np.stack([p - side, p + side], 1).reshape(-1, 3))
            gl = np.array([glow[0][i]] + [x[i] for x in glow])
            c = np.zeros((k * 2, 4), np.float32)
            c[:, 0 if s.second else 1] = np.repeat(gl, 2)
            c[:, 3] = 1
            cols.append(c)
            for a in range(k - 1):
                b = base + a * 2
                faces.append((b, b + 1, b + 3, b + 2))
            base += k * 2
    if obj is not None:
        old = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(old)
        obj = None
    if not verts:
        continue
    mesh = bpy.data.meshes.new("stars")
    mesh.from_pydata(np.vstack(verts).tolist(), [], faces)
    layer = mesh.color_attributes.new("light", "FLOAT_COLOR", "POINT")
    layer.data.foreach_set("color", np.vstack(cols).ravel())
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("stars", mesh)
    scene.collection.objects.link(obj)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(SIZE * SIZE * 16, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(SIZE * 2, SIZE * 2, 4)[::-1]
    px = px.reshape(SIZE, 2, SIZE, 2, 4).mean((1, 3))
    frames[f, :, :, 0], frames[f, :, :, 1] = px[:, :, 1], px[:, :, 0]
os.remove(path)
np.save(os.path.join(OUT, KIND + ".npy"), frames)
print("SHELL", KIND, "peak %.2f mean lit %.3f" % (frames.max(), (frames.sum(3) > 0.02).mean()))
