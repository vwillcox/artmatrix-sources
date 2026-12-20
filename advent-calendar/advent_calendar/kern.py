# Advent Calendar: the per-pixel drawing, in viper. Pixels are 128 x 128 framebuffer words,
# r | g << 8 | b << 16 | 255 << 24 (signed).
import micropython
from micropython import const

OPAQUE = const(-16777216)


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
def bulbs(fb: ptr32, pos: ptr32, col: ptr32, ph: ptr8, n: int, t: int, spr: ptr8, tab: ptr8):
    # n fairy lights. Bulb i is centred on pos[2i], pos[2i+1], its colour col[i]
    # (r | g << 8 | b << 16) at tab[(t + ph[i]) & 63] / 256 of full; spr is its light,
    # 5 x 5 strengths 0..255, added to what is there. Bulbs off the screen are skipped
    i = 0
    while i < n:
        x0 = pos[2 * i] - 2
        y0 = pos[2 * i + 1] - 2
        if x0 < -4 or x0 > 127 or y0 < -4 or y0 > 127:
            i += 1
            continue
        lv = tab[(t + ph[i]) & 63]
        c = col[i]
        r = ((c & 255) * lv) >> 8
        g = (((c >> 8) & 255) * lv) >> 8
        b = (((c >> 16) & 255) * lv) >> 8
        sy = 0
        while sy < 5:
            y = y0 + sy
            if y >= 0 and y < 128:
                sx = 0
                row = y * 128
                while sx < 5:
                    x = x0 + sx
                    k = spr[sy * 5 + sx]
                    if k and x >= 0 and x < 128:
                        p = fb[row + x]
                        pr = (p & 255) + ((r * k) >> 8)
                        pg = ((p >> 8) & 255) + ((g * k) >> 8)
                        pb = ((p >> 16) & 255) + ((b * k) >> 8)
                        if pr > 255:
                            pr = 255
                        if pg > 255:
                            pg = 255
                        if pb > 255:
                            pb = 255
                        fb[row + x] = pr | (pg << 8) | (pb << 16) | OPAQUE
                    sx += 1
            sy += 1
        i += 1


@micropython.viper
def flakes(fb: ptr32, f: ptr32, n: int, dt: int, rng: ptr32):
    # gentle snow: flake i is f[3i] x and f[3i+1] y in 1/256 px, f[3i+2] its speed. Each falls,
    # drifts and is added to the picture as a soft dot; one that leaves the bottom starts again
    # at the top. rng holds a 16-bit LCG's state
    i = 0
    while i < n:
        sp = f[3 * i + 2]
        y = f[3 * i + 1] + sp * dt
        x = f[3 * i] + (((((y >> 9) + i * 13) & 31) - 15) * dt >> 2)
        if y >= 33024 or x < 0 or x >= 32768:
            s = (rng[0] * 25173 + 13849) & 65535
            rng[0] = s
            x = s >> 1
            y = 0
        f[3 * i] = x
        f[3 * i + 1] = y
        px = x >> 8
        py = y >> 8
        if py < 128:
            a = 40 + sp * 24
            j = py * 128 + px
            p = fb[j]
            pr = (p & 255) + a
            pg = ((p >> 8) & 255) + a
            pb = ((p >> 16) & 255) + a
            if pr > 255:
                pr = 255
            if pg > 255:
                pg = 255
            if pb > 255:
                pb = 255
            fb[j] = pr | (pg << 8) | (pb << 16) | OPAQUE
        i += 1
