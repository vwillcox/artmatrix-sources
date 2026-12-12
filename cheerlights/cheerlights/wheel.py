# Wheel: a Ferris wheel at a fairground on a wet night, turning slowly, its gondolas hanging
# upright. The bulbs round its rim and along its spokes are the CheerLights colour, in a
# pattern that changes every few seconds: a chase, alternate bulbs, a sparkle, all on and
# breathing. A new colour runs round the rim from the top. The carousel's roof and the
# stalls are strung with bulbs in the recent colours, and every light shines in the wet
# ground.
#
# Modelled and lit in Blender (tools/wheel3d.py, tools/art_wheel.py). The wheel looks the
# same every 30 degrees, so its turning part is F pictures across 30 degrees, looped; each
# is only the pixels the turning part changes, painted over the backdrop. The bulbs are
# drawn over that where the renders say they are, moving smoothly.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/wheelart")

NB = A.NB  # the wheel's bulbs: NRIM round the rim, then three on each spoke
NRIM = A.NRIM
NF = A.F
M = A.M
TURN_MS = const(9000)  # 30 degrees of turn
PATTERN_MS = const(7000)
SWEEP_MS = const(2400)  # a new colour running round the rim
STEP_MS = const(450)  # the carousel's colours move on one bulb

MASK = bytearray(16384)  # in the wheel: how much its bulbs show; on the ground: how wet
POS = bytearray((M + 1) * NB * 8)
FPAL = bytearray(1024)
RUNS = bytearray(A.NRUN * 2)
PIX = bytearray(A.NPIX * 2)
ANG = array("i", A.ANG)
PERM = array("i", range(NB))  # the bulb at each place now
LV = array("i", [0] * NB)  # each bulb's level, 0..256
BX = array("i", [0] * NB)  # where it is now, 1/16 px
BY = array("i", [0] * NB)
MX = array("i", [0] * NB)  # and its reflection
MY = array("i", [0] * NB)
BL = array("i", [0] * NB)  # how bright it shows
BW = array("i", [0] * NB)  # its colour
NS = len(A.STATIC)
SX = array("i", [s[0] for s in A.STATIC])
SY = array("i", [s[1] for s in A.STATIC])
SMX = array("i", [s[2] for s in A.STATIC])
SMY = array("i", [s[3] for s in A.STATIC])
SB = array("i", [s[6] * 7 >> 3 for s in A.STATIC])
SL = array("i", [0] * NS)
SW = array("i", [0] * NS)
SPH = array("i", [random.getrandbits(16) for _ in range(NS)])
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
RNG = array("i", [1234])
RIM_HALO = C.soft(3, 1.7, 150)
SPOKE_HALO = C.soft(2, 1.6, 110)
SMALL_HALO = C.soft(2, 1.6, 120)
HUB_GLOW = C.soft(7, 2.0, 140)
# a reflection: a light drawn out up and down in the wet ground
RW = const(5)
RH = const(15)
RSPR = bytearray(RW * RH)
for _y in range(RH):
    for _x in range(RW):
        _d = ((_x - 2) / 2.7) ** 2 + ((_y - 7) / 7.8) ** 2
        if _d < 1:
            RSPR[_y * RW + _x] = int(255 * (1 - _d) ** 2)

loaded = False
seen = -1
t = 0
ang = 0  # ms of turning, over 12 lots of 30 degrees
cyc = -1
mode = 3
mode_at = 0
sweep_at = -SWEEP_MS
w_old = 0
w_new = 0
step = -1
hist_n = 0


@micropython.viper
def turn(fb: ptr32, runs: ptr8, pix: ptr8, pal: ptr32, r0: int, nr: int, p0: int, cr: int, cg: int, cb: int):
    # one picture of the turning part over the backdrop: runs of pixels (a byte to skip
    # from the last one's end, a byte of length), each pixel a colour from pal plus the
    # CheerLights colour (cr, cg, cb) as strongly as its light byte says
    k = r0 << 1
    end = (r0 + nr) << 1
    p = p0 << 1
    i = 0
    while k < end:
        i += runs[k]
        e = i + runs[k + 1]
        k += 2
        while i < e:
            c = pal[pix[p]]
            L = pix[p + 1]
            p += 2
            r = (c & 255) + ((L * cr) >> 8)
            g = ((c >> 8) & 255) + ((L * cg) >> 8)
            b = ((c >> 16) & 255) + ((L * cb) >> 8)
            if r > 255:
                r = 255
            if g > 255:
                g = 255
            if b > 255:
                b = 255
            fb[i] = r | (g << 8) | (b << 16) | -16777216
            i += 1


