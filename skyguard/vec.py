# Skyguard's drawing helpers, in viper for speed: the backdrop (sky, stars, far range,
# ground and its layers) a column at a time, sprites, the lance, the thrust flame, sparks,
# the minimap, lines and rings. colours are framebuffer words (RGBA bytes, as signed ints)
from array import array


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


# p[22], p[23]: the width and height the helpers clip to; p[24]: how far everything is
# moved down (the screen shake)
params = array("i", [0] * 32)
params[22] = 128
params[23] = 128


@micropython.viper
def backdrop(fb: ptr32, p: ptr32, near: ptr8, far: ptr8, wave: ptr8, tabs: ptr32, info: ptr32):
    # every pixel, a column at a time: sky (with two layers of stars), the far range, then
    # the ground: its glowing ridge and the coloured layers under it. info:
    #   0 camera x (0..1023)   1 far camera x (0..511)   2, 3 the star layers' offsets (0..127)
    #   4 ground drop (px)     5 far range drop (px)     6 sky table   7 far table
    #   8 layer table          9 its length              10, 11 star rows (128 each)
    #   12, 13 star inks       14 ground on              15 far range on
    W = p[22]
    H = p[23]
    oy = p[24]
    cam = info[0]
    camf = info[1]
    c1 = info[2]
    c2 = info[3]
    drop = info[4] + oy
    fdrop = info[5] + oy
    sky = info[6]
    ftab = info[7]
    stab = info[8]
    slen = info[9]
    st1 = info[10]
    st2 = info[11]
    ink1 = info[12]
    ink2 = info[13]
    ground = info[14]
    faron = info[15]
    x = 0
    while x < W:
        wx = (cam + x) & 1023
        hn = H + 1
        if ground != 0:
            hn = int(near[wx]) + drop
        hf = H + 1
        if faron != 0:
            hf = int(far[(camf + x) & 511]) + fdrop
        if hf > hn:
            hf = hn
        top = hf
        if top > H:
            top = H
        # sky
        y = 0
        i = x
        while y < top:
            fb[i] = tabs[sky + y]
            y += 1
            i += W
        s = tabs[st1 + ((c1 + x) & 127)]
        if s < top:
            fb[s * W + x] = ink1
        s = tabs[st2 + ((c2 + x) & 127)]
        if s < top:
            fb[s * W + x] = ink2
        # far range
        bot = hn
        if bot > H:
            bot = H
        d = 0
        while y < bot:
            if d < 47:
                fb[i] = tabs[ftab + d]
            else:
                fb[i] = tabs[ftab + 47]
            d += 1
            y += 1
            i += W
        # the ground: ridge rows as they are, the layers below wave a little
        d = 0
        off = int(wave[wx])
        while y < H:
            if d < 2:
                fb[i] = tabs[stab + d]
            else:
                k = d + off
                if k >= slen:
                    k = slen - 1
                fb[i] = tabs[stab + k]
            d += 1
            y += 1
            i += W
        x += 1


@micropython.viper
def spires(fb: ptr32, p: ptr32, h: ptr8, info: ptr32):
    # dark rocks in front of everything, moving faster than the ground. info: camera x
    # (0..255), drop, rim ink, body ink
    W = p[22]
    H = p[23]
    cam = info[0]
    drop = info[1] + p[24]
    rim = info[2]
    body = info[3]
    x = 0
    while x < W:
        top = H - int(h[(cam + x) & 255]) + drop
        if top < 0:
            top = 0
        y = top
        while y < H:
            if y == top:
                fb[y * W + x] = rim
            else:
                fb[y * W + x] = body
            y += 1
        x += 1


@micropython.viper
def moon(fb: ptr32, p: ptr32, far: ptr8, info: ptr32):
    # a moon low in the sky, lit from one side, behind the far range (its ring is drawn
    # by ellipse()). info: x, y, radius, shadow shift, lit ink, dark ink, (unused), far
    # camera x, far drop, far range on
    W = p[22]
    H = p[23]
    oy = p[24]
    cx = info[0]
    cy = info[1] + oy
    r = info[2]
    sh = info[3]
    lit = info[4]
    dark = info[5]
    camf = info[7]
    fdrop = info[8] + oy
    faron = info[9]
    rr = r * r
    y = 0 - r
    while y <= r:
        py = cy + y
        if py >= 0 and py < H:
            x = 0 - r
            while x <= r:
                px = cx + x
                if px >= 0 and px < W and x * x + y * y <= rr:
                    hidden = 0
                    if faron != 0 and py >= int(far[(camf + px) & 511]) + fdrop:
                        hidden = 1
                    if hidden == 0:
                        dx = x - sh
                        if dx * dx + y * y <= rr:
                            fb[py * W + px] = dark
                        else:
                            fb[py * W + px] = lit
                x += 1
        y += 1


