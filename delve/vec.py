# Delve's drawing helpers, in viper for speed. colours are framebuffer words (RGBA bytes,
# as signed ints). in a tile, 0 means see-through. the screen is 128 pixels square
from array import array


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


BLACK = ink(0, 0, 0)


@micropython.viper
def rect(fb: ptr32, x: int, y: int, w: int, h: int, c: int):
    # a filled rectangle, clipped
    x0 = x
    y0 = y
    x1 = x + w
    y1 = y + h
    if x0 < 0:
        x0 = 0
    if y0 < 0:
        y0 = 0
    if x1 > 128:
        x1 = 128
    if y1 > 128:
        y1 = 128
    yy = y0
    while yy < y1:
        k = (yy << 7) + x0
        e = (yy << 7) + x1
        while k < e:
            fb[k] = c
            k += 1
        yy += 1


@micropython.viper
def cave(fb: ptr32, tiles: ptr32, g: ptr8, f: ptr8, tmap: ptr8, anim: ptr8, v: ptr32):
    # the visible part of the cave, each pixel written once. v: width, height (tiles),
    # camera x, y (pixels), the screen rows it fills (top, bottom), animation frame, how far
    # through the tick (0-256), the background colour. a tile that moved this tick (flag 2;
    # bits 2-3 say which way: 1 down, 2 left, 3 right) is drawn sliding from where it was.
    # in a dark cave (v[9] set) the lamp is worked in as it's drawn, so each pixel is
    # still written once: v[10], v[11] the lamp's centre on screen, v[12], v[13] the
    # squares of its radii (full light inside the first, an eighth beyond the second,
    # fading between), v[14] the dimmed background, v[15] the fade's step, about
    # (224 << 16) // (v[13] - v[12]) (a multiply is cheaper than a divide), v[16] where
    # the dimmed tiles start in tiles. a tile wholly past the outer radius comes from the
    # dimmed tiles as it is; only tiles crossing the fading ring go pixel by pixel
    W = v[0]
    H = v[1]
    cx = v[2]
    cy = v[3]
    top = v[4]
    bot = v[5]
    fr = v[6]
    back = 256 - v[7]
    bg = v[8]
    lamp = v[9]
    lx = v[10]
    ly = v[11]
    la = v[12]
    lb = v[13]
    bgd = v[14]
    fade = v[15]
    doff = v[16]
    alpha = 0 - 16777216
    c0 = cx >> 3
    r0 = cy >> 3
    ox = cx & 7
    oy = cy & 7
    rows = ((bot - top) >> 3) + 2
    sh = (back << 3) >> 8
    p = 0
    while p < 2:
        r = 0
        while r < rows:
            ty = r0 + r
            if ty >= H:
                break
            sy0 = top + (r << 3) - oy
            c = 0
            while c < 17:
                tx = c0 + c
                if tx >= W:
                    break
                i = ty * W + tx
                t = g[i]
                fl = f[i]
                sx = (c << 3) - ox
                sy = sy0
                idx = 0
                go = 1
                if p == 0:
                    if (fl & 2) == 0:
                        idx = tmap[(t << 3) + ((fr * anim[t] + tx * 3 + ty * 5) & 7)]
                else:
                    if (fl & 2) == 0:
                        go = 0
                    else:
                        idx = tmap[(t << 3) + ((fr * anim[t] + tx * 3 + ty * 5) & 7)]
                        d = (fl >> 2) & 3
                        if d == 1:
                            sy = sy0 - sh
                        elif d == 2:
                            sx = sx + sh
                        elif d == 3:
                            sx = sx - sh
                if go:
                    base = idx << 6
                    fill = bg
                    mode = 0  # 0: as it is, 1: all dimmed, 2: pixel by pixel
                    if lamp:
                        # the nearest and furthest points of the tile from the lamp
                        nx = lx
                        if nx < sx:
                            nx = sx
                        elif nx > sx + 7:
                            nx = sx + 7
                        ny = ly
                        if ny < sy:
                            ny = sy
                        elif ny > sy + 7:
                            ny = sy + 7
                        if (nx - lx) * (nx - lx) + (ny - ly) * (ny - ly) >= lb:
                            mode = 1
                            base += doff
                            fill = bgd
                        else:
                            fx = lx - sx
                            if sx + 7 - lx > fx:
                                fx = sx + 7 - lx
                            fy = ly - sy
                            if sy + 7 - ly > fy:
                                fy = sy + 7 - ly
                            if fx * fx + fy * fy > la:
                                mode = 2
                    yy = 0
                    while yy < 8:
                        py = sy + yy
                        if py >= top and py < bot:
                            row = py << 7
                            k = base + (yy << 3)
                            xx = 0
                            if mode < 2:
                                while xx < 8:
                                    px = sx + xx
                                    if px >= 0 and px < 128:
                                        col = tiles[k + xx]
                                        if col != 0:
                                            fb[row + px] = col
                                        elif p == 0:
                                            fb[row + px] = fill
                                    xx += 1
                            else:
                                dy = py - ly
                                dy2 = dy * dy
                                while xx < 8:
                                    px = sx + xx
                                    if px >= 0 and px < 128:
                                        dx = px - lx
                                        d2 = dx * dx + dy2
                                        if d2 >= lb:
                                            col = tiles[k + xx + doff]
                                            if col == 0 and p == 0:
                                                col = bgd
                                        else:
                                            col = tiles[k + xx]
                                            if col == 0 and p == 0:
                                                col = bg
                                            if col != 0 and d2 > la:
                                                kk = 256 - (((d2 - la) * fade) >> 16)
                                                cr = ((col & 255) * kk) >> 8
                                                cg = (((col >> 8) & 255) * kk) >> 8
                                                cb = (((col >> 16) & 255) * kk) >> 8
                                                col = cr | (cg << 8) | (cb << 16) | alpha
                                        if col != 0:
                                            fb[row + px] = col
                                    xx += 1
                        yy += 1
                c += 1
            r += 1
        p += 1


