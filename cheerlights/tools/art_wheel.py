"""The fairground wheel's board files from tools/wheel3d.py's renders in art3d/wheel:

    uv run -q --with pillow python tools/art_wheel.py [--png previews/art] [--src DIR]

cheerlights/wheel.bin       the backdrop: the fairground without the wheel's turning part,
                            over a night sky with stars and a moon, and its light plane: the
                            wheel's glow on the ground, the legs and the stalls, and in the
                            haze round it
cheerlights/wheel_data.bin  MASK  a byte a pixel: in the wheel, how much its front bulbs
                                  can be seen there; on the ground, how much it mirrors
                            POS   every wheel bulb's place, and its reflection's, at M + 1
                                  steps across 30 degrees of turn: u16 x, y, mx, my in 1/16 px
                            FPAL  the turning part's 256 colours, as framebuffer words
                            RUNS  each frame of the turning part as runs of pixels: a byte
                                  to skip from the last run's end, a byte of length
                            PIX   their pixels: a FPAL index and a light byte each
cheerlights/wheelart.py     the counts and offsets, the hub, each bulb's angle, the
                            carousel's and the stalls' bulbs
"""
import argparse
import math
import os
import random
import struct
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art3d as A  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
ap.add_argument("--src", default=None, help="renders from here instead of art3d/wheel")
args = ap.parse_args()
S = "wheel"
if args.src:
    A.ART3D = os.path.dirname(os.path.abspath(args.src))
    S_DIR = os.path.basename(os.path.abspath(args.src))
else:
    S_DIR = S

LIGHT_GAIN = 1.6  # the light plane, from the light renders (see art3d.linear)
FRAME_GAIN = 0.9  # the turning part's own light: less, so its bulbs stand out
HAZE = 34  # the wheel's glow in the misty air round it, at its strongest

info = A.info(S_DIR, "wheel3d")
rng = random.Random(3)
F, M, NB, NRIM = info["F"], info["M"], info["nb"], info["nrim"]
hz = info["horizon"]
hub = info["hub"]


def load(name):
    return A.load(S_DIR, name, "RGBA")


def grey3(a):
    return Image.merge("RGB", (a, a, a))


def flat(img, under):
    # an RGBA render (straight alpha, any size) over under (RGB 128 x 128), averaged down
    # to 128 x 128 with its alpha, so the edges blend right; and that alpha
    a = img.getchannel("A")
    pre = ImageChops.multiply(img.convert("RGB"), grey3(a))
    a128 = A.shrink(a)
    out = ImageChops.add(A.shrink(pre), ImageChops.multiply(under, grey3(ImageChops.invert(a128))))
    return out, a128


def lin(img, gain=LIGHT_GAIN):
    # a light render (RGBA) as light: to linear at full size, then averaged down
    a = img.getchannel("A")
    v = ImageChops.multiply(img.convert("L"), a)
    return v.point(lambda x: min(255, int(255 * gain * (x / 255.0) ** 2.2 + 0.5))).resize((128, 128), Image.BOX)


# --- the sky: deep blue, lighter and a little warm low down over the fair, stars, a moon ----

sky = Image.new("RGB", (128, 128))
sp = sky.load()
for y in range(128):
    t = min(1.0, max(0.0, y / hz))
    for x in range(128):
        d = math.hypot((x - hub[0]) / 90.0, (y - hz) / 45.0)
        warm = max(0.0, 1 - d) ** 2
        sp[x, y] = (int(3 + 15 * t ** 1.6 + 14 * warm), int(4 + 16 * t ** 1.6 + 9 * warm), int(14 + 26 * t ** 1.4 + 10 * warm))
d = ImageDraw.Draw(sky)
# far trees along the horizon, beyond the fair
x = -2.0
while x < 130:
    h = rng.uniform(1.5, 4.5)
    w = h * rng.uniform(0.5, 0.7)
    d.polygon([(x - w, hz + 1), (x, hz - h), (x + w, hz + 1)], fill=(7, 9, 19))
    x += rng.uniform(1.5, 3.5)
