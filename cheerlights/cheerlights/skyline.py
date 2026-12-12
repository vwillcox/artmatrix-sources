# CheerLights Scenes: a city skyline across a wide river at night, modelled and lit in
# Blender (tools/skyline3d.py, tools/art_skyline.py). The tallest tower, a stepped stone
# landmark with a lantern and a spire, is floodlit in the CheerLights colour, the way real
# landmarks light up in a chosen colour. Three other towers' crowns glow in the colours
# before it, and each new colour passes down the line. The river reflects it all, and the
# reflections shimmer; red warning lights blink on the highest roofs, and now and then a
# river boat goes by.
import math
import random
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/skylineart")

Y0 = A.WATER_Y  # the river's first row
NR = 128 - Y0
GLIDE_MS = const(1600)  # a crown changing colour
STAGGER_MS = const(500)  # one after another, after the landmark
BOAT_SPEED = const(620)  # 1/256 px a second: about 2.4 px a second
REFL = 110  # a boat's reflection: its light and cover, /256

SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
P1 = array("i", [0] * NR)  # each river row's two ripples: phase and size (1/256 px)
P2 = array("i", [0] * NR)
A1 = array("i", [0] * NR)
A2 = array("i", [0] * NR)
CROWN = [array("i", [c[0][0], c[0][1], c[0][2], c[0][3], c[0][4], c[1][0], c[1][1], c[1][2], c[1][3], c[1][4]])
         for c in A.CROWNS]
HALO = C.soft(2, 1.4, 255)
LV = array("i", [0] * len(A.WARN))  # each warning light's brightness this frame
DATA = None  # the crowns' and the boat's sprites, from skyline_data.bin, loaded on first start

FROM = [None, None, None]  # each crown's colour gliding from, to, and when it starts
TO = [None, None, None]
AT = [0, 0, 0]
t = 0
seen = -1
boat_x = 0  # the boat's left edge, 1/256 px, its heading (0: none out) and the wait for the next
boat_dir = 0
boat_wait = 0


@micropython.viper
def ripple(fb: ptr32, y0: int, sn: ptr32, p1: ptr32, p2: ptr32, a1: ptr32, a2: ptr32, o1: int, o2: int):
    # the river's rows y0..127, each moved sideways by its own sum of two travelling waves
    # (1/256 px, blending the two pixels it falls between): the reflections shimmer. In
    # place: a row read from the right is done left to right, one read from the left the
    # other way, so nothing is read after it has been written.
    y = y0
    while y < 128:
        j = y - y0
        s = (sn[(p1[j] + o1) & 255] * a1[j] + sn[(p2[j] + o2) & 255] * a2[j]) >> 7
        ix = s >> 8
        f = s & 255
        g = 256 - f
        base = y * 128
        if ix >= 0:
            x = 0
            end = 127 - ix
            while x < end:
                i = base + x + ix
                p = fb[i]
                q = fb[i + 1]
                rb = (((p & 0xff00ff) * g + (q & 0xff00ff) * f) >> 8) & 0xff00ff
                gg = (((p & 0xff00) * g + (q & 0xff00) * f) >> 8) & 0xff00
                fb[base + x] = rb | gg | -16777216
                x += 1
            p = fb[base + 127]
            while x < 128:  # the right edge, repeated
                fb[base + x] = p
                x += 1
        else:
            x = 127
            while x >= 0 - ix:
                i = base + x + ix
                p = fb[i]
                q = fb[i + 1]
                rb = (((p & 0xff00ff) * g + (q & 0xff00ff) * f) >> 8) & 0xff00ff
                gg = (((p & 0xff00) * g + (q & 0xff00) * f) >> 8) & 0xff00
                fb[base + x] = rb | gg | -16777216
                x -= 1
            p = fb[base]
            while x >= 0:  # the left edge, repeated
                fb[base + x] = p
                x -= 1
        y += 1


