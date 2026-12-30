# New Year Countdown: the drawing, in viper. Most of it is CheerLights Scenes' own (kern.py
# and fireworks.py); neon() and tint() are this plugin's.
#
# Pixels are framebuffer words, r | g << 8 | b << 16 | 255 << 24 (signed), 128 x 128.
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
def sparks(work: ptr32, n: int, px: ptr32, py: ptr32, vx: ptr32, vy: ptr32, life: ptr32, pw: ptr32, dt: int):
    # moves every live spark (gravity, air) and adds it to the light in the sky
    g = (28 * 256 * dt) // 1000
    drag = 1024 - dt
    k = 0
    while k < n:
        l = life[k]
        if l > 0:
            l -= dt
            life[k] = l
            v = vx[k] * drag >> 10
            vx[k] = v
            x = px[k] + (v * dt) // 1000
            px[k] = x
            v = (vy[k] * drag >> 10) + g
            vy[k] = v
            y = py[k] + (v * dt) // 1000
            py[k] = y
            xx = x >> 8
            yy = y >> 8
            if l > 0 and xx >= 0 and xx < 128 and yy >= 0 and yy < 128:
                a = l >> 2
                if a > 256:
                    a = 256
                w = pw[k]
                i = yy * 128 + xx
                q = work[i]
                cr = (q & 255) + (((w & 255) * a) >> 8)
                cg = ((q >> 8) & 255) + ((((w >> 8) & 255) * a) >> 8)
                cb = ((q >> 16) & 255) + ((((w >> 16) & 255) * a) >> 8)
                if cr > 255:
                    cr = 255
                if cg > 255:
                    cg = 255
                if cb > 255:
                    cb = 255
                work[i] = cr | (cg << 8) | (cb << 16)
        k += 1


@micropython.viper
def show(fb: ptr32, bg: ptr32, work: ptr32, mask: ptr8, keep: int, fr: int, fg: int, fbl: int):
    # the city, with the sky's light (sparks and their fading trails) where the sky shows,
    # and the sky's flash; the light fades to keep/256 for the next frame
    i = 0
    while i < 16384:
        m = mask[i]
        p = bg[i]
        if m:
            w = work[i]
            if w:
                rb = (((w & 0xff00ff) * keep) >> 8) & 0xff00ff
                gg = (((w & 0xff00) * keep) >> 8) & 0xff00
                work[i] = rb | gg
            cr = (p & 255) + (((w & 255) + fr) * m >> 8)
            cg = ((p >> 8) & 255) + ((((w >> 8) & 255) + fg) * m >> 8)
            cb = ((p >> 16) & 255) + ((((w >> 16) & 255) + fbl) * m >> 8)
            if cr > 255:
                cr = 255
            if cg > 255:
                cg = 255
            if cb > 255:
                cb = 255
            p = cr | (cg << 8) | (cb << 16) | -16777216
        fb[i] = p
        i += 1


@micropython.viper
def tint(lut: ptr32, core: ptr8, halo: ptr8, r: int, g: int, b: int):
    # the neon's light by distance from the middle of the tube: white-hot core, coloured halo
    i = 0
    while i < 256:
        c = core[i]
        h = halo[i]
        cr = ((r * h) >> 8) + c
        cg = ((g * h) >> 8) + c
        cb = ((b * h) >> 8) + c
        if cr > 255:
            cr = 255
        if cg > 255:
            cg = 255
        if cb > 255:
            cb = 255
        lut[i] = cr | (cg << 8) | (cb << 16)
        i += 1


