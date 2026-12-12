# CheerLights Scenes: a snow globe. A little village in a glass globe on a table, its windows,
# lamp and tree lights in the CheerLights colour, fairy lights out of focus behind. Each new
# colour shakes the globe: it jolts, the snow lifts off the ground in a swirl, then drifts
# down and settles over the next half minute. It shakes too when it comes on screen, and
# now and then on its own. Made in Blender by tools/globe3d.py, see tools/art_globe.py.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/globeart")

N = const(260)  # flakes: the first half behind the village, the rest in front (every
HALF = const(130)  # third of those a bigger one)
FADE_MS = const(4096)  # a flake that has landed in front melts into the snow
IDLE_MS = 100000  # shakes itself if nothing has for this long
JOLT_MS = 700

MASK = bytearray(16384)  # 0 not water, 1 water behind the village, 2 open water
F = array("i", [0] * (N * 8))  # x, y (1/256 px), vx, vy (1/256 px a second), fall speed, depth, state, phase or life
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
loaded = False
seen = -1
t = 0
shook = -IDLE_MS
jolt = 0


@micropython.viper
def shifted(fb: ptr32, src: ptr32, dx: int):
    # fb = src moved dx px sideways, its edge pixels repeated into the gap
    y = 0
    while y < 16384:
        x = 0
        while x < 128:
            sx = x - dx
            if sx < 0:
                sx = 0
            if sx > 127:
                sx = 127
            fb[y + x] = src[y + sx]
            x += 1
        y += 128


@micropython.viper
def fly(fb: ptr32, f: ptr32, n: int, dt: int, mask: ptr8, light: ptr8, top: ptr8, land: ptr8, low: ptr8,
        left: ptr8, right: ptr8, sn: ptr32, cr: int, cg: int, cb: int, dx: int):
    # moves the snow through the water (drag, a slow fall, a little sway), keeps it in the
    # globe, lands it, and draws it: each flake over the pixels it overlaps, white plus as
    # much of the colour as the light plane gives there. Flakes behind the village show
    # only in open water and go under the snow when they land; those in front land on the
    # ground at their own depth and melt into it.
    half = n >> 1
    k = 0
    while k < n:
        o = k << 3
        st = f[o + 6]
        if st == 2:
            k += 1
            continue
        x = f[o]
        y = f[o + 1]
        if st == 0:
            vx = f[o + 2]
            vy = f[o + 3]
            vx -= (vx * dt) >> 10
            vy += ((f[o + 4] - vy) * dt) >> 10
            ph = f[o + 7] + dt * 3
            f[o + 7] = ph
            x += ((vx + sn[(ph >> 6) & 255] * 10) * dt) >> 10
            y += (vy * dt) >> 10
            px = x >> 8
            if px < 0:
                px = 0
            if px > 127:
                px = 127
            tp = top[px]
            if tp == 255:  # off the globe's side: back in
                x = 64 << 8
                px = 64
                tp = top[64]
            if (y >> 8) < tp:
                y = tp << 8
                if vy < 0:
                    vy = (0 - vy) >> 1
            py = y >> 8
            if py > 127:
                py = 127
            lo = left[py]
            hi = right[py]
            if lo <= hi:
                if px < lo:
                    x = lo << 8
                    if vx < 0:
                        vx = (0 - vx) >> 1
                elif px > hi:
                    x = (hi << 8) | 255
                    if vx > 0:
                        vx = 0 - (vx >> 1)
            px = x >> 8
            ld = land[px]
            stop = ld + (((low[px] - ld) * f[o + 5]) >> 8)
            if vy > 0 and (y >> 8) >= stop:
                y = stop << 8
                if k < half:
                    st = 2
                else:
                    st = 1
                    f[o + 7] = FADE_MS
            f[o + 2] = vx
            f[o + 3] = vy
        else:
            life = f[o + 7] - dt
            if life <= 0:
                life = 0
                st = 2
            f[o + 7] = life
        f[o] = x
        f[o + 1] = y
        f[o + 6] = st
        if st == 2:
            k += 1
            continue
        a0 = 215
        if k < half:
            a0 = 125
        if st == 1:
            a0 = (a0 * f[o + 7]) >> 12
        px = x >> 8
        py = y >> 8
        fx = x & 255
        fy = y & 255
        s = 1  # a small flake spreads over 2 x 2 pixels, a big one 3 x 3
        if k >= half and k % 3 == 0:
            s = 2
        w = s + 1
        j = 0
        while j < w * w:
            jx = j % w
            jy = j // w
            xx = px + jx
            yy = py + jy
            if xx >= 0 and xx < 128 and yy >= 0 and yy < 128:
                i0 = yy * 128 + xx
                if k >= half or mask[i0] == 2:
                    a = 256
                    if jx == 0:
                        a = 256 - fx
                    elif jx == s:
                        a = fx
                    if jy == 0:
                        a = (a * (256 - fy)) >> 8
                    elif jy == s:
                        a = (a * fy) >> 8
                    a = (a * a0) >> 8
                    sx = xx + dx
                    if sx >= 0 and sx < 128:
                        i = yy * 128 + sx
                        L = light[i0]
                        q = fb[i]
                        vr = (q & 255) + ((a * (170 + ((L * cr) >> 8))) >> 8)
                        vg = ((q >> 8) & 255) + ((a * (178 + ((L * cg) >> 8))) >> 8)
                        vb = ((q >> 16) & 255) + ((a * (196 + ((L * cb) >> 8))) >> 8)
                        if vr > 255:
                            vr = 255
                        if vg > 255:
                            vg = 255
                        if vb > 255:
                            vb = 255
                        fb[i] = vr | (vg << 8) | (vb << 16) | -16777216
            j += 1
        k += 1


