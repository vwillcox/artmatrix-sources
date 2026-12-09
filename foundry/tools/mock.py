"""Just enough of the Art Matrix's drawing calls to run Foundry on this computer: screen,
color, rect, image, micropython.viper (run as plain Python), and pico3d, the firmware's
C 3D renderer, stood in for by a small numpy rasteriser that follows the engine's rules
(counter-clockwise front faces, near-plane clipping, depth test, per-vertex fog, nearest
texel with edge clamp, alpha cutoff, vertex colour times texture).

Frames come out as PNGs. Colours are RGBA bytes, as in the board's framebuffer.

RENDER3D = False skips the rasterising (fast runs); STATS counts what the board would
have to do (calls, vertices, triangles, pixels) so frame cost can be estimated."""

import builtins
import importlib.abc
import importlib.util
import math
import os
import sys
import time as _time
import types

import numpy as np
from PIL import Image, ImageDraw


class Colour:
    def __init__(self, r, g, b, a=255):
        self.rgba = (int(r), int(g), int(b), int(a))


class _color:
    black = Colour(0, 0, 0)
    white = Colour(255, 255, 255)

    @staticmethod
    def rgb(r, g, b, a=255):
        return Colour(max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), max(0, min(255, a)))


class rect:
    def __init__(self, x=0, y=0, w=0, h=0):
        self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)


class Picture:
    def __init__(self, w, h, buffer=None):
        self.width, self.height = w, h
        self.buf = buffer if buffer is not None else bytearray(w * h * 4)
        self.pen = Colour(0, 0, 0)
        self.clip = rect(0, 0, w, h)
        self.alpha = 255

    @property
    def arr(self):
        return np.frombuffer(self.buf, np.uint8).reshape(self.height, self.width, 4)

    def __buffer__(self, flags):
        return memoryview(self.buf)

    def _fill(self, mask_slice_y, mask_slice_x, mask=None):
        r, g, b, a = self.pen.rgba
        area = self.arr[mask_slice_y, mask_slice_x].astype(np.float64)
        src = np.array([r, g, b, 255], np.float64)
        k = a / 255.0
        if mask is not None:
            k = k * mask[..., None]
        out = area * (1 - k) + src * k
        self.arr[mask_slice_y, mask_slice_x] = np.clip(np.round(out), 0, 255).astype(np.uint8)

    def _clipbox(self):
        c = self.clip
        return max(0, c.x), max(0, c.y), min(self.width, c.x + c.w), min(self.height, c.y + c.h)

    def clear(self):
        x0, y0, x1, y1 = self._clipbox()
        if x0 < x1 and y0 < y1:
            self._fill(slice(y0, y1), slice(x0, x1))

    def rectangle(self, x, y, w, h):
        cx0, cy0, cx1, cy1 = self._clipbox()
        x0, y0 = max(cx0, int(x)), max(cy0, int(y))
        x1, y1 = min(cx1, int(x) + int(w)), min(cy1, int(y) + int(h))
        if x0 < x1 and y0 < y1:
            self._fill(slice(y0, y1), slice(x0, x1))

    def put(self, x, y):
        self.rectangle(x, y, 1, 1)

    def line(self, x0, y0, x1, y1):
        im = Image.new("L", (self.width, self.height), 0)
        ImageDraw.Draw(im).line([(x0, y0), (x1, y1)], fill=255)
        m = np.asarray(im, np.float64) / 255
        self._fill(slice(0, self.height), slice(0, self.width), m)

    def circle(self, x, y, r):
        ys, xs = np.mgrid[0:self.height, 0:self.width]
        m = ((xs - x) ** 2 + (ys - y) ** 2 <= r * r).astype(np.float64)
        self._fill(slice(0, self.height), slice(0, self.width), m)

    def bloom(self, *a):
        pass

    def blit(self, src, x, y):
        x, y = int(x), int(y)
        h, w = src.height, src.width
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        if x0 < x1 and y0 < y1:
            self.arr[y0:y1, x0:x1] = src.arr[y0 - y:y1 - y, x0 - x:x1 - x]


def viper(fn):
    hints = fn.__annotations__

    def wrapped(*args):
        out = []
        for name, value in zip(fn.__code__.co_varnames, args):
            h = hints.get(name)
            if h == "ptr32":
                if isinstance(value, Picture):
                    value = memoryview(value.buf).cast("B").cast("i")
                elif not (isinstance(value, memoryview) and value.format == "i"):
                    value = memoryview(value).cast("B").cast("i")
            elif h == "ptr16":
                if not (isinstance(value, memoryview) and value.format == "H"):
                    value = memoryview(value).cast("B").cast("H")
            elif h == "ptr8":
                if isinstance(value, Picture):
                    value = memoryview(value.buf).cast("B")
                elif not (isinstance(value, memoryview) and value.format == "B"):
                    value = memoryview(value).cast("B")
            out.append(value)
        return fn(*out)
    wrapped.__name__ = fn.__name__
    return wrapped


