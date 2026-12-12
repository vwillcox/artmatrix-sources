# Tree: a Christmas tree in the snow at night. Its fairy lights and the star on top are the
# CheerLights colour; the baubles and the presents underneath are the recent colours. A
# new colour runs down the garland from the star. In the sky beside the star, the days
# left until Christmas Day; on the day itself, MERRY CHRISTMAS along the snow.
import math
import random
import time
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/artdata")
FONT = __import__(DIR + "/font")

try:
    import timezones  # the firmware's: the board's clock is UTC, its zone is in the settings
except ImportError:
    timezones = None

NL = len(A.TREE_LIGHTS)
NF = const(46)  # snowflakes
STEP_MS = const(16)
SWITCH_MS = const(160)

LX = array("i", [p[0] for p in A.TREE_LIGHTS])  # 1/16 px
LY = array("i", [p[1] for p in A.TREE_LIGHTS])
LB = array("i", [p[2] for p in A.TREE_LIGHTS])  # how bright: dimmer when half hidden or at the back
LW = array("i", [0] * NL)
PH = array("i", [random.getrandbits(16) for _ in range(NL)])
RATE = array("i", [30 + random.getrandbits(6) for _ in range(NL)])
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
FL = array("i", [0] * (NF * 4))  # flakes: x, y (1/256 px), speed (1/256 px a second), phase
HALO = C.soft(5, 1.9, 150)
STAR = C.soft(13, 1.8, 150)
# a glint: a short cross of light, for a bulb that catches the eye now and then
FLARE = bytearray(81)
for _i in range(9):
    _v = int(255 * (1 - abs(_i - 4) / 4.6) ** 2)
    FLARE[4 * 9 + _i] = max(FLARE[4 * 9 + _i], _v)
    FLARE[_i * 9 + 4] = max(FLARE[_i * 9 + 4], _v)
glint = -1  # the bulb glinting, or -1
glint_t = 0  # ms into its glint
GLINT_MS = const(450)
RNG = array("i", [777])

frm = [(0, 0, 0)] * NL
to = [(0, 0, 0)] * NL
at = [0] * NL
seen = -1
t = 0
busy = 0
days = None  # until Christmas Day, 0 on the day, None if the clock isn't set
days_at = -60000  # t when days was worked out


def ordinal(y, m, d):
    # days since a fixed day, for the difference between two dates (Howard Hinnant's
    # days_from_civil), so no mktime, whose epoch and arguments differ from board to PC
    if m <= 2:
        y -= 1
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy


def until_christmas():
    now = time.time()
    if timezones is not None:
        try:
            now += timezones.utc_offset(now) * 60
        except Exception:
            pass
    y, m, d = time.gmtime(now)[:3]
    if y < 2025:
        return None  # not set from the internet yet
    if m == 12 and d > 25:
        y += 1
        return ordinal(y, 12, 25) - ordinal(y - 1, m, d)
    return ordinal(y, 12, 25) - ordinal(y, m, d)


