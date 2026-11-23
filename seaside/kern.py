# Seaside's drawing, in viper. Everything a scene needs is in one int array per scene, T
# (offsets below), plus four texture tiles in TEX (tex.bin), the scene's static picture
# bg (sky, clouds, land and dry sand, as framebuffer words) and its state st (a byte of
# wetness then a byte of foam for each pixel of the shore band).
#
# Pixels are framebuffer words: r | g << 8 | b << 16 | 255 << 24, signed.
import micropython
from micropython import const

OPAQUE = const(-16777216)

# T: per row (16 ints), per column (8), the sea's palettes, the wet sand's look by
# wetness, glitter colours, water opacity by depth, params, three wave slots, a sine
ROW = const(0)
COL = const(2048)
PAL = const(3072)
WET = const(4096)
GLIT = const(5120)
ALPHA = const(5184)  # water opacity by depth, 1/4 px
P = const(5248)
WAVE = const(5376)
SINE = const(5424)
TSIZE = const(5680)

# per row
R_V1 = const(0)  # which texture row layer 1 starts at, 1/256 texel
R_V2 = const(1)
R_DU = const(2)  # texels per screen pixel, 1/256
R_U1 = const(3)  # layer 1's texel at x=0, 1/256
R_U2 = const(4)
R_PAL = const(5)  # where in T the row's sea palette starts
R_SWZ = const(6)  # where the row sits in the swell, sine steps x16
R_SWA = const(7)  # how strongly the swell shows, palette steps x1024/4096
R_GX = const(8)  # the sun's path on the water: centre, strength 0..256, falloff x256 a px
R_GPK = const(9)
R_GSL = const(10)
R_CR = const(11)  # the row's sky or sand colour x16
R_CG = const(12)
R_CB = const(13)
R_AUX = const(14)  # sky rows: cloud colour; sand rows: grain strength
R_RIP = const(15)  # sand rows: the ripple marks' phase, sine steps x16

# per column
C_B = const(0)  # where the still sea meets the sand, 1/16 px
C_L = const(1)  # how far the backwash falls back, 1/16 px
C_E = const(2)  # this frame: the water's edge << 16 | C_L, in one word
C_FT = const(3)  # the face of an incoming wave: top << 16 | bottom, 1/16 px, or 0
C_FA = const(5)  # and how bright it is
C_LAND = const(6)  # height of distant land above the horizon, 1/16 px
C_WRACK = const(7)  # the high water mark, 1/16 px

# params
P_H = const(0)  # horizon row
P_Y0 = const(1)  # shore band rows y0..y1-1
P_Y1 = const(2)
P_FRAME = const(3)
P_S1 = const(4)  # ripple layers' scroll down and across, 1/256 texel
P_S2 = const(5)
P_O1 = const(6)
P_O2 = const(7)
P_SWP = const(8)  # the swell's phase, sine steps x16
P_LX = const(9)  # foam lace drift
P_LY = const(10)
P_FOAM = const(11)  # colours
P_GLOW = const(12)
P_FACE = const(13)
P_FULL = const(14)  # 1: draw every pixel of the band this frame
P_SX = const(15)  # sun, x2 for half pixels
P_SY = const(16)
P_SR2 = const(17)  # sun disc radius squared, x4
P_A1 = const(18)  # glare: a wide glow and a tight one, strength x1024 and spread
P_W1 = const(19)
P_A2 = const(20)
P_W2 = const(21)
P_GC = const(22)  # glare colour
P_CORE = const(23)  # the sun's disc
P_FDW = const(24)  # foam fading in water and on sand, a frame
P_FDS = const(25)
P_FW = const(27)  # foam band width, 1/16 px
P_FACEW = const(28)
P_R0 = const(29)  # backwash below C_B, 1/16 px
P_DEEP = const(30)  # how fast the water gets deep seawards of C_L, x256
P_RIPT = const(31)  # the still edge's wobble
P_CY0 = const(32)  # cloud band rows
P_CY1 = const(33)
P_COFF = const(34)  # cloud drift, 1/16 px
P_DRY = const(35)  # how fast wet sand dries
P_FROM = const(37)  # rows for a staged fill
P_TO = const(38)
P_GLINT = const(39)  # the sun's glints on wet sand
P_LANDC = const(40)  # distant land colour
P_HAZE = const(41)  # sky colour at the horizon
P_SOX = const(42)  # sand texture offsets
P_SOY = const(43)
P_SRA = const(44)  # sand ripple strength
P_SPA = const(45)  # sand patch strength
P_WRACK = const(46)  # wrack colour
P_CNT = const(48)  # counts for the profile: sea, water, sand pixels drawn
P_UWR = const(56)  # how much sand darkens under the water, per channel x256
P_UWG = const(57)
P_UWB = const(58)
P_SKIP = const(59)  # if frames run long: 1 draws the deep water's rows on alternate frames, 2 every row
P_YDEEP = const(60)  # rows above this are always deep water this frame
# the real day's light (sun.py), all zero or the day's own in the midday look
P_STARS = const(61)  # how bright the stars are, of 256
P_MX = const(62)  # the moon, x2 for half pixels, and its glow: strength x1024, spread, colour
P_MY = const(63)
P_MGA = const(64)
P_MGW = const(65)
P_MGC = const(66)
P_GTS = const(67)  # the wet sand's sheen under the sun's path, per channel x16: r | g<<8 | b<<16
P_GLC = const(68)  # and the colour its glints add
P_SHELL = const(69)  # bits of shell along the high water mark