@micropython.viper
def ellipse(fb: ptr32, p: ptr32, pts: ptr32, cx: int, cy: int, a: int, b: int, ink: int, skip_r: int):
    # an ellipse from a table of unit-circle points (count, then cos, sin x256 for each),
    # leaving out the back half where it passes behind a disc of radius skip_r
    W = p[22]
    H = p[23]
    cy += p[24]
    n = pts[0]
    rr = skip_r * skip_r
    i = 0
    while i < n:
        c = pts[1 + i * 2]
        s = pts[2 + i * 2]
        dx = (c * a) >> 8
        dy = (s * b) >> 8
        if s >= 0 or dx * dx + dy * dy > rr:
            x = cx + dx
            y = cy + dy
            if x >= 0 and x < W and y >= 0 and y < H:
                fb[y * W + x] = ink
        i += 1


@micropython.viper
def blit(fb: ptr32, p: ptr32, s: ptr32, x: int, y: int, flip: int, solid: int):
    # a sprite (width, height, then an ink for each pixel, 0 for none) with its top left at
    # x, y, mirrored if flip, every pixel in one ink if solid isn't 0
    W = p[22]
    H = p[23]
    y += p[24]
    w = int(s[0])
    h = int(s[1])
    j = 0
    while j < h:
        yy = y + j
        if yy >= 0 and yy < H:
            row = yy * W
            base = 2 + j * w
            i = 0
            while i < w:
                c = s[base + i]
                if c != 0:
                    xx = x + i
                    if flip != 0:
                        xx = x + w - 1 - i
                    if xx >= 0 and xx < W:
                        if solid != 0:
                            c = solid
                        fb[row + xx] = c
                i += 1
        j += 1


@micropython.viper
def gather(fb: ptr32, p: ptr32, s: ptr32, x: int, y: int, flip: int, k: int, seed: int):
    # a sprite coming together out of scattered points: k from 0 (spread wide) to 256 (whole)
    W = p[22]
    H = p[23]
    y += p[24]
    w = int(s[0])
    h = int(s[1])
    cx = w >> 1
    cy = h >> 1
    spread = 256 - k
    j = 0
    while j < h:
        i = 0
        while i < w:
            c = s[2 + j * w + i]
            if c != 0:
                seed = (seed * 25173 + 13849) & 65535
                jx = ((seed & 255) - 128) * spread >> 11
                jy = ((seed >> 8) - 128) * spread >> 12
                ii = i
                if flip != 0:
                    ii = w - 1 - i
                xx = x + cx + (((ii - cx) * (256 + spread * 3)) >> 8) + jx
                yy = y + cy + (((j - cy) * (256 + spread * 3)) >> 8) + jy
                if xx >= 0 and xx < W and yy >= 0 and yy < H:
                    fb[yy * W + xx] = c
            i += 1
        j += 1


@micropython.viper
def lance(fb: ptr32, p: ptr32, info: ptr32, inks: ptr32):
    # the ship's lance: a bright core with two strands twisting round it, fading towards
    # the tail, and a hot head. info: screen x of the origin, y, direction, tail, head,
    # twist phase. inks: 8 core, 8 strand a, 8 strand b, then the head
    W = p[22]
    H = p[23]
    x0 = info[0]
    y = info[1] + p[24]
    d = info[2]
    tail = info[3]
    head = info[4]
    ph = info[5]
    if y < 2 or y >= H - 2:
        return
    span = head - tail + 1
    if span < 1:
        return
    i = tail
    while i <= head:
        x = x0 + d * i
        if x >= 0 and x < W:
            f = (head - i) * 8 // span
            if f > 7:
                f = 7
            fb[y * W + x] = inks[f]
            a = (i + ph) & 15
            t = a & 7
            o = (t + 1) >> 1
            if t > 4:
                o = (9 - t) >> 1
            if a >= 8:
                o = 0 - o
            if o != 0:
                fb[(y + o) * W + x] = inks[8 + f]
                fb[(y - o) * W + x] = inks[16 + f]
        i += 1
    x = x0 + d * head
    hot = inks[24]
    j = -1
    while j <= 1:
        xx = x + j
        if xx >= 0 and xx < W:
            fb[y * W + xx] = hot
            if j == 0:
                fb[(y - 1) * W + xx] = hot
                fb[(y + 1) * W + xx] = hot
        j += 1


@micropython.viper
def flame(fb: ptr32, p: ptr32, x: int, y: int, d: int, length: int, seed: int, inks: ptr32):
    # the thrust flame: three rows back from x (away from direction d), the middle one the
    # longest, flickering. inks: 8, hot to cool
    W = p[22]
    H = p[23]
    y += p[24]
    if length < 1:
        return
    r = -1
    while r <= 1:
        yy = y + r
        seed = (seed * 25173 + 13849) & 65535
        n = length
        if r != 0:
            n = (length * (90 + (seed & 63))) >> 8
        else:
            n = length - (seed & 3)
        if yy >= 0 and yy < H:
            i = 0
            while i < n:
                xx = x - d * i
                if xx >= 0 and xx < W:
                    f = i * 8 // (n + 1)
                    if r != 0:
                        f += 2
                    if f > 7:
                        f = 7
                    fb[yy * W + xx] = inks[f]
                i += 1
        r += 1