def countdown(ctx, fb):
    global days, days_at
    if t - days_at >= 10000 or ctx.back:
        days = until_christmas()
        days_at = t
    if days is None:
        return
    K = C.K
    ink = C.word(C.blend((236, 240, 250), ctx.rgb, 60))
    shadow = C.word((0, 0, 0))
    if days == 0:
        text = "MERRY CHRISTMAS"
        FONT.draw(K, fb, text, (128 - FONT.width(text, 1)) // 2, 118, 1, ink, shadow)
        return
    # the number big, top left clear of the star, and DAYS under it
    n = str(days)
    s = 3 if FONT.width(n, 3) <= 50 else 2
    FONT.draw(K, fb, n, 5, 5, s, ink, shadow)
    FONT.draw(K, fb, "DAY" if days == 1 else "DAYS", 5, 8 + 7 * s, 1, ink, shadow)


@micropython.viper
def fairy(fb: ptr32, n: int, lx: ptr32, ly: ptr32, lb: ptr32, lw: ptr32, ph: ptr32, rate: ptr32, sn: ptr32,
          dt: int, halo: ptr8, hs: int):
    # each bulb: a soft halo of its colour on the branches round it, then the bulb itself,
    # spread over the pixels it overlaps, so hot it is nearly white in the middle
    k = 0
    while k < n:
        p = ph[k] + rate[k] * dt
        ph[k] = p
        b = (lb[k] * (190 + ((sn[(p >> 8) & 255] * 66) >> 7))) >> 8
        w = lw[k]
        r = ((w & 255) * b) >> 8
        g = (((w >> 8) & 255) * b) >> 8
        bl = (((w >> 16) & 255) * b) >> 8
        cx = lx[k] >> 4
        cy = ly[k] >> 4
        x0 = cx - (hs >> 1)
        y0 = cy - (hs >> 1)
        sy = 0
        while sy < hs:
            y = y0 + sy
            sx = 0
            while sx < hs:
                x = x0 + sx
                v = halo[sy * hs + sx]
                if v and x >= 0 and x < 128 and y >= 0 and y < 128:
                    i = y * 128 + x
                    q = fb[i]
                    cr = (q & 255) + ((v * r) >> 8)
                    cg = ((q >> 8) & 255) + ((v * g) >> 8)
                    cb = ((q >> 16) & 255) + ((v * bl) >> 8)
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                sx += 1
            sy += 1
        # the bulb: its colour lifted most of the way to white
        hr = r + (((255 - r) * b * 150) >> 16)
        hg = g + (((255 - g) * b * 150) >> 16)
        hb = bl + (((255 - bl) * b * 150) >> 16)
        fx = lx[k] & 15
        fy = ly[k] & 15
        j = 0
        while j < 4:
            dx = j & 1
            dy = j >> 1
            a = 16 - fx
            if dx:
                a = fx
            if dy:
                a = a * fy
            else:
                a = a * (16 - fy)
            # a is 0..256: how much of the bulb falls on this pixel
            x = cx + dx
            y = cy + dy
            if a and x >= 0 and x < 128 and y >= 0 and y < 128:
                i = y * 128 + x
                q = fb[i]
                cr = (q & 255) + ((hr * a) >> 7)
                cg = ((q >> 8) & 255) + ((hg * a) >> 7)
                cb = ((q >> 16) & 255) + ((hb * a) >> 7)
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
            j += 1
        k += 1


def start(ctx, name):
    global seen, busy
    if seen < 0:
        for k in range(NF):
            FL[k * 4] = random.getrandbits(15)
            FL[k * 4 + 1] = random.getrandbits(15)
            FL[k * 4 + 2] = (6 + random.getrandbits(3)) << 8
            FL[k * 4 + 3] = random.getrandbits(16)
    for i in range(NL):
        frm[i] = to[i] = ctx.target
        LW[i] = C.word(ctx.target)
    seen = ctx.serial
    busy = 0


def frame(ctx, fb, dt):
    global seen, t, busy, glint, glint_t
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        for i in range(NL):
            frm[i] = to[i]
            to[i] = ctx.target
            at[i] = t + i * STEP_MS
        busy = NL * STEP_MS + SWITCH_MS
    if busy > 0:
        busy -= dt
        for i in range(NL):
            k = t - at[i]
            if k > 0:
                LW[i] = C.word(C.blend(frm[i], to[i], min(256, k * 256 // SWITCH_MS)))
    C.backdrop("tree", ctx.rgb)
    fb[:] = C.BG
    K = C.K
    # the star glows, swelling and settling
    sx, sy = A.STAR
    s = 0.75 + 0.25 * math.sin(t / 900.0)
    c = ctx.rgb
    K.glow(fb, STAR, 27, sx, sy, int(c[0] * s), int(c[1] * s), int(c[2] * s))
    # baubles in the recent colours, presents in the ones before
    n = len(ctx.hist)
    for i, (x, y, w, h, art) in enumerate(A.BAUBLE_ART):
        bc = ctx.hist[i % n]
        K.paint(fb, art, w, h, x, y, bc[0], bc[1], bc[2])
    for i, (x, y, w, h, art) in enumerate(A.PRESENT_ART):
        pc = ctx.hist[(i + 1) % n]
        K.paint(fb, art, w, h, x, y, pc[0], pc[1], pc[2])
    fairy(fb, NL, LX, LY, LB, LW, PH, RATE, SIN, dt, HALO, 11)
    # now and then one bulb glints
    if glint < 0:
        if random.getrandbits(5) == 0:
            glint = random.randrange(NL)
            if LB[glint] < 170:
                glint = -1
            glint_t = 0
    else:
        glint_t += dt
        if glint_t >= GLINT_MS:
            glint = -1
        else:
            e = math.sin(math.pi * glint_t / GLINT_MS)
            gc = C.lighten(ctx.rgb, 150)
            K.glow(fb, FLARE, 9, LX[glint] >> 4, LY[glint] >> 4, int(gc[0] * e), int(gc[1] * e), int(gc[2] * e))
    if ctx.countdown:
        countdown(ctx, fb)
    K.flakes(fb, FL, NF, SIN, dt, RNG)
