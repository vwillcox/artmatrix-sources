# Fireworks: rockets go up over a city at night and burst in the recent colours, the
# CheerLights colour most of all. Sparks leave trails that fade, and the sky flashes with
# each burst. A new colour gets a volley of its own.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")

NP = const(520)  # sparks
PX = array("i", [0] * NP)  # position, 1/256 px
PY = array("i", [0] * NP)
VX = array("i", [0] * NP)  # speed, 1/256 px a second
VY = array("i", [0] * NP)
LIFE = array("i", [0] * NP)  # ms left
PW = array("i", [0] * NP)  # colour
TRIG = array("i", [int(256 * math.cos(i * math.pi / 128)) for i in range(256)])

rockets = []  # [x, y, vy, burst height, colour]
next_at = 0
volley = []  # colours still to go up for a new colour
volley_at = 0
slot = 0
flash = 0.0
flash_rgb = (0, 0, 0)
seen = -1
t = 0


@micropython.viper
def sparks(work: ptr32, n: int, px: ptr32, py: ptr32, vx: ptr32, vy: ptr32, life: ptr32, pw: ptr32, dt: int):
    # moves every live spark (gravity, air) and adds it to the light in the sky
    g = (28 * 256 * dt) // 1000
    drag = 1024 - dt
    k = 0
    while k < n:
        l = life[k]
        if l > 0:
            l -= dt
            life[k] = l
            v = vx[k] * drag >> 10
            vx[k] = v
            x = px[k] + (v * dt) // 1000
            px[k] = x
            v = (vy[k] * drag >> 10) + g
            vy[k] = v
            y = py[k] + (v * dt) // 1000
            py[k] = y
            xx = x >> 8
            yy = y >> 8
            if l > 0 and xx >= 0 and xx < 128 and yy >= 0 and yy < 128:
                a = l >> 2
                if a > 256:
                    a = 256
                w = pw[k]
                i = yy * 128 + xx
                q = work[i]
                cr = (q & 255) + (((w & 255) * a) >> 8)
                cg = ((q >> 8) & 255) + ((((w >> 8) & 255) * a) >> 8)
                cb = ((q >> 16) & 255) + ((((w >> 16) & 255) * a) >> 8)
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                work[i] = cr | (cg << 8) | (cb << 16)
        k += 1


@micropython.viper
def show(fb: ptr32, bg: ptr32, work: ptr32, mask: ptr8, keep: int, fr: int, fg: int, fbl: int):
    # the city, with the sky's light (sparks and their fading trails) where the sky shows,
    # and the sky's flash; the light fades to keep/256 for the next frame
    i = 0
    while i < 16384:
        m = mask[i]
        p = bg[i]
        if m:
            w = work[i]
            if w:
                rb = (((w & 0xff00ff) * keep) >> 8) & 0xff00ff
                gg = (((w & 0xff00) * keep) >> 8) & 0xff00
                work[i] = rb | gg
            cr = (p & 255) + (((w & 255) + fr) * m >> 8)
            cg = ((p >> 8) & 255) + ((((w >> 8) & 255) + fg) * m >> 8)
            cb = ((p >> 16) & 255) + ((((w >> 16) & 255) + fbl) * m >> 8)
            if cr > 255:
                cr = 255
            if cg > 255:
                cg = 255
            if cb > 255:
                cb = 255
            p = cr | (cg << 8) | (cb << 16) | -16777216
        fb[i] = p
        i += 1


def pick(ctx):
    if len(ctx.hist) == 1 or random.random() < 0.5:
        return ctx.target
    return ctx.hist[1 + random.randrange(min(6, len(ctx.hist) - 1))]


def launch(c, x=None):
    if x is None:
        x = 18 + random.randrange(92)
    rockets.append([x * 256.0, 120 * 256.0, -(104 + random.randrange(26)) * 256.0, (20 + random.randrange(36)) * 256, c])


def burst(x, y, c, c2):
    global slot, flash, flash_rgb
    n = 64 + random.randrange(36)
    speed = 34 + random.randrange(14)
    life = 1300 + random.randrange(700)
    bright = C.word(C.lighten(c, 50))
    other = C.word(C.lighten(c2, 50))
    a0 = random.randrange(256)
    for j in range(n):
        k = slot
        slot = (slot + 1) % NP
        a = (a0 + j * 256 // n + random.randrange(4)) & 255
        s = speed * (0.82 + 0.18 * random.random()) if j % 4 else speed * random.random() * 0.7
        PX[k] = int(x)
        PY[k] = int(y)
        VX[k] = int(s * TRIG[a])
        VY[k] = int(s * TRIG[(a + 192) & 255])
        LIFE[k] = life + random.randrange(-200, 200)
        PW[k] = (bright if j % 3 else other) & 0xFFFFFF
    flash = 1.0
    flash_rgb = c


def start(ctx, name):
    global seen
    seen = ctx.serial
    C.backdrop("fireworks", (0, 0, 0))
    C.K.fill(C.WORK, 0)


def frame(ctx, fb, dt):
    global seen, t, next_at, volley_at, flash, slot
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        if ctx.fresh:
            volley[:] = [ctx.target] * 5
            volley_at = t
    if volley and t >= volley_at:
        launch(volley.pop())
        volley_at = t + 380
    elif not volley and t >= next_at:
        launch(pick(ctx))
        next_at = t + 600 + random.randrange(1500)
    s = dt / 1000.0
    for r in rockets[:]:
        r[1] += r[2] * s
        r[2] += 40 * 256 * s
        x, y = int(r[0]), int(r[1])
        # a trail of falling glitter behind it
        k = slot
        slot = (k + 1) % NP
        PX[k], PY[k] = x, y
        VX[k] = random.randrange(-700, 700)
        VY[k] = random.randrange(0, 1200)
        LIFE[k] = 120 + random.randrange(160)
        PW[k] = C.word((200, 160, 110)) & 0xFFFFFF
        if y <= r[3] or r[2] > -20 * 256:
            rockets.remove(r)
            burst(x, y, r[4], pick(ctx) if random.random() < 0.3 else r[4])
    sparks(C.WORK, NP, PX, PY, VX, VY, LIFE, PW, dt)
    flash = max(0.0, flash - s * 3.2)
    f = flash * 0.16
    C.backdrop("fireworks", (0, 0, 0))
    show(fb, C.BG, C.WORK, C.LIGHT, int(256 * math.exp(-dt / 80.0)), int(flash_rgb[0] * f), int(flash_rgb[1] * f), int(flash_rgb[2] * f))
