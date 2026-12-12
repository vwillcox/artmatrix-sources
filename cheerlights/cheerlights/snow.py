# Snow: flakes in the CheerLights colour fall on a village at night, whose windows glow in
# it. The nearest flakes settle into a drift along the bottom, so the drift keeps the
# recent colours as layers, oldest at the bottom. When the drift is full it sinks a pixel
# at a time. A new colour arrives as a flurry.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")

NF = const(150)  # flakes: the first FAR far off, then MID, then the rest near
FAR = const(50)
MID = const(100)
MAXH = const(24)  # the drift's deepest, px
FL = const(6)  # ints a flake: x, y (1/256 px), speed (1/256 px a second), sway phase, its colour, spare

F = array("i", [0] * (NF * FL))
H = array("i", [0] * 128)  # the drift's height in each column
DR = array("i", [0] * (128 * MAXH))  # its pixels, row 0 at the bottom
RNG = array("i", [12345])
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])

built = -1  # the colour serial the drift was laid down for
seen = -1
t = 0


@micropython.viper
def step(fb: ptr32, f: ptr32, h: ptr32, dr: ptr32, sn: ptr32, rng: ptr32, dt: int, wind: int, new: int, near_only: int):
    # moves every flake, settles or melts the ones that land, starts new ones at the top in
    # the colour new, and draws them: far and mid ones when near_only is 0, else the near ones
    k = 0
    if near_only:
        k = MID
    end = MID
    if near_only:
        end = NF
    while k < end:
        o = k * FL
        x = f[o]
        y = f[o + 1]
        y += (f[o + 2] * dt) // 1000
        x += (wind * dt) // 1000
        if x < 0:
            x += 128 << 8
        if x >= (128 << 8):
            x -= 128 << 8
        ph = f[o + 3] + dt * (24 + (k & 15))
        f[o + 3] = ph
        amp = 1
        if k >= FAR:
            amp = 2
        if k >= MID:
            amp = 3
        sx = x + sn[(ph >> 8) & 255] * amp * 2
        px = (sx >> 8) & 127
        py = y >> 8
        landed = 0
        if k < FAR:
            if py >= 84 + (k & 7):
                landed = 1
        elif k < MID:
            if py >= 98 + (k & 7):
                landed = 1
        else:
            if py >= 127 - h[px]:
                landed = 1
                # most near flakes settle (the rest melt), rolling off a heap that is too steep
                x2 = (rng[0] * 25173 + 13849) & 0xffff
                rng[0] = x2
                if x2 & 0x300:
                    c = px
                    hc = h[c]
                    if c > 0 and h[c - 1] < hc - 1:
                        c -= 1
                    elif c < 127 and h[c + 1] < hc - 1:
                        c += 1
                    hc = h[c]
                    if hc < MAXH:
                        # snow in coloured light: the flake's colour, paler, a little
                        # lighter or darker grain by grain
                        w = f[o + 4]
                        v = 196 + ((x2 >> 10) & 47)
                        cr = ((((w & 255) * 140) >> 8) + 70) * v >> 8
                        cg = (((((w >> 8) & 255) * 140) >> 8) + 76) * v >> 8
                        cb = (((((w >> 16) & 255) * 140) >> 8) + 92) * v >> 8
                        dr[hc * 128 + c] = cr | (cg << 8) | (cb << 16) | -16777216
                        h[c] = hc + 1
        if landed:
            x2 = (rng[0] * 25173 + 13849) & 0xffff
            rng[0] = x2
            x = (x2 >> 4) << 3
            y = 0 - (((x2 >> 9) & 31) << 8) - 512
            w = new
            if k < FAR:
                rb = (((w & 0xff00ff) * 90) >> 8) & 0xff00ff
                gg = (((w & 0xff00) * 90) >> 8) & 0xff00
                w = rb | gg
            elif k < MID:
                rb = (((w & 0xff00ff) * 170) >> 8) & 0xff00ff
                gg = (((w & 0xff00) * 170) >> 8) & 0xff00
                w = rb | gg
            f[o + 4] = w
            f[o] = x
            f[o + 1] = y
            k += 1
            continue
        f[o] = x
        f[o + 1] = y
        if py < 0:
            k += 1
            continue
        w = f[o + 4]
        cr = w & 255
        cg = (w >> 8) & 255
        cb = (w >> 16) & 255
        if k < FAR:
            i = py * 128 + px
            p = fb[i]
            r2 = (p & 255) + cr
            g2 = ((p >> 8) & 255) + cg
            b2 = ((p >> 16) & 255) + cb
            if r2 > 255:
                r2 = 255
            if g2 > 255:
                g2 = 255
            if b2 > 255:
                b2 = 255
            fb[i] = r2 | (g2 << 8) | (b2 << 16) | -16777216
        else:
            # spread over the four pixels it overlaps, so it glides between them; near ones
            # are two pixels across
            fx = sx & 255
            fy = y & 255
            size = 1
            if k >= MID:
                size = 2
            j = 0
            while j < (size + 1) * (size + 1):
                dx = j % (size + 1)
                dy = j // (size + 1)
                wx = 256
                if dx == 0:
                    wx = 256 - fx
                elif dx == size:
                    wx = fx
                wy = 256
                if dy == 0:
                    wy = 256 - fy
                elif dy == size:
                    wy = fy
                a = (wx * wy) >> 8
                xx = (px + dx) & 127
                yy = py + dy
                if a and yy < 128:
                    i = yy * 128 + xx
                    p = fb[i]
                    r2 = (p & 255) + ((cr * a) >> 8)
                    g2 = ((p >> 8) & 255) + ((cg * a) >> 8)
                    b2 = ((p >> 16) & 255) + ((cb * a) >> 8)
                    if r2 > 255:
                        r2 = 255
                    if g2 > 255:
                        g2 = 255
                    if b2 > 255:
                        b2 = 255
                    fb[i] = r2 | (g2 << 8) | (b2 << 16) | -16777216
                j += 1
        k += 1