@micropython.viper
def shine(fb: ptr32, spr: ptr8, at: int, w: int, h: int, x0: int, y0: int, c: int, hot: int):
    # adds a crown's light: spr[at:] holds w x h strengths 0..255 placed at x0, y0; c is its
    # colour (r | g << 8 | b << 16) already scaled by how bright it is, and hot (0..256) how
    # far the brightest of it goes towards white
    r = c & 255
    g = (c >> 8) & 255
    b = (c >> 16) & 255
    sy = 0
    while sy < h:
        y = y0 + sy
        if y >= 0 and y < 128:
            k = at + sy * w
            row = y * 128
            sx = 0
            while sx < w:
                v = spr[k + sx]
                x = x0 + sx
                if v and x >= 0 and x < 128:
                    i = row + x
                    p = fb[i]
                    e = 0
                    if v > 200:
                        e = ((v - 200) * hot) >> 8
                    cr = (p & 255) + ((v * r) >> 8) + e
                    cg = ((p >> 8) & 255) + ((v * g) >> 8) + e
                    cb = ((p >> 16) & 255) + ((v * b) >> 8) + e
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    fb[i] = cr | (cg << 8) | (cb << 16) | -16777216
                sx += 1
        sy += 1


@micropython.viper
def ship(fb: ptr32, spr: ptr8, at: int, w: int, h: int, x0: int, f: int, y0: int, flip: int, wl: int, k: int, ka: int):
    # lays the boat over fb: spr[at:] holds w x h pixels, r, g, b premultiplied and cover;
    # its left edge at x0 + f/256, facing left if flip. With wl > 0 it is the reflection
    # instead, upside down under the waterline row wl, its light k/256 and cover ka/256.
    g = 256 - f
    sy = 0
    while sy < h:
        y = y0 + sy
        if wl > 0:
            y = wl + wl - 1 - y
        if y >= 0 and y < 128:
            row = y * 128
            sx = 0
            while sx <= w:
                x = x0 + sx
                if x >= 0 and x < 128:
                    r = 0
                    gr = 0
                    b = 0
                    a = 0
                    if sx < w:
                        c = sx
                        if flip:
                            c = w - 1 - sx
                        o = at + ((sy * w + c) << 2)
                        r = spr[o] * g
                        gr = spr[o + 1] * g
                        b = spr[o + 2] * g
                        a = spr[o + 3] * g
                    if sx > 0:
                        c = sx - 1
                        if flip:
                            c = w - sx
                        o = at + ((sy * w + c) << 2)
                        r += spr[o] * f
                        gr += spr[o + 1] * f
                        b += spr[o + 2] * f
                        a += spr[o + 3] * f
                    if a:
                        r = (r * k) >> 16
                        gr = (gr * k) >> 16
                        b = (b * k) >> 16
                        a = (a * ka) >> 16
                        i = row + x
                        p = fb[i]
                        q = 256 - a
                        cr = r + (((p & 255) * q) >> 8)
                        cg = gr + ((((p >> 8) & 255) * q) >> 8)
                        cb = b + ((((p >> 16) & 255) * q) >> 8)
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
    global DATA, boat_wait
    DATA = bytearray(A.DATA_BYTES)
    with C.open_bin(C.DIR + "/skyline_data.bin") as f:
        f.readinto(DATA)
    # ripples: the river's rows run from the far bank (near the horizon, far away, waves
    # small and close together on screen) to the near water (big, slow)
    for j in range(NR):
        d = Y0 + j - A.HORIZON + 0.5
        P1[j] = int(2600 / d + j * 5) & 255
        P2[j] = int(6100 / d + j * 11) & 255
        A1[j] = int(18 + d * 4.2)
        A2[j] = int(8 + d * 2.2)
    boat_wait = 6000 + random.getrandbits(15)