# per wave slot (16 ints)
W_ON = const(0)
W_TAU = const(1)  # ms since it started breaking
W_TA = const(2)  # ms rolling in, running up the sand, falling back
W_TU = const(3)
W_TD = const(4)
W_IA = const(5)  # 65536 // those
W_IU = const(6)
W_ID = const(7)
W_D = const(8)  # how far out it breaks, 1/16 px
W_R = const(9)  # how far up the sand it runs, 1/16 px
W_DL = const(10)  # ms later per px across, x16 (a wave coming in at an angle)
W_X0 = const(11)
W_OFF = const(12)  # where in the noise its shape comes from
W_AMP = const(13)  # how much its reach varies across, of 256
W_STR = const(14)  # foam
W_JIT = const(15)  # how lacy its edge is, 1/16 px

# texture tiles in TEX
RIP = const(0)
LACE = const(16384)
FBM = const(32768)
GRAIN = const(49152)


@micropython.viper
def ramp(T: ptr32, at: int, c0: int, c1: int, c2: int):
    # 64 colours at T[at]: c0 to c1 over the first half, c1 to c2 over the second
    k = 0
    while k < 64:
        if k < 32:
            a = c0
            b = c1
            f = k << 3
        else:
            a = c1
            b = c2
            f = (k - 32) * 263 >> 5
        rb = ((((a & 0xff00ff) * (256 - f)) + ((b & 0xff00ff) * f)) >> 8) & 0xff00ff
        gg = ((((a & 0xff00) * (256 - f)) + ((b & 0xff00) * f)) >> 8) & 0xff00
        T[at + k] = OPAQUE | rb | gg
        k += 1


@micropython.viper
def wet_table(T: ptr32, dark: int, sheen: int):
    # how sand looks at each wetness 0..255: three channel factors x256 and the
    # sky's sheen to add. dark is how much each channel darkens when soaked (r | g<<8 |
    # b<<16, of 256); the sheen shows for the last bit of wetness, the glossy film
    dr = dark & 255
    dg = (dark >> 8) & 255
    db = (dark >> 16) & 255
    sr = sheen & 255
    sg = (sheen >> 8) & 255
    sb = (sheen >> 16) & 255
    w = 0
    while w < 256:
        c = (w - 20) * 256 // 215
        if c < 0:
            c = 0
        if c > 256:
            c = 256
        f = (c * c * (768 - 2 * c)) >> 16
        at = WET + (w << 2)
        T[at] = 256 - ((dr * f) >> 8)
        T[at + 1] = 256 - ((dg * f) >> 8)
        T[at + 2] = 256 - ((db * f) >> 8)
        s = 0
        if w > 196:
            s = (w - 196) * 256 // 59
            s = (s * s) >> 8
        T[at + 3] = ((sr * s) >> 8) | (((sg * s) >> 8) << 8) | (((sb * s) >> 8) << 16)
        w += 1


