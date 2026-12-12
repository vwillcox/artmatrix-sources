# CheerLights Scenes: a glass bauble. A close-up of one big bauble of deep glass in the
# CheerLights colour, hanging from a fir branch by its gold cap and a ribbon, slowly turning
# on its thread. Snowflakes, stars and a glitter band painted on it turn with it, the glitter
# glinting as it passes the light; the glass reflects the room, a window and the fire. Behind
# it the tree's fairy lights are big soft discs out of focus, in the recent colours. A new
# colour: the glass glides to it, the highlight flashes softly and the fairy lights take on
# the new set one by one.
#
# Made in Blender by tools/bauble3d.py: the backdrop, and the bauble in parts (its shading in
# white, its reflections in black glass), which the board puts back together over the turning
# decoration, the way the earth scene turns its maps. See tools/art_bauble.py.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
K = C.K
A = __import__(DIR + "/baubleart")

NPX = A.NPX
MAP = const(32768)  # 256 x 128
TURN_MS = const(36000)  # once round
FLASH_MS = const(1100)
GLINT_MS = const(520)
GLIDE_MS = 900  # a fairy light changing colour
BAKE_MS = 250  # the fairy lights are drawn into the backdrop's copy this often (they breathe slowly)

PAINT = bytearray(MAP)
ACC = bytearray(MAP)
GLIT = bytearray(MAP)
U = bytearray(NPX * 2)
V = bytearray(NPX)
SH = bytearray(NPX)
CV = bytearray(NPX)
GL = bytearray(NPX)
RI = bytearray(NPX)
X0 = bytearray(128)
NX = bytearray(128)
RPAL = bytearray(1024)
BOK = [bytearray(n * n) for _x, _y, n in A.BOKEH]
PAR = array("i", [0] * 8)
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
STAR = bytearray(81)  # a four-pointed glint, 9 x 9
NB = len(A.BOKEH)
B_COL = [[0, 0, 0] for _ in range(NB)]  # each fairy light's colour now
B_FROM = [(0, 0, 0)] * NB
B_TO = [(0, 0, 0)] * NB
B_AT = [0] * NB  # ms into its change (< 0: waiting)
B_PH = [random.getrandbits(8) for _ in range(NB)]  # its slow breathing
B_SP = [3 + random.getrandbits(3) for _ in range(NB)]

loaded = False
seen = -1
t = 0
bt = 0  # the fairy lights' breathing clock, round every 32768 ms
flash = 0
accent = (230, 180, 90)
acc_to = accent
glint = 0  # ms left of the glint showing
gx = gy = 0
next_glint = 1500
baked = None  # the backdrop's colour when the fairy lights were last drawn into C.WORK
bake_t = 0


@micropython.viper
def ball(fb: ptr32, x0s: ptr8, nxs: ptr8, uu: ptr16, vv: ptr8, sh: ptr8, cv: ptr8, gl: ptr8, ri: ptr8,
         rpal: ptr32, paint: ptr8, acc: ptr8, glit: ptr8, par: ptr32):
    # the bauble over fb, pixel by pixel: the glass in the colour as lit (sh), the paint over
    # it in white and the accent colour from the maps turned by rot (each pixel mixes the two
    # columns either side of where it looks, so it turns smoothly), glitter flakes as bright
    # as the light there lets them glint (gl), then what the glass reflects (rpal[ri]). At the
    # bauble's edge, and where needles hide it, it covers fb only as much as cv says. par:
    # rot, colour r g b, accent r g b, glitter gain.
    rot = par[0]
    cr = par[1]
    cg = par[2]
    cb = par[3]
    ar = par[4]
    ag = par[5]
    ab = par[6]
    gk = par[7]
    k = 0
    y = 0
    while y < 128:
        n = nxs[y]
        if n:
            i = (y << 7) + x0s[y]
            e = i + n
            while i < e:
                a = cv[k]
                if a:
                    s = sh[k]
                    r = (cr * s) >> 8
                    g = (cg * s) >> 8
                    b = (cb * s) >> 8
                    u = (uu[k] + rot) & 0xFFFF
                    f = u & 255
                    h = 256 - f
                    c0 = u >> 8
                    row = vv[k] << 8
                    t0 = row + c0
                    t1 = row + ((c0 + 1) & 255)
                    p = paint[t0] * h + paint[t1] * f
                    if p:
                        p = p >> 8
                        w = (s * 238) >> 8
                        r += ((w - r) * p) >> 8
                        g += ((w - g) * p) >> 8
                        b += ((w + (s >> 4) - b) * p) >> 8
                    q = acc[t0] * h + acc[t1] * f
                    if q:
                        q = q >> 8
                        r += ((((ar * s) >> 8) - r) * q) >> 8
                        g += ((((ag * s) >> 8) - g) * q) >> 8
                        b += ((((ab * s) >> 8) - b) * q) >> 8
                    if f < 128:
                        v = glit[t0]
                    else:
                        v = glit[t1]
                    if v:
                        v = (v * gl[k] * gk) >> 16
                        r += v
                        g += v
                        b += v
                    w = rpal[ri[k]]
                    r += w & 255
                    g += (w >> 8) & 255
                    b += (w >> 16) & 255
                    if r > 255:
                        r = 255
                    if g > 255:
                        g = 255
                    if b > 255:
                        b = 255
                    if a < 255:
                        q = fb[i]
                        h = 256 - a
                        r = (r * a + (q & 255) * h) >> 8
                        g = (g * a + ((q >> 8) & 255) * h) >> 8
                        b = (b * a + ((q >> 16) & 255) * h) >> 8
                    fb[i] = r | (g << 8) | (b << 16) | -16777216
                i += 1
                k += 1
        y += 1


