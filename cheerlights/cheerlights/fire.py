# Fire: flames in the CheerLights colour rising off a log fire, sparks drifting up. Heat
# spreads up from a bed of embers and cools as it goes, the old-school way, and each
# level of heat has a colour: black, the colour deep, the colour, then nearly white. A
# new colour climbs the flames from the bottom.
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/artdata")

STEP = const(28)  # ms a step of the flames
CLIMB = const(2400)  # ms for a new colour to climb from the bottom to the top
NS = const(28)  # sparks

HEAT = bytearray(128 * 130)  # two rows of embers under the screen
COOL = bytearray(16384)  # how much the flames cool, cell by cell: made once, in start()
PAL = array("i", [0] * 512)  # the old colour's palette, then the new one's
RNG = array("i", [4321])
SP = array("i", [0] * (NS * 4))  # sparks: x, y (1/256 px), life left (ms), drift

pal_rgb = [None, None]
climb = -1  # ms into a climb, or -1
acc = 0
off = 0  # how far the cooling map has scrolled
seen = -1


@micropython.viper
def noise(cool: ptr8, tmp: ptr8, rng: ptr32):
    # the cooling map: random, smoothed four times over so it comes in soft patches, then
    # scaled to 0..4 a row
    x2 = rng[0]
    i = 0
    while i < 16384:
        x2 = (x2 * 25173 + 13849) & 0xffff
        cool[i] = x2 >> 8
        i += 1
    rng[0] = x2
    n = 0
    while n < 4:
        y = 0
        while y < 128:
            x = 0
            while x < 128:
                s = 0
                dy = -1
                while dy < 2:
                    dx = -1
                    while dx < 2:
                        s += cool[((y + dy) & 127) * 128 + ((x + dx) & 127)]
                        dx += 1
                    dy += 1
                tmp[y * 128 + x] = s // 9
                x += 1
            y += 1
        i = 0
        while i < 16384:
            cool[i] = tmp[i]
            i += 1
        n += 1
    # smoothing pulls everything to the middle: stretch it back out, 0..4
    i = 0
    while i < 16384:
        v = (cool[i] - 104) * 5 // 50
        if v < 0:
            v = 0
        if v > 4:
            v = 4
        cool[i] = v
        i += 1


@micropython.viper
def spread(heat: ptr8, cool: ptr8, rng: ptr32, off: int):
    # embers flicker along the bottom; every cell above takes the average of the ones
    # under it, less the cooling map, which scrolls up with the flames
    x2 = rng[0]
    i = 128 * 128
    while i < 128 * 130:
        x2 = (x2 * 25173 + 13849) & 0xffff
        v = heat[i]
        if (x2 & 0x700) == 0:
            v = 255
        elif (x2 & 0x700) == 0x100:
            v = 90
        else:
            v = (v * 3 + 236) >> 2
        heat[i] = v
        i += 1
    rng[0] = x2
    y = 0
    while y < 128:
        row = y * 128
        crow = ((y + off) & 127) * 128
        x = 0
        while x < 128:
            b = row + 128 + x
            l = x - 1
            if l < 0:
                l = 0
            r = x + 1
            if r > 127:
                r = 127
            v = (heat[row + 128 + l] + heat[b] + heat[row + 128 + r] + heat[b + 128]) >> 2
            edge = x - 64
            if edge < 0:
                edge = 0 - edge
            v -= cool[crow + x] + (edge >> 4) * (edge >> 4) // 6
            if v < 0:
                v = 0
            heat[row + x] = v
            x += 1
        y += 1


@micropython.viper
def paint(fb: ptr32, heat: ptr8, pal: ptr32, line: int):
    # heat to colour: rows below line in the new palette (pal[256..]), above it in the old,
    # with a dithered band where the new colour is climbing through
    y = 0
    while y < 128:
        row = y * 128
        dy = y - line
        x = 0
        if dy > 16 or dy <= -16:
            o = 0
            if dy > 16:
                o = 256
            while x < 128:
                fb[row + x] = pal[o + heat[row + x]]
                x += 1
        else:
            while x < 128:
                o = 0
                if ((x * 7 + y * 13 + ((x * y) >> 3)) & 31) < dy + 16:
                    o = 256
                fb[row + x] = pal[o + heat[row + x]]
                x += 1
        y += 1


def ramp(rgb, at):
    # heat 0..255 to colour, for one colour: black, deep, the colour, then nearly white
    stops = ((0, (0, 0, 0)), (24, C.scale(rgb, 30)), (70, C.scale(rgb, 115)), (130, C.scale(rgb, 205)),
             (200, rgb), (255, C.lighten(rgb, 200)))
    for n in range(len(stops) - 1):
        h0, c0 = stops[n]
        h1, c1 = stops[n + 1]
        C.K.ramp(PAL, at + h0, h1 - h0 + 1, C.word(c0), C.word(c1))


def start(ctx, name):
    global seen, climb
    if COOL[0] == 0 and COOL[1] == 0 and COOL[2] == 0:
        noise(COOL, C.WORK, RNG)
    if pal_rgb[1] != ctx.target:
        ramp(ctx.target, 0)
        ramp(ctx.target, 256)
        pal_rgb[0] = pal_rgb[1] = ctx.target
    seen = ctx.serial
    climb = -1


def frame(ctx, fb, dt):
    global seen, climb, acc, off
    if ctx.serial != seen:
        seen = ctx.serial
        if ctx.target != pal_rgb[1]:
            # the colour shown now becomes the old one, and the new one climbs
            PAL[0:256] = PAL[256:512]
            ramp(ctx.target, 256)
            pal_rgb[0], pal_rgb[1] = pal_rgb[1], ctx.target
            climb = 0
    # a step of the flames every STEP ms, but never two in a frame: on a slow frame the
    # flames slow a touch rather than the next frame being slower still
    acc += dt
    if acc >= STEP:
        off = (off + 1) & 127
        spread(HEAT, COOL, RNG, off)
        acc = min(acc - STEP, STEP)
    line = 128
    if climb >= 0:
        climb += dt
        line = 136 - climb * 160 // CLIMB
        if line < -10:
            climb = -1
            PAL[0:256] = PAL[256:512]
            pal_rgb[0] = pal_rgb[1]
            line = -10
    paint(fb, HEAT, PAL, line)
    # sparks lift off the flames, sway and fade
    hot = C.lighten(pal_rgb[1], 120)
    for k in range(NS):
        o = k * 4
        if SP[o + 2] <= 0:
            if random.getrandbits(4) == 0:
                SP[o] = (34 + random.randrange(60)) << 8
                SP[o + 1] = (70 + random.randrange(30)) << 8
                SP[o + 2] = 900 + random.randrange(1400)
                SP[o + 3] = random.randrange(-40, 40)
            continue
        SP[o + 2] -= dt
        SP[o + 1] -= 34 * dt
        SP[o] += SP[o + 3] * dt // 16 + random.randrange(-60, 61)
        x, y = SP[o] >> 8, SP[o + 1] >> 8
        if 0 <= x < 128 and 0 <= y < 128:
            k2 = min(256, SP[o + 2] // 5)
            C.K.glow(fb, SPARK, 3, x, y, hot[0] * k2 >> 8, hot[1] * k2 >> 8, hot[2] * k2 >> 8)
    # the logs, dark against the flames, their edges lit by them
    C.K.paint(fb, A.LOGS, 128, A.LOGS_H, 0, 128 - A.LOGS_H, *C.blend((130, 80, 50), pal_rgb[1], 50))


SPARK = bytes((60, 140, 60, 140, 255, 140, 60, 140, 60))
