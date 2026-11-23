# Coast Road's drawing kernels, in viper for speed. The road is drawn with the classic
# segment projection: every segment edge ahead is projected once, then the ground is
# painted a row at a time from the bottom up as horizontal spans (each row exactly once,
# so hills hide what is behind them). The scenery, traffic, tunnels, bridges and gates
# become a list of jobs (rectangles, lines, scaled sprites) drawn far to near.
#
# colours in the framebuffer are r | g << 8 | b << 16 | 0xFF000000, as signed ints;
# colour tables made here hold plain r | g << 8 | b << 16 until fogtab() turns them to inks
from array import array

# p[22] and p[23] are the width and height the kernels clip to
params = array("i", [0] * 32)
params[22] = 128
params[23] = 128

# the camera block shared by road() and place(), see art.py for who fills what
CAM_SIZE = 40
# a job is 10 ints: kind, then its numbers. jobs[0] is the room, jobs[1] the count
JOB = 10
RECT, LINE, SPRITE, SHADE, GLOW = 1, 2, 3, 4, 5
# the colour table: 8 fog levels of the 32 ground colours, 2 headlight levels of them,
# then 8 fog levels of the 64 sprite colours
SLOTS = 32
LIT = 256
SPRITES = 320
SPRITE_COLOURS = 64
PAL_SIZE = SPRITES + 8 * SPRITE_COLOURS


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    return (r | (g << 8) | (b << 16) | 0xFF000000) - 0x100000000


def rgb(c):
    return int(c[0]) | (int(c[1]) << 8) | (int(c[2]) << 16)


