# Glow: the whole panel in the CheerLights colour, a soft light that slowly swells and
# settles, its brightest point wandering, with out-of-focus lights in the recent colours
# drifting up through it.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")

NBO = const(7)  # out-of-focus lights
LUT = array("i", [0] * 256)  # brightness by distance from the middle, 0..256
BOKEH = C.soft(15, 1.3, 70)

bx = [random.random() * 128 for _ in range(NBO)]
by = [random.random() * 140 for _ in range(NBO)]
bv = [4 + 5 * random.random() for _ in range(NBO)]
t = 0


@micropython.viper
def radial(fb: ptr32, lut: ptr32, cx: int, cy: int, r: int, g: int, b: int):
    # every pixel the colour r, g, b as bright as lut says for its distance from cx, cy
    y = 0
    while y < 128:
        dy = y - cy
        dy2 = dy * dy
        x = 0
        while x < 128:
            dx = x - cx
            d = (dx * dx + dy2) >> 6
            if d > 255:
                d = 255
            k = lut[d]
            fb[y * 128 + x] = ((r * k) >> 8) | (((g * k) >> 8) << 8) | (((b * k) >> 8) << 16) | -16777216
            x += 1
        y += 1


for _d in range(256):
    # d is distance squared / 64: 255 is about 128 px out
    _r = math.sqrt(_d * 64) / 120.0
    LUT[_d] = int(256 * (0.16 + 0.84 * max(0.0, 1 - _r) ** 1.6))


def start(ctx, name):
    pass


def frame(ctx, fb, dt):
    global t
    t += dt
    breath = 0.72 + 0.28 * math.sin(t / 2600.0)
    rgb = C.scale(ctx.rgb, int(256 * breath))
    cx = 64 + int(18 * math.sin(t / 7100.0))
    cy = 64 + int(14 * math.sin(t / 5300.0 + 1))
    radial(fb, LUT, cx, cy, rgb[0], rgb[1], rgb[2])
    s = dt / 1000.0
    for k in range(NBO):
        by[k] -= bv[k] * s
        if by[k] < -16:
            by[k] = 144
            bx[k] = random.random() * 128
        c = ctx.hist[k % len(ctx.hist)]
        a = 0.6 + 0.4 * math.sin(t / 1900.0 + k)
        C.K.glow(fb, BOKEH, 31, int(bx[k] + 4 * math.sin(t / 3000.0 + k * 2)), int(by[k]),
                 int(c[0] * a), int(c[1] * a), int(c[2] * a))
