# Disco: a mirror ball turning in a dark club. Two spotlights hung in the top corners shine
# at it through haze in the CheerLights colour, and its spots of that colour sweep round the
# walls, floor and ceiling as it turns, once in 20 seconds. The light-up dance floor's tiles
# flash in the recent colours, in a pattern that changes every few seconds: a chequer, rows
# chasing, a sparkle, a ripple from the middle. A new colour flashes the floor and spins the
# ball faster for a moment.
#
# The room, the ball and the beams were made in Blender (tools/disco3d.py, tools/art_disco.py).
# Each pixel knows which way it lies from the ball's centre and how much of the ball's light
# reaches it, so a spot is a lookup in a texture of the ball's reflections, shifted round as
# the ball turns; the ball's own pixels know their longitude on the ball, so its mirror tiles
# turn with it.
import math
import random

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/discoart")

SPOT = bytearray(65536)  # 128 rows of elevation x 512 of azimuth, from the ball's centre
TEX = bytearray(32768)  # u16 a pixel: its row * 512 + azimuth
WALL = bytearray(16384)  # how much of the ball's light reaches it
FACET = bytearray(32768)  # the ball's mirror tiles, 64 rows of latitude x 512 of longitude
BIDX = bytearray(2 * A.NB)  # u16: the ball's pixels
BLL = bytearray(2 * A.NB)  # u16: their latitude * 512 + longitude
BCOV = bytearray(A.NB)  # how much of each the ball covers
TSPR = bytearray(A.TSPR)  # the tiles' sprites
with C.open_bin(DIR + "/disco_data.bin") as _f:
    for _b in (SPOT, TEX, WALL, FACET, BIDX, BLL, BCOV):
        _f.readinto(_b)
    if A.PAD:
        _f.read(A.PAD)
    _f.readinto(TSPR)
_mv = memoryview(TSPR)
TILES = [(x, y, w, h, _mv[o:o + 2 * w * h]) for (x, y, w, h, o, i, j) in A.TILES]
NT = len(TILES)
TI = [t[5] for t in A.TILES]
TJ = [t[6] for t in A.TILES]
_cx = (A.GRID[0] - 1) / 2
_cy = (A.GRID[1] - 1) / 2
RING = [int(math.sqrt((TI[k] - _cx) ** 2 + (TJ[k] - _cy) ** 2) + 0.5) for k in range(NT)]
DIM = const(40)  # tiles never quite go out: a glow of the last colour they had
LV = [DIM] * NT  # each tile's light, 0..256
CI = [0] * NT  # and which recent colour

TURN_MS = const(20000)  # one turn of the ball
PATTERN_MS = const(6000)
STEP_MS = (480, 150, 110, 140)  # chequer, rows, sparkle, ripple
FADE_MS = (700, 330, 450, 380)  # a lit tile's light dying away
BURST_MS = const(1600)  # the spin and flash after a new colour

# a glint: a short cross of light where a spotlight catches the ball
FLARE = bytearray(121)
for _i in range(11):
    _v = int(255 * (1 - abs(_i - 5) / 5.6) ** 2)
    FLARE[5 * 11 + _i] = max(FLARE[5 * 11 + _i], _v)
    FLARE[_i * 11 + 5] = max(FLARE[_i * 11 + 5], _v)
HALO = C.soft(3, 1.6, 200)

seen = -1
t = 0
turn = 0.0  # the ball's turn, 512 a revolution
burst = 0
pat = 0
pat_t = 0
step = -1
glint = -1
glint_t = 0
GLINT_MS = const(500)


@micropython.viper
def spots(fb: ptr32, tex: ptr16, wall: ptr8, spot: ptr8, rot: int, fr: int, r: int, g: int, b: int):
    # the ball's spots: each pixel looks up its direction from the ball's centre in the spot
    # texture turned by rot + fr/256 (two texels, so they glide), times the light reaching it
    f0 = 256 - fr
    i = 0
    while i < 16384:
        w = wall[i]
        if w:
            t = tex[i]
            row = t & 0xFE00
            a = t - rot
            s0 = spot[row | (a & 511)]
            s1 = spot[row | ((a - 1) & 511)]
            if s0 | s1:
                v = ((s0 * f0 + s1 * fr) * w) >> 16
                if v:
                    p = fb[i]
                    cr = (p & 255) + ((v * r) >> 8)
                    cg = ((p >> 8) & 255) + ((v * g) >> 8)
                    cb = ((p >> 16) & 255) + ((v * b) >> 8)
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
        i += 1