@micropython.viper
def sparks(fb: ptr32, p: ptr32, ps: ptr32, dt_ms: int, cam: int):
    # moves, fades and draws the sparks, dropping spent ones. ps: count, then for each:
    # x (world, x16), y (x16), vx, vy (x16 px a second), ms left, colour (r | g << 8 |
    # b << 16), flags (1: falls, 2: no drag, 4: two pixels wide)
    W = p[22]
    H = p[23]
    oy = p[24]
    n = ps[0]
    out = 0
    i = 0
    while i < n:
        b = 1 + i * 7
        life = ps[b + 4] - dt_ms
        if life > 0:
            fl = ps[b + 6]
            vx = ps[b + 2]
            vy = ps[b + 3]
            if fl & 1:
                vy += 1100 * dt_ms // 1000
            x = (ps[b] + vx * dt_ms // 1000) & 16383
            y = ps[b + 1] + vy * dt_ms // 1000
            if (fl & 2) == 0:
                vx = (vx * 246) >> 8
                vy = (vy * 246) >> 8
            c = ps[b + 5]
            o = 1 + out * 7
            ps[o] = x
            ps[o + 1] = y
            ps[o + 2] = vx
            ps[o + 3] = vy
            ps[o + 4] = life
            ps[o + 5] = c
            ps[o + 6] = fl
            out += 1
            k = life * 400 // 1000
            if k > 256:
                k = 256
            px = ((x >> 4) - cam) & 1023
            py = (y >> 4) + oy
            if px < W and py >= 0 and py < H:
                r = ((c & 255) * k) >> 8
                g = (((c >> 8) & 255) * k) >> 8
                bb = (((c >> 16) & 255) * k) >> 8
                v = r | (g << 8) | (bb << 16) | (0 - 16777216)
                fb[py * W + px] = v
                if (fl & 4) and px + 1 < W:
                    fb[py * W + px + 1] = v
        i += 1
    ps[0] = out


@micropython.viper
def minimap(fb: ptr32, p: ptr32, prof: ptr8, dots: ptr32, info: ptr32):
    # the strip across the top: the whole planet's width, 8 px of world to a column. a dim
    # outline of the ground, an arc under it like a planet's edge, brackets round what's on
    # screen, and a dot for each thing. info: ground on, ground ink, arc ink, arc lit ink,
    # bracket ink, first column on screen. dots: count, then x, y, ink for each
    W = p[22]
    ground = info[0]
    gink = info[1]
    arc = info[2]
    lit = info[3]
    br = info[4]
    v0 = info[5]
    x = 0
    while x < W:
        d = x - 64
        ay = 10 + ((d * d) >> 11)
        inside = (x - v0) & 127
        if inside < 16:
            fb[ay * W + x] = lit
        else:
            fb[ay * W + x] = arc
        if ground != 0:
            gy = int(prof[x])
            if gy < 10:
                fb[gy * W + x] = gink
        x += 1
    # brackets: the corners of what's on screen
    j = 0
    while j < 2:
        x = (v0 + j * 15) & 127
        fb[x] = br
        fb[W + x] = br
        fb[8 * W + x] = br
        fb[7 * W + x] = br
        xn = (x + 1 - j * 2) & 127
        fb[xn] = br
        fb[8 * W + xn] = br
        j += 1
    n = dots[0]
    i = 0
    while i < n:
        b = 1 + i * 3
        x = dots[b]
        y = dots[b + 1]
        if x >= 0 and x < W and y >= 0 and y < 10:
            fb[y * W + x] = dots[b + 2]
        i += 1


@micropython.viper
def line(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, ink: int):
    # one clipped line, for cracks, the scoreboard and the HUD
    W = p[22]
    xmax = W - 1
    ymax = p[23] - 1
    oy = p[24]
    y0 += oy
    y1 += oy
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
    cy += p[24]
    x = r
    y = 0
    err = 1 - r
    while x >= y:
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
def bar(fb: ptr32, p: ptr32, x: int, y: int, w: int, h: int, ink: int):
    # a filled rectangle, clipped
    W = p[22]
    H = p[23]
    y += p[24]
    j = 0
    while j < h:
        yy = y + j
        if yy >= 0 and yy < H:
            i = 0
            while i < w:
                xx = x + i
                if xx >= 0 and xx < W:
                    fb[yy * W + xx] = ink
                i += 1
        j += 1
