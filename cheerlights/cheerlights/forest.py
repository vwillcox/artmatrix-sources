# CheerLights Scenes: a forest at night. Tall dark trunks stand in the mist, a mossy log lies
# among the ferns, pale moonbeams slant down through a gap in the canopy. Clusters of
# mushrooms on the log, on a stump and at the roots of trees glow in the CheerLights colour
# and light the moss and bark round them, breathing slowly. A new colour ripples through
# them from one cluster to the next. Fireflies drift between the trees, blinking, most in
# the colour now and a few in the ones before; trunks, the log and ferns hide them. Made in
# Blender by tools/forest3d.py, see tools/art_forest.py.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/forestart")

NP = A.N
NC = len(A.CLUSTERS)
NF = const(28)  # fireflies
SWITCH_MS = const(320)  # a cluster taking the new colour
RISE_MS = const(150)  # the flash that goes with it
FALL_MS = const(1100)
STEP_MS = const(14)  # the ripple's ms a pixel, from one cluster to the next
BREATH_MS = const(7000)

DEPTH = bytearray(16384)  # see tools/art_forest.py
PIX = bytearray(NP * 2)
START = array("i", A.START)
BASE = array("i", [0] * NP)  # the picture under each of PIX
YG = bytearray(256)
YT = bytearray(256)
CC = array("i", [0] * (NC * 3))  # each cluster's colour now, times how bright
F = array("i", [0] * (NF * 8))  # fireflies: x, y (1/256 px), depth, ms into blink, blink length, colour, phase, speed
COLS = array("i", [0] * 4)  # the fireflies' colours: now, and the three before
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
RNG = array("i", [4321])
HALOS = C.soft(4, 1.6, 170) + C.soft(6, 1.7, 160)  # 9 x 9 then 13 x 13
PH = [(k * 83) & 255 for k in range(NC)]  # each cluster breathes a little out of step

shown = [(0, 0, 0)] * NC  # the colour each cluster has (without its flash)
frm = [(0, 0, 0)] * NC
at = [0] * NC  # when the ripple reaches it
goal = (0, 0, 0)
busy = False
loaded = False
based = False
seen = -1
t = 0


@micropython.viper
def bases(base: ptr32, pal: ptr32, idx: ptr8, pix: ptr16, n: int):
    # the picture's word under each lit pixel, once
    k = 0
    while k < n:
        base[k] = pal[idx[pix[k]]]
        k += 1


@micropython.viper
def shine(fb: ptr32, base: ptr32, light: ptr8, pix: ptr16, start: ptr32, nc: int, cc: ptr32):
    # the pixels the mushrooms light, drawn again, cluster by cluster: the picture plus the
    # light plane times the cluster's colour and brightness now
    c = 0
    while c < nc:
        r = cc[c * 3]
        g = cc[c * 3 + 1]
        b = cc[c * 3 + 2]
        k = start[c]
        end = start[c + 1]
        while k < end:
            i = pix[k]
            p = base[k]
            v = light[i]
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
            k += 1
        c += 1


