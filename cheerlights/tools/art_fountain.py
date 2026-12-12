"""The fountain's board files from tools/fountain3d.py's renders in art3d/fountain:

    uv run -q --with pillow python tools/art_fountain.py [--png previews/art]

cheerlights/fountain.bin       the backdrop: the square by moonlight and lamplight under a night
                               sky with a moon and stars, and its light plane: the lights under
                               the water and round the jets, on the water, the column, the
                               bowls, the rim and the cobbles
cheerlights/fountain_data.bin  how far away each pixel is (a byte: 0 near .. 254, 255 the sky),
                               so the board hides droplets behind the rim, the column and the
                               bowls; then the lit water's pixels (16-bit index each) and, for
                               each, three wave phases from where it is on the water, which the
                               board turns into the water's shimmer
cheerlights/fountainart.py     the camera as integers, so the board can draw its droplets from
                               3D, and the fountain's sizes and jets, in 1/256 of a unit
"""
import argparse
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import art3d as A
import make_art as M

SCENE = "fountain"
S = 256  # the board's world units: 1/256 of a Blender unit
QM = 6400  # depth bytes: ((d - DN) * QM) >> 16 with d in 1/256 units, so 25 a unit
DN = 5 * S
LIGHT_GAIN = 1.35
MIN_LIGHT = 6  # water darker than this isn't worth the board's time

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
args = ap.parse_args()
rng = random.Random(23)
info = A.info(SCENE, "fountain3d")
base = A.load(SCENE, "base", "RGBA")
R = base.width
k = R // 128

# --- the picture: the night sky behind, a moon, stars ---------------------------------------------
alpha = base.getchannel("A").resize((128, 128), Image.BOX)
sky = Image.new("RGB", (R, R))
d = ImageDraw.Draw(sky)
for y in range(R):
    t = min(1.0, y / (60.0 * k))
    d.line([(0, y), (R, y)], fill=tuple(int(a + (b - a) * t ** 1.4) for a, b in zip((2, 3, 12), (20, 24, 50))))
# the moon, where the sky is open (the clearest spot up in the right of the sky): a soft
# halo and a pale disc
ap = alpha.load()


def clear(x, y, r=7):
    return all(ap[xx, yy] == 0 for yy in range(max(0, y - r), y + r + 1) for xx in range(x - r, x + r + 1))


mx, my = next(((x, y) for y in range(8, 24) for x in range(104, 70, -1) if clear(x, y)), (100, 10))
halo = Image.new("L", (R, R), 0)
ImageDraw.Draw(halo).ellipse([(mx - 11) * k, (my - 11) * k, (mx + 11) * k, (my + 11) * k], fill=60)
halo = halo.filter(ImageFilter.GaussianBlur(5 * k))
sky = Image.composite(Image.new("RGB", (R, R), (70, 80, 115)), sky, halo)
moon = Image.new("L", (R, R), 0)
ImageDraw.Draw(moon).ellipse([(mx - 3.6) * k, (my - 3.6) * k, (mx + 3.6) * k, (my + 3.6) * k], fill=255)
moon = moon.filter(ImageFilter.GaussianBlur(0.6 * k))
sky = Image.composite(Image.new("RGB", (R, R), (225, 228, 210)), sky, moon)
pic = A.shrink(A.over(sky, base))
M.stars(pic, rng, 75, 40, avoid=lambda x, y: alpha.getpixel((x, y)) > 0 or (x - mx) ** 2 + (y - my) ** 2 < 120)
# the near cobbles a little darker, so the eye goes to the fountain
px = pic.load()
for y in range(108, 128):
    f = 1.0 - 0.3 * ((y - 108) / 20.0)
    for x in range(128):
        px[x, y] = tuple(int(c * f) for c in px[x, y])

# --- the light plane ------------------------------------------------------------------------
light = A.load(SCENE, "light", "RGBA")
lit = Image.new("RGB", (R, R))
lit.paste(light.convert("RGB"), mask=light.getchannel("A"))
plane = A.linear(lit.convert("L"), LIGHT_GAIN)
hot = plane.point(lambda v: v if v >= 150 else 0).filter(ImageFilter.GaussianBlur(1.6))
plane = ImageChops.add(plane, hot.point(lambda v: int(v * 0.5)))
A.backdrop(SCENE, pic, plane, args.png)
L = plane.load()

# --- depth: a byte a pixel, the middle one of each block ---------------------------------------


def to_linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


