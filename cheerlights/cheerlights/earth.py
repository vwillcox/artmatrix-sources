# Earth: the Earth from space at night, slowly turning, its cities lit in the CheerLights
# colour, the colour people all over the world set. North is tipped towards us; a thin
# crescent on the left is in daylight, and as the Earth turns, the cities carried out of it
# into the night light up at dusk. A new colour spreads across the cities as a widening
# circle from a bright city on this side of the world.
#
# The backdrop (space, stars, the dark ball, the atmosphere) is a Blender render. The
# surface is two maps of the world (NASA's Blue Marble by day, Black Marble at night) that
# the board turns under tables of where each pixel of the disc looks on the globe and how
# much daylight and darkness it has: tools/earth3d.py and tools/art_earth.py.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/earthart")

NPX = A.NPX
LAND = bytearray(A.NV * 512)  # the daytime surface, as DAYPAL indexes
CITY = bytearray(A.NV * 512)  # the lights at night
U = bytearray(NPX * 2)  # each disc pixel's longitude on the maps, 1/128 column
V = bytearray(NPX)  # its row
DAY = bytearray(NPX)
NIGHT = bytearray(NPX)
X0 = bytearray(128)  # each row's first disc pixel
NX = bytearray(128)  # and how many
DAYPAL = bytearray(1024)
ROW = array("i", [0] * 128)  # the disc pixel number each row starts at
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
PAR = array("i", [0] * 16)

TURN_MS = const(131072)  # once round in 2 min 11 s: 65536 steps of rotation, one per 2 ms
SWEEP_MS = const(1500)
BAND = const(12)  # px: the width of the sweep's edge

loaded = False
t = 0  # ms into the turn
seen = -1
cur = (0, 0, 0)  # the lights' colour
new = (0, 0, 0)  # the colour sweeping in
sweep = -1  # ms into a sweep, or -1
scx = scy = 0  # where it started
reach = 0  # how far it goes


@micropython.viper
def disc(fb: ptr32, x0s: ptr8, nxs: ptr8, uu: ptr16, vv: ptr8, dy8: ptr8, nt8: ptr8, land: ptr8, city: ptr8,
         pal: ptr32, sn: ptr32, par: ptr32):
    # adds the turning surface to the backdrop in fb, over the disc's pixels only: the day
    # map where daylight falls (and faintly by moonlight), and the city lights where it is
    # dark, in the colour, the brightest lifted towards white. The maps slide smoothly:
    # each pixel mixes the two columns either side of where it looks. par: rotation, old
    # colour r g b, new colour r g b, sweeping, the sweep's centre x y, its edge's inner
    # and outer radius squared, 65536 / their difference, and the twinkle's clock.
    rot = par[0]
    r0 = par[1]
    g0 = par[2]
    b0 = par[3]
    r1 = par[4]
    g1 = par[5]
    b1 = par[6]
    sw = par[7]
    cx = par[8]
    cy = par[9]
    rin2 = par[10]
    rout2 = par[11]
    inv = par[12]
    tick = par[13]
    k = 0
    y = 0
    while y < 128:
        n = nxs[y]
        if n:
            x = x0s[y]
            i = (y << 7) + x
            e = i + n
            ddy = y - cy
            dy2 = ddy * ddy
            while i < e:
                q = fb[i]
                cr = q & 255
                cg = (q >> 8) & 255
                cb = (q >> 16) & 255
                u = (uu[k] + rot) & 0xFFFF
                f = u & 127
                h = 128 - f
                u = u >> 7
                row = vv[k] << 9
                t0 = row + u
                t1 = row + ((u + 1) & 511)
                d = dy8[k]
                if d:
                    a = pal[land[t0]]
                    if d > 40:
                        b = pal[land[t1]]
                        rb = (((a & 0xff00ff) * h + (b & 0xff00ff) * f) >> 7) & 0xff00ff
                        gg = (((a & 0xff00) * h + (b & 0xff00) * f) >> 7) & 0xff00
                    else:
                        rb = a & 0xff00ff
                        gg = a & 0xff00
                    rb = ((rb * d) >> 8) & 0xff00ff
                    gg = ((gg * d) >> 8) & 0xff00
                    cr += rb & 255
                    cg += gg >> 8
                    cb += rb >> 16
                nt = nt8[k]
                if nt:
                    v = (((city[t0] * h + city[t1] * f) >> 7) * nt) >> 8
                    lr = r0
                    lg = g0
                    lb = b0
                    ring = 0
                    if sw:
                        dx = x - cx
                        d2 = dx * dx + dy2
                        if d2 < rout2:
                            if d2 <= rin2:
                                lr = r1
                                lg = g1
                                lb = b1
                            else:
                                m = ((rout2 - d2) * inv) >> 8
                                lr = r0 + (((r1 - r0) * m) >> 8)
                                lg = g0 + (((g1 - g0) * m) >> 8)
                                lb = b0 + (((b1 - b0) * m) >> 8)
                                ring = m + m - 256
                                if ring < 0:
                                    ring = 0 - ring
                                ring = 256 - ring
                    if v:
                        # a slow, faint twinkle, each pixel to its own time
                        v = (v * (236 + ((sn[(((i * 40503) >> 7) + tick) & 255] * 20) >> 7))) >> 8
                    if ring:
                        # the edge of the sweep: its lights flare, and a faint ring shows
                        v = v + ((v * ring) >> 8) + ((ring * nt) >> 11)
                    if v:
                        if v > 255:
                            v = 255
                        pr = (lr * v) >> 8
                        pg = (lg * v) >> 8
                        pb = (lb * v) >> 8
                        if v > 120:
                            w = (v - 120) * 15 >> 3
                            pr += ((v - pr) * w) >> 8
                            pg += ((v - pg) * w) >> 8
                            pb += ((v - pb) * w) >> 8
                        cr += pr
                        cg += pg
                        cb += pb
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                i += 1
                k += 1
                x += 1
        y += 1


