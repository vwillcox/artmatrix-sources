# CheerLights Scenes: a lighthouse on a rocky headland at night, in light sea mist, the moon
# low over the sea behind thin cloud. Its lamp turns once in 12 seconds and the beam sweeps
# out through the mist in the CheerLights colour, catching the cottage, the rocks and the sea
# as it passes; swinging towards you it widens and the lantern flares, swinging away it
# narrows and fades. Waves roll in and break white on the rocks below, the moon's glint
# twinkles on the water, and the keeper's cottage has its windows lit in the colours before.
# A new colour flashes the lamp full on, then it settles.
#
# Modelled and lit in Blender (tools/lighthouse3d.py, tools/art_lighthouse.py), the beam
# rendered at 96 angles round the turn. Each pixel's light over the turn is a bump or two, and
# the bumps are all that is kept: where in the turn each peaks, how high and how wide each side, so
# the beam glides round smoothly whatever the frame rate.
import math

import micropython
from array import array
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/lighthouseart")

TURN_MS = const(12000)  # one turn of the lamp
WAVE_MS = const(7000)  # between waves
GLINT_MS = const(2300)
FLASH_MS = const(3200)  # a new colour's flash, to settled

NE = A.NE
ECEN = bytearray(2 * NE)  # u16: where in the turn (4096) each bump of the beam's light peaks
EIDX = bytearray(2 * NE)  # u16: its pixel
EAMP = bytearray(NE)  # how bright then
EWL = bytearray(NE)  # how wide before, one of A.INV
EWR = bytearray(NE)  # and after
MIST = bytearray(8192)  # 128 x 64, tiled: thicker and thinner mist, drifting
SIDX = bytearray(2 * A.NS)  # u16: the surf's pixels, their kind in the top two bits
SPH = bytearray(A.NS)  # where each is in the swell
SAM = bytearray(A.NS)  # how much foam (or glint) it gets
SPR = bytearray(A.SPR)  # the windows' light
INV = array("i", A.INV)
BUMP = bytearray(int(255 * math.exp(-0.5 * (3 * k / 64) ** 2)) for k in range(64))


def _profiles():
    # what the surf does over a wave (256 steps): 0 open water and breakers, a crest with
    # foam trailing behind it; 1 spray on the rocks, a burst; 2 the moon's glint, sparkles
    p = bytearray(768)
    for u in range(256):
        if u < 110:
            w = math.exp(-u / 30)
        elif u >= 226:
            w = ((u - 226) / 30) ** 2
        else:
            w = 0
        p[u] = int(255 * w)
        if u < 80:
            s = math.exp(-u / 16)
        elif u >= 244:
            s = (u - 244) / 12
        else:
            s = 0
        p[256 + u] = int(255 * s)
        g = max(0.0, math.cos(u * math.tau * 2 / 256)) ** 10
        p[512 + u] = int(255 * g)
    return p


PROF = _profiles()
CORE = C.soft(3, 1.4, 255)
HALO = C.soft(11, 2.0, 255)
BIG = C.soft(26, 2.4, 255)
STREAK = bytearray(61 * 3)  # the flare's horizontal streak
for _x in range(61):
    _v = (1 - abs(_x - 30) / 30.5) ** 2.2
    STREAK[61 + _x] = int(255 * _v)
    STREAK[_x] = STREAK[122 + _x] = int(90 * _v * _v)
DOT = bytearray(b"\xff")
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])

REACH = list(A.CLASS) + [4096]  # how far round the turn each class of bump shows
loaded = False
seen = -1
t = 0
turn = 0.0  # the lamp's turn, 4096 a revolution; 0 points at us
flash = 0
WFROM = [None, None, None]  # each window's colour gliding from
WTO = [None, None, None]  # to
WAT = [0, 0, 0]  # since


@micropython.viper
def beam(fb: ptr32, cen: ptr16, idx: ptr16, amp: ptr8, wl: ptr8, wr: ptr8, e: int, end: int, bump: ptr8,
         inv: ptr32, mist: ptr8, mo: int, th: int, r: int, g: int, b: int):
    # bumps e..end-1 at the turn th: each one's height times the profile at its distance from
    # the peak in its own width, thinned by the drifting mist, added in the colour
    while e < end:
        d = (th - cen[e]) & 4095
        if d < 2048:
            s = inv[wr[e]]
        else:
            d = 4096 - d
            s = inv[wl[e]]
        k = (d * s) >> 8
        v = 0
        if k < 64:
            v = (amp[e] * bump[k]) >> 8
        if v:
            i = idx[e]
            m = mist[(i + mo) & 8191]
            v = (v * m) >> 8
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
        e += 1


def sweep(fb, th, mo, r, g, b):
    # the bumps near enough their peak to show, class by class
    st = A.START
    for c in range(len(REACH)):
        o = c * 65
        reach = REACH[c]
        if reach >= 2048:
            beam(fb, ECEN, EIDX, EAMP, EWL, EWR, st[o], st[o + 64], BUMP, INV, MIST, mo, th, r, g, b)
            continue
        b0 = (th - reach) >> 6
        b1 = ((th + reach) >> 6) + 1
        for lo, hi in ((b0, b1),) if 0 <= b0 and b1 <= 64 else (((b0 + 64, 64), (0, b1)) if b0 < 0 else ((b0, 64), (0, b1 - 64))):
            if hi > lo:
                beam(fb, ECEN, EIDX, EAMP, EWL, EWR, st[o + lo], st[o + hi], BUMP, INV, MIST, mo, th, r, g, b)


