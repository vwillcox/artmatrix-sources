"""The earth scene's art: turns the renders of tools/earth3d.py (in art3d/earth) and NASA's
pictures of the Earth (in tools/data, see SOURCES.md) into the board's files.

    uv run --with pillow --with numpy python tools/art_earth.py [--png DIR]

Writes
  cheerlights/earth.bin       the backdrop: space, stars, the night side's dark ball and the
                              atmosphere, whose faint glow on the night side takes the
                              CheerLights colour (its light plane)
  cheerlights/earth_data.bin  what the board turns: two maps of the whole world, 512 x NV,
                              longitude across and latitude down, a byte a place
                                land   the daytime surface, an index into DAYPAL
                                city   how bright its lights are at night
                              then, for each pixel of the disc (row by row, left to right)
                                U      its longitude on the map, 1/128 of a column (16 bits)
                                V      its row on the map
                                DAY    how much daylight falls on it (and the moonlight on
                                       the night side), with how much of the pixel the
                                       ball covers
                                NIGHT  how dark it is there: 0 in daylight to 255 at night,
                                       so the lights come on at dusk; less near the edge
                              then X0 and NX: the first pixel and number of pixels of the
                              disc in each of the 128 rows; then DAYPAL, 256 words
  cheerlights/earthart.py     the sizes, and where the turning starts

The camera and the sun come from earth3d.json, so latitude and longitude for each pixel are
worked out exactly as Blender projected the ball (checked against points it projected).
"""
import argparse
import json
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art3d  # noqa: E402

DATA = os.path.join(HERE, "data")
TW, TH = 512, 256  # the maps: 512 columns round the world, 256 rows pole to pole
SS = 4  # samples a pixel each way, for edges and averages
START_LON = 0.0  # the longitude at dusk when the board starts: Europe, lights coming on

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
args = ap.parse_args()

info = art3d.info("earth", "earth3d")
R = info["radius_px"]
CX, CY = info["centre"]
TOWARD = np.array(info["toward"])
UP = np.array(info["up"])
RIGHT = np.array(info["right"])
SUN = np.array(info["to_sun"])

# --- the geometry, checked against Blender -------------------------------------------------------
worst = 0.0
for lat, az, bx, by in info["checks"]:
    a, b = math.radians(lat), math.radians(az)
    q = np.array([math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)])
    x = CX + R * q.dot(RIGHT)
    y = CY - R * q.dot(UP)
    worst = max(worst, abs(x - bx), abs(y - by))
print("projection matches Blender's to %.3f px" % worst)
assert worst < 0.05, "the projection differs from Blender's"


def smoothstep(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# every sample point of every board pixel
n = 128 * SS
c = (np.arange(n) + 0.5) / SS
X, Y = np.meshgrid(c, c)
sx = (X - CX) / R
sy = (CY - Y) / R
r2 = sx * sx + sy * sy
inside = r2 < 1.0
sz = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
P = sx[..., None] * RIGHT + sy[..., None] * UP + sz[..., None] * TOWARD
nl = P @ SUN  # the sun's height in the sky there, as a sine: < 0 is night


def per_pixel(a):
    return a.reshape(128, SS, 128, SS).mean(axis=(1, 3))


cover = per_pixel(inside.astype(float))
# how dark: the lights come on as the sun sets, fully once it is 3 degrees down; dimmer
# near the edge, seen slant through more air
dusk = smoothstep(0.10, -0.05, nl) * (0.42 + 0.58 * sz ** 0.6)
night = per_pixel(np.where(inside, dusk, 0.0))
# moonlight on the night side: just enough to make out the land
moon = per_pixel(np.where(inside, 0.06 * (0.35 + 0.65 * sz ** 0.5), 0.0))

# the day factor is Blender's: a white ball lit by the sun, encoded the way the picture is
day_im = art3d.load("earth", "day", "RGBA")
d = np.asarray(day_im).astype(float) / 255.0
lin = np.where(d[..., 0] <= 0.04045, d[..., 0] / 12.92, ((d[..., 0] + 0.055) / 1.055) ** 2.4) * d[..., 3]
k = day_im.width // 128
lin = lin.reshape(128, k, 128, k).mean(axis=(1, 3))
alpha = d[..., 3].reshape(128, k, 128, k).mean(axis=(1, 3))
day_lin = np.where(alpha > 0, lin / np.maximum(alpha, 1e-6), 0.0)
day = (day_lin / day_lin.max()) ** (1 / 2.2) * alpha
day = np.maximum(day, moon)

# the pixels the disc covers at all, and where each one looks on the globe: its covered
# samples' middle, pulled inside the ball if that falls just outside
keep = cover > 0.004
msx = per_pixel(np.where(inside, sx, 0.0)) / np.maximum(cover, 1e-9)
msy = per_pixel(np.where(inside, sy, 0.0)) / np.maximum(cover, 1e-9)
mr = np.sqrt(msx * msx + msy * msy)
pull = np.where(mr > 0.998, 0.998 / np.maximum(mr, 1e-9), 1.0)
msx, msy = msx * pull, msy * pull
msz = np.sqrt(np.clip(1.0 - msx * msx - msy * msy, 0.0, 1.0))
PP = msx[..., None] * RIGHT + msy[..., None] * UP + msz[..., None] * TOWARD
lat = np.degrees(np.arcsin(np.clip(PP[..., 2], -1, 1)))
az = np.degrees(np.arctan2(PP[..., 1], PP[..., 0]))

U = np.round(((az + 180.0) / 360.0 * TW - 0.5) * 128).astype(np.int64) % 65536
V = np.clip(np.floor((90.0 - lat) / 180.0 * TH), 0, TH - 1).astype(np.int64)

X0 = np.zeros(128, np.uint8)
NX = np.zeros(128, np.uint8)
order = []
for y in range(128):
    xs = np.nonzero(keep[y])[0]
    if len(xs):
        assert xs[-1] - xs[0] + 1 == len(xs), "a row of the disc has a gap"
        X0[y], NX[y] = xs[0], len(xs)
        order += [(y, x) for x in xs]
ys = np.array([p[0] for p in order])
xs = np.array([p[1] for p in order])
NPX = len(order)
NV = int(V[ys, xs].max()) + 1  # the rows of the map ever seen; the far south never is
u16 = U[ys, xs].astype("<u2")
v8 = V[ys, xs].astype(np.uint8)
day8 = np.clip(np.round(day[ys, xs] * 255), 0, 255).astype(np.uint8)
night8 = np.clip(np.round(night[ys, xs] * 255), 0, 255).astype(np.uint8)
print("disc: %d pixels, map rows 0..%d seen" % (NPX, NV - 1))

# --- the maps -----------------------------------------------------------------------------------
Image.MAX_IMAGE_PIXELS = None
blue = Image.open(os.path.join(DATA, "blue_marble_ng_3600.jpg")).convert("RGB").resize((TW, TH), Image.BOX)
# a touch brighter and warmer than NASA's, for a small bright crescent on LEDs
b = np.asarray(blue).astype(float) / 255.0
b = b ** 0.85 * np.array([1.08, 1.04, 0.98]) * 1.5
b = b / (1 + np.maximum(b - 0.8, 0) * 1.2)  # rolled off, not clipped
b = np.clip(b, 0, 1)
blue = Image.fromarray((b * 255).astype(np.uint8))
pq = blue.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
pal = (pq.getpalette() + [0] * 768)[:768]
daypal = b"".join(struct.pack("<I", pal[i * 3] | pal[i * 3 + 1] << 8 | pal[i * 3 + 2] << 16 | 0xFF000000) for i in range(256))
land = np.asarray(pq).astype(np.uint8)[:NV]

black = np.asarray(Image.open(os.path.join(DATA, "black_marble_2012_3840.jpg")).convert("RGB")).astype(float)
# the lights are yellow-white; the land and sea under them dark blue: red picks the lights out
lights = np.clip((black[..., 0] - 18.0) / 237.0, 0, 1) ** 2.2
lim = Image.fromarray(lights.astype(np.float32), "F").resize((TW, TH), Image.BOX)
m = np.asarray(lim)
top = np.percentile(m[m > 0], 98.8)
city = np.clip((m / top) ** (1 / 2.2), 0, 1) * 255
city = Image.fromarray(city.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.55))
city = np.asarray(city).astype(np.uint8)[:NV]
print("city map: %.1f%% of places lit, %.2f%% at full" % (100 * (city > 12).mean(), 100 * (city > 250).mean()))

