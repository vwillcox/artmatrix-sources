# Last Light's drawing helpers, in viper for speed (the line, ring and spark code began
# in Vortex's vec.py). colours come two ways: inks are framebuffer words (RGBA bytes as
# signed ints) for plain overwrites; rgb is r | g << 8 | b << 16 for glows, which are
# added onto what's there and saturate, scaled by k (0..256)
from array import array


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


def rgb(r, g, b):
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    return r | (g << 8) | (b << 16)


# p[20] is how far down everything moving is drawn (the shake); p[22] and p[23] are the
# width and height the helpers clip to
params = array("i", [0] * 32)
params[22] = 128
params[23] = 128


@micropython.viper
def line(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, ink: int):
    # a line in one ink, clipped a pixel at a time (short lines only: the HUD, wings)
    W = p[22]
    H = p[23]
    oy = p[20]
    y0 += oy
    y1 += oy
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
    while k < 300:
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
def streak(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, rgb: int, k0: int, k1: int):
    # a glowing trail from a tail (x0, y0) to a head (x1, y1), its brightness running
    # from k0 at the tail to k1 at the head, added onto the picture
    W = p[22]
    H = p[23]
    oy = p[20]
    y0 += oy
    y1 += oy
    cr = rgb & 255
    cg = (rgb >> 8) & 255
    cb = (rgb >> 16) & 255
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
    n = dx
    if dy > n:
        n = dy
    if n < 1:
        n = 1
    dk = ((k1 - k0) << 8) // n
    kk = k0 << 8
    dy = 0 - dy
    err = dx + dy
    x = x0
    y = y0
    i = 0
    while i <= n:
        if x >= 0 and x < W and y >= 0 and y < H:
            k = kk >> 8
            if k > 0:
                j = y * W + x
                c = fb[j]
                r = (c & 255) + ((cr * k) >> 8)
                if r > 255:
                    r = 255
                g = ((c >> 8) & 255) + ((cg * k) >> 8)
                if g > 255:
                    g = 255
                b = ((c >> 16) & 255) + ((cb * k) >> 8)
                if b > 255:
                    b = 255
                fb[j] = r | (g << 8) | (b << 16) | (0 - 16777216)
        if x == x1 and y == y1:
            break
        kk += dk
        e2 = err * 2
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy
        i += 1


@micropython.viper
def ring(fb: ptr32, p: ptr32, cx: int, cy: int, r: int, rgb: int, k: int):
    # a circle's outline (midpoint algorithm), added onto the picture
    W = p[22]
    H = p[23]
    cy += p[20]
    cr = ((rgb & 255) * k) >> 8
    cg = (((rgb >> 8) & 255) * k) >> 8
    cb = (((rgb >> 16) & 255) * k) >> 8
    if r < 1:
        r = 1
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
            # the points where the octants meet would be drawn twice: skip the repeats
            dup = 0
            if (j & 1) == 1:
                if y == 0 or x == y:
                    dup = 1
            if dup == 0 and px >= 0 and px < W and py >= 0 and py < H:
                q = py * W + px
                c = fb[q]
                rr = (c & 255) + cr
                if rr > 255:
                    rr = 255
                gg = ((c >> 8) & 255) + cg
                if gg > 255:
                    gg = 255
                bb = ((c >> 16) & 255) + cb
                if bb > 255:
                    bb = 255
                fb[q] = rr | (gg << 8) | (bb << 16) | (0 - 16777216)
            j += 1
        y += 1
        if err < 0:
            err += 2 * y + 1
        else:
            x -= 1
            err += 2 * (y - x) + 1


