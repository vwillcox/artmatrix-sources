# Vortex's drawing helpers, in viper for speed: clipped lines, rings, single pixels and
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
def ring(fb: ptr32, p: ptr32, cx: int, cy: int, r: int, ink: int):
    # a circle's outline (midpoint algorithm), clipped a pixel at a time
    W = p[22]
    H = p[23]
    x = r
    y = 0
    err = 1 - r
    while x >= y:
        # the eight points of symmetry
        j = 0
        while j < 8:
            if j == 0:
                px = cx + x
                py = cy + y
            elif j == 1:
                px = cx + y
                py = cy + x
            elif j == 2:
                px = cx - y
                py = cy + x
            elif j == 3:
                px = cx - x
                py = cy + y
            elif j == 4:
                px = cx - x
                py = cy - y
            elif j == 5:
                px = cx - y
                py = cy - x
            elif j == 6:
                px = cx + y
                py = cy - x
            else:
                px = cx + x
                py = cy - y
            if px >= 0 and px < W and py >= 0 and py < H:
                fb[py * W + px] = ink
            j += 1
        y += 1
        if err < 0:
            err += 2 * y + 1
        else:
            x -= 1
            err += 2 * (y - x) + 1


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
def pixels(fb: ptr32, p: ptr32, pts: ptr32):
    # pts: count, then x, y, ink for each, clipped
    W = p[22]
    H = p[23]
    n = pts[0]
    i = 0
    while i < n:
        x = pts[1 + i * 3]
        y = pts[2 + i * 3]
        if x >= 0 and x < W and y >= 0 and y < H:
            fb[y * W + x] = pts[3 + i * 3]
        i += 1


@micropython.viper
def poly(fb: ptr32, p: ptr32, pts: ptr32, m: ptr32):
    # a shape across a lane, as one connected line. pts: count, then a, b for each point
    # (x256; a runs across the lane, b into the tube). m: the lane's middle, its width and
    # its inward normal on screen (x16 px): bx, by, ax, ay, nx, ny, then the ink
    W = p[22]
    H = p[23]
    n = pts[0]
    bx = m[0]
    by = m[1]
    ax = m[2]
    ay = m[3]
    nx = m[4]
    ny = m[5]
    ink = m[6]
    x0 = 0
    y0 = 0
    i = 0
    while i < n:
        a = pts[1 + i * 2]
        b = pts[2 + i * 2]
        x1 = (bx + ((ax * a + nx * b) >> 8)) >> 4
        y1 = (by + ((ay * a + ny * b) >> 8)) >> 4
        if i > 0:
            # a short line, checked a pixel at a time
            x = x0
            y = y0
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
            k = 0
            while k < 400:
                if x >= 0 and x < W and y >= 0 and y < H:
                    fb[y * W + x] = ink
                if x == x1 and y == y1:
                    break
                e2 = err * 2
                if e2 >= dy:
                    err += dy
                    x += sx
                if e2 <= dx:
                    err += dx
                    y += sy
                k += 1
        x0 = x1
        y0 = y1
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
def stars(fb: ptr32, p: ptr32, st: ptr32, info: ptr32):
    # the starfield, flying out of the vanishing point. st: count, then x, y (-4096..4096)
    # and z (4096 far .. 0 here) for each. info: vanishing point x, y (x16 px), how far
    # the stars come this frame, streaks (0 or 1), a random seed (kept), then 8 inks
    W = p[22]
    H = p[23]
    n = st[0]
    vx = info[0]
    vy = info[1]
    dz = info[2]
    streak = info[3]
    seed = info[4]
    i = 0
    while i < n:
        b = 1 + i * 3
        z = st[b + 2] - dz
        if z < 160:
            seed = (seed * 25173 + 13849) & 65535
            st[b] = (seed >> 3) - 4096
            seed = (seed * 25173 + 13849) & 65535
            st[b + 1] = (seed >> 3) - 4096
            z = 4096
        st[b + 2] = z
        x1 = (vx + st[b] * 352 // z) >> 4
        y1 = (vy + st[b + 1] * 352 // z) >> 4
        lv = (4096 - z) >> 9
        if lv > 7:
            lv = 7
        if streak == 0:
            lv = lv >> 1
        ink = info[5 + lv]
        if streak != 0:
            z0 = z + dz * 3
            x0 = (vx + st[b] * 352 // z0) >> 4
            y0 = (vy + st[b + 1] * 352 // z0) >> 4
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
            x = x0
            y = y0
            k = 0
            while k < 200:
                if x >= 0 and x < W and y >= 0 and y < H:
                    fb[y * W + x] = ink
                if x == x1 and y == y1:
                    break
                e2 = err * 2
                if e2 >= dy:
                    err += dy
                    x += sx
                if e2 <= dx:
                    err += dx
                    y += sy
                k += 1
        elif x1 >= 0 and x1 < W and y1 >= 0 and y1 < H:
            fb[y1 * W + x1] = ink
        i += 1
    info[4] = seed