micropython = types.ModuleType("micropython")
micropython.viper = viper
micropython.native = lambda f: f
micropython.const = lambda v: v
sys.modules["micropython"] = micropython
builtins.micropython = micropython  # the board's compiler knows the name without an import
builtins.color = _color
builtins.rect = rect
builtins.ptr32 = "ptr32"
builtins.ptr16 = "ptr16"
builtins.ptr8 = "ptr8"
builtins.screen = Picture(128, 128)
builtins.image = Picture


# a clock that moves only when told
clock = {"ms": 0}
_time.ticks_ms = lambda: clock["ms"]
_time.ticks_us = lambda: clock["ms"] * 1000
_time.ticks_diff = lambda a, b: a - b
_time.ticks_add = lambda a, b: a + b

SETTINGS = {}
pc = types.ModuleType("plugin_config")


def plugin_config(name, defaults):
    out = dict(defaults)
    out.update(SETTINGS)
    return out


pc.plugin_config = plugin_config
sys.modules["plugin_config"] = pc


class PathFinder(importlib.abc.MetaPathFinder):
    # the board imports plugins by path: __import__("/lib/plugins/foundry/view")
    def find_spec(self, fullname, path, target=None):
        if not fullname.startswith("/"):
            return None
        if os.path.isdir(fullname):
            return importlib.util.spec_from_file_location(fullname, os.path.join(fullname, "__init__.py"),
                                                          submodule_search_locations=[])
        if os.path.exists(fullname + ".py"):
            return importlib.util.spec_from_file_location(fullname, fullname + ".py")
        return None


sys.meta_path.insert(0, PathFinder())

# MicroPython's random has only these: anything else (gauss, shuffle, sample, ...) fails on
# the board, so it fails here too. Bound to the same generator, so random.seed still works.
import random as _random  # noqa: E402

_mp_random = types.ModuleType("random")
for _name in ("getrandbits", "seed", "randrange", "randint", "choice", "random", "uniform"):
    setattr(_mp_random, _name, getattr(_random, _name))
sys.modules["random"] = _mp_random


def save(path, picture=None, scale=3):
    picture = picture or builtins.screen
    a = picture.arr[..., :3]
    Image.fromarray(a.copy(), "RGB").resize((picture.width * scale, picture.height * scale), Image.NEAREST).save(path)


# ====================================================================== pico3d
RENDER3D = True
STATS = {"calls": 0, "verts": 0, "tris_in": 0, "tris_drawn": 0, "px_tested": 0, "px_written": 0,
         "culled_meshes": 0}


def reset_stats():
    for k in STATS:
        STATS[k] = 0


class vec3:
    __slots__ = ("x", "y", "z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)

    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def length_squared(self):
        return self.x * self.x + self.y * self.y + self.z * self.z

    def normalized(self):
        n = self.length()
        return vec3(self.x / n, self.y / n, self.z / n) if n > 0 else vec3()

    def dot(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z

    def cross(self, o):
        return vec3(self.y * o.z - self.z * o.y, self.z * o.x - self.x * o.z, self.x * o.y - self.y * o.x)

    def lerp(self, o, t):
        return vec3(self.x + (o.x - self.x) * t, self.y + (o.y - self.y) * t, self.z + (o.z - self.z) * t)

    def __add__(self, o):
        return vec3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o):
        return vec3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, k):
        return vec3(self.x * k, self.y * k, self.z * k)

    def __truediv__(self, k):
        return vec3(self.x / k, self.y / k, self.z / k)

    def __repr__(self):
        return "vec3(%f, %f, %f)" % (self.x, self.y, self.z)


