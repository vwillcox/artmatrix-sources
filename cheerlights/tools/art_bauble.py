"""The bauble scene's art: turns the renders of tools/bauble3d.py (in art3d/bauble) into the
board's files.

    uv run -q --with pillow --with numpy python tools/art_bauble.py [--png DIR]

Writes
  cheerlights/bauble.bin       the backdrop: the branch, the cap and ribbon, the tree out of
                               focus behind; its light plane is the colour's glow among the far
                               branches, on the cap and the nearest needles, a far bauble, and
                               a few small fairy lights far back
  cheerlights/bauble_data.bin  the decoration, three maps of the whole ball, 256 x 128 (longitude
                               across, latitude down), a byte a place:
                                 PAINT  white paint: snowflakes, stars, the band's edges and
                                        its silver
                                 ACC    the dots in the accent colour
                                 GLIT   glitter flakes, how bright each catches the light
                               then for each pixel of the bauble (row by row, left to right)
                                 U      its longitude on the maps, 1/256 of a column (16 bits)
                                 V      its row on the maps
                                 SH     how much light falls on it (the matte white render,
                                        darker towards the rim, where the glass reflects more)
                                 CV     how much of the pixel is bauble (needles and the cap
                                        hide some)
                                 GL     how strongly glitter there catches the light
                                 RI     what the glass reflects there, an index into RPAL
                               then X0, NX (each row's first bauble pixel and how many), RPAL
                               (256 words), then the big out-of-focus fairy lights as sprites
                               for kern.glow, each already hidden where something is in front
  cheerlights/baubleart.py     sizes, where the highlight is, the fairy lights, glint places

The camera comes from bauble.json, so each pixel's place on the ball is worked out exactly as
Blender projected it (checked against points it projected).
"""
import argparse
import math
import os
import random
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art3d  # noqa: E402

TW, TH = 256, 128  # the decoration maps
SS = 4  # their supersampling

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
args = ap.parse_args()
rng = random.Random(1225)

info = art3d.info("bauble", "bauble")
base = art3d.load("bauble", "base", "RGB")
light = art3d.load("bauble", "light", "L")
ids = np.asarray(art3d.load("bauble", "id", "RGB")).astype(int)
shade = np.asarray(art3d.load("bauble", "shade", "RGBA")).astype(float) / 255.0
refl = np.asarray(art3d.load("bauble", "refl", "RGBA")).astype(float) / 255.0
R = base.width
k = R // 128


def per_pixel(a):
    return a.reshape(128, k, 128, k).mean(axis=(1, 3))


def smoothstep(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# --- the geometry: each pixel's ray, where it meets the ball, checked against Blender ------------------
M = np.array(info["cam"])
ROT, EYE = M[:3, :3], M[:3, 3]
F = info["lens"] / info["sensor"]
RB = info["radius"]


def project(p):
    q = ROT.T @ (np.asarray(p) - EYE)
    return 64 + 128 * F * q[0] / -q[2], 64 - 128 * F * q[1] / -q[2]


worst = 0.0
for lat, lon, bx, by in info["checks"]:
    a, b = math.radians(lat), math.radians(lon)
    x, y = project(np.array([math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)]) * RB)
    worst = max(worst, abs(x - bx), abs(y - by))
print("projection matches Blender's to %.3f px" % worst)
assert worst < 0.05, "the projection differs from Blender's"



def rays(n):
    # for an n x n grid over the screen: the ball's normal where each ray meets it (or comes
    # nearest), how squarely it faces the camera, its latitude and longitude
    c = (np.arange(n) + 0.5) * 128.0 / n
    X, Y = np.meshgrid(c, c)
    D = np.stack([(X - 64) / (128 * F), (64 - Y) / (128 * F), -np.ones_like(X)], -1) @ ROT.T
    D /= np.linalg.norm(D, axis=-1, keepdims=True)
    b = D @ EYE
    disc = b * b - (EYE @ EYE - RB * RB)
    tt = -b - np.sqrt(np.maximum(disc, 0.0))
    N = EYE + tt[..., None] * D
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return (N, np.clip(-(N * D).sum(-1), 0.0, 1.0), np.degrees(np.arcsin(np.clip(N[..., 2], -1, 1))),
            np.degrees(np.arctan2(N[..., 1], N[..., 0])))


def band_paint(lat):
    # the band round the middle, the same all the way round so it needn't turn: silver between
    # two white lines (its glitter does turn, in GLIT)
    a = np.abs(lat)
    return np.maximum(0.4 * smoothstep(6.6, 5.6, a), smoothstep(1.5, 0.7, np.abs(a - 9.2)))


N, facing, LAT, LON = rays(128)