@micropython.viper
def glow(fb: ptr32, p: ptr32, cx: int, cy: int, r: int, rgb: int, k: int):
    # a soft round glow, brightest in the middle and gone at radius r, added on
    W = p[22]
    H = p[23]
    cy += p[20]
    cr = rgb & 255
    cg = (rgb >> 8) & 255
    cb = (rgb >> 16) & 255
    r2 = r * r + r
    if r2 < 1:
        r2 = 1
    inv = (k << 12) // r2  # so each pixel needs no division
    y = 0 - r
    while y <= r:
        py = cy + y
        if py >= 0 and py < H:
            x = 0 - r
            while x <= r:
                px = cx + x
                d = x * x + y * y
                if d < r2 and px >= 0 and px < W:
                    f = ((r2 - d) * inv) >> 12
                    f = (f * f) >> 8
                    q = py * W + px
                    c = fb[q]
                    rr = (c & 255) + ((cr * f) >> 8)
                    if rr > 255:
                        rr = 255
                    gg = ((c >> 8) & 255) + ((cg * f) >> 8)
                    if gg > 255:
                        gg = 255
                    bb = ((c >> 16) & 255) + ((cb * f) >> 8)
                    if bb > 255:
                        bb = 255
                    fb[q] = rr | (gg << 8) | (bb << 16) | (0 - 16777216)
                x += 1
        y += 1


@micropython.viper
def fade(fb: ptr32, n: int, keep: int):
    # every pixel's colour times keep/256 (for the end of a game)
    i = 0
    while i < n:
        c = fb[i]
        if c & 0xFFFFFF:
            r = ((c & 0xFF) * keep) >> 8
            g = (((c >> 8) & 0xFF) * keep) >> 8
            b = (((c >> 16) & 0xFF) * keep) >> 8
            fb[i] = (0 - 16777216) | (b << 16) | (g << 8) | r
        i += 1


@micropython.viper
def pixels(fb: ptr32, p: ptr32, pts: ptr32):
    # pts: count, then x, y, ink for each, clipped (the HUD's pips)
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
def sparks(fb: ptr32, p: ptr32, ps: ptr32, dt_ms: int, drag: int, fall: int):
    # moves, fades and draws the sparks, dropping spent ones. ps: count, then for each:
    # x, y (x16 px), vx, vy (x16 px a second), ms left, rgb. drag/256 of the speed is
    # kept each frame, and fall is added to vy (x16 px a second, each frame)
    W = p[22]
    H = p[23]
    oy = p[20]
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
            ps[o + 2] = (vx * drag) >> 8
            ps[o + 3] = ((vy * drag) >> 8) + fall
            ps[o + 4] = life
            ps[o + 5] = c
            out += 1
            k = life * 400 // 1000
            if k > 256:
                k = 256
            px = x >> 4
            py = (y >> 4) + oy
            if px >= 0 and px < W and py >= 0 and py < H:
                q = py * W + px
                d = fb[q]
                r = (d & 255) + (((c & 255) * k) >> 8)
                if r > 255:
                    r = 255
                g = ((d >> 8) & 255) + ((((c >> 8) & 255) * k) >> 8)
                if g > 255:
                    g = 255
                bb = ((d >> 16) & 255) + ((((c >> 16) & 255) * k) >> 8)
                if bb > 255:
                    bb = 255
                fb[q] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        i += 1
    ps[0] = out


@micropython.viper
def smoke(fb: ptr32, p: ptr32, ps: ptr32, dt_ms: int):
    # smoke puffs: like sparks, but 2x2, slow, and blended towards their colour rather
    # than added (so they show grey against the lit sky without brightening it much)
    W = p[22]
    H = p[23]
    oy = p[20]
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
            ps[o + 2] = vx
            ps[o + 3] = vy
            ps[o + 4] = life
            ps[o + 5] = c
            out += 1
            # thin at first, thickest in the middle of its life, then gone
            a = life * 160 // 2600
            if life < 600:
                a = life * 70 // 600
            if a > 110:
                a = 110
            px = x >> 4
            py = (y >> 4) + oy
            cr = c & 255
            cg = (c >> 8) & 255
            cb = (c >> 16) & 255
            j = 0
            while j < 4:
                qx = px + (j & 1)
                qy = py + (j >> 1)
                if qx >= 0 and qx < W and qy >= 0 and qy < H:
                    q = qy * W + qx
                    d = fb[q]
                    r = d & 255
                    g = (d >> 8) & 255
                    bb = (d >> 16) & 255
                    r += ((cr - r) * a) >> 8
                    g += ((cg - g) * a) >> 8
                    bb += ((cb - bb) * a) >> 8
                    fb[q] = r | (g << 8) | (bb << 16) | (0 - 16777216)
                j += 1
        i += 1
    ps[0] = out