@micropython.viper
def levels(lv: ptr32, n: int, nrim: int, mode: int, t: int, dt: int, rng: ptr32, sn: ptr32) -> int:
    # each bulb's level in the pattern: it jumps up to what the pattern wants and dies away
    # from it, so a chase leaves a tail and one pattern melts into the next. Rim bulbs are
    # 0..nrim-1 clockwise from the top; then spoke s's bulbs, out from the hub, are
    # nrim + 3s .. nrim + 3s + 2. Gives the mean level.
    tot = 0
    x = rng[0]
    k = 0
    while k < n:
        s = 0
        r = 0
        if k >= nrim:
            s = (k - nrim) // 3
            r = k - nrim - s * 3
        tg = 34
        rate = 6
        if mode == 0:  # chase: six heads round the rim, rings running out along the spokes
            if k < nrim:
                if (k + 6 - (t // 75) % 6) % 6 == 0:
                    tg = 256
                rate = 5
            else:
                if r == (t // 170) % 4:
                    tg = 230
                rate = 4
        elif mode == 1:  # alternate: odd and even bulbs, odd and even spokes, by turns
            ph = (t // 620) & 1
            if k < nrim:
                if (k & 1) == ph:
                    tg = 256
            elif (s & 1) != ph:
                tg = 230
            rate = 8
        elif mode == 2:  # sparkle
            x = (x * 25173 + 13849) & 0xffff
            tg = 28
            if (x & 4095) < dt * 3:
                tg = 256
            rate = 3
        else:  # all on, breathing, the spokes a little behind going out
            a = sn[((t >> 3) - r * 22) & 255]
            tg = 172 + ((a * 84) >> 7)
            rate = 8
        cur = lv[k]
        if tg >= cur:
            cur = tg
        else:
            cur -= ((cur - tg) * dt * rate) >> 10
            if cur < tg:
                cur = tg
        lv[k] = cur
        tot += cur
        k += 1
    rng[0] = x
    return tot // n


@micropython.viper
def place(pos: ptr16, m: int, f: int, nb: int, perm: ptr32, lv: ptr32, vis: ptr8, ang: ptr32, pa: int, sweep: int,
          wold: int, wnew: int, bx: ptr32, by: ptr32, mx: ptr32, my: ptr32, bl: ptr32, bw: ptr32):
    # where each bulb is now, between steps m and m + 1 of the table (f/256 of the way),
    # how bright it shows (its level, less where something stands in front of it) and its
    # colour: while a new colour runs round from the top (sweep 0..1024 of a turn), the old
    # one ahead of it and a flash where it is
    o0 = m * nb * 4
    o1 = o0 + nb * 4
    g = 256 - f
    j = 0
    while j < nb:
        a = o0 + j * 4
        b = o1 + j * 4
        x = (pos[a] * g + pos[b] * f) >> 8
        y = (pos[a + 1] * g + pos[b + 1] * f) >> 8
        bx[j] = x
        by[j] = y
        mx[j] = (pos[a + 2] * g + pos[b + 2] * f) >> 8
        my[j] = (pos[a + 3] * g + pos[b + 3] * f) >> 8
        px = x >> 4
        py = y >> 4
        v = 0
        if px >= 0 and px < 128 and py >= 0 and py < 128:
            v = vis[py * 128 + px] + 1
        lvl = lv[perm[j]]
        w = wnew
        if sweep < 1024:
            sa = (ang[j] + pa) & 1023
            if sa >= sweep:  # still the old colour, waiting
                w = wold
                lvl = lvl >> 1
            elif sweep - sa < 96:  # just reached: a flash
                h = 256 - (sweep - sa)
                if h > lvl:
                    lvl = h
        bl[j] = (lvl * v) >> 8
        bw[j] = w
        j += 1


@micropython.viper
def lamps(fb: ptr32, k0: int, n: int, bx: ptr32, by: ptr32, bl: ptr32, bw: ptr32, halo: ptr8, hs: int, core: int):
    # bulbs k0 .. k0 + n - 1: a soft halo of its colour, then the bulb itself spread over
    # the pixels it overlaps, lifted towards white the brighter it is (core: how hot, 128 full)
    k = k0
    n += k0
    while k < n:
        lb = bl[k]
        if lb < 6:
            k += 1
            continue
        w = bw[k]
        r = ((w & 255) * lb) >> 8
        g = (((w >> 8) & 255) * lb) >> 8
        bb = (((w >> 16) & 255) * lb) >> 8
        cx = bx[k] >> 4
        cy = by[k] >> 4
        x0 = cx - (hs >> 1)
        y0 = cy - (hs >> 1)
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
                        cb = ((q >> 16) & 255) + ((v * bb) >> 8)
                        if cr > 255:
                            cr = 255
                        if cg > 255:
                            cg = 255
                        if cb > 255:
                            cb = 255
                        fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                    sx += 1
            sy += 1
        hr = (r + (((255 - r) * lb * 150) >> 16)) * core
        hg = (g + (((255 - g) * lb * 150) >> 16)) * core
        hb = (bb + (((255 - bb) * lb * 150) >> 16)) * core
        fx = bx[k] & 15
        fy = by[k] & 15
        j = 0
        while j < 4:
            a = 16 - fx
            if j & 1:
                a = fx
            if j >> 1:
                a = a * fy
            else:
                a = a * (16 - fy)
            x = cx + (j & 1)
            y = cy + (j >> 1)
            if a and x >= 0 and x < 128 and y >= 0 and y < 128:
                i = y * 128 + x
                q = fb[i]
                cr = (q & 255) + ((hr * a) >> 14)
                cg = ((q >> 8) & 255) + ((hg * a) >> 14)
                cb = ((q >> 16) & 255) + ((hb * a) >> 14)
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
            j += 1
        k += 1


@micropython.viper
def mirror(fb: ptr32, n: int, mx: ptr32, my: ptr32, bl: ptr32, bw: ptr32, wet: ptr8, spr: ptr8, sw: int, sh: int,
           k: int, t: int, sn: ptr32):
    # each bulb's reflection in the wet ground, k/256 as bright, drawn out up and down and
    # shivering a little row by row; only where the ground shows and as much as it is wet
    j = 0
    while j < n:
        lb = (bl[j] * k) >> 8
        cy = my[j] >> 4
        y0 = cy - (sh >> 1)
        if lb < 6 or y0 >= 128 or y0 + sh <= 0:
            j += 1
            continue
        w = bw[j]
        r = ((w & 255) * lb) >> 8
        g = (((w >> 8) & 255) * lb) >> 8
        b = (((w >> 16) & 255) * lb) >> 8
        x0 = (mx[j] >> 4) - (sw >> 1)
        sy = 0
        while sy < sh:
            y = y0 + sy
            if y >= 0 and y < 128:
                d = sn[(y * 13 + (t >> 4)) & 255] >> 7
                sx = 0
                while sx < sw:
                    x = x0 + sx + d
                    v = spr[sy * sw + sx]
                    if v and x >= 0 and x < 128:
                        i = y * 128 + x
                        v = (v * wet[i]) >> 8
                        if v:
                            q = fb[i]
                            cr = (q & 255) + ((v * r) >> 8)
                            cg = ((q >> 8) & 255) + ((v * g) >> 8)
                            cb = ((q >> 16) & 255) + ((v * b) >> 8)
                            if cr > 255:
                                cr = 255
                            if cg > 255:
                                cg = 255
                            if cb > 255:
                                cb = 255
                            fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                    sx += 1
            sy += 1
        j += 1


@micropython.viper
def twinkle(sl: ptr32, sb: ptr32, ph: ptr32, n: int, dt: int, sn: ptr32):
    # the carousel's and the stalls' bulbs, each glowing a little up and down at its own pace
    k = 0
    while k < n:
        p = ph[k] + dt * (24 + (k & 7) * 3)
        ph[k] = p
        sl[k] = (sb[k] * (210 + ((sn[(p >> 8) & 255] * 46) >> 7))) >> 8
        k += 1


def load():
    global loaded
    with C.open_bin(C.DIR + "/wheel_data.bin") as fh:
        for b in (MASK, POS, FPAL, RUNS, PIX):
            fh.readinto(b)
    loaded = True


def boost(rgb):
    # a colour as a bulb shows it: most of the way up to full brightness, so a dim colour
    # (purple, green) still shines
    m = max(rgb)
    if m == 0:
        return rgb
    k = 256 + (65280 // m - 256) * 3 // 5
    return (min(255, rgb[0] * k >> 8), min(255, rgb[1] * k >> 8), min(255, rgb[2] * k >> 8))


def recolour(ctx):
    # the carousel's bulbs move round the recent colours as it turns; the stalls' keep theirs
    n = len(ctx.hist)
    words = [C.word(boost(c)) for c in ctx.hist]
    for k, s in enumerate(A.STATIC):
        kind, i = s[4], s[5]
        if kind == 0:
            SW[k] = words[(i + step) % n]
        elif kind == 1:
            SW[k] = words[(i + step // 3) % n]
        else:
            SW[k] = words[(k * 5 + kind) % n]


def start(ctx, name):
    global seen, w_old, w_new, step, hist_n
    if not loaded:
        load()
    seen = ctx.serial
    w_old = w_new = C.word(boost(ctx.target))
    step = -1
    hist_n = 0


def frame(ctx, fb, dt):
    global t, ang, cyc, mode, mode_at, sweep_at, seen, w_old, w_new, step, hist_n
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        nw = C.word(boost(ctx.target))
        if nw != w_new:  # runs round the rim, then all the bulbs breathe
            w_old = w_new
            w_new = nw
            sweep_at = t
            mode = 3
            mode_at = t + SWEEP_MS
        step = -1
    if t - mode_at >= PATTERN_MS:
        mode = (mode + 1 + random.getrandbits(8) % 3) & 3
        mode_at = t
    s = t // STEP_MS
    if s != step or len(ctx.hist) != hist_n:
        step = s
        hist_n = len(ctx.hist)
        recolour(ctx)

    C.backdrop("wheel", ctx.rgb)
    fb[:] = C.BG
    K = C.K
    mean = levels(LV, NB, NRIM, mode, t, dt, RNG, SIN)

    # the turning part: the picture nearest its angle now
    ang = (ang + dt) % (12 * TURN_MS)
    c = ang // TURN_MS
    ph = ang - c * TURN_MS
    if c != cyc:
        cyc = c
        for j in range(NRIM):
            PERM[j] = (j - 3 * c) % NRIM
        for j in range(NRIM, NB):
            q = j - NRIM
            PERM[j] = NRIM + ((q // 3 - c) % 12) * 3 + q % 3
    rgb = ctx.rgb
    gk = 110 + mean * 146 // 256
    cr, cg, cb = rgb[0] * gk >> 8, rgb[1] * gk >> 8, rgb[2] * gk >> 8
    f = A.FR[(ph * NF + TURN_MS // 2) // TURN_MS % NF]
    turn(fb, RUNS, PIX, FPAL, f[0], f[1], f[2], cr, cg, cb)

    # the bulbs: where they are, their reflections, then them
    sp = ph * M
    m = sp // TURN_MS
    fm = (sp - m * TURN_MS) * 256 // TURN_MS
    sweep = (t - sweep_at) * 1024 // SWEEP_MS
    if sweep > 1024:
        sweep = 1024
    place(POS, m, fm, NB, PERM, LV, MASK, ANG, ph * 1024 // (12 * TURN_MS), sweep, w_old, w_new, BX, BY, MX, MY, BL, BW)
    twinkle(SL, SB, SPH, NS, dt, SIN)
    mirror(fb, NB, MX, MY, BL, BW, MASK, RSPR, RW, RH, 150, t, SIN)
    mirror(fb, NS, SMX, SMY, SL, SW, MASK, RSPR, RW, RH, 130, t, SIN)
    hx, hy = A.HUB
    hc = C.scale(rgb, 90 + mean * 166 // 256)
    K.glow(fb, HUB_GLOW, 15, hx >> 4, hy >> 4, hc[0], hc[1], hc[2])
    lamps(fb, NRIM, NB - NRIM, BX, BY, BL, BW, SPOKE_HALO, 5, 92)
    lamps(fb, 0, NRIM, BX, BY, BL, BW, RIM_HALO, 7, 128)
    lamps(fb, 0, NS, SX, SY, SL, SW, SMALL_HALO, 5, 80)