@micropython.viper
def fill_sky(bg: ptr32, T: ptr32, tex: ptr8):
    # rows P_FROM..P_TO-1 of the sky: the row's colour, the sun's glare and its disc,
    # dithered from x16
    sx = T[P + P_SX]
    sy = T[P + P_SY]
    r2 = T[P + P_SR2]
    a1 = T[P + P_A1]
    w1 = T[P + P_W1]
    a2 = T[P + P_A2]
    w2 = T[P + P_W2]
    gc = T[P + P_GC]
    gr = gc & 255
    gg = (gc >> 8) & 255
    gb = (gc >> 16) & 255
    core = T[P + P_CORE]
    # at night: stars, and the moon's glow
    stars = T[P + P_STARS]
    mx = T[P + P_MX]
    my = T[P + P_MY]
    mga = T[P + P_MGA]
    mgw = T[P + P_MGW]
    mgc = T[P + P_MGC]
    h = T[P + P_H]
    y = T[P + P_FROM]
    y1 = T[P + P_TO]
    while y < y1:
        r = ROW + (y << 4)
        cr = T[r + R_CR]
        cg = T[r + R_CG]
        cb = T[r + R_CB]
        dy = (y << 1) + 1 - sy
        mdy = (y << 1) + 1 - my
        # fewer, fainter stars down toward the haze on the horizon
        sfade = 0
        if stars > 0:
            sfade = (stars * (h - y) * 2) // h
            if sfade > stars:
                sfade = stars
        x = 0
        while x < 128:
            dx = (x << 1) + 1 - sx
            d2 = dx * dx + dy * dy
            g = (a1 * w1) // (w1 + d2) + (a2 * w2) // (w2 + d2)
            n = tex[GRAIN + ((y & 127) << 7) + x] >> 4
            red = (cr + ((gr * g) >> 6) + n) >> 4
            grn = (cg + ((gg * g) >> 6) + n) >> 4
            blu = (cb + ((gb * g) >> 6) + n) >> 4
            if mga > 0:
                mdx = (x << 1) + 1 - mx
                gm = (mga * mgw) // (mgw + mdx * mdx + mdy * mdy)
                red += ((mgc & 255) * gm) >> 10
                grn += (((mgc >> 8) & 255) * gm) >> 10
                blu += (((mgc >> 16) & 255) * gm) >> 10
            if sfade > 0:
                s = tex[GRAIN + ((((y * 37) ^ (x * 11)) + 5) & 16383)]
                if s > 251:
                    b = ((s - 251) * 50 + (tex[FBM + (((y * 9) & 127) << 7) + ((x * 13) & 127)] >> 2)) * sfade >> 8
                    red += b
                    grn += b
                    blu += b + (b >> 3)
            if d2 < r2 + 6:
                # the disc, with a soft rim
                k = 256
                if d2 > r2 - 6:
                    k = (r2 + 6 - d2) * 256 // 12
                red = red + ((((core & 255) - red) * k) >> 8)
                grn = grn + ((((core >> 8) & 255) - grn) * k >> 8)
                blu = blu + ((((core >> 16) & 255) - blu) * k >> 8)
            if red > 255:
                red = 255
            if grn > 255:
                grn = 255
            if blu > 255:
                blu = 255
            bg[(y << 7) + x] = OPAQUE | red | (grn << 8) | (blu << 16)
            x += 1
        y += 1


@micropython.viper
def fill_land(bg: ptr32, T: ptr32, tex: ptr8):
    # distant land standing on the horizon, hazy, its top edge antialiased
    h = T[P + P_H]
    base = T[P + P_LANDC]
    lr = base & 255
    lg = (base >> 8) & 255
    lb = (base >> 16) & 255
    x = 0
    while x < 128:
        top = (h << 4) - T[COL + (x << 3) + C_LAND]
        if top < (h << 4):
            y = top >> 4
            while y < h:
                k = 256
                if y == (top >> 4):
                    k = (16 - (top & 15)) << 4
                # a little lighter higher up, and patchy
                n = tex[FBM + ((y & 127) << 7) + ((x * 3) & 127)] - 128
                s = 256 + (n >> 2) - ((h - y) << 1)
                red = (lr * s) >> 8
                grn = (lg * s) >> 8
                blu = (lb * s) >> 8
                p = (y << 7) + x
                under = bg[p]
                red = ((under & 255) * (256 - k) + red * k) >> 8
                grn = (((under >> 8) & 255) * (256 - k) + grn * k) >> 8
                blu = (((under >> 16) & 255) * (256 - k) + blu * k) >> 8
                if red > 255:
                    red = 255
                if grn > 255:
                    grn = 255
                if blu > 255:
                    blu = 255
                bg[p] = OPAQUE | red | (grn << 8) | (blu << 16)
                y += 1
        x += 1


