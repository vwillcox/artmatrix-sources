# Foundry's fast helpers, in viper: unpacking textures, choosing which cells to draw,
# line of sight, route finding, and the 2D drawing on top of the 3D view (lines,
# sprites, sparks, rectangles, edge flashes). colours are framebuffer words: RGBA bytes,
# r | g << 8 | b << 16 | 0xFF000000, as signed ints
from array import array


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


# p[22] and p[23]: the width and height the 2D helpers clip to
params = array("i", [0] * 32)
params[22] = 128
params[23] = 128


def frame(w, h):
    params[22] = w
    params[23] = h


@micropython.viper
def expand(dst: ptr32, src: ptr8, pal: ptr32, n: int):
    # one byte a texel to RGBA through a palette
    i = 0
    while i < n:
        dst[i] = pal[src[i]]
        i += 1


@micropython.viper
def visible(sp: ptr8, nsp: int, oidx: ptr16, bits: ptr8, boff: int, w: int, h: int, ci: int, cj: int,
            cam: ptr32, out: ptr16, mark: ptr8, stamp: int) -> int:
    # the open cells to draw, nearest first: walk outwards from the camera's cell (sp holds
    # cell offsets, +32, in order of distance), keep those in the camera block's visible
    # set (bits) that fall inside the view wedge. cam: x, z (x256), forward x, z and right
    # x, z (x256), the wedge's slope and margin (x256). marks each one with stamp
    cx = cam[0]
    cz = cam[1]
    fx = cam[2]
    fz = cam[3]
    rx = cam[4]
    rz = cam[5]
    slope = cam[6]
    margin = cam[7]
    n = 0
    k = 0
    while k < nsp:
        i = ci + sp[k * 2] - 32
        j = cj + sp[k * 2 + 1] - 32
        k += 1
        if i < 0 or j < 0 or i >= w or j >= h:
            continue
        o = oidx[j * w + i]
        if o == 0xFFFF:
            continue
        if ((bits[boff + (o >> 3)] >> (o & 7)) & 1) == 0:
            continue
        dx = i * 256 + 128 - cx
        dz = j * 256 + 128 - cz
        df = (dx * fx + dz * fz) >> 8
        if df < 0 - margin:
            continue
        dl = (dx * rx + dz * rz) >> 8
        if dl < 0:
            dl = 0 - dl
        if dl > ((df * slope) >> 8) + margin:
            continue
        out[n] = o
        mark[o] = stamp
        n += 1
    return n


@micropython.viper
def los(block: ptr8, w: int, x0: int, z0: int, x1: int, z1: int) -> int:
    # 1 if nothing in `block` lies on the line between two points (x256), else 0. steps
    # an eighth of a cell at a time
    dx = x1 - x0
    dz = z1 - z0
    adx = dx if dx >= 0 else 0 - dx
    adz = dz if dz >= 0 else 0 - dz
    m = adx if adx > adz else adz
    n = (m >> 5) + 1
    i = 1
    while i < n:
        x = x0 + dx * i // n
        z = z0 + dz * i // n
        if block[(z >> 8) * w + (x >> 8)]:
            return 0
        i += 1
    return 1


@micropython.viper
def ray(block: ptr8, w: int, h: int, x: int, z: int, dx: int, dz: int, most: int) -> int:
    # how far (x256) a ray from (x, z) in direction (dx, dz) (x256, unit length) goes
    # before entering a blocked cell, at most `most`. steps 1/16 of a cell
    d = 0
    while d < most:
        d += 16
        px = x + ((dx * d) >> 8)
        pz = z + ((dz * d) >> 8)
        if px < 0 or pz < 0:
            return d
        ci = px >> 8
        cj = pz >> 8
        if ci >= w or cj >= h:
            return d
        if block[cj * w + ci]:
            return d
    return most


@micropython.viper
def bfs(mask: ptr8, w: int, h: int, start: int, dist: ptr16, q: ptr16) -> int:
    # steps from `start` to every cell whose mask is set (0xFFFF where it can't be
    # reached). returns how many cells were reached
    n = w * h
    i = 0
    while i < n:
        dist[i] = 0xFFFF
        i += 1
    dist[start] = 0
    q[0] = start
    head = 0
    tail = 1
    while head < tail:
        c = q[head]
        head += 1
        d = dist[c] + 1
        x = c % w
        if x + 1 < w:
            m = c + 1
            if mask[m] and dist[m] == 0xFFFF:
                dist[m] = d
                q[tail] = m
                tail += 1
        if x > 0:
            m = c - 1
            if mask[m] and dist[m] == 0xFFFF:
                dist[m] = d
                q[tail] = m
                tail += 1
        if c + w < n:
            m = c + w
            if mask[m] and dist[m] == 0xFFFF:
                dist[m] = d
                q[tail] = m
                tail += 1
        if c >= w:
            m = c - w
            if mask[m] and dist[m] == 0xFFFF:
                dist[m] = d
                q[tail] = m
                tail += 1
    return tail