@micropython.viper
def road(fb: ptr32, p: ptr32, trk: ptr32, proj: ptr32, cam: ptr32, pal: ptr32, terr: ptr32, B: ptr32):
    # projects every segment edge into proj (6 ints each: x, y, road half width, all x16,
    # the clip row, z, the other branch's x), then paints the ground from the bottom up.
    # trk holds 8 ints a segment: curve, height, look, split, then two sprites
    W = p[22]
    H = p[23]
    base = cam[0]
    frac = cam[1]
    camx = cam[2]
    camy = cam[3]
    hz16 = cam[4] << 4
    D16 = cam[5]
    N = cam[6]
    mask = cam[7]
    absb = cam[8]
    RWU = cam[9]
    fog0 = cam[10]
    zspan = cam[11]
    litz = cam[12]
    tick = cam[13]
    litw = cam[14]
    lc = cam[15]
    cx0 = W << 3
    x = 0
    dx = 0 - ((trk[(base & mask) << 3] * frac) >> 10)
    n = 0
    while n <= N + 1:
        s = ((base + n) & mask) << 3
        z = (n << 10) - frac
        if z < 128:
            z = 128
        o = n * 6
        proj[o] = cx0 + D16 * (x - camx) // z
        proj[o + 1] = hz16 + D16 * (camy - trk[s + 1]) // z
        proj[o + 2] = D16 * RWU // z
        proj[o + 4] = z
        proj[o + 5] = cx0 + D16 * (x + trk[s + 3] - camx) // z
        x += dx
        dx += trk[s]
        n += 1
    maxy = H
    n = 0
    while n <= N:
        o = n * 6
        proj[o + 3] = maxy
        yf16 = proj[o + 7]
        yn16 = proj[o + 1]
        ya = (yf16 + 15) >> 4
        yb = (yn16 + 15) >> 4
        if ya < 0:
            ya = 0
        if yb > maxy:
            yb = maxy
        if ya < yb:
            s = ((base + n) & mask) << 3
            look = trk[s + 2]
            ab = absb + n
            z = proj[o + 4]
            f = 0
            if z > fog0:
                f = (z - fog0) * 8 // zspan
                if f > 7:
                    f = 7
            pb = f << 5
            band = (ab >> 2) & 1
            sroad = band
            srum = 2 + ((ab >> 1) & 1)
            sline = 4
            if (ab >> 1) & 1:
                sline = sroad
            if look & 1024:
                sroad = 30
                sline = 30
            elif look & 2048:
                sroad = 4
                sline = 4
            if look & 768:
                srum = 27
            tl = (look & 15) * 12
            tr = ((look >> 4) & 15) * 12
            split = trk[s + 3]
            lit = 0
            if litz > 0 and z < litz:
                lit = 256
                if z * 2 > litz:
                    lit = 288
            wv = (ab * 5 + tick) & 31
            if wv > 15:
                wv = 31 - wv
            wave = 150 + wv * 9
            xn16 = proj[o]
            xf16 = proj[o + 6]
            wn16 = proj[o + 2]
            wf16 = proj[o + 8]
            on16 = proj[o + 5]
            of16 = proj[o + 11]
            dy = yn16 - yf16
            r = ya
            while r < yb:
                t = (r << 4) + 8 - yf16
                cx = xf16 + (xn16 - xf16) * t // dy
                w = wf16 + (wn16 - wf16) * t // dy
                rum = w >> 3
                L = cx - w
                R = cx + w
                sl = sline
                if w < 96:
                    sl = sroad
                # the left side, outwards from the road edge
                q = tl
                s1 = (w * terr[q]) >> 8
                s2 = (w * terr[q + 3]) >> 8
                s3 = (w * terr[q + 6]) >> 8
                k = terr[q + 11]
                if k == 1:
                    s1 = (s1 * wave) >> 8
                elif k == 2:
                    s2 = (s2 * wave) >> 8
                elif k == 3:
                    s3 = (s3 * wave) >> 8
                e0 = L - rum
                e1 = e0 - s1
                e2 = e1 - s2
                B[0] = -99999
                B[1] = terr[q + 9 + band]
                B[2] = (e2 - s3) >> 4
                B[3] = terr[q + 7 + band]
                B[4] = e2 >> 4
                B[5] = terr[q + 4 + band]
                B[6] = e1 >> 4
                B[7] = terr[q + 1 + band]
                B[8] = e0 >> 4
                B[9] = srum
                B[10] = L >> 4
                B[11] = sroad
                # the road and its two dashed lines
                w3 = (w * 85) >> 8
                lw = w >> 5
                la = (cx - w3 - lw) >> 4
                lb = (cx - w3 + lw) >> 4
                if lb <= la:
                    lb = la + 1
                ma = (cx + w3 - lw) >> 4
                mb = (cx + w3 + lw) >> 4
                if mb <= ma:
                    mb = ma + 1
                B[12] = la
                B[13] = sl
                B[14] = lb
                B[15] = sroad
                B[16] = ma
                B[17] = sl
                B[18] = mb
                B[19] = sroad
                B[20] = R >> 4
                B[21] = srum
                # the right side
                q = tr
                s1 = (w * terr[q]) >> 8
                s2 = (w * terr[q + 3]) >> 8
                s3 = (w * terr[q + 6]) >> 8
                k = terr[q + 11]
                if k == 1:
                    s1 = (s1 * wave) >> 8
                elif k == 2:
                    s2 = (s2 * wave) >> 8
                elif k == 3:
                    s3 = (s3 * wave) >> 8
                e0 = R + rum
                e1 = e0 + s1
                e2 = e1 + s2
                B[22] = e0 >> 4
                B[23] = terr[q + 1 + band]
                B[24] = e1 >> 4
                B[25] = terr[q + 4 + band]
                B[26] = e2 >> 4
                B[27] = terr[q + 7 + band]
                B[28] = (e2 + s3) >> 4
                B[29] = terr[q + 9 + band]
                B[30] = 99999
                # passes: start, spans, colour base, clip from, clip to
                B[64] = 0
                B[65] = 15
                B[66] = pb
                B[67] = 0
                B[68] = W
                npass = 1
                if split != 0:
                    # the other branch of a fork: its road over the ground, then this road
                    ox = of16 + (on16 - of16) * t // dy
                    B[32] = (ox - w - rum) >> 4
                    B[33] = srum
                    B[34] = (ox - w) >> 4
                    B[35] = sroad
                    B[36] = (ox - w3 - lw) >> 4
                    B[37] = sl
                    B[38] = B[36] + 1 + ((lw + lw) >> 4)
                    B[39] = sroad
                    B[40] = (ox + w3 - lw) >> 4
                    B[41] = sl
                    B[42] = B[40] + 1 + ((lw + lw) >> 4)
                    B[43] = sroad
                    B[44] = (ox + w) >> 4
                    B[45] = srum
                    B[46] = (ox + w + rum) >> 4
                    B[69] = 32
                    B[70] = 7
                    B[71] = pb
                    B[72] = 0
                    B[73] = W
                    B[74] = 8
                    B[75] = 7
                    B[76] = pb
                    B[77] = 0
                    B[78] = W
                    npass = 3
                if lit != 0:
                    hw = (w * litw) >> 12
                    lx0 = (lc >> 4) - hw
                    lx1 = (lc >> 4) + hw
                    q = 64 + npass * 5
                    B[q] = 0
                    B[q + 1] = 15
                    B[q + 2] = lit
                    B[q + 3] = lx0
                    B[q + 4] = lx1
                    npass += 1
                    if split != 0:
                        B[q + 5] = 32
                        B[q + 6] = 7
                        B[q + 7] = lit
                        B[q + 8] = lx0
                        B[q + 9] = lx1
                        B[q + 10] = 8
                        B[q + 11] = 7
                        B[q + 12] = lit
                        B[q + 13] = lx0
                        B[q + 14] = lx1
                        npass += 2
                row = r * W
                k = 0
                while k < npass:
                    q = 64 + k * 5
                    e = B[q]
                    cnt = B[q + 1]
                    pbase = B[q + 2]
                    c0 = B[q + 3]
                    c1 = B[q + 4]
                    if c0 < 0:
                        c0 = 0
                    if c1 > W:
                        c1 = W
                    j = 0
                    while j < cnt:
                        xs = B[e]
                        xe = B[e + 2]
                        if xs < c0:
                            xs = c0
                        if xe > c1:
                            xe = c1
                        if xs < xe:
                            v = pal[pbase + B[e + 1]]
                            pp = row + xs
                            pe = row + xe
                            while pp < pe:
                                fb[pp] = v
                                pp += 1
                        e += 2
                        j += 1
                    k += 1
                r += 1
            maxy = ya
        n += 1
    cam[16] = maxy