@micropython.viper
def ball(fb: ptr32, bg: ptr32, light: ptr8, idx: ptr16, ll: ptr16, cov: ptr8, n: int, fac: ptr8, rot: int,
         r: int, g: int, b: int):
    # the ball as rendered (bg), each pixel brightened or darkened by the mirror tile turning
    # past it (128 keeps it), and a tile over 192 glints, hottest where the spotlights catch
    # the ball (its light plane); edges blend over what is behind
    k = 0
    while k < n:
        i = idx[k]
        t = ll[k]
        v = fac[(t & 0xFE00) | ((t - rot) & 511)]
        p = bg[i]
        cr = ((p & 255) * v) >> 7
        cg = (((p >> 8) & 255) * v) >> 7
        cb = (((p >> 16) & 255) * v) >> 7
        if v > 192:
            h = ((v - 192) * (light[i] + 48)) >> 6
            cr += (r * h) >> 8
            cg += (g * h) >> 8
            cb += (b * h) >> 8
        if cr > 255:
            cr = 255
        if cg > 255:
            cg = 255
        if cb > 255:
            cb = 255
        a = cov[k]
        if a < 255:
            q = fb[i]
            e = 256 - a
            cr = (cr * a + (q & 255) * e) >> 8
            cg = (cg * a + ((q >> 8) & 255) * e) >> 8
            cb = (cb * a + ((q >> 16) & 255) * e) >> 8
        fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
        k += 1


def floor(dt, n):
    # the dance floor's pattern: tiles light on each step, then die away
    global pat, pat_t, step
    pat_t += dt
    if pat_t >= PATTERN_MS:
        pat_t = 0
        pat = (pat + 1 + random.getrandbits(8) % 3) % 4
        step = -1
    fade = dt * 256 // FADE_MS[pat]
    for k in range(NT):
        v = LV[k] - fade
        LV[k] = v if v > DIM else DIM
    s = pat_t // STEP_MS[pat]
    if s == step:
        return
    step = s
    if pat == 0:  # a chequer, swapping on the beat
        par = s & 1
        c = (s >> 1) % n
        for k in range(NT):
            if ((TI[k] + TJ[k]) & 1) == par:
                LV[k] = 256
                CI[k] = c
    elif pat == 1:  # rows chasing towards you, each wave the next colour
        for k in range(NT):
            if (s + TJ[k]) % 5 == 0:
                LV[k] = 256
                CI[k] = (s + TJ[k]) // 5 % n
    elif pat == 2:  # a sparkle
        for _ in range(3):
            k = random.getrandbits(8) % NT
            LV[k] = 256
            CI[k] = random.getrandbits(8) % n
    else:  # rings spreading from the middle
        ring = s % 7
        c = s // 7 % n
        for k in range(NT):
            if RING[k] == ring:
                LV[k] = 256
                CI[k] = c


def start(ctx, name):
    global seen, burst, pat_t, step
    seen = ctx.serial
    burst = 0
    pat_t = 0
    step = -1


def frame(ctx, fb, dt):
    global seen, t, turn, burst, glint, glint_t
    t += dt
    hist = ctx.hist
    n = len(hist)
    if ctx.serial != seen:
        seen = ctx.serial
        burst = BURST_MS
        for k in range(NT):  # the whole floor flashes the new colour
            LV[k] = 256
            CI[k] = 0
    e = 0
    if burst > 0:
        burst = max(0, burst - dt)
        e = burst * 256 // BURST_MS  # 256 just after a change, down to 0
    # the ball turns, spinning up to six times as fast just after a new colour
    turn = (turn + dt * 512 / TURN_MS * (1 + 5 * e * e / 65536)) % 512
    rot = int(turn)
    fr = int((turn - rot) * 256)

    C.backdrop("disco", ctx.rgb)
    fb[:] = C.BG
    K = C.K
    floor(dt, n)
    for k in range(NT):
        lv = LV[k]
        if lv:
            c = ctx.rgb if CI[k] == 0 else hist[CI[k] % n]
            x, y, w, h, spr = TILES[k]
            K.paint(fb, spr, w, h, x, y, c[0] * lv >> 8, c[1] * lv >> 8, c[2] * lv >> 8)
    # the spots, the colour lifted towards white, brighter in the flash of a new colour
    sc = C.lighten(ctx.rgb, 90)
    gain = 360 + (e * e >> 8)
    spots(fb, TEX, WALL, SPOT, rot, fr, sc[0] * gain >> 8, sc[1] * gain >> 8, sc[2] * gain >> 8)
    gc = C.lighten(ctx.rgb, 170)
    ball(fb, C.BG, C.LIGHT, BIDX, BLL, BCOV, A.NB, FACET, rot, gc[0], gc[1], gc[2])
    # now and then a spotlight glints in the ball
    if glint < 0:
        if A.GLINTS and random.getrandbits(5) == 0:
            glint = random.getrandbits(4) % len(A.GLINTS)
            glint_t = 0
    else:
        glint_t += dt
        if glint_t >= GLINT_MS:
            glint = -1
        else:
            s = math.sin(math.pi * glint_t / GLINT_MS)
            x, y = A.GLINTS[glint]
            K.glow(fb, FLARE, 11, x, y, int(gc[0] * s), int(gc[1] * s), int(gc[2] * s))
            K.glow(fb, HALO, 7, x, y, int(gc[0] * s), int(gc[1] * s), int(gc[2] * s))