@micropython.viper
def dimmed(t: ptr32, n: int):
    # the second half of a tile set (from n) as the first at an eighth of the brightness;
    # see-through stays see-through
    alpha = 0 - 16777216
    i = 0
    while i < n:
        c = t[i]
        if c != 0:
            t[n + i] = ((c >> 3) & 0x1F1F1F) | alpha
        else:
            t[n + i] = 0
        i += 1


@micropython.viper
def sprite(fb: ptr32, tiles: ptr32, idx: int, x: int, y: int, top: int, bot: int):
    # one 8x8 tile at a screen position, see-through, between rows top and bot
    base = idx << 6
    yy = 0
    while yy < 8:
        py = y + yy
        if py >= top and py < bot:
            row = py << 7
            k = base + (yy << 3)
            xx = 0
            while xx < 8:
                px = x + xx
                if px >= 0 and px < 128:
                    col = tiles[k + xx]
                    if col != 0:
                        fb[row + px] = col
                xx += 1
        yy += 1


@micropython.viper
def lsprite(fb: ptr32, tiles: ptr32, idx: int, x: int, y: int, v: ptr32):
    # sprite() under the lamp, with cave()'s v: rows v[4] to v[5], and in a dark cave
    # (v[9]) lit the same way as the cave around it
    top = v[4]
    bot = v[5]
    lamp = v[9]
    lx = v[10]
    ly = v[11]
    la = v[12]
    lb = v[13]
    fade = v[15]
    doff = v[16]
    alpha = 0 - 16777216
    base = idx << 6
    yy = 0
    while yy < 8:
        py = y + yy
        if py >= top and py < bot:
            row = py << 7
            k = base + (yy << 3)
            dy = py - ly
            dy2 = dy * dy
            xx = 0
            while xx < 8:
                px = x + xx
                if px >= 0 and px < 128:
                    col = tiles[k + xx]
                    if col != 0:
                        if lamp:
                            dx = px - lx
                            d2 = dx * dx + dy2
                            if d2 >= lb:
                                col = tiles[k + xx + doff]
                            elif d2 > la:
                                kk = 256 - (((d2 - la) * fade) >> 16)
                                cr = ((col & 255) * kk) >> 8
                                cg = (((col >> 8) & 255) * kk) >> 8
                                cb = (((col >> 16) & 255) * kk) >> 8
                                col = cr | (cg << 8) | (cb << 16) | alpha
                        fb[row + px] = col
                xx += 1
        yy += 1