@micropython.viper
def surf(fb: ptr32, idx: ptr16, ph: ptr8, am: ptr8, n: int, prof: ptr8, tw: int, tg: int, r: int, g: int, b: int):
    # foam, spray and glint: each pixel's profile (its kind's) at its place in the swell
    k = 0
    while k < n:
        q = idx[k]
        kind = q >> 14
        if kind == 2:
            u = (ph[k] + tg) & 255
        else:
            u = (ph[k] + tw) & 255
        v = (am[k] * prof[(kind << 8) | u]) >> 8
        if v:
            i = q & 16383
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
        k += 1


@micropython.viper
def shine(fb: ptr32, spr: ptr8, at: int, w: int, h: int, x0: int, y0: int, r: int, g: int, b: int, hot: int):
    # a window's light (w x h strengths at spr[at:]) in its colour, the glass itself (over
    # 200) lifted towards white by up to hot/256
    sy = 0
    while sy < h:
        row = (y0 + sy) * 128 + x0
        o = at + sy * w
        sx = 0
        while sx < w:
            v = spr[o + sx]
            if v:
                i = row + sx
                p = fb[i]
                cr = (p & 255) + ((v * r) >> 8)
                cg = ((p >> 8) & 255) + ((v * g) >> 8)
                cb = ((p >> 16) & 255) + ((v * b) >> 8)
                if v > 200:
                    e = ((v - 200) * hot) >> 6
                    cr += e
                    cg += e
                    cb += e
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
            sx += 1
        sy += 1


def load():
    global loaded
    with C.open_bin(DIR + "/lighthouse_data.bin") as f:
        for b in (ECEN, EIDX, EAMP, EWL, EWR, MIST, SIDX, SPH, SAM, SPR):
            f.readinto(b)
    loaded = True


def start(ctx, name):
    global seen
    if not loaded:
        load()
    seen = ctx.serial


def frame(ctx, fb, dt):
    global seen, t, turn, flash
    t += dt
    if ctx.serial != seen:
        seen = ctx.serial
        flash = FLASH_MS
    turn = (turn + dt * 4096 / TURN_MS) % 4096
    th = int(turn)
    f = 0  # the flash: full on at once, then settling
    if flash > 0:
        flash = max(0, flash - dt)
        e = flash / FLASH_MS
        f = int(256 * e * e)

    rgb = ctx.rgb
    C.backdrop("lighthouse", rgb)
    K = C.K
    fb[:] = C.BG

    # the moon's glint, the swell and the breakers
    surf(fb, SIDX, SPH, SAM, A.NS, PROF, (t * 256 // WAVE_MS) & 255, (t * 256 // GLINT_MS) & 255, 150, 165, 190)

    # the cottage's windows, in the colours before this one, gliding when they change
    hist = ctx.hist
    n = len(hist)
    for k in range(3):
        want = hist[(1 + k) % n] if n > 1 else hist[0]
        if WTO[k] is None:
            WFROM[k] = WTO[k] = want
        elif want != WTO[k]:
            WFROM[k] = C.blend(WFROM[k], WTO[k], min(256, (t - WAT[k]) * 256 // 900))
            WTO[k] = want
            WAT[k] = t
        c = C.blend(WFROM[k], WTO[k], min(256, (t - WAT[k]) * 256 // 900))
        lv = 220 + (SIN[(t // 23 + k * 85) & 255] * 18 >> 7) + (SIN[(t // 7 + k * 40) & 255] * 8 >> 7)
        x, y, w, h, at = A.WINDOWS[k]
        shine(fb, SPR, at, w, h, x, y, c[0] * lv >> 8, c[1] * lv >> 8, c[2] * lv >> 8, 150)

    # the beam, a little paler than the colour, stronger in the flash
    bc = C.lighten(rgb, 64)
    gain = 300 + f
    sweep(fb, th, (t // 380 + (t // 1500 << 7)) & 8191, min(255, bc[0] * gain >> 8), min(255, bc[1] * gain >> 8),
          min(255, bc[2] * gain >> 8))

    # the lantern: always alight, flaring as the beam swings towards us
    to = max(0.0, math.cos(th * math.tau / 4096))
    lx, ly = A.LAMP
    lamp = C.blend(rgb, ctx.target, f) if f else rgb  # the flash is already the new colour
    hot = C.lighten(lamp, 150)
    warm = C.lighten(lamp, 40)
    s = min(255, int(110 + 145 * to * to) + f)
    K.glow(fb, CORE, 7, lx, ly, hot[0] * s >> 8, hot[1] * s >> 8, hot[2] * s >> 8)
    s = min(255, int(230 * to ** 4) + f)
    if s > 3:
        K.glow(fb, HALO, 23, lx, ly, warm[0] * s >> 8, warm[1] * s >> 8, warm[2] * s >> 8)
    s = min(255, int(170 * to ** 16) + f)
    if s > 3:
        K.glow(fb, BIG, 53, lx, ly, warm[0] * s >> 8, warm[1] * s >> 8, warm[2] * s >> 8)
    s = min(255, int(255 * to ** 20) + (f >> 1))
    if s > 3:
        K.add(fb, STREAK, 61, 3, lx - 30, ly - 1, hot[0] * s >> 8, hot[1] * s >> 8, hot[2] * s >> 8)

    # a few stars twinkle
    for k, (x, y) in enumerate(A.STARS):
        v = SIN[(t // 9 + k * 53) & 255] * (40 + (k & 3) * 10) >> 7
        if v > 0:
            K.glow(fb, DOT, 1, x, y, v, v, v + 6)