@micropython.viper
def backdrop(fb: ptr32, p: ptr32, grad: ptr32, bg: ptr32, far: ptr8, near: ptr8, stars: ptr8):
    # the rows above the road, a column at a time: sky (with the sun or moon, its halo,
    # and stars), the far ridge, the near ridge, then sea or land down to the road.
    # bg: rows to fill, horizon, far and near scroll, sun x, y, radius, halo radius,
    # sun ink, halo rgb, far ink, near ink, near edge ink, ground ink, glitter ink, star
    # ink, tick; from 20 the sun's half heights by distance from its middle, from 60
    # the halo's
    W = p[22]
    top = bg[0]
    hz = bg[1]
    foff = bg[2]
    noff = bg[3]
    sx = bg[4]
    sy = bg[5]
    sr = bg[6]
    hr = bg[7]
    sink = bg[8]
    halo = bg[9]
    fink = bg[10]
    nink = bg[11]
    eink = bg[12]
    gink = bg[13]
    glit = bg[14]
    stink = bg[15]
    tick = bg[16]
    x = 0
    while x < W:
        yf = hz - far[(x + foff) & 255]
        yn = hz - near[(x + noff) & 255]
        se = yf
        if yn < se:
            se = yn
        if top < se:
            se = top
        o = x
        y = 0
        while y < se:
            fb[o] = grad[y]
            o += W
            y += 1
        # the halo, then the disc
        ddx = x - sx
        if ddx < 0:
            ddx = 0 - ddx
        if hr > 0 and ddx <= hr:
            c = bg[60 + ddx]
            ya = sy - c
            yb = sy + c + 1
            if ya < 0:
                ya = 0
            if yb > se:
                yb = se
            yy = ya
            while yy < yb:
                q = yy * W + x
                v = fb[q]
                r = (v & 255) + (halo & 255)
                g = ((v >> 8) & 255) + ((halo >> 8) & 255)
                b = ((v >> 16) & 255) + ((halo >> 16) & 255)
                if r > 255:
                    r = 255
                if g > 255:
                    g = 255
                if b > 255:
                    b = 255
                fb[q] = r | (g << 8) | (b << 16) | (0 - 16777216)
                yy += 1
        if sr > 0 and ddx <= sr:
            c = bg[20 + ddx]
            ya = sy - c
            yb = sy + c + 1
            if ya < 0:
                ya = 0
            if yb > se:
                yb = se
            yy = ya
            while yy < yb:
                fb[yy * W + x] = sink
                yy += 1
        if stink != 0:
            sty = stars[x]
            if sty < se and ((x * 7 + (tick >> 2) + sty) & 15) != 0:
                fb[sty * W + x] = stink
        # the ridges and the ground
        y = se
        o = y * W + x
        e = yn
        if top < e:
            e = top
        while y < e:
            fb[o] = fink
            o += W
            y += 1
        e = hz
        if top < e:
            e = top
        if y < e:
            fb[o] = eink
            o += W
            y += 1
        while y < e:
            fb[o] = nink
            o += W
            y += 1
        while y < top:
            v = gink
            if glit != 0:
                d = x - sx
                if d < 0:
                    d = 0 - d
                if d < ((y - hz) << 1) + 2 and ((x * 3 + y * 5 + (tick >> 1)) & 7) == 0:
                    v = glit
            fb[o] = v
            o += W
            y += 1
        x += 1


