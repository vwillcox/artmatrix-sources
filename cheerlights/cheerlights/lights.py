# Lights: four strings of bulbs swagged across a garden at night. As "lights" every bulb
# is the CheerLights colour, each twinkling at its own pace; as "bulbs" they show the
# recent colours in turn along the strings, newest first. A new colour runs along the
# strings from the first bulb to the last, which snakes from string to string.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/artdata")

NB = len(A.BULBS)
STEP_MS = const(22)  # how long a new colour takes to pass from one bulb to the next
SWITCH_MS = const(180)  # how long a bulb takes to change colour

BX = array("i", [b[0] for b in A.BULBS])
BY = array("i", [b[1] for b in A.BULBS])
BW = array("i", [0] * NB)  # each bulb's colour now, as a word
PH = array("i", [random.getrandbits(16) for _ in range(NB)])  # twinkle phase, 1/256 steps
RATE = array("i", [40 + random.getrandbits(6) for _ in range(NB)])  # and its speed
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
GLASS = A.BULB
HALO = C.soft(9, 2.2, 150)

# the order a change runs in: along the first string, back along the second, and so on
_order = sorted(range(NB), key=lambda i: (A.BULBS[i][2], A.BULBS[i][0] * (1 if A.BULBS[i][2] % 2 == 0 else -1)))
PATH = [0] * NB
for _p, _i in enumerate(_order):
    PATH[_i] = _p

frm = [(0, 0, 0)] * NB  # colour a bulb is changing from
to = [(0, 0, 0)] * NB  # and to
at = [0] * NB  # ms when its change starts
seen = -1
mode = None
t = 0
busy = 0  # ms until every bulb has finished changing


@micropython.viper
def draw(fb: ptr32, n: int, bx: ptr32, by: ptr32, bw: ptr32, ph: ptr32, rate: ptr32, sn: ptr32, dt: int,
         halo: ptr8, hs: int, glass: ptr8, gw: int, gh: int):
    # each bulb: a halo of its light on the night around it, then its glass, as bright as
    # its twinkle says
    k = 0
    while k < n:
        p = ph[k] + rate[k] * dt
        ph[k] = p
        b = 196 + ((sn[(p >> 8) & 255] * 60) >> 7)
        w = bw[k]
        r = ((w & 255) * b) >> 8
        g = (((w >> 8) & 255) * b) >> 8
        bl = (((w >> 16) & 255) * b) >> 8
        # the halo, centred on the glass
        x0 = bx[k] - (hs >> 1)
        y0 = by[k] + 3 - (hs >> 1)
        sy = 0
        while sy < hs:
            y = y0 + sy
            if y >= 0 and y < 128:
                sx = 0
                while sx < hs:
                    x = x0 + sx
                    v = halo[sy * hs + sx]
                    if v and x >= 0 and x < 128:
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
        # the glass: cover and shade a pixel; shade below 192 darkens, above lifts to white
        x0 = bx[k] - (gw >> 1)
        y0 = by[k]
        sy = 0
        while sy < gh:
            y = y0 + sy
            sx = 0
            while sx < gw:
                x = x0 + sx
                j = (sy * gw + sx) << 1
                a = glass[j]
                if a and x >= 0 and x < 128 and y >= 0 and y < 128:
                    s = glass[j + 1]
                    if s < 192:
                        cr = (r * s * 341) >> 16
                        cg = (g * s * 341) >> 16
                        cb = (bl * s * 341) >> 16
                    else:
                        tt = ((s - 192) << 2) * b >> 8
                        cr = r + (((255 - r) * tt) >> 8)
                        cg = g + (((255 - g) * tt) >> 8)
                        cb = bl + (((255 - bl) * tt) >> 8)
                    i = y * 128 + x
                    if a < 250:
                        q = fb[i]
                        aa = 256 - a
                        cr = (cr * a + (q & 255) * aa) >> 8
                        cg = (cg * a + ((q >> 8) & 255) * aa) >> 8
                        cb = (cb * a + ((q >> 16) & 255) * aa) >> 8
                    fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                sx += 1
            sy += 1
        k += 1


def wanted(ctx, i):
    if mode == "bulbs":
        return ctx.hist[PATH[i] % len(ctx.hist)]
    return ctx.target


def start(ctx, name):
    global mode, seen, busy
    if mode != name:
        mode = name
        for i in range(NB):
            c = wanted(ctx, i)
            frm[i] = to[i] = c
            BW[i] = C.word(c)
        seen = ctx.serial
        busy = 0


def frame(ctx, fb, dt):
    global seen, t, busy
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        # run the new colours along the strings
        for i in range(NB):
            frm[i] = to[i] if at[i] + SWITCH_MS <= t else C.blend(frm[i], to[i], 128)
            to[i] = wanted(ctx, i)
            at[i] = t + PATH[i] * STEP_MS
        busy = NB * STEP_MS + SWITCH_MS
    if busy > 0:
        busy -= dt
        for i in range(NB):
            k = t - at[i]
            if k <= 0:
                continue
            if k >= SWITCH_MS:
                BW[i] = C.word(to[i])
            else:
                # a quick dip as it changes, like a bulb being swapped
                c = C.blend(frm[i], to[i], k * 256 // SWITCH_MS)
                dip = 256 - (110 * math.sin(math.pi * k / SWITCH_MS))
                BW[i] = C.word(c, int(dip))
    C.backdrop("lights", (0, 0, 0))
    fb[:] = C.BG
    draw(fb, NB, BX, BY, BW, PH, RATE, SIN, dt, HALO, 19, GLASS, A.BULB_W, A.BULB_H)