@micropython.viper
def frontier(dist: ptr16, known: ptr8, grid: ptr8, w: int, h: int, out: ptr16, most: int) -> int:
    # reachable known cells beside an unknown cell that isn't a wall: where exploring
    # goes next. writes up to `most` of them, the nearest first-found, returns the count
    n = w * h
    c = 0
    found = 0
    while c < n and found < most:
        if dist[c] != 0xFFFF:
            x = c % w
            hit = 0
            if x + 1 < w and known[c + 1] == 0 and (grid[c + 1] >> 4) != 0:
                hit = 1
            elif x > 0 and known[c - 1] == 0 and (grid[c - 1] >> 4) != 0:
                hit = 1
            elif c + w < n and known[c + w] == 0 and (grid[c + w] >> 4) != 0:
                hit = 1
            elif c >= w and known[c - w] == 0 and (grid[c - w] >> 4) != 0:
                hit = 1
            if hit:
                out[found] = c
                found += 1
        c += 1
    return found


@micropython.viper
def scroll(atlas: ptr32, src: ptr32, tile: int, dx: int, dy: int):
    # redraw one 32 x 32 atlas tile from its source, shifted (wrapping) by dx, dy texels
    tx = (tile & 3) * 32
    ty = (tile >> 2) * 32
    y = 0
    while y < 32:
        row = (ty + y) * 128 + tx
        sy = ((y + dy) & 31) * 32
        x = 0
        while x < 32:
            atlas[row + x] = src[sy + ((x + dx) & 31)]
            x += 1
        y += 1


@micropython.viper
def grab(atlas: ptr32, dst: ptr32, tile: int):
    # copy one atlas tile out (the source for scroll)
    tx = (tile & 3) * 32
    ty = (tile >> 2) * 32
    y = 0
    while y < 32:
        x = 0
        while x < 32:
            dst[y * 32 + x] = atlas[(ty + y) * 128 + tx + x]
            x += 1
        y += 1


@micropython.viper
def rect(fb: ptr32, x: int, y: int, w: int, h: int, ink: int):
    # a filled rectangle, clipped to the screen
    x1 = x + w
    y1 = y + h
    if x < 0:
        x = 0
    if y < 0:
        y = 0
    if x1 > 128:
        x1 = 128
    if y1 > 128:
        y1 = 128
    while y < y1:
        i = y * 128 + x
        e = y * 128 + x1
        while i < e:
            fb[i] = ink
            i += 1
        y += 1


@micropython.viper
def sprite(fb: ptr32, spr: ptr32, sw: int, sx: int, sy: int, w: int, h: int, x: int, y: int, ybot: int,
           shade: int):
    # a w x h piece of an RGBA sheet (sw wide) from (sx, sy), at (x, y) on screen, skipping
    # clear texels (alpha < 128), clipped to rows above ybot; shade 256 = as is
    j = 0
    while j < h:
        py = y + j
        if py >= 0 and py < ybot:
            i = 0
            while i < w:
                px = x + i
                if px >= 0 and px < 128:
                    c = spr[(sy + j) * sw + sx + i]
                    if (c >> 24) & 0x80:
                        if shade != 256:
                            r = ((c & 255) * shade) >> 8
                            g = (((c >> 8) & 255) * shade) >> 8
                            b = (((c >> 16) & 255) * shade) >> 8
                            if r > 255:
                                r = 255
                            if g > 255:
                                g = 255
                            if b > 255:
                                b = 255
                            c = r | (g << 8) | (b << 16) | (0 - 16777216)
                        fb[py * 128 + px] = c
                i += 1
        j += 1


@micropython.viper
def line(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, ink: int):
    # one line, each pixel clipped (lines here are short)
    W = p[22]
    H = p[23]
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
        if x0 >= 0 and x0 < W and y0 >= 0 and y0 < H:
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
        k += 1


@micropython.viper
def add_line(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, r: int, g: int, b: int):
    # a line that adds its light to what is there (for arcs and glows)
    W = p[22]
    H = p[23]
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
        if x0 >= 0 and x0 < W and y0 >= 0 and y0 < H:
            i = y0 * W + x0
            c = fb[i]
            cr = (c & 255) + r
            cg = ((c >> 8) & 255) + g
            cb = ((c >> 16) & 255) + b
            if cr > 255:
                cr = 255
            if cg > 255:
                cg = 255
            if cb > 255:
                cb = 255
            fb[i] = cr | (cg << 8) | (cb << 16) | (0 - 16777216)
        if x0 == x1 and y0 == y1:
            break
        e2 = err * 2
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
        k += 1


@micropython.viper
def glow(fb: ptr32, x: int, y: int, rad: int, r: int, g: int, b: int, ybot: int):
    # a soft round light added to the picture, brightest in the middle
    rr = rad * rad
    j = 0 - rad
    while j <= rad:
        py = y + j
        if py >= 0 and py < ybot:
            i = 0 - rad
            while i <= rad:
                px = x + i
                d = i * i + j * j
                if px >= 0 and px < 128 and d < rr:
                    k = 256 - (d << 8) // rr
                    o = py * 128 + px
                    c = fb[o]
                    cr = (c & 255) + ((r * k) >> 8)
                    cg = ((c >> 8) & 255) + ((g * k) >> 8)
                    cb = ((c >> 16) & 255) + ((b * k) >> 8)
                    if cr > 255:
                        cr = 255
                    if cg > 255:
                        cg = 255
                    if cb > 255:
                        cb = 255
                    fb[o] = cr | (cg << 8) | (cb << 16) | (0 - 16777216)
                i += 1
        j += 1