class mat4:
    def __init__(self):
        self.m = np.eye(4)

    def _post(self, t):
        self.m = self.m @ t
        return self

    @staticmethod
    def perspective(fov, aspect, near, far):
        f = 1.0 / math.tan(0.5 * fov * math.pi / 180.0)
        p = np.zeros((4, 4))
        p[0, 0] = f / aspect
        p[1, 1] = f
        p[2, 2] = (far + near) / (near - far)
        p[2, 3] = (2.0 * far * near) / (near - far)
        p[3, 2] = -1.0
        return mat4()._post(p)

    @staticmethod
    def look_at(eye, target, up):
        f = (target - eye).normalized()
        s = f.cross(up).normalized()
        u = s.cross(f)
        m = np.eye(4)
        m[0, :3] = (s.x, s.y, s.z)
        m[0, 3] = -s.dot(eye)
        m[1, :3] = (u.x, u.y, u.z)
        m[1, 3] = -u.dot(eye)
        m[2, :3] = (-f.x, -f.y, -f.z)
        m[2, 3] = f.dot(eye)
        return mat4()._post(m)

    def translate(self, x, y, z):
        t = np.eye(4)
        t[0, 3], t[1, 3], t[2, 3] = x, y, z
        return self._post(t)

    def scale(self, x, y=None, z=None):
        y = x if y is None else y
        z = x if z is None else z
        return self._post(np.diag([x, y, z, 1.0]))

    def rotate_x_radians(self, a):
        c, s = math.cos(a), math.sin(a)
        r = np.eye(4)
        r[1, 1], r[1, 2], r[2, 1], r[2, 2] = c, -s, s, c
        return self._post(r)

    def rotate_y_radians(self, a):
        c, s = math.cos(a), math.sin(a)
        r = np.eye(4)
        r[0, 0], r[0, 2], r[2, 0], r[2, 2] = c, s, -s, c
        return self._post(r)

    def rotate_z_radians(self, a):
        c, s = math.cos(a), math.sin(a)
        r = np.eye(4)
        r[0, 0], r[0, 1], r[1, 0], r[1, 1] = c, -s, s, c
        return self._post(r)

    def rotate_x(self, d):
        return self.rotate_x_radians(d * math.pi / 180)

    def rotate_y(self, d):
        return self.rotate_y_radians(d * math.pi / 180)

    def rotate_z(self, d):
        return self.rotate_z_radians(d * math.pi / 180)

    def multiply(self, o):
        return self._post(o.m)

    def __mul__(self, o):
        r = mat4()
        r.m = self.m @ o.m
        return r

    def project(self, p):
        v = self.m @ np.array([p.x, p.y, p.z, 1.0])
        return vec3(v[0] / v[3], v[1] / v[3], v[2] / v[3])

    def transform_direction(self, d):
        v = self.m[:3, :3] @ np.array([d.x, d.y, d.z])
        return vec3(*v)


def _floats(buf):
    return np.frombuffer(memoryview(buf).cast("B"), np.float32)


class mesh:
    def __init__(self, positions, indices, normals=None, uvs=None, colors=None, tangents=None, quantise=False):
        self.positions, self.indices, self.normals, self.uvs, self.colors = positions, indices, normals, uvs, colors
        self.vertices = len(_floats(positions)) // 3
        ind = np.frombuffer(memoryview(indices).cast("B"), np.uint16)
        self.triangles = len(ind) // 3
        if self.vertices == 0 or self.triangles == 0:
            raise ValueError("a mesh needs at least one triangle")
        if ind.max() >= self.vertices:
            raise ValueError("an index is past the end of positions")
        if uvs is not None and len(_floats(uvs)) < self.vertices * 2:
            raise ValueError("uvs is short for the vertex count")
        if colors is not None and len(memoryview(colors).cast("B")) // 4 < self.vertices:
            raise ValueError("colors is short for the vertex count")

    def update_bounds(self):
        pass


class material:
    FLAT, GOURAUD, UNLIT = 0, 1, 2
    NEAREST, BILINEAR = 0, 1

    def __init__(self, color=None, texture=None, shading=None, filter=None, double_sided=False,
                 alpha_cutoff=128, normal_map=None, matcap=None, specular=None, shininess=32):
        if texture is not None and (texture.width * texture.height * 4 > len(texture.buf)):
            raise ValueError("a texture must be an RGBA image")
        self.color = color or Colour(255, 255, 255)
        self.texture = texture
        self.shading = material.FLAT if shading is None else shading
        self.filter = filter or 0
        self.double_sided = double_sided
        self.alpha_cutoff = alpha_cutoff


class light:
    def __init__(self, direction=None, color=None, ambient=None, position=None, atten=1.0):
        self.direction = direction or vec3(0, 0, -1)
        self.color = color or Colour(255, 255, 255)
        self.ambient = ambient or Colour(0, 0, 0)
        self.position = position
        self.point = position is not None
        self.atten = atten


class engine:
    _cores = 1

    @staticmethod
    def cores(n):
        engine._cores = 2 if n >= 2 else 1
        return engine._cores

    @staticmethod
    def core_count():
        return engine._cores

    @staticmethod
    def work_bands(n):
        return n

    @staticmethod
    def profile():
        return (0,) * 8


