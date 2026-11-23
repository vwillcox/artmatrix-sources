# Stack Clock's drawing helpers (lines, fade and sparks from Vortex), in viper for speed: clipped lines, rings, single pixels and
# the phosphor afterglow. colours are framebuffer words (RGBA bytes, as signed ints)
from array import array


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


# p[22] and p[23] are the width and height the helpers clip to (as in Starlane's renderer)
params = array("i", [0] * 32)
params[22] = 128
params[23] = 128


def frame(w, h):
    params[22] = w
    params[23] = h


@micropython.viper
def line(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, ink: int):
    # one clipped line, for lasers, the HUD and rings
    W = p[22]
    xmax = W - 1
    ymax = p[23] - 1
    while True:
        c0 = 0
        if x0 < 0:
            c0 = 1
        elif x0 > xmax:
            c0 = 2
        if y0 < 0:
            c0 |= 4
        elif y0 > ymax:
            c0 |= 8
        c1 = 0
        if x1 < 0:
            c1 = 1
        elif x1 > xmax:
            c1 = 2
        if y1 < 0:
            c1 |= 4
        elif y1 > ymax:
            c1 |= 8
        if (c0 | c1) == 0:
            break
        if (c0 & c1) != 0:
            return
        c = c0
        if c == 0:
            c = c1
        if c & 1:
            y = y0 + (y1 - y0) * (0 - x0) // (x1 - x0)
            x = 0
        elif c & 2:
            y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
            x = xmax
        elif c & 4:
            x = x0 + (x1 - x0) * (0 - y0) // (y1 - y0)
            y = 0
        else:
            x = x0 + (x1 - x0) * (ymax - y0) // (y1 - y0)
            y = ymax
        if c == c0:
            x0 = x
            y0 = y
        else:
            x1 = x
            y1 = y
    dx = x1 - x0
    sx = 1
    if dx < 0:
        dx = 0 - dx
        sx = -1
    dy = y1 - y0
    sy = 1
    if dy < 0:
        dy = 0 - dy
        sy = -1
    dy = 0 - dy
    err = dx + dy
    while True:
        fb[y0 * W + x0] = ink
        if x0 == x1 and y0 == y1:
            break
        e2 = err * 2
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy



@micropython.viper
def fade(fb: ptr32, n: int, keep: int):
    # phosphor afterglow: every pixel's colour times keep/256
    i = 0
    while i < n:
        c = fb[i]
        if c & 0xFFFFFF:
            r = ((c & 0xFF) * keep) >> 8
            g = (((c >> 8) & 0xFF) * keep) >> 8
            b = (((c >> 16) & 0xFF) * keep) >> 8
            fb[i] = ((c >> 24) << 24) | (b << 16) | (g << 8) | r
        i += 1



@micropython.viper
def sparks(fb: ptr32, p: ptr32, ps: ptr32, dt_ms: int):
    # moves, fades and draws the sparks, dropping spent ones. ps: count, then for each:
    # x, y (x16 px), vx, vy (x16 px a second), ms left, colour (r | g << 8 | b << 16)
    W = p[22]
    H = p[23]
    n = ps[0]
    out = 0
    i = 0
    while i < n:
        b = 1 + i * 6
        life = ps[b + 4] - dt_ms
        if life > 0:
            vx = ps[b + 2]
            vy = ps[b + 3]
            x = ps[b] + vx * dt_ms // 1000
            y = ps[b + 1] + vy * dt_ms // 1000
            c = ps[b + 5]
            o = 1 + out * 6
            ps[o] = x
            ps[o + 1] = y
            ps[o + 2] = (vx * 246) >> 8
            ps[o + 3] = (vy * 246) >> 8
            ps[o + 4] = life
            ps[o + 5] = c
            out += 1
            k = life * 512 // 1000
            if k > 256:
                k = 256
            px = x >> 4
            py = y >> 4
            if px >= 0 and px < W and py >= 0 and py < H:
                r = ((c & 255) * k) >> 8
                g = (((c >> 8) & 255) * k) >> 8
                bb = (((c >> 16) & 255) * k) >> 8
                fb[py * W + px] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        i += 1
    ps[0] = out


@micropython.viper
def blocks(fb: ptr32, p: ptr32, bs: ptr32):
    # bevelled 4x4 blocks. bs: count, then for each: x, y (pixels, top left), colour
    # (r | g << 8 | b << 16) and brightness (256 is full; above 256 goes towards white)
    W = p[22]
    H = p[23]
    n = bs[0]
    i = 0
    while i < n:
        b = 1 + i * 4
        x0 = bs[b]
        y0 = bs[b + 1]
        c = bs[b + 2]
        k = bs[b + 3]
        r = c & 255
        g = (c >> 8) & 255
        bl = (c >> 16) & 255
        w = 0
        if k > 256:
            w = k - 256
            if w > 256:
                w = 256
            k = 256
        r = (r * k) >> 8
        g = (g * k) >> 8
        bl = (bl * k) >> 8
        r = r + (((255 - r) * w) >> 8)
        g = g + (((255 - g) * w) >> 8)
        bl = bl + (((255 - bl) * w) >> 8)
        dy = 0
        while dy < 4:
            y = y0 + dy
            if y >= 0 and y < H:
                dx = 0
                while dx < 4:
                    x = x0 + dx
                    if x >= 0 and x < W:
                        if dx == 3 or dy == 3:
                            m = 110  # the shaded edges
                        elif dx == 0 or dy == 0:
                            m = 215  # the lit edges
                        elif dx == 1 and dy == 1:
                            m = 400  # the glint
                        else:
                            m = 256
                        if m > 256:
                            rr = r + (((255 - r) * (m - 256)) >> 8)
                            gg = g + (((255 - g) * (m - 256)) >> 8)
                            bb = bl + (((255 - bl) * (m - 256)) >> 8)
                        else:
                            rr = (r * m) >> 8
                            gg = (g * m) >> 8
                            bb = (bl * m) >> 8
                        fb[y * W + x] = rr | (gg << 8) | (bb << 16) | (0 - 16777216)
                    dx += 1
            dy += 1
        i += 1


@micropython.viper
def clear(fb: ptr32, n: int):
    # every pixel black
    i = 0
    v = 0 - 16777216
    while i < n:
        fb[i] = v
        i += 1