@micropython.viper
def edge(fb: ptr32, side: int, width: int, ybot: int, r: int, g: int, b: int, k: int):
    # a flash along the edges of the view (side: 1 left, 2 right, 4 top and bottom), mixed
    # in by k/256 at the very edge, fading inwards over `width` pixels
    y = 0
    while y < ybot:
        x = 0
        while x < width:
            m = (k * (width - x)) // width
            if side & 1:
                o = y * 128 + x
                c = fb[o]
                cr = c & 255
                cg = (c >> 8) & 255
                cb = (c >> 16) & 255
                fb[o] = (cr + (((r - cr) * m) >> 8)) | ((cg + (((g - cg) * m) >> 8)) << 8) | ((cb + (((b - cb) * m) >> 8)) << 16) | (0 - 16777216)
            if side & 2:
                o = y * 128 + 127 - x
                c = fb[o]
                cr = c & 255
                cg = (c >> 8) & 255
                cb = (c >> 16) & 255
                fb[o] = (cr + (((r - cr) * m) >> 8)) | ((cg + (((g - cg) * m) >> 8)) << 8) | ((cb + (((b - cb) * m) >> 8)) << 16) | (0 - 16777216)
            x += 1
        y += 1
    if side & 4:
        j = 0
        while j < width:
            m = (k * (width - j)) // width
            x = 0
            while x < 128:
                o = j * 128 + x
                c = fb[o]
                cr = c & 255
                cg = (c >> 8) & 255
                cb = (c >> 16) & 255
                fb[o] = (cr + (((r - cr) * m) >> 8)) | ((cg + (((g - cg) * m) >> 8)) << 8) | ((cb + (((b - cb) * m) >> 8)) << 16) | (0 - 16777216)
                o = (ybot - 1 - j) * 128 + x
                c = fb[o]
                cr = c & 255
                cg = (c >> 8) & 255
                cb = (c >> 16) & 255
                fb[o] = (cr + (((r - cr) * m) >> 8)) | ((cg + (((g - cg) * m) >> 8)) << 8) | ((cb + (((b - cb) * m) >> 8)) << 16) | (0 - 16777216)
                x += 1
            j += 1


@micropython.viper
def dim(fb: ptr32, start: int, n: int, keep: int):
    # every pixel's colour times keep/256 (fades)
    i = start
    e = start + n
    while i < e:
        c = fb[i]
        if c & 0xFFFFFF:
            r = ((c & 0xFF) * keep) >> 8
            g = (((c >> 8) & 0xFF) * keep) >> 8
            b = (((c >> 16) & 0xFF) * keep) >> 8
            fb[i] = (0 - 16777216) | (b << 16) | (g << 8) | r
        i += 1


@micropython.viper
def tint(fb: ptr32, start: int, n: int, r: int, g: int, b: int, k: int):
    # mix every pixel towards a colour by k/256
    i = start
    e = start + n
    while i < e:
        c = fb[i]
        cr = c & 255
        cg = (c >> 8) & 255
        cb = (c >> 16) & 255
        cr = cr + (((r - cr) * k) >> 8)
        cg = cg + (((g - cg) * k) >> 8)
        cb = cb + (((b - cb) * k) >> 8)
        fb[i] = cr | (cg << 8) | (cb << 16) | (0 - 16777216)
        i += 1


@micropython.viper
def sparks(fb: ptr32, ps: ptr32, dt_ms: int, ybot: int):
    # moves, fades and draws the sparks, dropping spent ones. ps: count, then for each:
    # x, y (x16 px), vx, vy (x16 px a second), ms left, colour (r | g << 8 | b << 16)
    n = ps[0]
    out = 0
    i = 0
    while i < n:
        b = 1 + i * 6
        life = ps[b + 4] - dt_ms
        if life > 0:
            vx = ps[b + 2]
            vy = ps[b + 3] + ((dt_ms * 600) >> 10)
            x = ps[b] + vx * dt_ms // 1000
            y = ps[b + 1] + vy * dt_ms // 1000
            c = ps[b + 5]
            o = 1 + out * 6
            ps[o] = x
            ps[o + 1] = y
            ps[o + 2] = (vx * 250) >> 8
            ps[o + 3] = vy
            ps[o + 4] = life
            ps[o + 5] = c
            out += 1
            k = life * 512 // 1000
            if k > 256:
                k = 256
            px = x >> 4
            py = y >> 4
            if px >= 0 and px < 128 and py >= 0 and py < ybot:
                r = ((c & 255) * k) >> 8
                g = (((c >> 8) & 255) * k) >> 8
                bb = (((c >> 16) & 255) * k) >> 8
                fb[py * 128 + px] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        i += 1
    ps[0] = out
