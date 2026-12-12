# Stained glass: inside a dim stone chapel at night, a tall pointed window of two lancets under
# a round light, modelled and lit in Blender (tools/stained3d.py, tools/art_stained.py). Its
# fourteen panes show the recent colours: each new colour fades into the next pane round a
# fixed ring. The moon shines through them in shafts through the dusty air and throws their
# colours on the floor and the pillar; it swells and dims as clouds pass. Dust drifts in the
# air and sparkles in the shafts. A stand of candles burns in the CheerLights colour.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/stainedart")

NP = len(A.PANES)
NM = const(48)  # dust motes
FADE_MS = const(2600)  # a new colour fading into its pane
HOT = const(40)  # how far the brightest glass goes towards white
CLEAR = (58, 68, 96)  # a pane with no colour yet: plain glass, faint in the moonlight

PY = array("i", [p[0] for p in A.PANES])
PH = array("i", [p[1] for p in A.PANES])
PAT = array("i", [p[2] for p in A.PANES])
ORDER = A.ORDER
BRIGHT = array("i", [216 + random.getrandbits(5) for _ in range(NP)])  # the glass differs a little
OLD = [CLEAR] * NP  # each pane's colour before the newest, and the newest, brightened
NEW = [CLEAR] * NP
AT = array("i", [-FADE_MS] * NP)  # when each pane's colour came
COLW = array("i", [0] * NP)  # each pane's light now, lightened, for the motes (r | g << 8 | b << 16)
MOTE = array("i", [0] * (NM * 5))  # x, y (1/256 px), vx, vy (1/256 px a second), phase
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
HALO = C.soft(3, 1.6, 210)  # round each flame
DATA = None  # the panes' light and the rest, from stained_data.bin, loaded on first start

t = 0
seen = -1
nxt = 0  # the next pane in the ring
lit = 0  # how many panes have a colour


@micropython.viper
def runs(fb: ptr32, d: ptr8, at: int, y0: int, h: int, r: int, g: int, b: int, hot: int):
    # adds a light kept as runs at d[at:]: for each of h rows from y0, its first column, how
    # many pixels, then their strengths 0..255. r, g, b is its colour already scaled by how
    # bright it is now; hot (0..64) how far strengths over 200 (the glass) go towards white
    k = at
    row = y0 * 128
    end = row + h * 128
    while row < end:
        i = row + d[k]
        e = k + 2 + d[k + 1]
        k += 2
        while k < e:
            v = d[k]
            if v:
                p = fb[i]
                w = 0
                if v > 200:
                    w = ((v - 200) * hot) >> 6
                cr = (p & 255) + ((v * r) >> 8) + w
                cg = ((p >> 8) & 255) + ((v * g) >> 8) + w
                cb = ((p >> 16) & 255) + ((v * b) >> 8) + w
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
            k += 1
            i += 1
        row += 128


@micropython.viper
def motes(fb: ptr32, m: ptr32, n: int, dt: int, mask: ptr8, cols: ptr32, sn: ptr32, bx: int, by: int, bw: int, bh: int):
    # dust drifting slowly through the box bx, by, bw x bh, swaying, seen only where a shaft
    # lights it: mask holds the shaft there (pane << 4 | strength 0..15) and cols each pane's
    # light now. Each mote twinkles as it turns, and is spread over the pixels it overlaps.
    x0 = bx << 8
    y0 = by << 8
    w = bw << 8
    h = bh << 8
    k = 0
    while k < n:
        o = k * 5
        x = m[o] + ((m[o + 2] * dt) >> 10)
        y = m[o + 1] + ((m[o + 3] * dt) >> 10)
        if x < x0:
            x += w
        elif x >= x0 + w:
            x -= w
        if y < y0:
            y += h
        elif y >= y0 + h:
            y -= h
        m[o] = x
        m[o + 1] = y
        ph = m[o + 4] + dt
        m[o + 4] = ph
        sx = x + sn[(ph >> 6) & 255] * 2
        sy = y + sn[((ph >> 7) + 64) & 255]
        px = sx >> 8
        py = sy >> 8
        if px >= 0 and px < 127 and py >= 0 and py < 127:
            q = mask[py * 128 + px]
            s = q & 15
            if s:
                tw = sn[((ph * (3 + (k & 3))) >> 8) & 255] + 128
                a = (s * (36 + ((tw * tw) >> 8))) >> 4
                c = cols[q >> 4]
                ar = ((c & 255) * a) >> 8
                ag = (((c >> 8) & 255) * a) >> 8
                ab = (((c >> 16) & 255) * a) >> 8
                fx = sx & 255
                fy = sy & 255
                j = 0
                while j < 4:
                    wt = 256 - fx
                    if j & 1:
                        wt = fx
                    if j >> 1:
                        wt = (wt * fy) >> 8
                    else:
                        wt = (wt * (256 - fy)) >> 8
                    i = (py + (j >> 1)) * 128 + px + (j & 1)
                    p = fb[i]
                    vr = (p & 255) + ((ar * wt) >> 8)
                    vg = ((p >> 8) & 255) + ((ag * wt) >> 8)
                    vb = ((p >> 16) & 255) + ((ab * wt) >> 8)
                    if vr > 255:
                        vr = 255
                    if vg > 255:
                        vg = 255
                    if vb > 255:
                        vb = 255
                    fb[i] = vr | (vg << 8) | (vb << 16) | -16777216
                    j += 1
        k += 1