def load():
    global loaded
    with C.open_bin(C.DIR + "/bauble_data.bin") as f:
        for buf in (PAINT, ACC, GLIT, U, V, SH, CV, GL, RI, X0, NX, RPAL):
            f.readinto(buf)
        for buf in BOK:
            f.readinto(buf)
    for y in range(9):
        for x in range(9):
            dx, dy = abs(x - 4), abs(y - 4)
            v = 0
            if dx == 0 or dy == 0:
                v = (255, 190, 95, 38, 12)[dx + dy]
            elif dx == dy:
                v = (0, 90, 25, 0, 0)[dx]
            STAR[y * 9 + x] = v
    loaded = True


def pick_accent(ctx):
    # the colour before this one for the dots, or gold if there is none or it's too like this
    tg = ctx.target
    if len(ctx.hist) > 1:
        c = ctx.hist[1]
        if abs(c[0] - tg[0]) + abs(c[1] - tg[1]) + abs(c[2] - tg[2]) > 90:
            return c
    return (230, 180, 90)


def recolour(ctx, now):
    # each fairy light to one of the recent colours, one after another
    hist = ctx.hist
    for j in range(NB):
        c = hist[j % len(hist)]
        if now:
            B_COL[j][0], B_COL[j][1], B_COL[j][2] = c
            B_TO[j] = c
            B_AT[j] = GLIDE_MS
        elif c != B_TO[j]:
            B_FROM[j] = tuple(B_COL[j])
            B_TO[j] = c
            B_AT[j] = -150 * j - 250


def start(ctx, name):
    global seen, accent, acc_to
    if not loaded:
        load()
    seen = ctx.serial
    accent = acc_to = pick_accent(ctx)
    recolour(ctx, True)
    unbake()


def unbake():
    global baked
    baked = None  # C.WORK may hold another scene's


def frame(ctx, fb, dt):
    global seen, t, bt, flash, accent, acc_to, glint, gx, gy, next_glint, baked, bake_t
    t = (t + dt) % TURN_MS
    bt = (bt + dt) & 32767
    rot = (t << 13) // 4500  # t * 65536 // TURN_MS, kept to small ints
    if ctx.serial != seen:
        seen = ctx.serial
        flash = FLASH_MS
        acc_to = pick_accent(ctx)
        recolour(ctx, False)
    if ctx.back:
        unbake()
    C.backdrop("bauble", ctx.rgb)

    # the fairy lights, far behind: drawn over a copy of the backdrop, again only when the
    # backdrop or their colours change, or every BAKE_MS for their slow breathing
    moving = False
    for j in range(NB):
        at = B_AT[j]
        if at < GLIDE_MS:
            moving = True
            at += dt
            B_AT[j] = at
            if at > 0:
                m = min(256, at * 256 // GLIDE_MS)
                c = B_COL[j]
                f0, f1 = B_FROM[j], B_TO[j]
                c[0] = f0[0] + ((f1[0] - f0[0]) * m >> 8)
                c[1] = f0[1] + ((f1[1] - f0[1]) * m >> 8)
                c[2] = f0[2] + ((f1[2] - f0[2]) * m >> 8)
    bake_t += dt
    if moving or bake_t >= BAKE_MS or baked != C.lit:
        bake_t = 0
        baked = C.lit
        W = C.WORK
        W[:] = C.BG
        for j in range(NB):
            c = B_COL[j]
            br = 214 + (SIN[((bt * B_SP[j]) >> 7) + B_PH[j] & 255] * 42 >> 7)
            x, y, n = A.BOKEH[j]
            K.glow(W, BOK[j], n, x, y, c[0] * br >> 8, c[1] * br >> 8, c[2] * br >> 8)
    fb[:] = C.WORK

    # the bauble
    if accent != acc_to:
        accent = C.blend(accent, acc_to, min(256, 8 + dt * 256 // 700))
        if abs(accent[0] - acc_to[0]) + abs(accent[1] - acc_to[1]) + abs(accent[2] - acc_to[2]) < 6:
            accent = acc_to
    c = ctx.rgb
    P = PAR
    P[0] = rot
    P[1], P[2], P[3] = c
    P[4], P[5], P[6] = accent
    P[7] = 300
    ball(fb, X0, NX, U, V, SH, CV, GL, RI, RPAL, PAINT, ACC, GLIT, P)

    # now and then a glitter flake in the band flashes as it turns through the light
    next_glint -= dt
    if next_glint <= 0 and glint <= 0:
        next_glint = 700 + random.getrandbits(11)
        for _ in range(6):
            k, x, y = A.GLINTS[random.getrandbits(6) % len(A.GLINTS)]
            u = ((U[2 * k] | U[2 * k + 1] << 8) + rot) & 0xFFFF
            if GLIT[(V[k] << 8) + (u >> 8)] > 170:
                glint, gx, gy = GLINT_MS, x, y
                break
    if glint > 0:
        glint = max(0, glint - dt)
        e = GLINT_MS - glint
        v = e * 256 // 110 if e < 110 else glint * 256 // (GLINT_MS - 110)
        w = C.lighten(c, 190)
        K.glow(fb, STAR, 9, gx, gy, w[0] * v >> 8, w[1] * v >> 8, w[2] * v >> 8)

    # a new colour: the highlight flares softly
    if flash > 0:
        flash = max(0, flash - dt)
        e = FLASH_MS - flash
        v = e * 256 // 160 if e < 160 else flash * flash // ((FLASH_MS - 160) * (FLASH_MS - 160) >> 8)
        v = v * 220 >> 8
        hx, hy = A.HL
        K.glow(fb, C.soft(15, 2.2), 31, hx, hy, v, v * 31 >> 5, v * 29 >> 5)