dimg = A.load(SCENE, "depth")
dp = dimg.load()
D0, D1 = info["D0"], info["D1"]
mask = bytearray(16384)
for y in range(128):
    for x in range(128):
        vals = sorted(dp[xx, yy] for yy in range(y * k, y * k + k) for xx in range(x * k, x * k + k))
        v = vals[len(vals) // 2] / 65535.0
        if v > 0.999:
            mask[y * 128 + x] = 255
            continue
        dist = D0 + to_linear(v) * (D1 - D0)
        mask[y * 128 + x] = max(0, min(254, int(((dist * S - DN) * QM) / 65536)))

# --- the camera, as integers ------------------------------------------------------------------
rot, cam, F = info["rot"], info["cam"], info["F"]


def row(r, sign=1):
    return [round(sign * r[j] * 4096) for j in range(3)] + [round(-sign * sum(r[j] * cam[j] for j in range(3)) * 4096 * S)]


MAT = tuple(row(rot[0]) + row(rot[1]) + row(rot[2], -1))


def project(p):
    X, Y, Z = (round(c * S) for c in p)
    xv = (MAT[0] * X + MAT[1] * Y + MAT[2] * Z + MAT[3]) >> 12
    yv = (MAT[4] * X + MAT[5] * Y + MAT[6] * Z + MAT[7]) >> 12
    dd = (MAT[8] * X + MAT[9] * Y + MAT[10] * Z + MAT[11]) >> 12
    FU = round(F * 256)
    return (FU * xv + 16384 * dd) / dd / 256, (16384 * dd - FU * yv) / dd / 256, ((dd - DN) * QM) >> 16


# check: the column's front just above the water should be seen, a point behind it hidden
u, v, q = project((0, -0.75, 0.6))
u2, v2, q2 = project((0, 0.75, 0.6))
print("fountain: column front at %.1f, %.1f depth %d, mask %d; behind it %d" % (u, v, q, mask[int(v) * 128 + int(u)], q2))

# --- the lit water: where, and its wave phases ----------------------------------------------------
ids = A.load(SCENE, "id", "RGBA").load()
planes = {(0, 255, 0): info["ZW"], (0, 0, 255): info["Z_LB"], (255, 0, 0): info["Z_UB"]}


def world_on(u, v, z):
    # the point on the level z seen at board pixel u, v
    xv, yv = (u - 64) / F, (64 - v) / F
    dx = sum(rot[j][0] * c for j, c in enumerate((xv, yv, -1)))
    dy = sum(rot[j][1] * c for j, c in enumerate((xv, yv, -1)))
    dz = sum(rot[j][2] * c for j, c in enumerate((xv, yv, -1)))
    t = (z - cam[2]) / dz
    return cam[0] + t * dx, cam[1] + t * dy


widx, wph = bytearray(), bytearray()
for y in range(128):
    for x in range(128):
        if L[x, y] < MIN_LIGHT:
            continue
        counts = {}
        for yy in range(y * k, y * k + k):
            for xx in range(x * k, x * k + k):
                q = ids[xx, yy]
                key = (q[0] > 128) * 1 + (q[1] > 128) * 2 + (q[2] > 128) * 4
                counts[key] = counts.get(key, 0) + 1
        best = max(counts, key=counts.get)
        if counts[best] * 2 < k * k:
            continue
        colour = {2: (0, 255, 0), 4: (0, 0, 255), 1: (255, 0, 0)}.get(best)
        if not colour:
            continue
        wx, wy = world_on(x + 0.5, y + 0.5, planes[colour])
        i = y * 128 + x
        widx += bytes((i & 255, i >> 8))
        wph += bytes((int((wx * 0.87 + wy * 0.5) * 256 / 0.55) & 255,
                      int((-wx * 0.6 + wy * 0.8) * 256 / 0.4) & 255,
                      int(math.hypot(wx, wy) * 256 / 0.36) & 255))
nwater = len(widx) // 2

size = A.write_bin(SCENE, mask, widx, wph)


def fx(v):
    return round(v * S)


jets = tuple(tuple(fx(c) for c in j) for j in info["jets"])
A.write_data(SCENE, """
the fountain, from tools/fountain3d.py. MAT turns a point (x, y, z in 1/256 of a unit) into
the camera's right, up and distance (each row: three factors and an offset, then >> 12);
the board pixel is 64 + FU * right / distance (in 1/256 px), and the depth byte to test
against fountain_data.bin's ((distance - DN) * QM) >> 16. The fountain's levels (Z) and
radii (R) in 1/256 of a unit; the jets round the basin; NWATER lit water pixels.""",
             MAT=MAT, FU=round(F * 256), DN=DN, QM=QM, ZW=fx(info["ZW"]), Z_RIM=fx(info["Z_RIM"]),
             R_IN=fx(info["R_IN"]), R_OUT=fx(info["R_OUT"]), R_LB=fx(info["R_LB"]), Z_LB=fx(info["Z_LB"]),
             Z_LB_RIM=fx(info["Z_LB_RIM"]), R_UB=fx(info["R_UB"]), Z_UB=fx(info["Z_UB"]),
             Z_UB_RIM=fx(info["Z_UB_RIM"]), Z_TOP=fx(info["Z_TOP"]), R_COL=fx(info["R_COL"]), JETS=jets,
             NWATER=nwater)
print("fountain: %d lit water pixels, %d bytes of data" % (nwater, size))
if args.png:
    Image.frombytes("L", (128, 128), bytes(mask)).save("%s/fountain_depth.png" % args.png)