def load():
    global loaded
    with C.open_bin(C.DIR + "/earth_data.bin") as f:
        for buf in (LAND, CITY, U, V, DAY, NIGHT, X0, NX, DAYPAL):
            f.readinto(buf)
    k = 0
    for y in range(128):
        ROW[y] = k
        k += NX[y]
    loaded = True


def rotation():
    return (A.ROT0 - (t >> 1)) & 0xFFFF


def bright_city():
    # a bright city in the dark on this side of the world, from a few dozen tries
    rot = rotation()
    best = 0
    bx, by = A.CENTRE
    for _ in range(60):
        y = A.CENTRE[1] - A.RADIUS + random.getrandbits(7) % (2 * A.RADIUS)
        n = NX[y]
        if not n:
            continue
        dx = random.getrandbits(7) % n
        k = ROW[y] + dx
        u = (((U[2 * k] | U[2 * k + 1] << 8) + rot) & 0xFFFF) >> 7
        s = CITY[(V[k] << 9) + u] * NIGHT[k]
        if s > best:
            best, bx, by = s, X0[y] + dx, y
    return bx, by


def start(ctx, name):
    global seen, cur, sweep
    if not loaded:
        load()
    cur = ctx.target
    seen = ctx.serial
    sweep = -1


def frame(ctx, fb, dt):
    global t, seen, cur, new, sweep, scx, scy, reach
    t = (t + dt) % TURN_MS
    if ctx.serial != seen:
        seen = ctx.serial
        if sweep >= 0:
            cur = new  # a colour while one is still spreading: start again from it
        new = ctx.target
        scx, scy = bright_city()
        reach = int(math.sqrt((scx - A.CENTRE[0]) ** 2 + (scy - A.CENTRE[1]) ** 2)) + A.RADIUS + BAND + 2
        sweep = 0
    C.backdrop("earth", ctx.rgb)
    fb[:] = C.BG
    P = PAR
    P[0] = rotation()
    P[1], P[2], P[3] = cur
    if sweep >= 0:
        sweep += dt
        if sweep >= SWEEP_MS:
            sweep = -1
            cur = new
            P[1], P[2], P[3] = cur
    if sweep >= 0:
        e = sweep / SWEEP_MS
        r = int(reach * (1 - (1 - e) * (1 - e) * 0.6 - 0.4 * (1 - e)))  # quick, easing off
        rin = max(0, r - BAND)
        P[4], P[5], P[6] = new
        P[7] = 1
        P[8], P[9] = scx, scy
        P[10] = rin * rin
        P[11] = r * r
        P[12] = 65536 // max(1, r * r - rin * rin)
    else:
        P[7] = 0
    P[13] = (t >> 4) & 255
    disc(fb, X0, NX, U, V, DAY, NIGHT, LAND, CITY, DAYPAL, SIN, P)