def load():
    global loaded
    with C.open_bin(DIR + "/globe_data.bin") as fh:
        fh.readinto(MASK)
    xs = [x for x in range(128) if A.TOP[x] != 255]
    for k in range(N):
        o = k * 8
        F[o + 4] = (3 + random.getrandbits(3)) << 7  # 1.5..5 px a second
        F[o + 5] = 0 if k < HALF else 30 + random.getrandbits(8) * 225 // 256
        F[o + 6] = 2
        F[o] = xs[random.getrandbits(7) % len(xs)] << 8
        F[o + 1] = A.LAND[F[o] >> 8] << 8
    loaded = True


def shake(strength=256):
    # lift the snow off the ground and swirl everything round the middle
    global shook, jolt
    shook = t
    jolt = JOLT_MS
    cx, cy = A.CENTRE
    turn = 1 if random.getrandbits(1) else -1
    r = A.RADIUS * 3 // 4
    for k in range(N):
        o = k * 8
        if F[o + 6]:
            x = cx - r + random.getrandbits(8) * 2 * r // 256
            if A.TOP[x] == 255:
                x = cx
            F[o] = (x << 8) | random.getrandbits(8)
            F[o + 1] = (A.LAND[x] - 1) << 8
            F[o + 2] = (random.getrandbits(6) - 32) << 8
            F[o + 3] = -((45 + random.getrandbits(6)) << 8) * strength // 256
            F[o + 6] = 0
            F[o + 7] = random.getrandbits(14)
        x = F[o] >> 8
        y = F[o + 1] >> 8
        F[o + 2] += turn * (y - cy) * 380 * strength // 256
        F[o + 3] -= turn * (x - cx) * 380 * strength // 256


def start(ctx, name):
    global seen
    if not loaded:
        load()
    seen = ctx.serial


def frame(ctx, fb, dt):
    global seen, t, jolt
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        shake()
    elif ctx.back:
        shake(200)
    elif t - shook > IDLE_MS:
        shake(170)
    C.backdrop("globe", ctx.rgb)
    dx = 0
    if jolt > 0:
        jolt = max(0, jolt - dt)
        dx = int(2.6 * math.sin((JOLT_MS - jolt) / 38.0) * jolt / JOLT_MS)
    if dx:
        shifted(fb, C.BG, dx)
    else:
        fb[:] = C.BG
    c = ctx.rgb
    fly(fb, F, N, dt, MASK, C.LIGHT, A.TOP, A.LAND, A.LOW, A.LEFT, A.RIGHT, SIN, c[0], c[1], c[2], dx)