@micropython.viper
def neon(fb: ptr32, sdf: ptr8, at: int, cx: int, cy: int, scale: int, lut: ptr32, hide: ptr8):
    # one neon digit centred on cx, cy (1/256 px) at scale/256: sdf holds 40 x 56 distances
    # from the tube (0..255 is 0..16 px), read between its points so any size is smooth.
    # hide darkens what is behind, so the digit reads over fireworks
    step = 65536 // scale
    x0 = (cx - 20 * scale) >> 8
    y0 = (cy - 28 * scale) >> 8
    x1 = ((cx + 20 * scale) >> 8) + 1
    y1 = ((cy + 28 * scale) >> 8) + 1
    if x0 < 0:
        x0 = 0
    if y0 < 0:
        y0 = 0
    if x1 > 128:
        x1 = 128
    if y1 > 128:
        y1 = 128
    u0 = (((x0 << 8) - cx) * step >> 8) + 20 * 256
    v = (((y0 << 8) - cy) * step >> 8) + 28 * 256
    y = y0
    while y < y1:
        if v >= 0 and v < 55 * 256:
            row = at + (v >> 8) * 40
            fv = v & 255
            u = u0
            i = y * 128 + x0
            end = y * 128 + x1
            while i < end:
                if u >= 0 and u < 39 * 256:
                    k = row + (u >> 8)
                    fu = u & 255
                    a = sdf[k] * (256 - fu) + sdf[k + 1] * fu
                    b = sdf[k + 40] * (256 - fu) + sdf[k + 41] * fu
                    d = (a * (256 - fv) + b * fv) >> 16
                    w = lut[d]
                    q = 256 - hide[d]
                    if w or q < 256:
                        p = fb[i]
                        cr = (((p & 255) * q) >> 8) + (w & 255)
                        cg = ((((p >> 8) & 255) * q) >> 8) + ((w >> 8) & 255)
                        cb = ((((p >> 16) & 255) * q) >> 8) + ((w >> 16) & 255)
                        if cr > 255:
                            cr = 255
                        if cg > 255:
                            cg = 255
                        if cb > 255:
                            cb = 255
                        fb[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
                u += step
                i += 1
        v += step
        y += 1


@micropython.viper
def inks(lut: ptr32, r: int, g: int, b: int, r2: int, g2: int, b2: int):
    # a shell's light, by its rendered bytes: 0-127 how bright in the first colour, 128-255 in
    # the second. The brightest go white
    i = 0
    while i < 128:
        k = i * 3
        if k > 256:
            k = 256
        w = 0
        if i > 88:
            w = (i - 88) * 5
        j = 0
        while j < 2:
            if j:
                cr = r2
                cg = g2
                cb = b2
            else:
                cr = r
                cg = g
                cb = b
            cr = ((cr * k) >> 8) + w
            cg = ((cg * k) >> 8) + w
            cb = ((cb * k) >> 8) + w
            if cr > 255:
                cr = 255
            if cg > 255:
                cg = 255
            if cb > 255:
                cb = 255
            lut[i + (j << 7)] = cr | (cg << 8) | (cb << 16)
            j += 1
        i += 1


@micropython.viper
def shell(fb: ptr32, sky: ptr8, data: ptr8, at: int, end: int, x0: int, y0: int, flip: int, lut: ptr32):
    # adds one frame of a rendered shell (tools/pack_shells.py) where the sky shows: runs of
    # x, y, count, then that many bytes. flip mirrors it
    while at < end:
        x = data[at]
        y = y0 + data[at + 1]
        n = data[at + 2]
        at += 3
        if y < 0 or y > 127:
            at += n
        else:
            step = 1
            x += x0
            if flip:
                x = x0 + x0 + 95 - x
                step = -1
            stop = at + n
            row = y * 128
            while at < stop:
                if x >= 0 and x < 128:
                    i = row + x
                    if sky[i] > 127:
                        w = lut[data[at]]
                        p = fb[i]
                        cr = (p & 255) + (w & 255)
                        cg = ((p >> 8) & 255) + ((w >> 8) & 255)
                        cb = ((p >> 16) & 255) + ((w >> 16) & 255)
                        if cr > 255:
                            cr = 255
                        if cg > 255:
                            cg = 255
                        if cb > 255:
                            cb = 255
                        fb[i] = cr | (cg << 8) | (cb << 16) | OPAQUE
                x += step
                at += 1