@micropython.viper
def drift(fb: ptr32, h: ptr32, dr: ptr32):
    # the drift, its top grain lit brighter like a crust catching the light
    x = 0
    while x < 128:
        n = h[x]
        r = 0
        while r < n:
            w = dr[r * 128 + x]
            if r >= n - 2:
                k = 60
                if r == n - 1:
                    k = 110
                cr = w & 255
                cg = (w >> 8) & 255
                cb = (w >> 16) & 255
                cr += ((255 - cr) * k) >> 8
                cg += ((255 - cg) * k) >> 8
                cb += ((255 - cb) * k) >> 8
                w = cr | (cg << 8) | (cb << 16) | -16777216
            fb[(127 - r) * 128 + x] = w
            r += 1
        x += 1


@micropython.viper
def sink(h: ptr32, dr: ptr32):
    # the whole drift down a pixel
    i = 0
    while i < 128 * (MAXH - 1):
        dr[i] = dr[i + 128]
        i += 1
    while i < 128 * MAXH:
        dr[i] = 0
        i += 1
    x = 0
    while x < 128:
        if h[x] > 0:
            h[x] = h[x] - 1
        x += 1


def pastel(rgb):
    # as step() colours a settled flake
    return ((rgb[0] * 140 >> 8) + 70, (rgb[1] * 140 >> 8) + 76, (rgb[2] * 140 >> 8) + 92)


def recolour(rgb):
    for k in range(NF):
        F[k * FL + 4] = C.word(C.scale(rgb, 90 if k < FAR else 170 if k < MID else 256))


def lay(hist):
    # a drift that has been building a while: a layer for each recent colour, oldest at the
    # bottom, each with a wavy top
    for i in range(128 * MAXH):
        DR[i] = 0
    colours = list(hist[:6])
    colours.reverse()
    top = [0] * 128
    ph = random.random() * 6
    for n, rgb in enumerate(colours):
        pale = pastel(rgb)
        thick = 4 if n == len(colours) - 1 else 3
        for x in range(128):
            want = (n + 1) * thick + 1.2 * math.sin(x / 9.0 + ph + n) + 0.8 * math.sin(x / 4.0 + n * 2)
            want = int(max(top[x], min(MAXH - 6, want)))
            for r in range(top[x], want):
                DR[r * 128 + x] = C.word(pale, 196 + random.randrange(48))
            top[x] = want
    for x in range(128):
        H[x] = top[x]


def start(ctx, name):
    global built
    if built < 0 or (built == 0 and ctx.serial > 0):
        lay(ctx.hist)
        built = ctx.serial
        for k in range(NF):
            o = k * FL
            F[o] = random.getrandbits(7) << 8
            F[o + 1] = random.getrandbits(7) << 8
            if k < FAR:
                F[o + 2] = (5 + random.getrandbits(2)) << 8
            elif k < MID:
                F[o + 2] = (10 + random.getrandbits(3)) << 8
            else:
                F[o + 2] = (18 + random.getrandbits(3)) << 8
            F[o + 3] = random.getrandbits(16)
        recolour(ctx.target)


def frame(ctx, fb, dt):
    global built, seen, t
    t += dt
    if ctx.serial != seen:
        if seen >= 0 and ctx.fresh:
            # a flurry: a third of the near flakes start again at the top in the new colour
            w = C.word(ctx.target)
            for k in range(MID, NF, 3):
                o = k * FL
                F[o + 1] = -(random.getrandbits(5) << 8)
                F[o + 4] = w
        elif built == 0 and ctx.serial > 0:
            # the first reading: the drift as it would have built up, and the snow in it
            lay(ctx.hist)
            recolour(ctx.target)
            built = ctx.serial
        seen = ctx.serial
    C.backdrop("snow", ctx.rgb)
    fb[:] = C.BG
    wind = int(900 * math.sin(t / 9000.0) + 250)  # 1/256 px a second
    new = C.word(ctx.target)
    step(fb, F, H, DR, SIN, RNG, dt, wind, new, 0)
    drift(fb, H, DR)
    step(fb, F, H, DR, SIN, RNG, dt, wind, new, 1)
    if max(H) >= MAXH:
        sink(H, DR)  # full: the whole drift sinks a pixel