# --- coverage from the ids: the bauble white, things in front of the tree red -------------------------
white = (ids[..., 0] > 200) & (ids[..., 1] > 200) & (ids[..., 2] > 200)
red = (ids[..., 0] > 200) & (ids[..., 1] < 80)
cover = per_pixel(white.astype(float))
front = np.clip(per_pixel((white | red).astype(float)), 0, 1)

# --- the bauble's shading and reflections: alpha-weighted averages of the renders ---------------------
sa = shade[..., 3]
alpha = per_pixel(sa)
lum = (0.3 * shade[..., 0] + 0.59 * shade[..., 1] + 0.11 * shade[..., 2]) * sa
S = per_pixel(lum) / np.maximum(alpha, 1e-6)
ra = refl[..., 3]
RF = np.stack([per_pixel(refl[..., i] * ra) for i in range(3)], -1) / np.maximum(alpha, 1e-6)[..., None]
inside = (alpha > 0.5) & (cover > 0.0)
lo, hi = np.percentile(S[inside], 0.5), np.percentile(S[inside], 99.5)
t = np.clip((S - lo) / (hi - lo), 0, 1)
SH = 0.09 + 0.91 * t ** 1.35
# glass reflects more and shows less of its colour towards the rim
SH *= 1.0 - 0.6 * (1.0 - facing) ** 2.5
RF = np.clip(RF * 1.15, 0, 1)
rl = 0.3 * RF[..., 0] + 0.59 * RF[..., 1] + 0.11 * RF[..., 2]

# the highlight: the brightest of the reflections, softened
rl_im = Image.fromarray(np.clip(rl * 255 * (alpha > 0.5), 0, 255).astype(np.uint8))
soft = np.asarray(rl_im.filter(ImageFilter.GaussianBlur(1.2))).astype(float)
hy, hx = np.unravel_index(np.argmax(soft), soft.shape)
# glitter catches the light most where the glass reflects something bright, a little anywhere lit
lobe = np.asarray(rl_im.filter(ImageFilter.GaussianBlur(3.5))).astype(float)
GL = np.clip(0.16 * SH + 1.0 * lobe / lobe.max(), 0, 1) ** 1.2
# the band is painted on here, sharp at the board's pixels, rather than turned with the maps:
# it takes its share of the glass's colour away (SH) and adds its white (to the reflections)
_n, _f, lat_ss, _l = rays(128 * 4)
bp = band_paint(lat_ss).reshape(128, 4, 128, 4).mean(axis=(1, 3))
RF = np.clip(RF + (SH * bp)[..., None] * np.array([0.93, 0.93, 0.96]), 0, 1)
SH = SH * (1 - bp)

# --- the bauble's pixels -----------------------------------------------------------------------------------
keep = cover > 0.02
X0 = np.zeros(128, np.uint8)
NX = np.zeros(128, np.uint8)
order = []
for y in range(128):
    xs = np.nonzero(keep[y])[0]
    if len(xs):
        X0[y], NX[y] = xs[0], xs[-1] - xs[0] + 1
        order += [(y, x) for x in range(xs[0], xs[-1] + 1)]
ys = np.array([p[0] for p in order])
xs = np.array([p[1] for p in order])
NPX = len(order)
U = np.round(((LON + 180.0) / 360.0 * TW - 0.5) * 256).astype(np.int64) % 65536
V = np.clip(np.floor((90.0 - LAT) / 180.0 * TH), 0, TH - 1).astype(np.int64)
u16 = U[ys, xs].astype("<u2")
v8 = V[ys, xs].astype(np.uint8)
sh8 = np.clip(np.round(SH[ys, xs] * 255), 0, 255).astype(np.uint8)
cv8 = np.clip(np.round(cover[ys, xs] * 255), 0, 255).astype(np.uint8)
cv8[cover[ys, xs] < 0.02] = 0
gl8 = np.clip(np.round(GL[ys, xs] * 255), 0, 255).astype(np.uint8)
rimg = Image.fromarray(np.clip(RF[ys, xs] * 255, 0, 255).astype(np.uint8)[None, :, :])
rq = rimg.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
rpal = (rq.getpalette() + [0] * 768)[:768]
RPAL = b"".join(struct.pack("<I", rpal[i * 3] | rpal[i * 3 + 1] << 8 | rpal[i * 3 + 2] << 16 | 0xFF000000)
                for i in range(256))
ri8 = np.asarray(rq).astype(np.uint8)[0]
print("bauble: %d pixels, highlight at %d, %d" % (NPX, hx, hy))

