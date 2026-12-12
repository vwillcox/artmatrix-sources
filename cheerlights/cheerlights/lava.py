# Lava: a lava lamp's wax in the CheerLights colour. Blobs warm in the pool at the bottom,
# rise, cool at the top and sink again, merging and parting as they pass, in a glass lit
# from below. Worked out on a 64 x 64 grid and smoothed up to the screen.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")

NBL = const(8)  # blobs
FIELD = array("i", [0] * (64 * 65))  # one spare row for smoothing past the bottom
BLOBS = array("i", [0] * (NBL * 3))  # x, y (1/16 grid px), radius squared (1/256 px)
PAL = array("i", [0] * 256)
BGROW = array("i", [0] * 128)

xs = [0.0] * NBL
ys = [0.0] * NBL
heat = [0.0] * NBL
rad = [0.0] * NBL
wob = [0.0] * NBL
made = None  # the colour the palette was made in
t = 0


@micropython.viper
def field(f: ptr32, b: ptr32, n: int):
    # how much wax each grid point is in: the pool along the bottom, then every blob adds
    # radius^2 / distance^2 (256 at its edge) over the square where that is 24 or more
    gy = 0
    while gy < 65:
        dyb = 64 - gy
        pool = 10240 // (dyb * dyb + 6)
        i = gy * 64
        e = i + 64
        while i < e:
            f[i] = pool
            i += 1
        gy += 1
    k = 0
    while k < n:
        bx = b[k * 3]
        by = b[k * 3 + 1]
        r2 = b[k * 3 + 2]
        # out to sqrt(256 / 24) = 3.3 radii
        reach = 0
        need = (r2 * 11) >> 8
        while reach * reach < need:
            reach += 1
        x0 = (bx >> 4) - reach
        x1 = (bx >> 4) + reach + 1
        y0 = (by >> 4) - reach
        y1 = (by >> 4) + reach + 1
        if x0 < 0:
            x0 = 0
        if x1 > 64:
            x1 = 64
        if y0 < 0:
            y0 = 0
        if y1 > 65:
            y1 = 65
        gy = y0
        while gy < y1:
            dy = (gy << 4) - by
            dy2 = dy * dy
            gx = x0
            i = gy * 64 + gx
            while gx < x1:
                dx = (gx << 4) - bx
                f[i] += r2 // (((dx * dx + dy2) >> 8) + 1)
                gx += 1
                i += 1
            gy += 1
        k += 1


@micropython.viper
def draw(fb: ptr32, f: ptr32, pal: ptr32, bg: ptr32):
    # smoothed up from the grid a 2 x 2 block at a time: inside the wax its colour by depth,
    # outside the glass's glow for the row, a little lighter close to the wax
    gy = 0
    while gy < 64:
        gx = 0
        while gx < 64:
            i = gy * 64 + gx
            a = f[i]
            c = f[i + 64]
            if gx < 63:
                b2 = f[i + 1]
                d = f[i + 65]
            else:
                b2 = a
                d = c
            j = 0
            while j < 4:
                if j == 0:
                    v = a
                elif j == 1:
                    v = (a + b2) >> 1
                elif j == 2:
                    v = (a + c) >> 1
                else:
                    v = (a + b2 + c + d) >> 2
                y = (gy << 1) + (j >> 1)
                k = v >> 2
                if k > 255:
                    k = 255
                p = pal[k]
                if k < 64:
                    # outside: the glass's glow plus the wax's light
                    w = bg[y]
                    cr = (w & 255) + (p & 255)
                    cg = ((w >> 8) & 255) + ((p >> 8) & 255)
                    cb = ((w >> 16) & 255) + ((p >> 16) & 255)
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    p = cr | (cg << 8) | (cb << 16) | -16777216
                fb[y * 128 + (gx << 1) + (j & 1)] = p
                j += 1
            gx += 1
        gy += 1


def palette(rgb):
    K = C.K
    w = C.word
    # outside the wax (0..63): nothing far off (field() leaves out what a blob adds past 3.3
    # radii, under 24, so even three such edges overlapping stay in the black), then its
    # light, faint, rising to a glow at its edge
    K.ramp(PAL, 0, 16, w((0, 0, 0)), w((0, 0, 0)))
    K.ramp(PAL, 16, 24, w((0, 0, 0)), w(C.scale(rgb, 20)))
    K.ramp(PAL, 40, 24, w(C.scale(rgb, 20)), w(C.scale(rgb, 70)))
    # the wax: a bright skin, the colour, then hotter towards the middle of a blob
    K.ramp(PAL, 64, 6, w(C.lighten(rgb, 150)), w(rgb))
    K.ramp(PAL, 70, 30, w(rgb), w(C.scale(rgb, 200)))
    K.ramp(PAL, 100, 156, w(C.scale(rgb, 200)), w(C.lighten(C.scale(rgb, 230), 50)))
    # the glass, lit from the lamp below: brighter faster towards the bottom
    stops = [C.word(C.lighten(C.scale(rgb, 14 + y * y * 34 // 16384), 6)) for y in (0, 48, 80, 104, 127)]
    K.ramp(BGROW, 0, 49, stops[0], stops[1])
    K.ramp(BGROW, 48, 33, stops[1], stops[2])
    K.ramp(BGROW, 80, 25, stops[2], stops[3])
    K.ramp(BGROW, 104, 24, stops[3], stops[4])


def start(ctx, name):
    global made
    if made is None:
        for k in range(NBL):
            xs[k] = 8 + 48 * random.random()
            ys[k] = 6 + 54 * random.random()
            heat[k] = random.random()
            rad[k] = 3.8 + 3.0 * random.random()
            wob[k] = random.random() * 6.28
    made = None


def frame(ctx, fb, dt):
    global made, t
    t += dt
    s = dt / 1000.0
    for k in range(NBL):
        # warmed near the bottom, cooled near the top; warm wax rises, cool wax sinks
        y = ys[k]
        heat[k] += s * (0.16 if y > 52 else -0.11 if y < 14 else 0.0)
        heat[k] = min(1.0, max(0.0, heat[k]))
        ys[k] = y - s * (heat[k] - 0.5) * 9.0
        if ys[k] > 66:
            ys[k] = 66
        if ys[k] < -2:
            ys[k] = -2
        xs[k] += s * 2.2 * math.sin(t / 4300.0 + wob[k])
        xs[k] = min(58.0, max(6.0, xs[k]))
        r = rad[k] * (1 + 0.08 * math.sin(t / 1700.0 + wob[k] * 3))
        BLOBS[k * 3] = int(xs[k] * 16)
        BLOBS[k * 3 + 1] = int(ys[k] * 16)
        BLOBS[k * 3 + 2] = int(r * r * 256)
    if made != ctx.rgb:
        palette(ctx.rgb)
        made = ctx.rgb
    field(FIELD, BLOBS, NBL)
    draw(fb, FIELD, PAL, BGROW)