@micropython.viper
def fill_sand(bg: ptr32, T: ptr32, tex: ptr8):
    # rows P_FROM..P_TO-1 of dry sand: the row's colour, broad patches, ripple marks, grain
    # and the odd bright or dark speck, and a line of wrack along the high water mark
    ox = T[P + P_SOX]
    oy = T[P + P_SOY]
    ra = T[P + P_SRA]
    pa = T[P + P_SPA]
    wrack = T[P + P_WRACK]
    shell = T[P + P_SHELL]
    y = T[P + P_FROM]
    y1 = T[P + P_TO]
    while y < y1:
        r = ROW + (y << 4)
        cr = T[r + R_CR]
        cg = T[r + R_CG]
        cb = T[r + R_CB]
        ga = T[r + R_AUX]
        rph = T[r + R_RIP]
        ty = ((y + oy) & 127) << 7
        y16 = (y << 4) + 8
        x = 0
        while x < 128:
            j = ty + ((x + ox) & 127)
            f = tex[FBM + j] - 128
            g = tex[GRAIN + j] - 128
            rip = T[SINE + (((rph + (x << 2) + f * 6) >> 4) & 255)]
            k = 4096 + ((f * pa) >> 4) + ((g * ga) >> 4) + ((rip * ra) >> 10)
            s = tex[GRAIN + (j ^ 0x2a5f)]
            if s > 253:
                k += 650
            elif s < 2:
                k -= 700
            n = tex[GRAIN + (((y * 7) & 127) << 7) + ((x * 5 + 31) & 127)] >> 4
            red = ((cr * k) >> 12) + n
            grn = ((cg * k) >> 12) + n
            blu = ((cb * k) >> 12) + n
            # wrack: bits of weed and shell along the high water mark
            dw = y16 - T[COL + (x << 3) + C_WRACK]
            if dw > -20 and dw < 20:
                if s > 200 and s < 222:
                    red = (red * 3 + (wrack & 255) * 16) >> 2
                    grn = (grn * 3 + ((wrack >> 8) & 255) * 16) >> 2
                    blu = (blu * 3 + ((wrack >> 16) & 255) * 16) >> 2
                elif s > 240 and s < 247:
                    red = (shell & 255) << 4
                    grn = ((shell >> 8) & 255) << 4
                    blu = ((shell >> 16) & 255) << 4
            red >>= 4
            grn >>= 4
            blu >>= 4
            if red > 255:
                red = 255
            if grn > 255:
                grn = 255
            if blu > 255:
                blu = 255
            if red < 0:
                red = 0
            if grn < 0:
                grn = 0
            if blu < 0:
                blu = 0
            bg[(y << 7) + x] = OPAQUE | red | (grn << 8) | (blu << 16)
            x += 1
        y += 1


@micropython.viper
def clouds(cl: ptr8, blobs: ptr32, tex: ptr8, rows: int):
    # soft blobs into the cloud strip (256 across, wrapping): per blob x, y, across,
    # up, down (x16) and density; flat-ish bottoms, frayed by noise. blobs end at -1
    i = 0
    while blobs[i] >= 0:
        cx = blobs[i]
        cy = blobs[i + 1]
        rx = blobs[i + 2]
        ru = blobs[i + 3]
        rd = blobs[i + 4]
        dens = blobs[i + 5]
        ix = 16777216 // (rx * rx)
        iu = 16777216 // (ru * ru)
        idn = 16777216 // (rd * rd)
        y = (cy - ru) >> 4
        if y < 0:
            y = 0
        yend = ((cy + rd) >> 4) + 1
        if yend > rows:
            yend = rows
        while y < yend:
            dy = (y << 4) + 8 - cy
            if dy < 0:
                fy = (dy * dy * iu) >> 12
            else:
                fy = (dy * dy * idn) >> 12
            x = (cx - rx) >> 4
            xend = ((cx + rx) >> 4) + 1
            while x < xend:
                dx = (x << 4) + 8 - cx
                d = ((dx * dx * ix) >> 12) + fy
                if d < 4096:
                    n = tex[FBM + ((y & 127) << 7) + ((x * 2) & 127)] - 128
                    a = ((4096 - d) >> 3) + n * 2
                    a = (a * dens) >> 8
                    if a > 255:
                        a = 255
                    if a > 0:
                        p = (y << 8) + (x & 255)
                        if cl[p] < a:
                            cl[p] = a
                x += 1
            y += 1
        i += 6