@micropython.viper
def stars(fb: ptr32, p: ptr32, st: ptr32, phase: int):
    # twinkling stars. st: count, then x, y, rgb, rate for each. each one's brightness
    # rises and falls at its own rate; they're added onto the sky
    W = p[22]
    n = st[0]
    i = 0
    while i < n:
        b = 1 + i * 4
        x = st[b]
        y = st[b + 1]
        c = st[b + 2]
        v = (phase * st[b + 3] + i * 97) & 511
        if v > 255:
            v = 511 - v
        k = 40 + ((v * 216) >> 8)
        q = y * W + x
        d = fb[q]
        r = (d & 255) + (((c & 255) * k) >> 8)
        if r > 255:
            r = 255
        g = ((d >> 8) & 255) + ((((c >> 8) & 255) * k) >> 8)
        if g > 255:
            g = 255
        bb = ((d >> 16) & 255) + ((((c >> 16) & 255) * k) >> 8)
        if bb > 255:
            bb = 255
        fb[q] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        i += 1


# ---------------------------------------------------------------- the background
@micropython.viper
def sky(buf: ptr32, x0: int, x1: int, y0: int, y1: int, rows: ptr32):
    # fills columns x0..x1-1 of rows y0..y1-1 with one ink per row
    y = y0
    while y < y1:
        c = rows[y]
        q = y * 128 + x0
        e = y * 128 + x1
        while q < e:
            buf[q] = c
            q += 1
        y += 1


@micropython.viper
def rect(buf: ptr32, x0: int, y0: int, w: int, h: int, ink: int, cx0: int, cx1: int):
    # a filled rectangle, kept to columns cx0..cx1-1 (the band being painted)
    a = x0
    if a < cx0:
        a = cx0
    e = x0 + w
    if e > cx1:
        e = cx1
    if y0 < 0:
        h += y0
        y0 = 0
    y = y0
    while y < y0 + h and y < 128:
        q = y * 128 + a
        z = y * 128 + e
        while q < z:
            buf[q] = ink
            q += 1
        y += 1


@micropython.viper
def reflect(buf: ptr32, x0: int, x1: int, top: int, rows: int, src: int, tint: int, keep: int):
    # the sea: each of its rows is a dimmed, tinted copy of a row of the town above the
    # waterline, from src upwards two rows at a time (a squashed reflection), going
    # darker further down. tint is the water's own colour, added in (rgb)
    tr = tint & 255
    tg = (tint >> 8) & 255
    tb = (tint >> 16) & 255
    k = 0
    while k < rows:
        sy = src - k * 2
        kk = keep - k * 9
        if kk < 30:
            kk = 30
        x = x0
        while x < x1:
            c = buf[sy * 128 + x]
            r = (((c & 255) * kk) >> 8) + tr
            g = ((((c >> 8) & 255) * kk) >> 8) + tg
            b = ((((c >> 16) & 255) * kk) >> 8) + tb
            if r > 255:
                r = 255
            if g > 255:
                g = 255
            if b > 255:
                b = 255
            buf[(top + k) * 128 + x] = r | (g << 8) | (b << 16) | (0 - 16777216)
            x += 1
        k += 1


@micropython.viper
def ripple(fb: ptr32, bg: ptr32, p: ptr32, y0: int, y1: int, phase: int, tab: ptr32):
    # the sea moving: each row of the sea copied from the background shifted a little
    # sideways, by an amount that drifts with the phase. tab: 64 offsets
    oy = p[20]
    y = y0
    while y < y1:
        o = tab[(phase + y * 11) & 63]
        d = (y + oy)
        if d >= 0 and d < 128:
            src = y * 128
            dst = d * 128
            x = 0
            while x < 128:
                sx = x + o
                if sx < 0:
                    sx = 0
                elif sx > 127:
                    sx = 127
                fb[dst + x] = bg[src + sx]
                x += 1
        y += 1


@micropython.viper
def tower(fb: ptr32, p: ptr32, x: int, y: int, w: int, h: int, body: int, win: int, dark: int):
    # a block of flats for the scoreboard: a body with a window on every other column
    # and every third row, a few of them dark
    W = p[22]
    H = p[23]
    yy = y
    row = 0
    floor = 0  # counts 0, 1, 2 down the rows: windows on 2
    while yy < y + h:
        if yy >= 0 and yy < H:
            xx = x
            col = 0
            while xx < x + w:
                if xx >= 0 and xx < W:
                    c = body
                    if floor == 2 and (col & 1) == 1 and col < w - 1:
                        c = win
                        if ((row * 7 + col * 13 + x) & 15) == 5:
                            c = dark
                    fb[yy * W + xx] = c
                xx += 1
                col += 1
        yy += 1
        row += 1
        floor += 1
        if floor == 3:
            floor = 0