def boost(rgb):
    # a colour as the glass shows it with the moon behind: most of the way up to full
    # brightness, so a dim colour (purple, green) still glows
    m = max(rgb)
    if m == 0:
        return CLEAR
    k = 256 + (65280 // m - 256) * 3 // 5
    return (min(255, rgb[0] * k >> 8), min(255, rgb[1] * k >> 8), min(255, rgb[2] * k >> 8))


def fill(ctx):
    # the panes from the recent colours, oldest first round the ring, so the newest is in the
    # latest pane; any left over stay plain glass
    global nxt, lit
    for i in range(NP):
        OLD[i] = NEW[i] = CLEAR
        AT[i] = t - FADE_MS
    n = min(len(ctx.hist), NP)
    for k in range(n):
        OLD[ORDER[k]] = NEW[ORDER[k]] = boost(ctx.hist[n - 1 - k])
    nxt = n % NP
    lit = n


def news(ctx, jump):
    # a new colour fades into the next pane in the ring
    global nxt, lit
    if jump != 1 or lit < min(len(ctx.hist), NP) - 1:
        fill(ctx)  # missed some while away, or the first real reading
        return
    p = ORDER[nxt]
    OLD[p] = now(p)
    NEW[p] = boost(ctx.target)
    AT[p] = t
    nxt = (nxt + 1) % NP
    lit = min(NP, lit + 1)


def now(p):
    e = t - AT[p]
    if e >= FADE_MS:
        return NEW[p]
    k = e * 256 // FADE_MS
    return C.blend(OLD[p], NEW[p], k * k * (768 - 2 * k) >> 16)


def start(ctx, name):
    global DATA, seen
    if DATA is None:
        DATA = bytearray(A.DATA_BYTES)
        with C.open_bin(C.DIR + "/stained_data.bin") as f:
            f.readinto(DATA)
        bx, by, bw, bh = A.MOTES
        for k in range(NM):
            o = k * 5
            MOTE[o] = (bx << 8) + random.getrandbits(16) % (bw << 8)
            MOTE[o + 1] = (by << 8) + random.getrandbits(16) % (bh << 8)
            MOTE[o + 2] = random.getrandbits(9) - 256
            MOTE[o + 3] = random.getrandbits(8) - 96
            MOTE[o + 4] = random.getrandbits(16)
    fill(ctx)
    seen = ctx.serial


def frame(ctx, fb, dt):
    global t, seen
    t += dt
    if ctx.serial != seen:
        news(ctx, ctx.serial - seen)
        seen = ctx.serial
    C.backdrop("stained", ctx.rgb)
    fb[:] = C.BG
    # clouds passing the moon: its light swells and dims, slowly
    c = 0.5 + 0.32 * math.sin(t / 11000.0) + 0.18 * math.sin(t / 4300.0 + 1.3)
    lv = int(256 * (0.5 + 0.5 * c))
    for i in range(NP):
        rgb = now(i)
        m = lv * BRIGHT[i] >> 8
        e = t - AT[i]
        if e < FADE_MS:
            m = m * (256 + SIN[(e * 128 // FADE_MS) & 255] * 5 // 8) >> 8  # it brightens as it comes
        runs(fb, DATA, PAT[i], PY[i], PH[i], rgb[0] * m >> 8, rgb[1] * m >> 8, rgb[2] * m >> 8, HOT)
        q = C.lighten(rgb, 130)
        COLW[i] = (q[0] * m >> 8) | ((q[1] * m >> 8) << 8) | ((q[2] * m >> 8) << 16)
    bx, by, bw, bh = A.MOTES
    motes(fb, MOTE, NM, dt, DATA, COLW, SIN, bx, by, bw, bh)
    # the candles: their light round about, and each flame, wavering
    rgb = ctx.rgb
    q = C.lighten(rgb, 120)
    K = C.K
    tot = 0
    for k, (x, y) in enumerate(A.FLAMES):
        s = 150 + int(52 * math.sin(t / 173.0 + k * 1.7) + 30 * math.sin(t / 61.0 + k * 2.9))
        tot += s
        K.glow(fb, HALO, 7, x, y, q[0] * s >> 8, q[1] * s >> 8, q[2] * s >> 8)
    s = tot // len(A.FLAMES)
    cy, ch, cat = A.CANDLE
    runs(fb, DATA, cat, cy, ch, rgb[0] * s >> 8, rgb[1] * s >> 8, rgb[2] * s >> 8, 0)