@micropython.viper
def sky_comp(bg: ptr32, sky: ptr32, cl: ptr8, T: ptr32):
    # the cloud rows: clear sky from sky, clouds over it from the strip at its drift
    y0 = T[P + P_CY0]
    y1 = T[P + P_CY1]
    off = T[P + P_COFF]
    y = y0
    while y < y1:
        cc = T[ROW + (y << 4) + R_AUX]
        crb = cc & 0xff00ff
        cgg = cc & 0xff00
        srow = (y - y0) << 7
        crow = (y - y0) << 8
        u = off
        x = 0
        while x < 128:
            c0 = cl[crow + ((u >> 4) & 255)]
            c1 = cl[crow + (((u >> 4) + 1) & 255)]
            f = u & 15
            a = (c0 * (16 - f) + c1 * f) >> 4
            s = sky[srow + x]
            if a == 0:
                bg[(y << 7) + x] = s
            else:
                a = a + 1
                rb = ((((s & 0xff00ff) * (256 - a)) + (crb * a)) >> 8) & 0xff00ff
                gg = ((((s & 0xff00) * (256 - a)) + (cgg * a)) >> 8) & 0xff00
                bg[(y << 7) + x] = OPAQUE | rb | gg
            u += 16
            x += 1
        y += 1


@micropython.viper
def init_state(st: ptr8, T: ptr32, tex: ptr8):
    # the band as a wave has just left it: wet up to a ragged line, foam-free
    y0 = T[P + P_Y0]
    y1 = T[P + P_Y1]
    n = (y1 - y0) << 7
    y = y0
    while y < y1:
        y16 = (y << 4) + 8
        x = 0
        while x < 128:
            i = ((y - y0) << 7) + x
            c = COL + (x << 3)
            reach = T[c + C_B] + ((T[c + C_WRACK] - T[c + C_B]) >> 1)
            reach += (tex[FBM + ((y & 127) << 7) + x] - 128) >> 2
            w = 0
            if y16 < T[c + C_L]:
                w = 255
            elif y16 < reach:
                w = 255 - (((y16 - T[c + C_L]) * 160) // (reach - T[c + C_L] + 1))
                if w < 0:
                    w = 0
                if w > 160:
                    w = 160
            st[i] = w
            st[n + i] = 0
            x += 1
        y += 1


@micropython.viper
def fronts(T: ptr32, st: ptr8, tex: ptr8):
    # each column's water edge this frame, from the still sea and each wave in, and the
    # foam each wave lays down where it is breaking or running
    y0 = T[P + P_Y0]
    y1 = T[P + P_Y1]
    n = (y1 - y0) << 7
    fw = T[P + P_FW]
    facew = T[P + P_FACEW]
    r0 = T[P + P_R0]
    rip = T[P + P_RIPT]
    deep = 99999
    x = 0
    while x < 128:
        c = COL + (x << 3)
        b = T[c + C_B]
        rest = T[c + C_L]
        if rest < deep:
            deep = rest
        e = rest + ((T[SINE + ((x * 3 + rip) & 255)] * 5) >> 10)
        ft = 0
        fbt = 0
        fa = 0
        k = 0
        while k < 3:
            w = WAVE + (k << 4)
            if T[w + W_ON] != 0:
                t = T[w + W_TAU] - (((x - T[w + W_X0]) * T[w + W_DL]) >> 4)
                ta = T[w + W_TA]
                tu = T[w + W_TU]
                td = T[w + W_TD]
                if t >= 0 and t < ta + tu + td:
                    off = T[w + W_OFF]
                    # its reach and lacy edge vary across, from the soft noise at half
                    # resolution, so neighbouring columns stay close
                    row = FBM + (((off >> 7) & 127) << 7) + (off & 63)
                    xf = x & 3
                    n1 = (tex[row + (x >> 2)] * (4 - xf) + tex[row + (x >> 2) + 1] * xf) >> 2
                    reach = (T[w + W_R] * (256 + (((n1 - 128) * T[w + W_AMP]) >> 7))) >> 8
                    # scallops: two slow waves across, each wave its own lengths and
                    # phases, roughened by the soft noise
                    row = FBM + ((((off >> 5) + 53) & 127) << 7) + ((off >> 4) & 63)
                    n2 = (tex[row + (x >> 2)] * (4 - xf) + tex[row + (x >> 2) + 1] * xf) >> 2
                    s1 = T[SINE + ((((x * (96 + (off & 63))) >> 4) + off) & 255)]
                    s2 = T[SINE + ((((x * (220 + ((off >> 6) & 127))) >> 4) + (off >> 3)) & 255)]
                    jit = ((s1 * 2 + s2 + (n2 - 128) * 10) * T[w + W_JIT]) >> 12
                    strength = T[w + W_STR]
                    if t < ta:
                        u = (t * T[w + W_IA]) >> 8
                        pos = ((u - 256) * T[w + W_D]) >> 8
                        jit = (jit * u) >> 8
                        if u < 128:
                            strength = (strength * u) >> 7
                        width = fw + ((fw * (256 - u)) >> 8)
                        if fbt == 0:
                            fbt = b + pos + jit - width
                            ft = fbt - facew
                            fa = (u * 110) >> 8
                    elif t < ta + tu:
                        u = ((t - ta) * T[w + W_IU]) >> 8
                        v = 256 - u
                        pos = (reach * (65536 - v * v)) >> 16
                        strength = (strength * (256 - (u >> 1))) >> 8
                        width = fw
                    else:
                        u = ((t - ta - tu) * T[w + W_ID]) >> 8
                        s = (u * u * (768 - 2 * u)) >> 16
                        pos = reach - (((reach + r0) * s) >> 8)
                        strength = (strength * (256 - u)) >> 10
                        width = fw >> 1
                        jit = (jit * (256 - (u >> 1))) >> 8
                    front = b + pos + jit
                    if front > e:
                        e = front
                    # foam along the front
                    if strength > 0:
                        yy = (front - width) >> 4
                        if yy < y0:
                            yy = y0
                        ye = front >> 4
                        if ye >= y1:
                            ye = y1 - 1
                        while yy <= ye:
                            i = n + ((yy - y0) << 7) + x
                            if st[i] < strength:
                                st[i] = strength
                            yy += 1
            k += 1
        T[c + C_E] = (e << 16) | rest
        if fbt > ft and ft > 0:
            T[c + C_FT] = (ft << 16) | fbt
        else:
            T[c + C_FT] = 0
        T[c + C_FA] = fa
        x += 1
    T[P + P_YDEEP] = (deep >> 4) - 2


@micropython.viper
def water(fb: ptr32, bg: ptr32, st: ptr8, T: ptr32, tex: ptr8):
    # the moving part of the picture: the open sea from the horizon, then the shore band,
    # where each pixel is sea, a thin wash over the sand, or sand drying in the sun
    h = T[P + P_H]
    y0 = T[P + P_Y0]
    y1 = T[P + P_Y1]
    n = (y1 - y0) << 7
    frame = T[P + P_FRAME]
    s1 = T[P + P_S1]
    s2 = T[P + P_S2]
    o1 = T[P + P_O1]
    o2 = T[P + P_O2]
    swp = T[P + P_SWP]
    lx = T[P + P_LX]
    ly = T[P + P_LY]
    foamc = T[P + P_FOAM]
    frb = foamc & 0xff00ff
    fgg = foamc & 0xff00
    glow = T[P + P_GLOW]
    grb = glow & 0xff00ff
    ggg = glow & 0xff00
    facec = T[P + P_FACE]
    full = T[P + P_FULL]
    fdw = T[P + P_FDW]
    fds = T[P + P_FDS]
    deep = T[P + P_DEEP]
    dry = T[P + P_DRY]
    glint = T[P + P_GLINT]
    uwr = T[P + P_UWR]
    uwg = T[P + P_UWG]
    uwb = T[P + P_UWB]
    film = (T[WET + (255 << 2) + 3] >> 1) & 0x7f7f7f
    gts = T[P + P_GTS]
    gtr = gts & 255
    gtg = (gts >> 8) & 255
    gtb = (gts >> 16) & 255
    glc = T[P + P_GLC]
    glr = glc & 255
    glg = (glc >> 8) & 255
    glb = (glc >> 16) & 255
    skip = T[P + P_SKIP]
    if full != 0:
        # the screen was just filled with the picture, which has no sea: every row now
        skip = 0
    ydeep = T[P + P_YDEEP]
    nsea = 0
    nwater = 0
    nsand = 0
    y = h
    while y < y1:
        r = ROW + (y << 4)
        row1 = RIP + ((((T[r + R_V1] + s1) >> 8) & 127) << 7)
        row2 = RIP + ((((T[r + R_V2] + s2) >> 8) & 127) << 7)
        du = T[r + R_DU]
        u1 = T[r + R_U1] + o1
        u2 = T[r + R_U2] + o2
        pal = T[r + R_PAL]
        sw = (T[SINE + (((T[r + R_SWZ] - swp) >> 4) & 255)] * T[r + R_SWA]) >> 16
        gx = T[r + R_GX]
        gpk = T[r + R_GPK]
        gsl = T[r + R_GSL]
        line = y << 7
        y16 = (y << 4) + 8
        bi = (y - y0) << 7
        lrow = LACE + (((y + ly) & 127) << 7)
        if skip != 0 and ((y + frame) & 1) != 0 and (y < ydeep or skip > 1):
            y += 1
            continue
        x = 0
        while x < 128:
            p = line + x
            ua = u1
            ub = u2
            u1 += du
            u2 -= du
            if y < y0:
                kind = 1
            else:
                i = bi + x
                c = COL + (x << 3)
                el = T[c + C_E]
                e = el >> 16
                if y16 < e:
                    kind = 2
                else:
                    kind = 0
                    w = st[i]
                    f = st[n + i]
                    if w == 0 and f == 0:
                        kind = 3
                    elif f == 0 and w < 250 and full == 0 and ((y + frame) & 1) != 0:
                        kind = 3
            if kind == 3:
                x += 1
                continue
            if kind != 0:
                # the sea's colour here: two ripple layers, the swell, the sun's path
                a = tex[row1 + ((ua >> 8) & 127)] + tex[row2 + ((ub >> 8) & 127)]
                idx = (a >> 3) + sw
                if idx < 0:
                    idx = 0
                elif idx > 63:
                    idx = 63
                col = T[pal + idx]
                if gpk > 0:
                    dx = x - gx
                    if dx < 0:
                        dx = 0 - dx
                    g = gpk - ((dx * gsl) >> 8)
                    if g > 0:
                        sp = a + g + (tex[GRAIN + row1 + ((ua >> 8) & 127)] >> 1) - 570
                        if sp > 0:
                            sp >>= 1
                            if sp > 63:
                                sp = 63
                            col = T[GLIT + sp]
                        else:
                            k = (g * 3) >> 2
                            rb = ((((col & 0xff00ff) * (256 - k)) + (grb * k)) >> 8) & 0xff00ff
                            gg = ((((col & 0xff00) * (256 - k)) + (ggg * k)) >> 8) & 0xff00
                            col = OPAQUE | rb | gg
                if kind == 1:
                    fb[p] = col
                    nsea += 1
                    x += 1
                    continue
                # water over the shore band: thin near its edge, showing the wet sand
                th = (e - y16) >> 2
                dl = (el & 0xffff) - y16
                if dl > 0:
                    th += (dl * deep) >> 6
                if th < 64:
                    al = T[ALPHA + th]
                    under = bg[p]
                    ur = (((under & 255) * uwr) >> 8) + (film & 255)
                    ug = ((((under >> 8) & 255) * uwg) >> 8) + ((film >> 8) & 255)
                    ub = ((((under >> 16) & 255) * uwb) >> 8) + ((film >> 16) & 255)
                    if ur > 255:
                        ur = 255
                    if ug > 255:
                        ug = 255
                    if ub > 255:
                        ub = 255
                    rb = (((ur | (ub << 16)) * (256 - al) + (col & 0xff00ff) * al) >> 8) & 0xff00ff
                    gg = (((ug << 8) * (256 - al) + (col & 0xff00) * al) >> 8) & 0xff00
                    col = OPAQUE | rb | gg
                fc = T[c + C_FT]
                if fc != 0 and y16 >= (fc >> 16) and y16 < (fc & 0xffff):
                    k = T[c + C_FA]
                    rb = ((((col & 0xff00ff) * (256 - k)) + ((facec & 0xff00ff) * k)) >> 8) & 0xff00ff
                    gg = ((((col & 0xff00) * (256 - k)) + ((facec & 0xff00) * k)) >> 8) & 0xff00
                    col = OPAQUE | rb | gg
                if dl < 8:
                    st[i] = 255
                f = st[n + i]
                fd = fdw
                nwater += 1
            else:
                # sand: wet darkens it and the glossy film reflects the sky, then it dries
                under = bg[p]
                at = WET + (w << 2)
                red = ((under & 255) * T[at]) >> 8
                grn = (((under >> 8) & 255) * T[at + 1]) >> 8
                blu = (((under >> 16) & 255) * T[at + 2]) >> 8
                sh = T[at + 3]
                if sh != 0:
                    red += sh & 255
                    grn += (sh >> 8) & 255
                    blu += (sh >> 16) & 255
                    if gpk > 0:
                        dx = x - gx
                        if dx < 0:
                            dx = 0 - dx
                        g = gpk - ((dx * gsl) >> 8)
                        if g > 0:
                            s = tex[GRAIN + ((p * 5 + frame * 3) & 16383)]
                            red += (g * gtr) >> 4
                            grn += (g * gtg) >> 4
                            blu += (g * gtb) >> 4
                            if s + ((g * glint) >> 8) + (w >> 2) > 430:
                                red += glr
                                grn += glg
                                blu += glb
                    if red > 255:
                        red = 255
                    if grn > 255:
                        grn = 255
                    if blu > 255:
                        blu = 255
                col = OPAQUE | red | (grn << 8) | (blu << 16)
                if w > 0:
                    step = 1
                    if full == 0 and f == 0:
                        step = 2
                    if w > 196:
                        w -= step
                    elif ((tex[GRAIN + (p & 16383)] + frame * 41) & 255) < dry + (tex[FBM + (p & 16383)] >> 1):
                        w -= step
                    if w < 0:
                        w = 0
                    st[i] = w
                fd = fds
                nsand += 1
            # foam: a net of bubbles that thins as it fades
            if f > 0:
                amt = (f - tex[lrow + ((x + lx) & 127)]) * 5 >> 1
                if amt > 0:
                    if amt > 235:
                        amt = 235
                    rb = ((((col & 0xff00ff) * (256 - amt)) + (frb * amt)) >> 8) & 0xff00ff
                    gg = ((((col & 0xff00) * (256 - amt)) + (fgg * amt)) >> 8) & 0xff00
                    col = OPAQUE | rb | gg
                f -= fd
                if f < 0:
                    f = 0
                st[n + i] = f
            fb[p] = col
            x += 1
        y += 1
    T[P + P_CNT] = nsea
    T[P + P_CNT + 1] = nwater
    T[P + P_CNT + 2] = nsand


@micropython.viper
def copy_rect(fb: ptr32, bg: ptr32, x0: int, y0: int, w: int, h: int):
    # put the picture back under a sprite
    y = y0
    if y < 0:
        y = 0
    ye = y0 + h
    if ye > 128:
        ye = 128
    xs = x0
    if xs < 0:
        xs = 0
    xe = x0 + w
    if xe > 128:
        xe = 128
    while y < ye:
        x = xs
        while x < xe:
            fb[(y << 7) + x] = bg[(y << 7) + x]
            x += 1
        y += 1


@micropython.viper
def sprite(fb: ptr32, spr: ptr32, x0: int, y0: int):
    # pixels at x0, y0: dx, dy, colour each, ending with dx -1000
    i = 0
    while spr[i] != -1000:
        x = x0 + spr[i]
        y = y0 + spr[i + 1]
        if x >= 0 and x < 128 and y >= 0 and y < 128:
            fb[(y << 7) + x] = spr[i + 2]
        i += 3


@micropython.viper
def same(fb: ptr32, bg: ptr32, p: int) -> int:
    # whether the screen still holds this scene's pixel p
    if fb[p] == bg[p]:
        return 1
    return 0


@micropython.viper
def blend(bg: ptr32, spr: ptr32, h: int):
    # pixels over the sky's rows above h: x, y, colour with its cover (0..255) in the top
    # byte each, ending with x -1000. the moon
    i = 0
    while spr[i] != -1000:
        x = spr[i]
        y = spr[i + 1]
        c = spr[i + 2]
        if x >= 0 and x < 128 and y >= 0 and y < h:
            a = ((c >> 24) & 255) + 1
            p = (y << 7) + x
            under = bg[p]
            rb = ((((under & 0xff00ff) * (256 - a)) + ((c & 0xff00ff) * a)) >> 8) & 0xff00ff
            gg = ((((under & 0xff00) * (256 - a)) + ((c & 0xff00) * a)) >> 8) & 0xff00
            bg[p] = OPAQUE | rb | gg
        i += 3


@micropython.viper
def copy_dry(fb: ptr32, bg: ptr32, st: ptr8, T: ptr32, yf: int, yt: int):
    # rows yf..yt-1 of the picture onto the screen wherever water() leaves the screen as it
    # is: dry sand with no water over it and no foam, and all of the rows below the band
    y0 = T[P + P_Y0]
    y1 = T[P + P_Y1]
    n = (y1 - y0) << 7
    y = yf
    if y < y0:
        y = y0
    while y < yt:
        line = y << 7
        x = 0
        if y >= y1:
            while x < 128:
                fb[line + x] = bg[line + x]
                x += 1
        else:
            y16 = (y << 4) + 8
            bi = (y - y0) << 7
            while x < 128:
                if y16 >= (T[COL + (x << 3) + C_E] >> 16):
                    i = bi + x
                    if st[i] == 0 and st[n + i] == 0:
                        fb[line + x] = bg[line + x]
                x += 1
        y += 1