@micropython.viper
def dots(fb: ptr32, p: ptr32, x0: int, y0: int, cols: int, start: int, n: int, ink: int):
    # the tally: dots numbered start .. start+n-1 on a grid, two pixels apart across and
    # three down, cols to a row
    W = p[22]
    H = p[23]
    col = 0
    row = 0
    i = 0
    while i < start:
        col += 1
        if col == cols:
            col = 0
            row += 1
        i += 1
    while i < start + n:
        x = x0 + col * 2
        y = y0 + row * 3
        if x >= 0 and x < W and y >= 0 and y < H:
            fb[y * W + x] = ink
        col += 1
        if col == cols:
            col = 0
            row += 1
        i += 1


# ---------------------------------------------------------------- the pilot's sums
@micropython.viper
def near(tb: ptr32, n: int, px: int, py: int, t: int, r: int) -> int:
    # how much would a bloom at (px, py) catch? tb holds, from tb[4], five numbers for
    # each threat: x, y (x16 px), vx, vy (x16 px a second) and its worth. each is looked
    # for t ms on, and tb[1], tb[2] and tb[3] ms after that (while the ring is open); if
    # it is within r px (x16) any of those times, its worth counts and its bit is set in
    # tb[0]
    r2 = r * r
    total = 0
    mask = 0
    i = 0
    while i < n:
        b = 4 + i * 5
        x = tb[b]
        y = tb[b + 1]
        vx = tb[b + 2]
        vy = tb[b + 3]
        hit = 0
        s = 0
        while s < 4 and hit == 0:
            ts = t
            if s > 0:
                ts = t + tb[s]
            dx = x + vx * ts // 1000 - px
            dy = y + vy * ts // 1000 - py
            if dx < r and dx > 0 - r and dy < r and dy > 0 - r:
                if dx * dx + dy * dy < r2:
                    hit = 1
            s += 1
        if hit:
            total += tb[b + 4]
            mask |= 1 << i
        i += 1
    tb[0] = mask
    return total


@micropython.viper
def cover(tb: ptr32, n: int, px: int, py: int, t: int, r: int, cv: ptr32):
    # like near(), for a flare already on its way or a ring already open: adds one to
    # cv[i] for each threat it will catch
    r2 = r * r
    i = 0
    while i < n:
        b = 4 + i * 5
        x = tb[b]
        y = tb[b + 1]
        vx = tb[b + 2]
        vy = tb[b + 3]
        s = 0
        while s < 4:
            ts = t
            if s > 0:
                ts = t + tb[s]
            dx = x + vx * ts // 1000 - px
            dy = y + vy * ts // 1000 - py
            if dx < r and dx > 0 - r and dy < r and dy > 0 - r:
                if dx * dx + dy * dy < r2:
                    cv[i] = cv[i] + 1
                    break
            s += 1
        i += 1


@micropython.viper
def middle(tb: ptr32, n: int, px: int, py: int, t: int, r: int, out: ptr32) -> int:
    # the worth-weighted middle of the threats within r px (x16) of (px, py) t ms on:
    # out[0], out[1] (x16 px). returns how many there are (only those with worth count)
    r2 = r * r
    sx = 0
    sy = 0
    sw = 0
    count = 0
    i = 0
    while i < n:
        b = 4 + i * 5
        w = tb[b + 4]
        if w > 0:
            x = tb[b] + tb[b + 2] * t // 1000
            y = tb[b + 1] + tb[b + 3] * t // 1000
            dx = x - px
            dy = y - py
            if dx < r and dx > 0 - r and dy < r and dy > 0 - r:
                if dx * dx + dy * dy < r2:
                    sx += x * w
                    sy += y * w
                    sw += w
                    count += 1
        i += 1
    if sw > 0:
        out[0] = sx // sw
        out[1] = sy // sw
    return count