def boost(rgb):
    # a colour as a lit crown shows it: most of the way up to full brightness, so a dim
    # colour (purple, green) still glows
    m = max(rgb)
    if m == 0:
        return rgb
    k = 256 + (65280 // m - 256) * 3 // 5
    return (min(255, rgb[0] * k >> 8), min(255, rgb[1] * k >> 8), min(255, rgb[2] * k >> 8))


def wanted(ctx, k):
    h = ctx.hist
    return boost(h[min(k + 1, len(h) - 1)])


def showing(k):
    a, b = FROM[k], TO[k]
    e = t - AT[k]
    if e >= GLIDE_MS or a is None:
        return b
    if e <= 0:
        return a
    return C.blend(a, b, e * 256 // GLIDE_MS)


def crowns(ctx, glide):
    # the crowns take the colours before the newest, crown 0 the one just before
    for k in range(3):
        want = wanted(ctx, k)
        if glide:
            FROM[k] = showing(k)
            AT[k] = t + 300 + k * STAGGER_MS
        else:
            FROM[k] = want
            AT[k] = t
        TO[k] = want


def start(ctx, name):
    global seen
    if DATA is None:
        load()
    crowns(ctx, False)
    seen = ctx.serial


def boat(dt):
    # now and then a boat goes by, one way or the other
    global boat_x, boat_dir, boat_wait
    w = A.BOAT[2]
    if boat_dir == 0:
        boat_wait -= dt
        if boat_wait <= 0:
            boat_dir = 1 if random.getrandbits(1) else -1
            boat_x = (-w - 1) << 8 if boat_dir > 0 else 129 << 8
        return
    boat_x += boat_dir * BOAT_SPEED * dt // 1000
    if (boat_dir > 0 and boat_x > (129 << 8)) or (boat_dir < 0 and boat_x < (-w - 1) << 8):
        boat_dir = 0
        boat_wait = 40000 + random.getrandbits(16)


def frame(ctx, fb, dt):
    global t, seen
    t += dt
    if ctx.serial != seen:
        crowns(ctx, True)
        seen = ctx.serial
    elif ctx.back:
        crowns(ctx, False)
    boat(dt)
    C.backdrop("skyline", ctx.rgb)
    fb[:] = C.BG
    K = C.K
    for k in range(3):
        rgb = showing(k)
        cw = (rgb[0] * 225 >> 8) | ((rgb[1] * 225 >> 8) << 8) | ((rgb[2] * 225 >> 8) << 16)
        c = CROWN[k]
        shine(fb, DATA, c[4], c[2], c[3], c[0], c[1], cw, 200)
        shine(fb, DATA, c[9], c[7], c[8], c[5], c[6], cw, 120)
    # warning lights, each flashing on its own beat, and their reflections
    for i, w in enumerate(A.WARN):
        e = (t + i * 677) % (1500 + i * 70)
        v = e * 2 if e < 120 else 255 if e < 520 else max(0, 255 - (e - 520) * 2) if e < 650 else 0
        LV[i] = v
        if v and w[3] < 130:
            K.glow(fb, HALO, 5, w[2], w[3], v * 90 >> 8, v * 6 >> 8, v * 4 >> 8)
    bt = A.BOAT
    bx = boat_x >> 8
    if boat_dir:
        ship(fb, DATA, bt[4], bt[2], bt[3], bx, boat_x & 255, bt[1], 1 if boat_dir < 0 else 0, bt[5], REFL, 150)
    ripple(fb, Y0, SIN, P1, P2, A1, A2, (t % 2300) * 256 // 2300, -((t % 1450) * 256 // 1450))
    for i, w in enumerate(A.WARN):
        v = LV[i]
        if v:
            K.glow(fb, HALO, 5, w[0], w[1], v, v * 14 >> 8, v * 8 >> 8)
    if boat_dir:
        ship(fb, DATA, bt[4], bt[2], bt[3], bx, boat_x & 255, bt[1], 1 if boat_dir < 0 else 0, 0, 256, 256)