d.rectangle([0, int(hz), 128, 128], fill=(7, 9, 19))
for _ in range(70):
    sx, sy = rng.uniform(0, 127), rng.uniform(0, hz - 12) ** 1.15 / (hz - 12) ** 0.15
    v = rng.uniform(0.25, 1.0) ** 2
    px, py = int(sx), int(sy)
    c = sp[px, py]
    b = int(40 + 150 * v)
    sp[px, py] = tuple(min(255, a + b) for a in c)
    if v > 0.7:
        for qx, qy in ((px - 1, py), (px + 1, py), (px, py - 1), (px, py + 1)):
            if 0 <= qx < 128 and 0 <= qy < 128:
                c = sp[qx, qy]
                sp[qx, qy] = tuple(min(255, a + b // 4) for a in c)
# a full moon, top left, with a soft ring of haze
mx, my, mr = 15.0, 14.0, 4.2
moon = Image.new("L", (512, 512), 0)
ImageDraw.Draw(moon).ellipse([(mx - mr) * 4, (my - mr) * 4, (mx + mr) * 4, (my + mr) * 4], fill=255)
moon = moon.resize((128, 128), Image.BOX)
halo = moon.filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * 0.55))
mp, hp = moon.load(), halo.load()
for y in range(128):
    for x in range(128):
        m, h = mp[x, y], hp[x, y]
        if m or h:
            c = sp[x, y]
            # the moon a little mottled
            k = 1 - 0.12 * (math.sin(x * 2.1 + y * 1.3) * 0.5 + 0.5) if m > 128 else 1
            sp[x, y] = (min(255, c[0] + int(h * 0.35) + int(m * 0.86 * k)),
                        min(255, c[1] + int(h * 0.4) + int(m * 0.86 * k)),
                        min(255, c[2] + int(h * 0.55) + int(m * 0.8 * k)))

# --- the backdrop and the turning part ---------------------------------------------------

base = load("base")
pic, alpha = flat(base, sky)
# the wheel's light in the haze round it, where the sky shows
haze = Image.new("L", (128, 128))
hp = haze.load()
for y in range(128):
    for x in range(128):
        dd = math.hypot(x - hub[0], (y - hub[1]) * 1.1) / 66.0
        hp[x, y] = int(HAZE * max(0.0, 1 - dd) ** 1.6)
plane = ImageChops.add(lin(load("light")), ImageChops.multiply(haze, ImageChops.invert(alpha)))

# each frame: the whole scene, and where the turning part is in it
shots = []
for f in range(F):
    fb = load("f%02d_base" % f)
    fpic, fa = flat(fb, sky)
    fplane = ImageChops.add(lin(load("f%02d_light" % f), FRAME_GAIN), ImageChops.multiply(haze, ImageChops.invert(fa)))
    ids = load("f%02d_id" % f).convert("RGB").getchannel("R").point(lambda v: 255 if v > 128 else 0)
    shots.append((fpic.load(), fplane.load(), A.shrink(ids).load()))
bpix, bplane = pic.load(), plane.load()
A.backdrop(S, pic, plane, args.png)

# --- where the bulbs can be seen, and the wet ground ----------------------------------------

vis = A.shrink(load("disc").convert("RGB").getchannel("R"))
wet = A.shrink(load("wet").convert("RGB").getchannel("R")).point(lambda v: int(255 * (v / 255.0) ** 1.4))
# one byte a pixel for both: the bulbs only look inside the wheel, the reflections only on
# the ground below it
mask = bytes(v if v else w for v, w in zip(vis.tobytes(), wet.tobytes()))

# --- the turning part, frame by frame: the pixels it changes ---------------------------------

frames = []
for pp, pl, cov in shots:
    px = {}
    for y in range(128):
        for x in range(128):
            if cov[x, y]:
                c, L = pp[x, y], pl[x, y]
                b = bpix[x, y]
                if max(abs(c[0] - b[0]), abs(c[1] - b[1]), abs(c[2] - b[2])) > 2 or abs(L - bplane[x, y]) > 2:
                    px[y * 128 + x] = (c, L)
    frames.append(px)
