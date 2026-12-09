"""Builds Foundry's sprites from simple 3D models (boxes, cylinders, spheres), rendered at
eight angles through the PC stand-in for pico3d, four times over-size and shrunk to
32 x 32 cells with a dark outline, then kept as one byte a pixel and a palette in
foundry/data/spr.bin (256 x 192). Blasts, sparks and the exit beacon are painted flat.
Also the robot's arc welder, seen from behind, for the bottom of the view
(foundry/data/tool.bin, two frames side by side). Writes previews/sprites.png.

    uv run --with numpy --with pillow python tools/spritegen.py
"""
import math
import sys
from array import array
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402
import texgen  # noqa: E402

sys.path.insert(0, str(ROOT / "foundry"))
import atlas as A  # noqa: E402

P3 = mock.pico3d
V3, M4 = P3.vec3, P3.mat4
BIG = 128


class Model:
    def __init__(self):
        self.tris = []  # (p0, p1, p2, colour, emissive, centre)

    def tri(self, a, b, c, col, glow=False, centre=None):
        self.tris.append((np.array(a, float), np.array(b, float), np.array(c, float), np.array(col, float), glow,
                          None if centre is None else np.array(centre, float)))

    def quad(self, a, b, c, d, col, glow=False, centre=None):
        self.tri(a, b, c, col, glow, centre)
        self.tri(a, c, d, col, glow, centre)

    def box(self, c, s, col, glow=False, cols=None):
        cx, cy, cz = c
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        p = [(cx + sx * hx, cy + sy * hy, cz + sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        # index = (sx>0)*4 + (sy>0)*2 + (sz>0)
        faces = ((4, 6, 7, 5), (0, 1, 3, 2), (2, 3, 7, 6), (0, 4, 5, 1), (1, 5, 7, 3), (0, 2, 6, 4))
        for k, f in enumerate(faces):
            fc = cols[k] if cols else col
            self.quad(p[f[0]], p[f[1]], p[f[2]], p[f[3]], fc, glow, c)

    def cyl(self, c, axis, r, length, col, n=12, cap=None, stripes=None, turn=0.0, glow=False, capglow=False):
        c = np.array(c, float)
        ax = np.array(axis, float)
        ax /= np.linalg.norm(ax)
        u = np.cross(ax, [0, 1, 0] if abs(ax[1]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(ax, u)
        a0 = c - ax * length / 2
        a1 = c + ax * length / 2
        ring = []
        for k in range(n):
            t = 2 * math.pi * k / n + turn
            ring.append(u * math.cos(t) * r + v * math.sin(t) * r)
        for k in range(n):
            q0, q1 = ring[k], ring[(k + 1) % n]
            fc = stripes[k % len(stripes)] if stripes else col
            self.quad(a0 + q0, a0 + q1, a1 + q1, a1 + q0, fc, glow, c)
        cc = cap if cap is not None else col
        for k in range(n):
            q0, q1 = ring[k], ring[(k + 1) % n]
            self.tri(a1, a1 + q0, a1 + q1, cc, capglow, c)
            self.tri(a0, a0 + q1, a0 + q0, cc, capglow, c)

    def sphere(self, c, r, col, n=10, m=7, glow=False, squash=1.0, band=None):
        c = np.array(c, float)
        pts = []
        for j in range(m + 1):
            ph = math.pi * j / m - math.pi / 2
            row = []
            for k in range(n):
                th = 2 * math.pi * k / n
                row.append(c + np.array([math.cos(ph) * math.cos(th) * r, math.sin(ph) * r * squash,
                                         math.cos(ph) * math.sin(th) * r]))
            pts.append(row)
        for j in range(m):
            for k in range(n):
                fc = band if (band is not None and j in (m // 2 - 1, m // 2)) else col
                self.quad(pts[j][k], pts[j][(k + 1) % n], pts[j + 1][(k + 1) % n], pts[j + 1][k], fc, glow, c)

    def moved(self, dx, dy, dz, rot=0.0):
        out = Model()
        cr, sr = math.cos(rot), math.sin(rot)

        def f(p):
            x, y, z = p
            return np.array([x * cr - z * sr + dx, y + dy, x * sr + z * cr + dz])
        for a, b, c, col, glow, cen in self.tris:
            out.tris.append((f(a), f(b), f(c), col, glow, None if cen is None else f(cen)))
        return out

    def add(self, other):
        self.tris += other.tris
        return self


def render(model, angle, elev=12.0, fov=12.0, look_y=0.5, height=1.0, yaw=0.0):
    # the model (facing +x) seen from direction `angle` (radians, from +x towards +z)
    pic = mock.Picture(BIG, BIG)
    pic.arr[:] = 0
    surf = P3.surface(pic)
    half = math.tan(math.radians(fov / 2))
    dist = height / (2 * half)
    el = math.radians(elev)
    eye = V3(math.cos(angle) * math.cos(el) * dist, look_y + math.sin(el) * dist, math.sin(angle) * math.cos(el) * dist)
    vp = M4.perspective(fov, 1.0, dist * 0.5, dist * 2) * M4.look_at(eye, V3(0, look_y, 0), V3(0, 1, 0))
    e = np.array([eye.x, eye.y, eye.z])
    # the light comes from over the viewer's left shoulder
    fwd = np.array([0, look_y, 0]) - e
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 1, 0])
    right /= np.linalg.norm(right)
    L = -fwd * 0.6 - right * 0.55 + np.array([0, 0.75, 0])
    L /= np.linalg.norm(L)
    pos, col, idx = array("f"), array("I"), array("H")
    for a, b, c, fc, glow, cen in model.tris:
        n = np.cross(b - a, c - a)
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            continue
        n /= ln
        mid = (a + b + c) / 3
        if cen is not None and n @ (mid - cen) < 0:
            n = -n
        if glow:
            lit = fc
        else:
            k = 0.42 + 0.75 * max(0.0, float(n @ L))
            rim = max(0.0, 1.0 - abs(float(n @ fwd))) ** 3 * 0.25
            lit = fc * (k + rim)
        packed = int(min(255, lit[0])) | (int(min(255, lit[1])) << 8) | (int(min(255, lit[2])) << 16)
        base = len(pos) // 3
        for p in (a, b, c):
            pos.extend(p)
            col.append(packed)
        idx.extend((base, base + 1, base + 2))
    mesh = P3.mesh(pos, idx, colors=col)
    mat = P3.material(shading=P3.material.UNLIT, double_sided=True)
    m = M4().rotate_y(math.degrees(yaw))
    surf.render(mesh, m, vp, mat)
    return pic.arr.copy()


def shrink(big, outline=True, k=4):
    h, w = big.shape[0] // k, big.shape[1] // k
    out = np.zeros((h, w, 4), np.uint8)
    blk = big.reshape(h, k, w, k, 4).astype(float)
    cov = (blk[..., 3] > 0).mean((1, 3))
    rgb = (blk[..., :3] * (blk[..., 3:] > 0)).sum((1, 3)) / np.maximum(1, (blk[..., 3] > 0).sum((1, 3)))[..., None]
    solid = cov >= 0.4
    out[solid, :3] = np.clip(rgb[solid], 0, 255)
    out[solid, 3] = 255
    if outline:
        o = np.zeros((h, w), bool)
        o[1:] |= solid[:-1]
        o[:-1] |= solid[1:]
        o[:, 1:] |= solid[:, :-1]
        o[:, :-1] |= solid[:, 1:]
        edge = o & ~solid
        out[edge] = (14, 10, 10, 255)
    return out


# --------------------------------------------------------------------- models
STEEL = (110, 118, 134)
DARK = (52, 56, 66)
RUST = (170, 92, 46)
HAZ = (235, 180, 25)
ORANGE = (240, 120, 30)
CYAN = (90, 235, 255)
WHITE = (255, 255, 255)


def drone():
    m = Model()
    m.sphere((0, 0.5, 0), 0.27, STEEL, n=12, m=8, band=ORANGE)
    m.sphere((0.24, 0.52, 0), 0.11, CYAN, glow=True)
    m.sphere((0.31, 0.53, 0), 0.05, WHITE, glow=True)
    for s in (-1, 1):
        m.box((-0.02, 0.5, 0.31 * s), (0.2, 0.05, 0.14), DARK)
        m.box((-0.02, 0.56, 0.37 * s), (0.08, 0.14, 0.04), RUST)
    m.box((-0.05, 0.84, 0), (0.03, 0.16, 0.03), DARK)
    m.sphere((-0.05, 0.93, 0), 0.05, (170, 210, 255), glow=True)
    m.cyl((0, 0.22, 0), (0, 1, 0), 0.08, 0.08, (255, 150, 60), glow=True, capglow=True)
    return m


def drum(turn):
    m = Model()
    stripes = [RUST, (96, 60, 36), (150, 150, 160), (96, 60, 36)]
    m.cyl((0, 0.38, 0), (0, 0, 1), 0.36, 0.82, RUST, n=16, cap=HAZ, stripes=stripes, turn=turn)
    m.cyl((0, 0.38, 0.43), (0, 0, 1), 0.12, 0.06, DARK, n=8)
    m.cyl((0, 0.38, -0.43), (0, 0, 1), 0.12, 0.06, DARK, n=8)
    # studs round the drum
    for k in range(8):
        t = 2 * math.pi * k / 8 + turn
        for zz in (-0.25, 0.25):
            m.box((math.cos(t) * 0.38, 0.38 + math.sin(t) * 0.38, zz), (0.08, 0.08, 0.08), (200, 200, 210))
    return m


def arm(frame):
    m = Model()
    # a wall plate it comes out of (in the wall, at x = -0.3: the card stands 0.3 out)
    m.box((-0.33, 0.45, 0), (0.06, 0.5, 0.5), DARK, cols=[DARK, DARK, DARK, DARK, (70, 74, 84), (70, 74, 84)])
    m.box((-0.29, 0.45, 0), (0.03, 0.3, 0.3), (30, 30, 34))
    if frame == 0:
        return m
    out = 0.18 if frame == 1 else 0.42
    m.cyl((-0.3 + out / 2, 0.45, 0), (1, 0, 0), 0.06, out, STEEL)
    m.box((-0.3 + out, 0.45, 0), (0.1, 0.12, 0.12), HAZ)
    if frame >= 2:
        m.cyl((-0.3 + out + 0.05, 0.36, 0), (0.3, -1, 0), 0.04, 0.18, STEEL)
        m.box((-0.3 + out + 0.1, 0.26, 0), (0.1, 0.08, 0.08), DARK)
        m.sphere((-0.3 + out + 0.16, 0.25, 0), 0.04, (255, 170, 60), glow=True)
    if frame == 3:
        m.sphere((-0.3 + out + 0.22, 0.25, 0), 0.1, (255, 240, 170), glow=True)
        m.sphere((-0.3 + out + 0.3, 0.25, 0), 0.06, (255, 140, 40), glow=True)
    return m


def walker(stride):
    m = Model()
    # body: a heavy press block with a ram on top
    m.box((0, 0.72, 0), (0.5, 0.36, 0.52), (120, 110, 100),
          cols=[HAZ, (90, 84, 78), (140, 130, 120), (70, 66, 60), (110, 102, 94), (110, 102, 94)])
    m.box((0.26, 0.74, 0), (0.03, 0.08, 0.36), (255, 40, 20), glow=True)
    m.cyl((0, 0.98, 0), (0, 1, 0), 0.13, 0.2, STEEL, cap=(160, 168, 180))
    m.box((0, 1.1, 0), (0.42, 0.06, 0.42), DARK)
    for s in (-1, 1):
        ph = (stride * 2 - 1) * s * 0.12
        m.box((ph, 0.33, 0.2 * s), (0.12, 0.46, 0.12), STEEL)
        m.box((ph + 0.04, 0.05, 0.2 * s), (0.28, 0.1, 0.18), DARK)
        m.cyl((ph, 0.56, 0.2 * s), (0, 0, 1), 0.08, 0.14, RUST)
    return m


def kit():
    m = Model()
    m.box((0, 0.2, 0), (0.42, 0.34, 0.6), (200, 60, 40), cols=[(220, 70, 40), (150, 50, 30), (230, 90, 60),
                                                               (120, 40, 20), (190, 60, 40), (190, 60, 40)])
    m.box((0.215, 0.2, 0), (0.02, 0.07, 0.36), (120, 255, 140), glow=True)
    m.box((0.215, 0.2, 0), (0.02, 0.26, 0.08), (120, 255, 140), glow=True)
    m.box((0, 0.42, 0), (0.08, 0.06, 0.34), DARK)
    return m


def charge():
    m = Model()
    m.cyl((0, 0.3, 0), (0, 1, 0), 0.17, 0.5, DARK, n=12, cap=(150, 150, 160),
          stripes=[DARK, (50, 120, 255), DARK, DARK])
    m.cyl((0, 0.3, 0), (0, 1, 0), 0.18, 0.08, (80, 160, 255), n=12, glow=True)
    m.cyl((0, 0.17, 0), (0, 1, 0), 0.18, 0.05, (80, 160, 255), n=12, glow=True)
    m.cyl((0, 0.6, 0), (0, 1, 0), 0.06, 0.08, (200, 200, 210))
    return m


def key():
    m = Model()
    teeth = 8
    m.cyl((0, 0.45, 0), (1, 0, 0), 0.27, 0.1, (235, 235, 240), n=16, cap=(255, 255, 255), capglow=True)
    for k in range(teeth):
        t = 2 * math.pi * k / teeth
        m.box((0, 0.45 + math.sin(t) * 0.33, math.cos(t) * 0.33), (0.1, 0.12, 0.12), (220, 220, 225))
    m.cyl((0.02, 0.45, 0), (1, 0, 0), 0.1, 0.12, (40, 40, 46), n=10)
    return m


def wreck(kind):
    m = Model()
    if kind == 0:
        m.sphere((0.05, 0.1, 0.05), 0.24, (70, 74, 84), squash=0.45)
        m.box((-0.2, 0.05, -0.18), (0.18, 0.05, 0.12), DARK)
        m.sphere((0.2, 0.06, -0.1), 0.06, (60, 90, 110))
    elif kind == 1:
        m.cyl((0.1, 0.2, 0.05), (1, 0.15, 0.6), 0.22, 0.6, (90, 56, 34), n=10, cap=(120, 90, 20))
        m.box((-0.25, 0.05, -0.2), (0.2, 0.06, 0.16), (110, 70, 40))
    else:
        m.box((0, 0.18, 0), (0.55, 0.3, 0.5), (90, 82, 76), cols=[(140, 110, 20), (70, 64, 60), (110, 100, 92),
                                                               (60, 56, 50), (80, 74, 68), (80, 74, 68)])
        m.box((0.3, 0.05, 0.25), (0.35, 0.08, 0.12), DARK)
        m.box((-0.25, 0.05, -0.28), (0.12, 0.08, 0.35), STEEL)
    return m


def blob():
    s = 32
    yy, xx = np.mgrid[0:s, 0:s]
    d = np.hypot(xx - 15.5, yy - 15.5) / 15.5
    img = np.zeros((s, s, 4), np.uint8)
    core = np.clip(1.0 - d * 1.3, 0, 1)
    img[..., 0] = 255
    img[..., 1] = (150 + 105 * core).astype(np.uint8)
    img[..., 2] = (90 + 165 * core).astype(np.uint8)
    img[..., 3] = np.where(d < 0.62 + 0.1 * np.sin(np.arctan2(yy - 15.5, xx - 15.5) * 5), 255, 0)
    return img


def boom(f):
    s = 32
    rng = np.random.default_rng(40 + f)
    yy, xx = np.mgrid[0:s, 0:s]
    ang = np.arctan2(yy - 15.5, xx - 15.5)
    d = np.hypot(xx - 15.5, yy - 15.5) / 15.5
    rough = 1.0 + 0.18 * np.sin(ang * 7 + f) + 0.1 * np.sin(ang * 13 + 2 * f)
    r = (0.45, 0.78, 0.98)[f] * rough
    img = np.zeros((s, s, 4), np.uint8)
    t = np.clip(d / r, 0, 1)
    if f == 0:
        col = np.stack([np.full_like(t, 255), 255 - 60 * t, 220 - 200 * t], -1)
    elif f == 1:
        col = np.stack([np.full_like(t, 255), 220 - 160 * t, 80 - 80 * t], -1)
    else:
        col = np.stack([200 - 120 * t, 80 - 50 * t, 30 - 20 * t], -1)
    mask = d < r
    if f == 2:
        mask &= d > r * 0.45
        mask &= rng.random((s, s)) < 0.8
    img[mask, :3] = np.clip(col[mask], 0, 255)
    img[mask, 3] = 255
    for _ in range(6 + 4 * f):
        a = rng.random() * 6.28
        rr = (0.6 + 0.4 * rng.random()) * min(15, (r.max() if np.ndim(r) else r) * 15.5 + 3)
        x, y = int(15.5 + math.cos(a) * rr), int(15.5 + math.sin(a) * rr)
        if 0 <= x < s and 0 <= y < s:
            img[y, x] = (255, 230, 150, 255)
    return img


def spark():
    s = 32
    img = np.zeros((s, s, 4), np.uint8)
    for k in range(-10, 11):
        a = 255 - abs(k) * 18
        for x, y in ((15 + k, 15), (15, 15 + k), (15 + k // 2, 15 + k // 2), (15 + k // 2, 15 - k // 2)):
            img[y, x] = (255, 255, max(80, a), 255)
    return img


def beacon():
    s = 32
    img = np.zeros((s, s, 4), np.uint8)
    for y in range(s):
        k = y / (s - 1)
        half = 3 + 9 * k
        for x in range(s):
            d = abs(x - 15.5)
            if d < half and (y % 4 != 0 or d < 2):
                c = 1.0 - d / half
                img[y, x] = (int(40 + 140 * c), 255, int(90 + 120 * c), 255)
    return img


def tool(firing):
    m = Model()
    m.box((0, 0, 0), (0.95, 0.28, 0.42), (70, 76, 88), cols=[(90, 96, 110), (40, 44, 52), (120, 128, 144),
                                                            (30, 32, 38), (80, 86, 98), (80, 86, 98)])
    m.box((-0.1, 0.15, 0), (0.6, 0.04, 0.1), (235, 130, 30))
    m.box((-0.3, -0.18, 0), (0.18, 0.2, 0.18), (50, 52, 60))
    coil = (120, 200, 255) if firing else (60, 120, 220)
    m.cyl((0.32, 0, 0), (1, 0, 0), 0.19, 0.22, DARK, n=12, stripes=[coil, DARK], glow=False)
    m.cyl((0.32, 0, 0), (1, 0, 0), 0.2, 0.05, coil, n=12, glow=True)
    for s in (-1, 1):
        m.box((0.62, 0.05, 0.12 * s), (0.36, 0.05, 0.05), (200, 120, 60))
        tip = (255, 255, 255) if firing else (255, 170, 90)
        m.box((0.82, 0.06, 0.13 * s), (0.07, 0.07, 0.07), tip, glow=True)
    return m


def tool_frame(firing):
    # the arc welder, painted flat: a tapering body coming up from the bottom of the view,
    # coil rings, and two copper prongs whose tips glow (white-blue when it fires)
    w, h = A.TOOL_W, A.TOOL_H
    img = np.zeros((h, w, 4), float)
    yy, xx = np.mgrid[0:h, 0:w]
    top, bot = 12, h
    t = np.clip((yy - top) / (bot - top), 0, 1)
    left = 21 - 10 * t
    right = 30 + 12 * t
    body = (yy >= top) & (xx >= left) & (xx <= right)
    u = (xx - left) / np.maximum(1, right - left)
    shade = 0.55 + 0.75 * np.clip(1.0 - np.abs(u - 0.32) * 1.7, 0, 1)
    base = np.array((92, 100, 116), float)
    img[body, :3] = (base * shade[..., None])[body]
    # the orange stripe up the middle
    mid = (left + right) / 2
    stripe = body & (np.abs(xx - mid + 1) < 1.2 + 2.2 * t)
    img[stripe, :3] = np.array((240, 130, 30)) * (0.7 + 0.5 * shade[..., None])[stripe]
    # coil rings
    coil = (120, 210, 255) if firing else (60, 130, 230)
    for ry in (14, 17, 20):
        ring = body & (yy == ry)
        img[ring, :3] = coil
        img[body & (yy == ry + 1), :3] *= 0.5
    # side vents low down
    for vy in (25, 28, 31):
        vent = body & (yy == vy) & ((xx < left + 5) | (xx > right - 5))
        img[vent, :3] = (30, 32, 38)
    img[body, 3] = 255
    # the prongs
    tip = (255, 255, 255) if firing else (255, 160, 70)
    for x0, x1 in ((22, 20), (29, 32)):
        for y in range(3, top + 1):
            f = (y - 3) / (top - 3)
            x = int(round(x1 + (x0 - x1) * f))
            img[y, x, :3] = (205, 120, 60)
            img[y, x + 1, :3] = (120, 64, 30)
            img[y, x, 3] = img[y, x + 1, 3] = 255
        img[1:4, x1 - 1:x1 + 2, :3] = tip
        img[1:4, x1 - 1:x1 + 2, 3] = 255
        if firing:
            img[0, x1, :3] = (180, 230, 255)
            img[0, x1, 3] = 255
    out = np.clip(img, 0, 255).astype(np.uint8)
    solid = out[..., 3] > 0
    o = np.zeros_like(solid)
    o[1:] |= solid[:-1]
    o[:-1] |= solid[1:]
    o[:, 1:] |= solid[:, :-1]
    o[:, :-1] |= solid[:, 1:]
    out[o & ~solid] = (14, 10, 10, 255)
    return out


def main():
    sheet = np.zeros((A.SHEET_H, A.SHEET_W, 4), np.uint8)

    def put(cell, img):
        x, y = (cell % A.COLS) * A.CELL, (cell // A.COLS) * A.CELL
        sheet[y:y + 32, x:x + 32] = img
    for k in range(8):
        a = k * math.pi / 4
        put(A.DRONE + k, shrink(render(drone(), a, look_y=0.55)))
        put(A.WALKER + k, shrink(render(walker(0), a, look_y=0.6, height=1.24)))
        put(A.WALKER + 8 + k, shrink(render(walker(1), a, look_y=0.6, height=1.24)))
    for k in range(4):
        a = k * math.pi / 4
        for ph in range(2):
            put(A.DRUM + k * 2 + ph, shrink(render(drum(ph * math.pi / 8), a, look_y=0.5, height=1.08)))
    for f in range(4):
        put(A.ARM + f, shrink(render(arm(f), 0.45, look_y=0.42, height=0.9)))
    put(A.KIT, shrink(render(kit(), 0.5, elev=25)))
    put(A.CHARGE, shrink(render(charge(), 0.5, elev=20)))
    put(A.KEY, shrink(render(key(), 0.0, elev=8)))
    put(A.BLOB, blob())
    for f in range(3):
        put(A.BOOM + f, boom(f))
    put(A.WRECK_DRONE, shrink(render(wreck(0), 0.6, elev=25, look_y=0.35, height=0.8)))
    put(A.WRECK_DRUM, shrink(render(wreck(1), 0.6, elev=25, look_y=0.35, height=0.8)))
    put(A.WRECK_WALKER, shrink(render(wreck(2), 0.6, elev=25, look_y=0.4, height=0.9)))
    put(A.SPARK, spark())
    put(A.BEACON, beacon())
    full, idx = texgen.palettise(sheet)
    n = texgen.write_bin(ROOT / "foundry" / "data" / "spr.bin", full, idx)
    back = full[idx]
    view = np.zeros((A.SHEET_H, A.SHEET_W, 3), np.uint8) + 40
    m = back[..., 3] > 0
    view[m] = back[m, :3]
    Image.fromarray(view).resize((A.SHEET_W * 3, A.SHEET_H * 3), Image.NEAREST).save(ROOT / "previews" / "sprites.png")
    tl = np.concatenate([tool_frame(False), tool_frame(True)], 1)
    tfull, tidx = texgen.palettise(tl)
    n2 = texgen.write_bin(ROOT / "foundry" / "data" / "tool.bin", tfull, tidx)
    tv = np.zeros(tl.shape[:2] + (3,), np.uint8) + 40
    tb = tfull[tidx]
    tm = tb[..., 3] > 0
    tv[tm] = tb[tm, :3]
    Image.fromarray(tv).resize((tl.shape[1] * 4, tl.shape[0] * 4), Image.NEAREST).save(ROOT / "previews" / "tool.png")
    print("spr.bin %d bytes, tool.bin %d bytes (%dx%d)" % (n, n2, tl.shape[1], tl.shape[0]))


if __name__ == "__main__":
    main()
