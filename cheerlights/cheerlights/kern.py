# CheerLights Scenes: the drawing every scene shares, in viper.
#
# Pixels are framebuffer words, r | g << 8 | b << 16 | 255 << 24 (signed), 128 x 128.
# Colours passed in as r, g, b are 0..255. Random numbers come from a 16-bit LCG kept in a
# one-word array, the same on the board and on a PC.
import micropython
from micropython import const

OPAQUE = const(-16777216)


@micropython.viper
def fill(fb: ptr32, word: int):
    i = 0
    while i < 16384:
        fb[i] = word
        i += 1


@micropython.viper
def compose(dst: ptr32, pal: ptr32, idx: ptr8, light: ptr8, r: int, g: int, b: int):
    # a scene's backdrop in the colour: its picture (palette pal, indexes idx) plus the
    # colour as strongly as its light plane says (lit windows, glowing snow, a lamp's halo)
    i = 0
    while i < 16384:
        p = pal[idx[i]]
        k = light[i]
        cr = (p & 255) + ((k * r) >> 8)
        cg = ((p >> 8) & 255) + ((k * g) >> 8)
        cb = ((p >> 16) & 255) + ((k * b) >> 8)
        if cr > 255:
            cr = 255
        if cg > 255:
            cg = 255
        if cb > 255:
            cb = 255
        dst[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
        i += 1


@micropython.viper
def glow(fb: ptr32, spr: ptr8, size: int, cx: int, cy: int, r: int, g: int, b: int):
    # adds a soft light centred on cx, cy: spr is size x size strengths 0..255, and r, g, b
    # the light's colour already scaled by how bright it is
    x0 = cx - (size >> 1)
    y0 = cy - (size >> 1)
    sy = 0
    if y0 < 0:
        sy = 0 - y0
    ey = size
    if y0 + ey > 128:
        ey = 128 - y0
    sx0 = 0
    if x0 < 0:
        sx0 = 0 - x0
    ex = size
    if x0 + ex > 128:
        ex = 128 - x0
    while sy < ey:
        row = (y0 + sy) * 128 + x0
        k = sy * size
        sx = sx0
        while sx < ex:
            v = spr[k + sx]
            if v:
                i = row + sx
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
                fb[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
            sx += 1
        sy += 1


@micropython.viper
def paint(fb: ptr32, spr: ptr8, w: int, h: int, x0: int, y0: int, r: int, g: int, b: int):
    # lays a shaded shape in the colour over fb (a bulb, a bauble, a present): spr holds two
    # bytes a pixel, cover 0..255 and shade, where shade 0..191 darkens the colour to black
    # and 192..255 lifts it towards white (a highlight)
    sy = 0
    while sy < h:
        y = y0 + sy
        if y >= 0 and y < 128:
            sx = 0
            while sx < w:
                x = x0 + sx
                k = (sy * w + sx) << 1
                a = spr[k]
                if a and x >= 0 and x < 128:
                    s = spr[k + 1]
                    if s < 192:
                        cr = (r * s * 341) >> 16
                        cg = (g * s * 341) >> 16
                        cb = (b * s * 341) >> 16
                    else:
                        t = (s - 192) << 2
                        cr = r + (((255 - r) * t) >> 8)
                        cg = g + (((255 - g) * t) >> 8)
                        cb = b + (((255 - b) * t) >> 8)
                    i = y * 128 + x
                    if a < 255:
                        p = fb[i]
                        q = 256 - a
                        cr = (cr * a + (p & 255) * q) >> 8
                        cg = (cg * a + ((p >> 8) & 255) * q) >> 8
                        cb = (cb * a + ((p >> 16) & 255) * q) >> 8
                    fb[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
                sx += 1
        sy += 1


@micropython.viper
def mix(fb: ptr32, src: ptr32, a: int):
    # fb becomes src by a/256 (0 keeps fb, 256 is all src): fading between frames
    k = 256 - a
    i = 0
    while i < 16384:
        p = fb[i]
        q = src[i]
        rb = ((((p & 0xff00ff) * k) + ((q & 0xff00ff) * a)) >> 8) & 0xff00ff
        gg = ((((p & 0xff00) * k) + ((q & 0xff00) * a)) >> 8) & 0xff00
        fb[i] = rb | gg | OPAQUE
        i += 1


@micropython.viper
def dim(fb: ptr32, y0: int, y1: int, k: int):
    # rows y0..y1-1 darkened to k/256
    i = y0 * 128
    end = y1 * 128
    while i < end:
        p = fb[i]
        rb = (((p & 0xff00ff) * k) >> 8) & 0xff00ff
        gg = (((p & 0xff00) * k) >> 8) & 0xff00
        fb[i] = rb | gg | OPAQUE
        i += 1


@micropython.viper
def glyph(fb: ptr32, font: ptr8, at: int, x0: int, y0: int, s: int, word: int):
    # one 5 x 7 character (seven row bytes at font[at], high bit on the left), each dot s x s
    row = 0
    while row < 7:
        bits = font[at + row]
        col = 0
        while col < 5:
            if bits & (16 >> col):
                yy = y0 + row * s
                ye = yy + s
                while yy < ye:
                    if yy >= 0 and yy < 128:
                        xx = x0 + col * s
                        xe = xx + s
                        while xx < xe:
                            if xx >= 0 and xx < 128:
                                fb[yy * 128 + xx] = word
                            xx += 1
                    yy += 1
            col += 1
        row += 1


@micropython.viper
def ramp(pal: ptr32, at: int, n: int, w0: int, w1: int):
    # pal[at..at+n-1]: from colour w0 to w1, evenly (n > 1)
    r0 = w0 & 255
    g0 = (w0 >> 8) & 255
    b0 = (w0 >> 16) & 255
    dr = (w1 & 255) - r0
    dg = ((w1 >> 8) & 255) - g0
    db = ((w1 >> 16) & 255) - b0
    k = 0
    while k < n:
        f = (k << 8) // (n - 1)
        pal[at + k] = (r0 + ((dr * f) >> 8)) | ((g0 + ((dg * f) >> 8)) << 8) | ((b0 + ((db * f) >> 8)) << 16) | OPAQUE
        k += 1


@micropython.viper
def flakes(fb: ptr32, f: ptr32, n: int, sn: ptr32, dt: int, rng: ptr32):
    # gentle white snow over the whole screen, each flake spread over the pixels it overlaps.
    # f holds n flakes of 4 words: x, y (1/256 px), fall speed (1/256 px a second), phase;
    # sn is a 256-entry sine table (-127..127) and rng the LCG's one-word state. Start
    # each flake at a random x, y, speed (6 + 0..7) << 8 and phase.
    k = 0
    while k < n:
        o = k * 4
        y = f[o + 1] + (f[o + 2] * dt) // 1000
        ph = f[o + 3] + dt * 20
        f[o + 3] = ph
        x = f[o] + sn[(ph >> 8) & 255] * 3
        if y >= (124 << 8):
            x2 = (rng[0] * 25173 + 13849) & 0xffff
            rng[0] = x2
            f[o] = (x2 >> 4) << 3
            y = 0 - (((x2 >> 9) & 15) << 8)
        f[o + 1] = y
        py = y >> 8
        if py >= 0:
            px = (x >> 8) & 127
            fx = x & 255
            fy = y & 255
            j = 0
            while j < 4:
                dx = j & 1
                dy = j >> 1
                a = 256 - fx
                if dx:
                    a = fx
                if dy:
                    a = (a * fy) >> 8
                else:
                    a = (a * (256 - fy)) >> 8
                a = (a * 150) >> 8
                xx = (px + dx) & 127
                yy = py + dy
                if yy < 128:
                    i = yy * 128 + xx
                    q = fb[i]
                    cr = (q & 255) + a
                    cg = ((q >> 8) & 255) + a
                    cb = ((q >> 16) & 255) + a
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    fb[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
                j += 1
        k += 1


@micropython.viper
def add(fb: ptr32, spr: ptr8, w: int, h: int, x0: int, y0: int, r: int, g: int, b: int):
    # adds a light shaped by spr (w x h strengths 0..255, one byte a pixel) at x0, y0: r, g,
    # b is the light's colour already scaled by how bright it is. Clipped to the screen.
    sy = 0
    while sy < h:
        y = y0 + sy
        if y >= 0 and y < 128:
            row = sy * w
            sx = 0
            while sx < w:
                x = x0 + sx
                v = spr[row + sx]
                if v and x >= 0 and x < 128:
                    i = y * 128 + x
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
                    fb[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
                sx += 1
        sy += 1