allc = [c for px in frames for c, _ in px.values()]
strip = Image.new("RGB", (len(allc), 1))
strip.putdata(allc)
q = strip.quantize(colors=256, method=Image.Quantize.MEDIANCUT, kmeans=2, dither=Image.Dither.NONE)
pal = q.getpalette()[:768]
pal += [0] * (768 - len(pal))
qi = q.tobytes()
fpal = b"".join(struct.pack("<I", pal[i * 3] | pal[i * 3 + 1] << 8 | pal[i * 3 + 2] << 16 | 0xFF000000) for i in range(256))
runs, pix, fr = bytearray(), bytearray(), []
n = 0
for px in frames:
    r0, p0 = len(runs) // 2, len(pix) // 2
    keys = sorted(px)
    i = at = 0
    while i < len(keys):
        j = i
        while j + 1 < len(keys) and keys[j + 1] == keys[j] + 1 and keys[j + 1] % 128:
            j += 1
        skip = keys[i] - at
        while skip > 255:
            runs += bytes((255, 0))
            skip -= 255
        runs += bytes((skip, j - i + 1))
        at = keys[j] + 1
        for kk in keys[i:j + 1]:
            pix += bytes((qi[n], px[kk][1]))
            n += 1
        i = j + 1
    fr.append((r0, len(runs) // 2 - r0, p0))

# --- the bulbs ------------------------------------------------------------------------------


def u16(v):
    return max(0, min(65535, int(round(v * 16))))


pos = bytearray()
for row in info["pos"]:
    for x, y, mx_, my_ in row:
        pos += struct.pack("<4H", u16(x), u16(y), u16(mx_), u16(min(my_, 150.0)))
angles = tuple(int(a * 1024 / 360) & 1023 for a in info["angles"])
KIND = {"ring": 0, "roof": 1, "stall0": 2, "stall1": 3}
static = []
for b in info["static"]:
    if -2 <= b["x"] <= 130 and -2 <= b["y"] <= 130:
        static.append((u16(b["x"]), u16(b["y"]), u16(b["mx"]), u16(min(b["my"], 150.0)), KIND[b["kind"]], b["i"],
                       min(256, int(b["seen"] * 300))))

size = A.write_bin(S, mask, pos, fpal, runs, pix)
A.write_data(S, """
the fairground wheel's constants; its tables are in wheel_data.bin (see tools/art_wheel.py).
F frames of the turning part across 30 degrees; bulb places at M + 1 steps across them.
NB bulbs: NRIM round the rim (10 degrees apart, from the top, clockwise), then three on each
of the 12 spokes (out from the hub). ANG: each bulb's angle (1024 a turn) at the first
step. NRUN runs and NPIX pixels in all; FR: each frame's first run, its runs, its first
pixel. HUB: the hub on the screen. STATIC: the carousel's and stalls' bulbs: x, y, mirror
x, y (1/16 px), kind (0 round the carousel's roof, 1 up it, 2 and 3 the stalls), number,
how much shows (256 all).""",
             F=F, M=M, NB=NB, NRIM=NRIM, NRUN=len(runs) // 2, NPIX=len(pix) // 2, FR=tuple(fr),
             HUB=(int(hub[0] * 16), int(hub[1] * 16)), ANG=angles, STATIC=tuple(static))
L = sorted(v for px in frames for _, v in px.values())
print("wheel: data %d bytes, frames %s px, runs %d, light plane max %d, rotor light median %d, 90%% %d, static %d" % (
    size, [len(p) for p in frames], len(runs) // 2, max(plane.tobytes()), L[len(L) // 2], L[len(L) * 9 // 10], len(static)))
if args.png:
    # a preview: the backdrop and frame 0 in red, as the board would draw them
    out = Image.new("RGB", (128, 128))
    o, pl = out.load(), plane.load()
    for y in range(128):
        for x in range(128):
            c = bpix[x, y]
            o[x, y] = (min(255, c[0] + pl[x, y]), c[1], c[2])
    for kk, (c, Lv) in frames[0].items():
        o[kk % 128, kk // 128] = (min(255, c[0] + Lv), c[1], c[2])
    out.resize((384, 384), Image.NEAREST).save(os.path.join(os.path.dirname(os.path.normpath(args.png)), "wheel_art.png"))