# --- the decoration ----------------------------------------------------------------------------------------
n_u, n_v = TW * SS, TH * SS
lon = ((np.arange(n_u) + 0.5) / n_u) * 360.0 - 180.0
lat = 90.0 - (np.arange(n_v) + 0.5) / n_v * 180.0
LO, LA = np.meshgrid(np.radians(lon), np.radians(lat))
P = np.stack([np.cos(LA) * np.cos(LO), np.cos(LA) * np.sin(LO), np.sin(LA)], -1)
paint = np.zeros((n_v, n_u))
acc = np.zeros((n_v, n_u))


def motif(draw, size=512):
    im = Image.new("L", (size, size), 0)
    draw(ImageDraw.Draw(im), size / 2.0)
    return np.asarray(im.resize((size // 2, size // 2), Image.BOX)).astype(float) / 255.0


def snowflake(d, c):
    L = c * 0.94
    for arm in range(6):
        a = math.radians(90 + 60 * arm)
        ux, uy = math.cos(a), -math.sin(a)
        d.line([(c, c), (c + ux * L, c + uy * L)], fill=255, width=20)
        for at, ln in ((0.42, 0.34), (0.7, 0.22)):
            px, py = c + ux * L * at, c + uy * L * at
            for s in (-1, 1):
                b = a + s * math.radians(55)
                d.line([(px, py), (px + math.cos(b) * L * ln, py - math.sin(b) * L * ln)], fill=255, width=16)
        ex, ey = c + ux * L, c + uy * L
        d.ellipse([ex - 15, ey - 15, ex + 15, ey + 15], fill=255)
    d.regular_polygon((c, c, 46), 6, fill=255)


def star(d, c):
    pts = []
    for i in range(10):
        r = c * (0.95 if i % 2 == 0 else 0.4)
        a = math.radians(90 + 36 * i)
        pts.append((c + r * math.cos(a), c - r * math.sin(a)))
    d.polygon(pts, fill=255)


def dot(d, c):
    d.ellipse([c * 0.08, c * 0.08, c * 1.92, c * 1.92], fill=255)


FLAKE, STAR, DOT = motif(snowflake), motif(star), motif(dot)


def stamp(into, img, lat0, lon0, ext, strength=1.0):
    # img (covering +-ext radians on the plane touching the ball at lat0, lon0) onto the map
    a0, b0 = math.radians(lat0), math.radians(lon0)
    m = np.array([math.cos(a0) * math.cos(b0), math.cos(a0) * math.sin(b0), math.sin(a0)])
    east = np.array([-math.sin(b0), math.cos(b0), 0.0])
    north = np.cross(m, east)
    dm = P @ m
    ok = dm > 0.3
    u = (P @ east) / np.maximum(dm, 1e-6)
    v = (P @ north) / np.maximum(dm, 1e-6)
    n = img.shape[0]
    ix = np.floor((u / ext * 0.5 + 0.5) * n).astype(int)
    iy = np.floor((0.5 - v / ext * 0.5) * n).astype(int)
    ok &= (ix >= 0) & (ix < n) & (iy >= 0) & (iy < n)
    val = np.zeros_like(dm)
    val[ok] = img[iy[ok], ix[ok]] * strength
    np.maximum(into, val, out=into)


for i in range(5):
    stamp(paint, FLAKE, 33, i * 72, 0.43)
    stamp(acc, DOT, 33, i * 72, 0.055)  # a jewel at each snowflake's heart
    stamp(acc, DOT, 30, i * 72 + 36, 0.06)
    stamp(paint, STAR, -32, i * 72 + 36, 0.2)
    stamp(acc, DOT, -30, i * 72, 0.055)
    stamp(paint, DOT, -17, i * 72, 0.025)
    stamp(paint, DOT, -17, i * 72 + 36, 0.025)
# the band round the middle: silver glitter between two white lines
paint = np.clip(paint, 0, 1)
acc = np.clip(acc, 0, 1)


def down(a):
    return a.reshape(TH, SS, TW, SS).mean(axis=(1, 3))


PAINT = np.clip(np.round(down(paint) * 255), 0, 255).astype(np.uint8)
ACC = np.clip(np.round(down(acc) * 255), 0, 255).astype(np.uint8)
# glitter: dense in the band, some on the snowflakes and stars
GLIT = np.zeros((TH, TW), np.uint8)
latc = 90.0 - (np.arange(TH) + 0.5) / TH * 180.0
for v in range(TH):
    for u in range(TW):
        if abs(latc[v]) < 6.5:
            if rng.random() < 0.42:
                GLIT[v, u] = rng.randint(90, 255)
        elif PAINT[v, u] > 150 and rng.random() < 0.3:
            GLIT[v, u] = rng.randint(60, 200)

# --- the backdrop -----------------------------------------------------------------------------------------
pic = art3d.shrink(base)
pa = np.asarray(pic).astype(float)
pa = np.clip((pa - 14) * 1.25 + 8, 0, 255)  # a little more contrast in the dark tree
pic = Image.fromarray(pa.astype(np.uint8))
plane = np.asarray(art3d.linear(light, 0.75)).astype(float)
plane = np.minimum(plane, 70.0) * (1 - cover)
behind = 1.0 - front  # where the tree shows


def bokeh_disc(r, v, fill=150, rim=255):
    # a fairy light far out of focus: a soft disc with a brighter rim, as a lens draws it, at 4x
    n = int(math.ceil(r)) * 2 + 3
    im = Image.new("L", (n * 4, n * 4), 0)
    d = ImageDraw.Draw(im)
    c = n * 2
    d.ellipse([c - r * 4, c - r * 4, c + r * 4, c + r * 4], fill=int(fill * v))
    d.ellipse([c - r * 4, c - r * 4, c + r * 4, c + r * 4], outline=int(rim * v), width=4)
    im = im.filter(ImageFilter.GaussianBlur(2.6)).resize((n, n), Image.BOX)
    return np.asarray(im).astype(float), n


# small, far ones in the light plane (in the colour now)
small = []
while len(small) < 9:
    x, y = rng.uniform(4, 124), rng.uniform(4, 124)
    if behind[int(y), int(x)] < 0.9:
        continue
    r = rng.uniform(2.0, 3.4)
    spr, n = bokeh_disc(r, rng.uniform(0.25, 0.45))
    x0, y0 = int(x) - n // 2, int(y) - n // 2
    for j in range(n):
        for i in range(n):
            if 0 <= x0 + i < 128 and 0 <= y0 + j < 128:
                plane[y0 + j, x0 + i] += spr[j, i] * behind[y0 + j, x0 + i]
    small.append((x, y))
light_im = Image.fromarray(np.clip(plane, 0, 255).astype(np.uint8), "L")
art3d.backdrop("bauble", pic, light_im, args.png)

# big ones, drawn on the board in the recent colours: kept clear of each other, mostly showing
BIG = []
sprites = []
tries = 0
brng = random.Random(31)
while len(BIG) < 12 and tries < 4000:
    tries += 1
    x, y = brng.randint(2, 125), brng.randint(2, 125)
    r = brng.uniform(5.0, 9.5)
    if abs(x - 64) < 20 and y < 34:
        continue  # leave the cap and ribbon clear
    if any((x - bx) ** 2 + (y - by) ** 2 < (r + br * 0.9) ** 2 for bx, by, br in BIG):
        continue
    spr, n = bokeh_disc(r, brng.uniform(0.6, 0.95), fill=120)
    x0, y0 = x - n // 2, y - n // 2
    seen = np.zeros((n, n))
    for j in range(n):
        for i in range(n):
            if 0 <= x0 + i < 128 and 0 <= y0 + j < 128:
                seen[j, i] = behind[y0 + j, x0 + i]
    out = spr * seen
    if out.sum() < 0.55 * spr.sum():
        continue
    BIG.append((x, y, r))
    sprites.append((x, y, n, np.clip(np.round(out), 0, 255).astype(np.uint8)))

# glints: places in the glitter band, bright, wholly bauble
band_px = [(GL[y, x], i) for i, (y, x) in enumerate(order) if abs(LAT[y, x]) < 6.0 and cover[y, x] > 0.99]
band_px.sort(reverse=True)
GLINTS = tuple((i, order[i][1], order[i][0]) for _g, i in band_px[:36])

size = art3d.write_bin("bauble", PAINT.tobytes(), ACC.tobytes(), GLIT.tobytes(), u16.tobytes(), v8.tobytes(),
                       sh8.tobytes(), cv8.tobytes(), gl8.tobytes(), ri8.tobytes(), X0.tobytes(), NX.tobytes(), RPAL,
                       *[s[3].tobytes() for s in sprites])
art3d.write_data("bauble", """
The bauble scene's sizes (see tools/art_bauble.py for bauble_data.bin's layout): TW x TH maps,
NPX pixels of bauble, the highlight's place HL, the big fairy lights BOKEH (x, y, sprite size)
in the order their sprites follow, and GLINTS: (pixel number, x, y) in the glitter band
where a flake can flash.""", TW=TW, TH=TH, NPX=NPX, HL=(int(hx), int(hy)),
                 BOKEH=tuple((x, y, n) for x, y, n, _s in sprites), GLINTS=GLINTS)
print("bauble_data.bin: %d bytes, %d fairy lights, %d glint places" % (size, len(sprites), len(GLINTS)))

if args.png:
    os.makedirs(args.png, exist_ok=True)
    t = np.zeros((TH * 3, TW), np.uint8)
    t[:TH], t[TH:2 * TH], t[2 * TH:] = PAINT, ACC, GLIT
    Image.fromarray(t).save(os.path.join(args.png, "bauble_maps.png"))