def _rgb_of(c):
    return np.array(c.rgba[:3], np.float64)


class surface:
    def __init__(self, image):
        self.image = image
        self.width, self.height = image.width, image.height
        self.bands, self.band_rows = 1, image.height
        self.depth = np.full((image.height, image.width), np.inf)
        self.fog = Colour(0, 0, 0)
        self.fog_near = 0.0
        self.fog_far = 0.0

    def clear_depth(self, value=65535):
        self.depth[:] = np.inf

    def draw(self, sc, clear_to=65535):
        self.clear_depth()
        n = 0
        for args, kw in sc.items:
            n += self.render(*args, **kw)
        return n

    def render(self, mesh, model, view_proj, material, light=None, depth=True, view=None):
        STATS["calls"] += 1
        STATS["verts"] += mesh.vertices
        STATS["tris_in"] += mesh.triangles
        if not RENDER3D:
            return 0
        pos = _floats(mesh.positions)[:mesh.vertices * 3].reshape(-1, 3).astype(np.float64)
        mvp = view_proj.m @ model.m
        clip = np.hstack([pos, np.ones((len(pos), 1))]) @ mvp.T
        # whole-mesh frustum cull (the engine does this from the bounding box)
        if (np.all(clip[:, 0] > clip[:, 3]) or np.all(clip[:, 0] < -clip[:, 3]) or
                np.all(clip[:, 1] > clip[:, 3]) or np.all(clip[:, 1] < -clip[:, 3]) or
                np.all(clip[:, 2] < -clip[:, 3]) or np.all(clip[:, 2] > clip[:, 3])):
            STATS["culled_meshes"] += 1
            return 0
        n = len(pos)
        if mesh.colors is not None:
            cw = np.frombuffer(memoryview(mesh.colors).cast("B"), np.uint32)[:n]
            col = np.stack([cw & 255, (cw >> 8) & 255, (cw >> 16) & 255], 1).astype(np.float64)
        else:
            col = np.tile(_rgb_of(material.color), (n, 1))
        lit = light is not None and material.shading != 2
        fog_f = None
        if self.fog_far > self.fog_near:
            fog_f = np.clip((self.fog_far - clip[:, 3]) / (self.fog_far - self.fog_near), 0, 1)[:, None]
        uv = _floats(mesh.uvs)[:n * 2].reshape(-1, 2).astype(np.float64) if mesh.uvs is not None else np.zeros((n, 2))
        ind = np.frombuffer(memoryview(mesh.indices).cast("B"), np.uint16)[:mesh.triangles * 3].reshape(-1, 3)
        world = (np.hstack([pos, np.ones((n, 1))]) @ model.m.T)[:, :3] if lit else None
        tex = material.texture
        texarr = tex.arr if tex is not None else None
        fogc = _rgb_of(self.fog)
        drawn = 0
        for a, b, c in ind:
            vcol = col[[a, b, c]].copy()
            if lit:
                nrm = np.cross(world[b] - world[a], world[c] - world[a])
                ln = np.linalg.norm(nrm)
                nrm = nrm / ln if ln > 0 else nrm
                d = light.direction
                L = -np.array([d.x, d.y, d.z])
                L = L / (np.linalg.norm(L) or 1)
                k = max(0.0, float(nrm @ L))
                lv = np.clip(_rgb_of(light.ambient) + _rgb_of(light.color) * k, 0, 255)
                vcol = vcol * lv / 255.0
            if fog_f is not None:
                ff = fog_f[[a, b, c]]
                vcol = fogc * (1 - ff) + vcol * ff
            verts = [(clip[i], vcol[j], uv[i]) for j, i in enumerate((a, b, c))]
            poly = _clip_near(verts)
            for k in range(1, len(poly) - 1):
                if self._raster(poly[0], poly[k], poly[k + 1], material, texarr, depth):
                    drawn += 1
        STATS["tris_drawn"] += drawn
        return drawn

    def _raster(self, v0, v1, v2, mat, tex, use_depth):
        W, H = self.width, self.height
        pts = []
        for cpos, vcol, vuv in (v0, v1, v2):
            iw = 1.0 / cpos[3]
            sx = (cpos[0] * iw * 0.5 + 0.5) * W
            sy = (1.0 - (cpos[1] * iw * 0.5 + 0.5)) * H
            pts.append((sx, sy, cpos[2] * iw, iw, vcol, vuv))
        (x0, y0, z0, w0, c0, t0), (x1, y1, z1, w1, c1, t1), (x2, y2, z2, w2, c2, t2) = pts
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if area == 0:
            return False
        if area > 0 and not mat.double_sided:  # clockwise in NDC (y up): a back face
            return False
        cx0, cy0, cx1, cy1 = self.image._clipbox()
        bx0 = max(cx0, int(math.floor(min(x0, x1, x2))))
        bx1 = min(cx1 - 1, int(math.ceil(max(x0, x1, x2))))
        by0 = max(cy0, int(math.floor(min(y0, y1, y2))))
        by1 = min(cy1 - 1, int(math.ceil(max(y0, y1, y2))))
        if bx0 > bx1 or by0 > by1:
            return True
        ys, xs = np.mgrid[by0:by1 + 1, bx0:bx1 + 1]
        px, py = xs + 0.5, ys + 0.5
        e0 = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)
        e1 = (x0 - x2) * (py - y2) - (y0 - y2) * (px - x2)
        e2 = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)
        l0, l1, l2 = e0 / area, e1 / area, e2 / area
        inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        if not inside.any():
            return True
        z = l0 * z0 + l1 * z1 + l2 * z2
        dslice = self.depth[by0:by1 + 1, bx0:bx1 + 1]
        STATS["px_tested"] += int(inside.sum())
        ok = inside & (z < dslice) & (z >= -1.0) if use_depth else inside
        if not ok.any():
            return True
        rgb = (l0[..., None] * c0 + l1[..., None] * c1 + l2[..., None] * c2)
        if tex is not None:
            iw = l0 * w0 + l1 * w1 + l2 * w2
            u = (l0 * t0[0] * w0 + l1 * t1[0] * w1 + l2 * t2[0] * w2) / iw
            v = (l0 * t0[1] * w0 + l1 * t1[1] * w1 + l2 * t2[1] * w2) / iw
            th, tw = tex.shape[:2]
            tx = np.clip(np.floor(u * tw).astype(int), 0, tw - 1)
            ty = np.clip(np.floor(v * th).astype(int), 0, th - 1)
            tc = tex[ty, tx].astype(np.float64)
            if mat.alpha_cutoff:
                ok = ok & (tc[..., 3] >= mat.alpha_cutoff)
            rgb = np.floor(rgb) * tc[..., :3] / 255.0
        out = self.image.arr[by0:by1 + 1, bx0:bx1 + 1]
        rgb = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
        out[ok, :3] = rgb[ok]
        out[ok, 3] = 255
        if use_depth:
            dslice[ok] = z[ok]
        STATS["px_written"] += int(ok.sum())
        return True