@micropython.viper
def flies(fb: ptr32, f: ptr32, n: int, dt: int, depth: ptr8, yg: ptr8, yt: ptr8, sn: ptr32, cols: ptr32,
          halos: ptr8, rng: ptr32, bn: int, bf: int, bm: int):
    # each firefly wanders slowly and blinks: a second or two of glow, a fade, a rest. Drawn
    # as a soft halo and a hot core over the pixels it overlaps, only where nothing nearer
    # than it is (depth). Now and then, resting, it moves somewhere else.
    span = bf - bn
    k = 0
    while k < n:
        o = k << 3
        x = f[o]
        y = f[o + 1]
        b = f[o + 2]
        tau = f[o + 3] + dt
        per = f[o + 4]
        if tau >= per:
            tau -= per
            if tau >= per:
                tau = 0
            r = (rng[0] * 25173 + 13849) & 0xffff
            per = 2600 + (r & 4095)
            f[o + 4] = per
            r = (r * 25173 + 13849) & 0xffff
            if r & 0x6000:  # move on, most times
                x = ((r >> 4) % 136 - 4) << 8
                r = (r * 25173 + 13849) & 0xffff
                b = bn + (r >> 3) % span
                r = (r * 25173 + 13849) & 0xffff
                lo = yt[b]
                y = (lo + (r >> 3) % (yg[b] - lo + 1)) << 8
                r = (r * 25173 + 13849) & 0xffff
                ci = 0
                if ((r >> 8) & 3) == 0:
                    ci = 1 + (r >> 11) % 3
                f[o + 5] = ci
                f[o + 7] = 110 + ((bf - b) * 300) // span
            rng[0] = r
        f[o + 3] = tau
        # wander
        ph = f[o + 6] + dt * (2 + (k & 3))
        f[o + 6] = ph
        a = ph >> 7
        sp = f[o + 7]
        x += (sn[a & 255] * sp * dt) >> 15
        y += (sn[(a + (a >> 1) + 64 + k * 40) & 255] * sp * dt) >> 16
        if x < -1536:
            x += 35840
        elif x >= 34304:
            x -= 35840
        lo = yt[b] << 8
        hi = yg[b] << 8
        if y < lo:
            y = lo
        if y > hi:
            y = hi
        f[o] = x
        f[o + 1] = y
        f[o + 2] = b
        # blink: rise, glow (a slight shimmer), fade, rest
        hold = 900 + ((per >> 2) & 511)
        e = 0
        if tau < 380:
            e = (tau * 256) // 380
            e = (e * e) >> 8
        elif tau < 380 + hold:
            e = 232 + ((sn[(ph >> 3) & 255] * 24) >> 7)
        elif tau < 1080 + hold:
            e = 256 - ((tau - 380 - hold) * 256) // 700
            e = (e * e) >> 8
        if e > 0:
            amp = (e * (256 - ((b - bn) * 150) // span)) >> 8
            w = cols[f[o + 5]]
            cr = ((w & 255) * amp) >> 8
            cg = (((w >> 8) & 255) * amp) >> 8
            cb = (((w >> 16) & 255) * amp) >> 8
            px = x >> 8
            py = y >> 8
            hs = 9
            off = 0
            if b < bm:
                hs = 13
                off = 81
            x0 = px - (hs >> 1)
            y0 = py - (hs >> 1)
            sy = 0
            while sy < hs:
                yy = y0 + sy
                if yy >= 0 and yy < 128:
                    sx = 0
                    while sx < hs:
                        xx = x0 + sx
                        v = halos[off + sy * hs + sx]
                        if v and xx >= 0 and xx < 128:
                            i = yy * 128 + xx
                            if depth[i] > b:
                                q = fb[i]
                                vr = (q & 255) + ((v * cr) >> 8)
                                vg = ((q >> 8) & 255) + ((v * cg) >> 8)
                                vb = ((q >> 16) & 255) + ((v * cb) >> 8)
                                if vr > 255:
                                    vr = 255
                                if vg > 255:
                                    vg = 255
                                if vb > 255:
                                    vb = 255
                                fb[i] = vr | (vg << 8) | (vb << 16) | -16777216
                        sx += 1
                sy += 1
            # the core, its colour lifted most of the way to white
            hr = cr + (((255 - cr) * amp * 150) >> 16)
            hg = cg + (((255 - cg) * amp * 150) >> 16)
            hb = cb + (((255 - cb) * amp * 150) >> 16)
            fx = (x >> 4) & 15
            fy = (y >> 4) & 15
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
                xx = px + dx
                yy = py + dy
                if a and xx >= 0 and xx < 128 and yy >= 0 and yy < 128:
                    i = yy * 128 + xx
                    if depth[i] > b:
                        q = fb[i]
                        vr = (q & 255) + ((hr * a) >> 7)
                        vg = ((q >> 8) & 255) + ((hg * a) >> 7)
                        vb = ((q >> 16) & 255) + ((hb * a) >> 7)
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
    with C.open_bin(DIR + "/forest_data.bin") as fh:
        fh.readinto(DEPTH)
        fh.readinto(PIX)
        fh.readinto(YG)
        fh.readinto(YT)
    span = A.B_FAR - A.B_NEAR
    for k in range(NF):
        o = k * 8
        b = A.B_NEAR + random.getrandbits(8) % span
        F[o] = (random.getrandbits(7) << 8) | random.getrandbits(8)
        F[o + 1] = (YT[b] + random.getrandbits(7) % (YG[b] - YT[b] + 1)) << 8
        F[o + 2] = b
        F[o + 4] = 2600 + random.getrandbits(12)
        F[o + 3] = random.getrandbits(12) % F[o + 4]
        F[o + 5] = 0 if random.getrandbits(2) else 1 + random.getrandbits(4) % 3
        F[o + 6] = random.getrandbits(16)
        F[o + 7] = 110 + (A.B_FAR - b) * 300 // span
    loaded = True


def ripple(to):
    # the new colour reaches each cluster in turn, outward from one picked at random
    global goal, busy
    s = random.getrandbits(8) % NC
    sx, sy = A.CLUSTERS[s]
    for k in range(NC):
        x, y = A.CLUSTERS[k]
        at[k] = t + int(math.sqrt((x - sx) * (x - sx) + (y - sy) * (y - sy))) * STEP_MS
        frm[k] = shown[k]
    goal = to
    busy = True


def tint():
    # each cluster's colour and brightness now: CC
    global busy
    done = True
    for k in range(NC):
        g = 238 + (SIN[(t * 256 // BREATH_MS + PH[k]) & 255] * 42 >> 7)
        col = shown[k]
        if busy:
            tau = t - at[k]
            if tau < SWITCH_MS + RISE_MS + FALL_MS:
                done = False
            if tau >= 0:
                col = C.blend(frm[k], goal, min(256, tau * 256 // SWITCH_MS))
                shown[k] = col
                e = tau * 256 // RISE_MS if tau < RISE_MS else max(0, 256 - (tau - RISE_MS) * 256 // FALL_MS)
                if e:
                    g += e * 230 >> 8
                    col = C.lighten(col, e * 70 >> 8)
        o = k * 3
        CC[o] = col[0] * g >> 8
        CC[o + 1] = col[1] * g >> 8
        CC[o + 2] = col[2] * g >> 8
    if busy and done:
        busy = False


def start(ctx, name):
    global seen
    if not loaded:
        load()
        for k in range(NC):
            shown[k] = ctx.target
    seen = ctx.serial


def frame(ctx, fb, dt):
    global seen, t, based
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        ripple(ctx.target)
    elif ctx.back:
        ripple(ctx.target)
    C.backdrop("forest", ctx.rgb)
    if not based:
        bases(BASE, C.PAL, C.IDX, PIX, NP)
        based = True
    fb[:] = C.BG
    tint()
    shine(fb, BASE, C.LIGHT, PIX, START, NC, CC)
    h = ctx.hist
    n = len(h)
    COLS[0] = C.word(ctx.rgb)
    for i in range(1, 4):
        COLS[i] = C.word(h[i % n] if n > 1 else h[0])
    flies(fb, F, NF, dt, DEPTH, YG, YT, SIN, COLS, HALOS, RNG, A.B_NEAR, A.B_FAR, A.B_MID)