# --- the backdrop: Blender's base render, its night-side glow as the light plane --------------------
pic = art3d.shrink(art3d.load("earth", "base", "RGB"))
glow = np.asarray(art3d.linear(art3d.load("earth", "light"), 1.0)).astype(float)
# keep the glow to the limb on the night side: which way each pixel lies from the centre
gx, gy = np.meshgrid(np.arange(128) + 0.5 - CX, CY - (np.arange(128) + 0.5))
gr = np.maximum(np.hypot(gx, gy), 1e-6)
limb_sun = (gx / gr)[..., None] * RIGHT + (gy / gr)[..., None] * UP
side = smoothstep(0.0, -0.35, limb_sun @ SUN)
light = np.clip(glow * side * (90.0 / max(1.0, glow.max())), 0, 255).astype(np.uint8)
art3d.backdrop("earth", pic, Image.fromarray(light, "L"), args.png)

# --- the board's files -----------------------------------------------------------------------------
size = art3d.write_bin("earth", land.tobytes(), city.tobytes(), u16.tobytes(), v8.tobytes(), day8.tobytes(),
                       night8.tobytes(), X0.tobytes(), NX.tobytes(), daypal)
# the turning starts with START_LON at dusk, on the equator: where the terminator crosses it
dusk_az = math.degrees(math.atan2(SUN[1], SUN[0])) + 90.0
rot0 = int(round((START_LON - dusk_az) / 360.0 * 65536)) % 65536
art3d.write_data("earth", """
The earth scene's sizes: NPX pixels in the disc, NV rows of each 512-column map (see
tools/art_earth.py for earth_data.bin's layout). ROT0 turns the maps so Europe starts at dusk.
""", NPX=NPX, NV=NV, ROT0=rot0, CENTRE=(int(CX), int(CY)), RADIUS=int(R))
print("earth_data.bin: %d bytes" % size)

if args.png:
    os.makedirs(args.png, exist_ok=True)
    lp = pq.convert("RGB").crop((0, 0, TW, NV))
    sheet = Image.new("RGB", (TW, NV * 2))
    sheet.paste(lp, (0, 0))
    sheet.paste(Image.fromarray(city).convert("RGB"), (0, NV))
    sheet.save(os.path.join(args.png, "earth_maps.png"))
    t = np.zeros((128, 128, 3), np.uint8)
    t[ys, xs, 0] = night8
    t[ys, xs, 1] = day8
    t[ys, xs, 2] = (v8.astype(int) * 255 // NV).astype(np.uint8)
    Image.fromarray(t).save(os.path.join(args.png, "earth_tables.png"))