@micropython.viper
def pixels(fb: ptr32, pts: ptr32):
    # pts: count, then x, y, colour for each
    n = pts[0]
    i = 0
    while i < n:
        x = pts[1 + i * 3]
        y = pts[2 + i * 3]
        if x >= 0 and x < 128 and y >= 0 and y < 128:
            fb[(y << 7) + x] = pts[3 + i * 3]
        i += 1


@micropython.viper
def sparks(fb: ptr32, ps: ptr32, dt_ms: int, v: ptr32):
    # moves, fades and draws the sparks, dropping spent ones. ps: count, then for each:
    # x, y (x16 pixels in the cave), vx, vy (x16 pixels a second), ms left, colour
    # (r | g << 8 | b << 16). v: camera x, y (pixels), top and bottom screen rows, gravity
    cx = v[0] << 4
    cy = v[1] << 4
    top = v[2]
    bot = v[3]
    grav = v[4]
    n = ps[0]
    out = 0
    i = 0
    while i < n:
        b = 1 + i * 6
        life = ps[b + 4] - dt_ms
        if life > 0:
            vx = ps[b + 2]
            vy = ps[b + 3] + grav * dt_ms // 1000
            x = ps[b] + vx * dt_ms // 1000
            y = ps[b + 1] + vy * dt_ms // 1000
            c = ps[b + 5]
            o = 1 + out * 6
            ps[o] = x
            ps[o + 1] = y
            ps[o + 2] = (vx * 250) >> 8
            ps[o + 3] = (vy * 250) >> 8
            ps[o + 4] = life
            ps[o + 5] = c
            out += 1
            k = life * 400 // 1000
            if k > 256:
                k = 256
            px = (x - cx) >> 4
            py = ((y - cy) >> 4) + top
            if px >= 0 and px < 128 and py >= top and py < bot:
                r = ((c & 255) * k) >> 8
                g = (((c >> 8) & 255) * k) >> 8
                bb = (((c >> 16) & 255) * k) >> 8
                fb[(py << 7) + px] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        i += 1
    ps[0] = out


@micropython.viper
def iris(fb: ptr32, sp: ptr32, top: int, blk: int):
    # black outside a circle: sp[y] is the half-width open on row y (below 0: closed),
    # sp[128 + y] the circle's centre x
    y = top
    while y < 128:
        hw = sp[y]
        row = y << 7
        x0 = 128
        x1 = 0
        if hw >= 0:
            x0 = sp[128 + y] - hw
            x1 = sp[128 + y] + hw + 1
        x = 0
        while x < 128:
            if x < x0 or x >= x1:
                fb[row + x] = blk
            x += 1
        y += 1


@micropython.viper
def fade(fb: ptr32, n: int, keep: int):
    # every pixel's colour times keep/256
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
def glow(fb: ptr32, pts: ptr32, top: int):
    # warm light added to pixels: pts: count, then x, y, strength (0-255) for each
    n = pts[0]
    i = 0
    while i < n:
        x = pts[1 + i * 3]
        y = pts[2 + i * 3]
        if x >= 0 and x < 128 and y >= top and y < 128:
            k = pts[3 + i * 3]
            c = fb[(y << 7) + x]
            r = (c & 255) + k
            g = ((c >> 8) & 255) + ((k * 220) >> 8)
            b = ((c >> 16) & 255) + ((k * 120) >> 8)
            if r > 255:
                r = 255
            if g > 255:
                g = 255
            if b > 255:
                b = 255
            fb[(y << 7) + x] = r | (g << 8) | (b << 16) | (0 - 16777216)
        i += 1