@micropython.viper
def place(trk: ptr32, proj: ptr32, cam: ptr32, stab: ptr32, cars: ptr32, jobs: ptr32, pal: ptr32):
    # turns what is on the road into jobs for run_jobs(), far to near: tunnel walls,
    # the traffic in each segment, then bridge rails, gates and roadside sprites at its
    # near edge. cars: count, then for each: segment, how far into it (0..1023),
    # sideways (world units), sprite, flags (1 mirrored)
    base = cam[0]
    N = cam[6]
    mask = cam[7]
    absb = cam[8]
    RWU = cam[9]
    fog0 = cam[10]
    zspan = cam[11]
    tick = cam[13]
    TW = cam[17]
    TH = cam[18]
    GW = cam[19]
    GH = cam[20]
    PH = cam[21]
    W = cam[22]
    zmin = cam[25]
    PW = cam[27]
    QH = cam[31]
    room = jobs[0] - 1
    nj = 0
    nc = cars[0]
    cam[28] = 0
    n = N - 1
    while n >= 0:
        o = n * 6
        s = ((base + n) & mask) << 3
        look = trk[s + 2]
        ab = absb + n
        z = proj[o + 4]
        clip = proj[o + 3]
        f = 0
        if z > fog0:
            f = (z - fog0) * 8 // zspan
            if f > 7:
                f = 7
        xs = proj[o]
        ys = proj[o + 1]
        ws = proj[o + 2]
        if (look & 256) != 0 and nj < room - 8:
            # a tunnel: the walls and roof between this edge and the next
            wink = pal[(f << 5) + 28 + ((ab >> 1) & 1)]
            tw = ws * TW // RWU
            th = ws * TH // RWU
            nx0 = (xs - tw) >> 4
            nx1 = (xs + tw) >> 4
            ny0 = (ys - th) >> 4
            xf = proj[o + 6]
            wf = proj[o + 8]
            tw = wf * TW // RWU
            th = wf * TH // RWU
            fx0 = (xf - tw) >> 4
            fx1 = (xf + tw) >> 4
            fy1 = proj[o + 7] >> 4
            fy0 = (proj[o + 7] - th) >> 4
            q = 2 + nj * 10
            jobs[q] = 1
            jobs[q + 1] = nx0
            jobs[q + 2] = ny0
            jobs[q + 3] = nx1
            jobs[q + 4] = fy0
            jobs[q + 5] = wink
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = nx0
            jobs[q + 2] = fy0
            jobs[q + 3] = fx0
            jobs[q + 4] = fy1
            jobs[q + 5] = wink
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = fx1
            jobs[q + 2] = fy0
            jobs[q + 3] = nx1
            jobs[q + 4] = fy1
            jobs[q + 5] = wink
            jobs[q + 6] = clip
            nj += 3
            if (ab & 3) == 0 and z > 3072:
                # a lamp in the roof, and a light strip along each wall
                lamp = pal[(f << 5) + 30]
                q += 10
                jobs[q] = 1
                jobs[q + 1] = ((xs + xf) >> 5) - ((fx1 - fx0) >> 4)
                jobs[q + 2] = ny0
                jobs[q + 3] = ((xs + xf) >> 5) + ((fx1 - fx0) >> 4) + 1
                jobs[q + 4] = ny0 + ((fy0 - ny0) >> 1) + 1
                jobs[q + 5] = lamp
                jobs[q + 6] = clip
                y = fy0 + ((fy1 - fy0) >> 2)
                q += 10
                jobs[q] = 2
                jobs[q + 1] = nx0
                jobs[q + 2] = ny0 + (((ys >> 4) - ny0) >> 2)
                jobs[q + 3] = fx0
                jobs[q + 4] = y
                jobs[q + 5] = lamp
                jobs[q + 6] = clip
                q += 10
                jobs[q] = 2
                jobs[q + 1] = nx1
                jobs[q + 2] = ny0 + (((ys >> 4) - ny0) >> 2)
                jobs[q + 3] = fx1
                jobs[q + 4] = y
                jobs[q + 5] = lamp
                jobs[q + 6] = clip
                nj += 3
            if n > 0 and (trk[(((base + n - 1) & mask) << 3) + 2] & 256) == 0 and nj < room - 9:
                # the entrance: a stepped hillside of rock round a concrete mouth
                pink = pal[(f << 5) + 31]
                kerb = pal[(f << 5) + 27]
                pw = ws * PW // RWU
                ph = ws * QH // RWU
                yb = (ys >> 4) + 1
                m = (nx1 - nx0) >> 4
                if m < 1:
                    m = 1
                k = 0
                while k < 8:
                    q = 2 + nj * 10
                    jobs[q] = 1
                    jobs[q + 6] = clip
                    jobs[q + 5] = pink
                    if k == 0:
                        jobs[q + 1] = (xs - pw) >> 4
                        jobs[q + 2] = (ys - ((ph * 9) >> 4)) >> 4
                        jobs[q + 3] = (xs + pw) >> 4
                        jobs[q + 4] = ny0 - m
                    elif k == 1:
                        jobs[q + 1] = (xs - ((pw * 11) >> 4)) >> 4
                        jobs[q + 2] = (ys - ((ph * 13) >> 4)) >> 4
                        jobs[q + 3] = (xs + ((pw * 11) >> 4)) >> 4
                        jobs[q + 4] = (ys - ((ph * 9) >> 4)) >> 4
                    elif k == 2:
                        jobs[q + 1] = (xs - ((pw * 6) >> 4)) >> 4
                        jobs[q + 2] = (ys - ph) >> 4
                        jobs[q + 3] = (xs + ((pw * 6) >> 4)) >> 4
                        jobs[q + 4] = (ys - ((ph * 13) >> 4)) >> 4
                    elif k == 3:
                        jobs[q + 1] = (xs - pw) >> 4
                        jobs[q + 2] = ny0 - m
                        jobs[q + 3] = nx0 - m
                        jobs[q + 4] = yb
                    elif k == 4:
                        jobs[q + 1] = nx1 + m
                        jobs[q + 2] = ny0 - m
                        jobs[q + 3] = (xs + pw) >> 4
                        jobs[q + 4] = yb
                    else:
                        jobs[q + 5] = kerb
                        if k == 5:
                            jobs[q + 1] = nx0 - m
                            jobs[q + 2] = ny0 - m
                            jobs[q + 3] = nx1 + m
                            jobs[q + 4] = ny0
                        elif k == 6:
                            jobs[q + 1] = nx0 - m
                            jobs[q + 2] = ny0
                            jobs[q + 3] = nx0
                            jobs[q + 4] = yb
                        else:
                            jobs[q + 1] = nx1
                            jobs[q + 2] = ny0
                            jobs[q + 3] = nx1 + m
                            jobs[q + 4] = yb
                    nj += 1
                    k += 1
        # traffic in this segment, farthest first (the list comes sorted)
        c = 0
        while c < nc and nj < room:
            q = 1 + c * 5
            if cars[q] == n:
                fz = cars[q + 1]
                cxs = xs + (((proj[o + 6] - xs) * fz) >> 10)
                cys = ys + (((proj[o + 7] - ys) * fz) >> 10)
                cws = ws + (((proj[o + 8] - ws) * fz) >> 10)
                sid = cars[q + 3]
                e = sid << 3
                dw = (stab[e + 3] * cws // RWU) >> 4
                dh = (stab[e + 4] * cws // RWU) >> 4
                x = (cxs + cars[q + 2] * cws // RWU) >> 4
                if dw > 0 and dh > 0 and x + dw > 0 and x - dw < W:
                    j = 2 + nj * 10
                    jobs[j] = 3
                    jobs[j + 1] = sid
                    jobs[j + 2] = x
                    jobs[j + 3] = cys >> 4
                    jobs[j + 4] = dw
                    jobs[j + 5] = dh
                    jobs[j + 6] = clip
                    jobs[j + 7] = 320 + (f << 6)
                    jobs[j + 8] = cars[q + 4] & 1
                    nj += 1
            c += 1
        if (look & 512) != 0 and nj < room - 6:
            # a bridge: posts at each edge, rails to the next edge
            post = pal[320 + (f << 6) + 3]
            rail = pal[320 + (f << 6) + 2]
            bw = (ws * 300) >> 8
            ph = ws * PH // RWU
            pw = ws >> 7
            xl = (xs - bw) >> 4
            xr = (xs + bw) >> 4
            yt = (ys - ph) >> 4
            yb = ys >> 4
            q = 2 + nj * 10
            jobs[q] = 1
            jobs[q + 1] = xl - pw
            jobs[q + 2] = yt
            jobs[q + 3] = xl + 1
            jobs[q + 4] = yb
            jobs[q + 5] = post
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = xr
            jobs[q + 2] = yt
            jobs[q + 3] = xr + pw + 1
            jobs[q + 4] = yb
            jobs[q + 5] = post
            jobs[q + 6] = clip
            nj += 2
            if (trk[(((base + n + 1) & mask) << 3) + 2] & 512) != 0:
                xf = proj[o + 6]
                wf = proj[o + 8]
                bf = (wf * 300) >> 8
                ytf = (proj[o + 7] - wf * PH // RWU) >> 4
                ymf = (proj[o + 7] - (wf * PH // RWU >> 1)) >> 4
                ym = (ys - (ph >> 1)) >> 4
                q += 10
                jobs[q] = 2
                jobs[q + 1] = xl
                jobs[q + 2] = yt
                jobs[q + 3] = (xf - bf) >> 4
                jobs[q + 4] = ytf
                jobs[q + 5] = rail
                jobs[q + 6] = clip
                q += 10
                jobs[q] = 2
                jobs[q + 1] = xr
                jobs[q + 2] = yt
                jobs[q + 3] = (xf + bf) >> 4
                jobs[q + 4] = ytf
                jobs[q + 5] = rail
                jobs[q + 6] = clip
                q += 10
                jobs[q] = 2
                jobs[q + 1] = xl
                jobs[q + 2] = ym
                jobs[q + 3] = (xf - bf) >> 4
                jobs[q + 4] = ymf
                jobs[q + 5] = rail
                jobs[q + 6] = clip
                q += 10
                jobs[q] = 2
                jobs[q + 1] = xr
                jobs[q + 2] = ym
                jobs[q + 3] = (xf + bf) >> 4
                jobs[q + 4] = ymf
                jobs[q + 5] = rail
                jobs[q + 6] = clip
                nj += 4
        if (look & 1024) != 0 and nj < room - 9:
            # a gate: an arch of light across the road
            white = pal[320 + (f << 6) + 2]
            glow = pal[320 + (f << 6) + 58]
            gw = ws * GW // RWU
            gh = ws * GH // RWU
            pw = ws * 52 // RWU
            if pw < 16:
                pw = 16
            x0 = (xs - gw) >> 4
            x1 = (xs + gw) >> 4
            y0 = (ys - gh) >> 4
            y1 = ys >> 4
            t = pw >> 4
            q = 2 + nj * 10
            jobs[q] = 1
            jobs[q + 1] = x0 - t
            jobs[q + 2] = y0
            jobs[q + 3] = x0 + 1
            jobs[q + 4] = y1
            jobs[q + 5] = white
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = x1
            jobs[q + 2] = y0
            jobs[q + 3] = x1 + t + 1
            jobs[q + 4] = y1
            jobs[q + 5] = white
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = x0 - t
            jobs[q + 2] = y0 - t - 1
            jobs[q + 3] = x1 + t + 1
            jobs[q + 4] = y0 + 1
            jobs[q + 5] = white
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = x0 + 1
            jobs[q + 2] = y0 + 1
            jobs[q + 3] = x0 + 2 + (t >> 1)
            jobs[q + 4] = y1
            jobs[q + 5] = glow
            jobs[q + 6] = clip
            q += 10
            jobs[q] = 1
            jobs[q + 1] = x1 - 1 - (t >> 1)
            jobs[q + 2] = y0 + 1
            jobs[q + 3] = x1
            jobs[q + 4] = y1
            jobs[q + 5] = glow
            jobs[q + 6] = clip
            nj += 5
            # lamps along the beam
            k = 0
            while k < 5:
                lx = x0 + ((x1 - x0) * (k * 2 + 1)) // 10
                q += 10
                jobs[q] = 1
                jobs[q + 1] = lx - (t >> 1)
                jobs[q + 2] = y0 - t
                jobs[q + 3] = lx + (t >> 1) + 1
                jobs[q + 4] = y0
                jobs[q + 5] = glow
                jobs[q + 6] = clip
                nj += 1
                k += 1
        if z >= zmin:
            k = 0
            while k < 2 and nj < room:
                sid = trk[s + 4 + k + k]
                if sid > 0:
                    e = sid << 3
                    fr = stab[e + 5]
                    if fr > 1:
                        sid += ((tick >> 3) + ab) & (fr - 1)
                        e = sid << 3
                    off = trk[s + 5 + k + k]
                    dw = (stab[e + 3] * ws // RWU) >> 4
                    dh = (stab[e + 4] * ws // RWU) >> 4
                    x = (xs + off * ws // RWU) >> 4
                    if dw > 0 and dh > 0 and x + dw > 0 and x - dw < W:
                        j = 2 + nj * 10
                        jobs[j] = 3
                        jobs[j + 1] = sid
                        jobs[j + 2] = x
                        jobs[j + 3] = ys >> 4
                        jobs[j + 4] = dw
                        jobs[j + 5] = dh
                        jobs[j + 6] = clip
                        jobs[j + 7] = 320 + (f << 6)
                        flip = 0
                        if off < 0 and (stab[e + 6] & 1) != 0:
                            flip = 1
                        jobs[j + 8] = flip
                        nj += 1
                        if (stab[e + 6] & 2) != 0:
                            # a lighthouse: remember where its lamp is
                            cam[28] = x
                            cam[29] = (ys >> 4) - ((dh * 220) >> 8)
                            cam[30] = dh
                k += 1
        n -= 1
    jobs[1] = nj


@micropython.viper
def run_jobs(fb: ptr32, p: ptr32, jobs: ptr32, atlas: ptr8, stab: ptr32, pal: ptr32):
    # rectangles, lines, scaled sprites (nearest pixel, index 0 is see-through), shaded
    # rectangles (k/256) and glows (rgb added), each clipped to the screen and to its
    # clip row
    W = p[22]
    H = p[23]
    nj = jobs[1]
    j = 0
    while j < nj:
        q = 2 + j * 10
        t = jobs[q]
        clip = jobs[q + 6]
        if clip > H:
            clip = H
        if t == 3:
            sid = jobs[q + 1]
            cx = jobs[q + 2]
            by = jobs[q + 3]
            dw = jobs[q + 4]
            dh = jobs[q + 5]
            pb = jobs[q + 7]
            flip = jobs[q + 8]
            e = sid << 3
            aoff = stab[e]
            sw = stab[e + 1]
            sh = stab[e + 2]
            x0 = cx - (dw >> 1)
            y0 = by - dh
            du = (sw << 16) // dw
            dv = (sh << 16) // dh
            xa = x0
            if xa < 0:
                xa = 0
            xb = x0 + dw
            if xb > W:
                xb = W
            ya = y0
            if ya < 0:
                ya = 0
            yb = by
            if yb > clip:
                yb = clip
            y = ya
            while y < yb:
                src = aoff + (((y - y0) * dv) >> 16) * sw
                u = (xa - x0) * du
                pp = y * W + xa
                pe = y * W + xb
                if flip:
                    src += sw - 1
                    while pp < pe:
                        i = atlas[src - (u >> 16)]
                        if i != 0:
                            fb[pp] = pal[pb + i]
                        u += du
                        pp += 1
                else:
                    while pp < pe:
                        i = atlas[src + (u >> 16)]
                        if i != 0:
                            fb[pp] = pal[pb + i]
                        u += du
                        pp += 1
                y += 1
        elif t == 2:
            x0 = jobs[q + 1]
            y0 = jobs[q + 2]
            x1 = jobs[q + 3]
            y1 = jobs[q + 4]
            v = jobs[q + 5]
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
            if dx < 400 and dy < 400:
                dy = 0 - dy
                err = dx + dy
                while True:
                    if x0 >= 0 and x0 < W and y0 >= 0 and y0 < clip:
                        fb[y0 * W + x0] = v
                    if x0 == x1 and y0 == y1:
                        break
                    e2 = err * 2
                    if e2 >= dy:
                        err += dy
                        x0 += sx
                    if e2 <= dx:
                        err += dx
                        y0 += sy
        else:
            x0 = jobs[q + 1]
            y0 = jobs[q + 2]
            x1 = jobs[q + 3]
            y1 = jobs[q + 4]
            v = jobs[q + 5]
            if x0 < 0:
                x0 = 0
            if x1 > W:
                x1 = W
            if y0 < 0:
                y0 = 0
            if y1 > clip:
                y1 = clip
            y = y0
            while y < y1:
                pp = y * W + x0
                pe = y * W + x1
                if t == 1:
                    while pp < pe:
                        fb[pp] = v
                        pp += 1
                elif t == 4:
                    while pp < pe:
                        c = fb[pp]
                        r = ((c & 255) * v) >> 8
                        g = (((c >> 8) & 255) * v) >> 8
                        b = (((c >> 16) & 255) * v) >> 8
                        fb[pp] = r | (g << 8) | (b << 16) | (0 - 16777216)
                        pp += 1
                else:
                    while pp < pe:
                        c = fb[pp]
                        r = (c & 255) + (v & 255)
                        g = ((c >> 8) & 255) + ((v >> 8) & 255)
                        b = ((c >> 16) & 255) + ((v >> 16) & 255)
                        if r > 255:
                            r = 255
                        if g > 255:
                            g = 255
                        if b > 255:
                            b = 255
                        fb[pp] = r | (g << 8) | (b << 16) | (0 - 16777216)
                        pp += 1
                y += 1
        j += 1


@micropython.viper
def gradient(out: ptr32, n: int, a: int, b: int, c: int, mid: int):
    # a sky: rows 0..mid fade from a to b, then to c at row n (colours as rgb)
    y = 0
    while y < n:
        if y < mid:
            k = (y << 8) // mid
            p = a
            q = b
        else:
            k = ((y - mid) << 8) // (n - mid)
            p = b
            q = c
        r = ((p & 255) * (256 - k) + (q & 255) * k) >> 8
        g = (((p >> 8) & 255) * (256 - k) + ((q >> 8) & 255) * k) >> 8
        bb = (((p >> 16) & 255) * (256 - k) + ((q >> 16) & 255) * k) >> 8
        out[y] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        y += 1


@micropython.viper
def light(out: ptr32, src: ptr32, n: int, lr: int, lg: int, lb: int, glow: ptr8):
    # colours lit by the time of day (x256 a channel); glowing ones keep their own
    i = 0
    while i < n:
        c = src[i]
        if glow[i]:
            out[i] = c
        else:
            r = ((c & 255) * lr) >> 8
            g = (((c >> 8) & 255) * lg) >> 8
            b = (((c >> 16) & 255) * lb) >> 8
            if r > 255:
                r = 255
            if g > 255:
                g = 255
            if b > 255:
                b = 255
            out[i] = r | (g << 8) | (b << 16)
        i += 1


@micropython.viper
def fogtab(out: ptr32, src: ptr32, n: int, fog: int, levels: int, most: int, glow: ptr8):
    # out[l * n + i]: colour i faded towards the fog, more at each level, as inks.
    # glowing colours fade half as much
    fr = fog & 255
    fg = (fog >> 8) & 255
    fbb = (fog >> 16) & 255
    l = 0
    while l < levels:
        den = levels - 1
        if den < 1:
            den = 1
        k0 = most * l // den
        i = 0
        while i < n:
            k = k0
            if glow[i]:
                k = k0 >> 1
            c = src[i]
            r = ((c & 255) * (256 - k) + fr * k) >> 8
            g = (((c >> 8) & 255) * (256 - k) + fg * k) >> 8
            b = (((c >> 16) & 255) * (256 - k) + fbb * k) >> 8
            out[l * n + i] = r | (g << 8) | (b << 16) | (0 - 16777216)
            i += 1
        l += 1


@micropython.viper
def morph(cur: ptr8, tgt: ptr8, n: int, step: int):
    # moves a ridge's heights towards another's
    i = 0
    while i < n:
        a = cur[i]
        b = tgt[i]
        if a < b:
            a += step
            if a > b:
                a = b
        elif a > b:
            a -= step
            if a < b:
                a = b
        cur[i] = a
        i += 1


@micropython.viper
def sparks(fb: ptr32, p: ptr32, ps: ptr32, dt_ms: int, grav: int):
    # moves, fades and draws the sparks, dropping spent ones. ps: count, then for each:
    # x, y (x16 px), vx, vy (x16 px a second), ms left, colour (rgb)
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
            vy = ps[b + 3] + grav * dt_ms // 1000
            x = ps[b] + vx * dt_ms // 1000
            y = ps[b + 1] + vy * dt_ms // 1000
            c = ps[b + 5]
            o = 1 + out * 6
            ps[o] = x
            ps[o + 1] = y
            ps[o + 2] = (vx * 248) >> 8
            ps[o + 3] = (vy * 248) >> 8
            ps[o + 4] = life
            ps[o + 5] = c
            out += 1
            k = life * 400 // 1000
            if k > 256:
                k = 256
            px = x >> 4
            py = y >> 4
            if k > 80 and px >= 0 and px < W and py >= 0 and py < H:
                r = ((c & 255) * k) >> 8
                g = (((c >> 8) & 255) * k) >> 8
                bb = (((c >> 16) & 255) * k) >> 8
                fb[py * W + px] = r | (g << 8) | (bb << 16) | (0 - 16777216)
        i += 1
    ps[0] = out


@micropython.viper
def fill(fb: ptr32, p: ptr32, x0: int, y0: int, x1: int, y1: int, v: int):
    # a plain rectangle, clipped
    W = p[22]
    H = p[23]
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if y0 < 0:
        y0 = 0
    if y1 > H:
        y1 = H
    y = y0
    while y < y1:
        pp = y * W + x0
        pe = y * W + x1
        while pp < pe:
            fb[pp] = v
            pp += 1
        y += 1
