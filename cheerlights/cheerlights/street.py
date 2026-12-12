# Street: a terrace of old houses in the snow at night, modelled and lit in Blender
# (tools/street3d.py, tools/art_street.py). The two lampposts burn in the CheerLights
# colour. The windows show the recent colours: each new colour lights the next window in a
# fixed shuffled ring, with a flicker as it comes on, and the window keeps it until the
# ring comes round again. Now and then someone turns a light off for a few seconds.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/streetart")

NW = len(A.WINDOWS)
NF = const(40)  # snowflakes
FLICK_STEP = const(40)  # ms a step of the flicker
# a window coming on: a stutter, then steady (0..256 a step)
FLICK = (0, 70, 210, 120, 0, 0, 0, 40, 190, 256, 150, 230, 256, 200, 256)
FLICK_MS = len(FLICK) * FLICK_STEP
OFF_MS = const(140)  # a light turned off fades this fast

WX = array("i", [w[0] for w in A.WINDOWS])
WY = array("i", [w[1] for w in A.WINDOWS])
WW = array("i", [w[2] for w in A.WINDOWS])
WH = array("i", [w[3] for w in A.WINDOWS])
WAT = array("i", [w[4] for w in A.WINDOWS])
ORDER = A.ORDER
BRIGHT = array("i", [192 + random.getrandbits(6) for _ in range(NW)])  # bulbs and shades differ
ON = array("i", [0] * NW)  # when each window came on, for its flicker
COL = [None] * NW  # each window's colour, brightened, or None while it's dark
LIGHT = None  # the windows' light, from street_data.bin, loaded on first start

SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
FL = array("i", [0] * (NF * 4))  # flakes: x, y (1/256 px), speed (1/256 px a second), phase
RNG = array("i", [4321])
HALO = C.soft(4, 2.0, 120)  # round each lamp's mantle

t = 0
seen = -1
nxt = 0  # the next window in the ring
lit = 0  # how many windows have a colour
dark = -1  # the window someone has turned off, or -1
dark_at = 0
dark_end = 0
next_dark = 0


@micropython.viper
def shine(fb: ptr32, spr: ptr8, at: int, w: int, h: int, x0: int, y0: int, c: int, hot: int):
    # adds a window's light: spr[at:] holds w x h strengths 0..255 placed at x0, y0; c is
    # its colour (r | g << 8 | b << 16) already scaled by how bright it is now, and hot
    # (0..256) how far the brightest of it, the glass, goes towards white
    r = c & 255
    g = (c >> 8) & 255
    b = (c >> 16) & 255
    sy = 0
    while sy < h:
        y = y0 + sy
        if y >= 0 and y < 128:
            k = at + sy * w
            row = y * 128
            sx = 0
            while sx < w:
                v = spr[k + sx]
                x = x0 + sx
                if v and x >= 0 and x < 128:
                    i = row + x
                    p = fb[i]
                    e = 0
                    if v > 176:
                        e = ((v - 176) * hot) >> 8
                    cr = (p & 255) + ((v * r) >> 8) + e
                    cg = ((p >> 8) & 255) + ((v * g) >> 8) + e
                    cb = ((p >> 16) & 255) + ((v * b) >> 8) + e
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                sx += 1
        sy += 1


def boost(rgb):
    # a colour as a lit window shows it: most of the way up to full brightness, so a dim
    # colour (purple, green) still glows like a lamp behind the glass
    m = max(rgb)
    if m == 0:
        return rgb
    k = 256 + (65280 // m - 256) * 3 // 5
    return (min(255, rgb[0] * k >> 8), min(255, rgb[1] * k >> 8), min(255, rgb[2] * k >> 8))


def fill(ctx):
    # the windows from the recent colours, oldest first round the ring, so the newest is in
    # the latest window; any left over stay dark
    global nxt, lit, dark
    for i in range(NW):
        COL[i] = None
    n = min(len(ctx.hist), NW)
    for k in range(n):
        w = ORDER[k]
        COL[w] = boost(ctx.hist[n - 1 - k])
        ON[w] = t - FLICK_MS
    nxt = n % NW
    lit = n
    dark = -1


def news(ctx, jump):
    # a new colour: the next window in the ring comes on in it
    global nxt, lit, dark
    if jump != 1 or lit < min(len(ctx.hist), NW) - 1:
        fill(ctx)  # missed some while away, or the first real reading
        return
    w = ORDER[nxt]
    COL[w] = boost(ctx.target)
    ON[w] = t
    nxt = (nxt + 1) % NW
    lit = min(NW, lit + 1)
    if w == dark:
        dark = -1


def start(ctx, name):
    global LIGHT, seen, next_dark
    if LIGHT is None:
        LIGHT = bytearray(A.DATA_BYTES)
        with C.open_bin(C.DIR + "/street_data.bin") as f:
            f.readinto(LIGHT)
        for k in range(NF):
            FL[k * 4] = random.getrandbits(15)
            FL[k * 4 + 1] = random.getrandbits(15)
            FL[k * 4 + 2] = (6 + random.getrandbits(3)) << 8
            FL[k * 4 + 3] = random.getrandbits(16)
    fill(ctx)
    seen = ctx.serial
    next_dark = t + 20000 + random.randrange(20000)


def blackout():
    # now and then someone turns a light off for a few seconds
    global dark, dark_at, dark_end, next_dark
    if dark >= 0:
        if t >= dark_end:
            ON[dark] = t  # back on, with a flicker
            dark = -1
        return
    if t < next_dark:
        return
    next_dark = t + 20000 + random.randrange(20000)
    pick = [i for i in range(NW) if COL[i] is not None and t - ON[i] >= FLICK_MS]
    if pick:
        dark = pick[random.randrange(len(pick))]
        dark_at = t
        dark_end = t + 2500 + random.randrange(3500)


def frame(ctx, fb, dt):
    global t, seen
    t += dt
    if ctx.serial != seen:
        news(ctx, ctx.serial - seen)
        seen = ctx.serial
    blackout()
    C.backdrop("street", ctx.rgb)
    fb[:] = C.BG
    K = C.K
    # the lamps' mantles, wavering a little
    c = C.lighten(ctx.rgb, 90)
    for k, (x, y) in enumerate(A.LAMPS):
        s = 150 + int(22 * math.sin(t / 210.0 + k * 2.1) + 12 * math.sin(t / 67.0 + k))
        K.glow(fb, HALO, 9, x, y, c[0] * s >> 8, c[1] * s >> 8, c[2] * s >> 8)
    for i in range(NW):
        rgb = COL[i]
        if rgb is None:
            continue
        e = t - ON[i]
        lv = FLICK[e // FLICK_STEP] if 0 <= e < FLICK_MS else 256
        if i == dark:
            lv = lv * max(0, OFF_MS - (t - dark_at)) // OFF_MS
        if lv <= 0:
            continue
        lv = lv * BRIGHT[i] >> 8
        word = (rgb[0] * lv >> 8) | ((rgb[1] * lv >> 8) << 8) | ((rgb[2] * lv >> 8) << 16)
        shine(fb, LIGHT, WAT[i], WW[i], WH[i], WX[i], WY[i], word, lv * 230 >> 8)
    K.flakes(fb, FL, NF, SIN, dt, RNG)