def _clip_near(verts):
    # Sutherland-Hodgman against the near plane, z >= -w, in clip space
    def d(v):
        return v[0][2] + v[0][3]
    if all(d(v) >= 0 for v in verts):
        return verts
    out = []
    for i in range(len(verts)):
        a, b = verts[i], verts[(i + 1) % len(verts)]
        da, db = d(a), d(b)
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t))
    return out if len(out) >= 3 else []


class scene:
    def __init__(self, surface, meshes=16, vertices=512, triangles=512):
        self.surface = surface
        self.items = []
        self.mesh_capacity = meshes

    def reset(self):
        self.items = []

    def add(self, mesh, model, view_proj, material, light=None, view=None):
        if len(self.items) >= self.mesh_capacity:
            return False
        m = mat4()
        m.m = model.m.copy()
        vp = mat4()
        vp.m = view_proj.m.copy()
        self.items.append(((mesh, m, vp, material, light), {}))
        return True

    @property
    def meshes(self):
        return len(self.items)


pico3d = types.ModuleType("pico3d")
for _n in ("vec3", "mat4", "mesh", "material", "light", "surface", "scene", "engine"):
    setattr(pico3d, _n, globals()[_n])
sys.modules["pico3d"] = pico3d


def estimate_ms(stats=None, cores=2):
    """A rough board cost for the 3D part of a frame from the counts, using the speeds
    measured on the board (memory: pico3d-on-board): a full-screen textured wall is
    12.2 ms on one core / 8.1 ms on two (about 0.74 / 0.49 us a written pixel), each
    drawn triangle 7-9 us; plus guesses: 35 us of Python and setup a render() call,
    0.4 us a vertex, 2 us a culled triangle, 0.12 us a pixel that fails the depth test."""
    s = stats or STATS
    px = 0.49 if cores == 2 else 0.74
    rejected = max(0, s["px_tested"] - s["px_written"])
    us = (s["px_written"] * px + rejected * 0.12 + s["tris_drawn"] * 8 + (s["tris_in"] - s["tris_drawn"]) * 2 +
          s["verts"] * 0.4 + s["calls"] * 35)
    return us / 1000
