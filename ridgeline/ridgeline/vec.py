# Ridgeline's drawing kernels, in viper for speed. the wireframe renderer is Starlane's
# (wire.py: integer transform, near-plane cut, Cohen-Sutherland clip, Bresenham), turned
# into batches for a camera that only yaws and pitches over a flat plain: one call draws
# every model in a list, every 3D segment, ring, ground speck or skyline point.
#
# fixed point: world units x16, angles in 1024ths of a turn, sines x4096 (TRIG), normals
# and the sun x256. colours are framebuffer words (RGBA bytes, as signed ints)
import math
from array import array


def ink(r, g, b):
    # a colour as the framebuffer holds it, as a signed 32-bit number
    r = 0 if r < 0 else 255 if r > 255 else int(r)
    g = 0 if g < 0 else 255 if g > 255 else int(g)
    b = 0 if b < 0 else 255 if b > 255 else int(b)
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


TRIG = array("i", [int(round(math.sin(k * 6.283185307 / 1024) * 4096)) for k in range(1024)])

# the camera, filled each frame by art.py:
#  0-2 eye x, y, z (x16)   3 yaw   4 pitch (1024ths)   5 focal (px)   6, 7 middle x, y
#  8-11 clip: x min, x max, y min, y max   12 row width   13 near   14 far (x16)
#  15-17 the sun's direction (x256)   18, 19 the eye's place in the ground's tile (x16)
CAM = array("i", [0] * 24)
# a clip rectangle for flat drawing: x min, x max, y min, y max, row width
SCREEN = array("i", [0, 127, 0, 127, 128])


@micropython.viper
def world(fb: ptr32, M: ptr32, inst: ptr32, cam: ptr32, w: ptr32, T: ptr32, ramp: ptr32) -> int:
    # draws a list of models. inst: count, then for each (stride 10): model offset in M,
    # x, y, z (x16), yaw, pitch, roll, scale (x256), colour family, spare. edges are lit,
    # dim or hidden by their faces; the family's ramp of 8 inks is picked by distance
    ex = cam[0]
    ey = cam[1]
    ez = cam[2]
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    near = cam[13]
    far = cam[14]
    lx = cam[15]
    ly = cam[16]
    lz = cam[17]
    c00 = ca
    c02 = 0 - sa
    c10 = ((0 - sq) * sa) >> 12
    c11 = cq
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c21 = sq
    c22 = (cq * ca) >> 12
    left = xmin - cx
    right = xmax - cx
    n = inst[0]
    drawn = 0
    i = 0
    while i < n:
        k = 1 + i * 10
        i += 1
        mo = inst[k]
        dx = inst[k + 1] - ex
        dy = inst[k + 2] - ey
        dz = inst[k + 3] - ez
        TX = (c00 * dx + c02 * dz) >> 12
        TY = (c10 * dx + c11 * dy + c12 * dz) >> 12
        TZ = (c20 * dx + c21 * dy + c22 * dz) >> 12
        s = inst[k + 7]
        rad = (M[mo + 3] * s) >> 8
        if TZ + rad < near or TZ - rad > far:
            continue
        if TX - rad > 0 and (TX - rad) * foc > right * (TZ + rad):
            continue
        if TX + rad < 0 and (TX + rad) * foc < left * (TZ + rad):
            continue
        lv = 7 - (TZ * 7) // far
        if lv > 7:
            lv = 7
        if lv < 1:
            lv = 1
        fam = inst[k + 8] * 8
        bright = ramp[fam + lv]
        j = lv - 3
        if j < 1:
            j = 1
        dim = ramp[fam + j]
        j = lv - 5
        xr = 0
        if j >= 1 and (M[mo + 4] & 1):
            xr = ramp[fam + j]
        # the model's own turn: yaw, then pitch, then roll
        b = inst[k + 4]
        p = inst[k + 5]
        r = inst[k + 6]
        sb = T[b & 1023]
        cb = T[(b + 256) & 1023]
        if p == 0 and r == 0:
            m00 = cb
            m01 = 0
            m02 = sb
            m10 = 0
            m11 = 4096
            m12 = 0
            m20 = 0 - sb
            m21 = 0
            m22 = cb
        else:
            sp = T[p & 1023]
            cp = T[(p + 256) & 1023]
            sr = T[r & 1023]
            cr = T[(r + 256) & 1023]
            a01 = ((0 - sb) * sp) >> 12
            a21 = ((0 - cb) * sp) >> 12
            m00 = (cb * cr + a01 * sr) >> 12
            m01 = (a01 * cr - cb * sr) >> 12
            m02 = (sb * cp) >> 12
            m10 = (cp * sr) >> 12
            m11 = (cp * cr) >> 12
            m12 = sp
            m20 = ((0 - sb) * cr + a21 * sr) >> 12
            m21 = (a21 * cr + sb * sr) >> 12
            m22 = (cb * cp) >> 12
        # camera times model, with the scale folded in
        r00 = (((c00 * m00 + c02 * m20) >> 12) * s) >> 8
        r01 = (((c00 * m01 + c02 * m21) >> 12) * s) >> 8
        r02 = (((c00 * m02 + c02 * m22) >> 12) * s) >> 8
        r10 = (((c10 * m00 + c11 * m10 + c12 * m20) >> 12) * s) >> 8
        r11 = (((c10 * m01 + c11 * m11 + c12 * m21) >> 12) * s) >> 8
        r12 = (((c10 * m02 + c11 * m12 + c12 * m22) >> 12) * s) >> 8
        r20 = (((c20 * m00 + c21 * m10 + c22 * m20) >> 12) * s) >> 8
        r21 = (((c20 * m01 + c21 * m11 + c22 * m21) >> 12) * s) >> 8
        r22 = (((c20 * m02 + c21 * m12 + c22 * m22) >> 12) * s) >> 8
        # the eye and the sun in the model's own space
        mx = ((0 - (m00 * dx + m10 * dy + m20 * dz)) >> 12) * 256 // s
        my = ((0 - (m01 * dx + m11 * dy + m21 * dz)) >> 12) * 256 // s
        mz = ((0 - (m02 * dx + m12 * dy + m22 * dz)) >> 12) * 256 // s
        sx = (m00 * lx + m10 * ly + m20 * lz) >> 12
        sy = (m01 * lx + m11 * ly + m21 * lz) >> 12
        sz = (m02 * lx + m12 * ly + m22 * lz) >> 12
        nv = M[mo]
        nf = M[mo + 1]
        ne = M[mo + 2]
        ov = mo + M[mo + 5]
        on = mo + M[mo + 6]
        od = mo + M[mo + 7]
        oe = mo + M[mo + 8]
        fo = nv * 5
        j = 0
        while j < nf:
            h = on + j * 3
            fa = M[h]
            fb_ = M[h + 1]
            fc = M[h + 2]
            if fa * mx + fb_ * my + fc * mz > M[od + j]:
                if fa * sx + fb_ * sy + fc * sz > 0:
                    w[fo + j] = 2
                else:
                    w[fo + j] = 1
            else:
                w[fo + j] = 0
            j += 1
        j = 0
        while j < nv:
            h = ov + j * 3
            x = M[h]
            y = M[h + 1]
            z = M[h + 2]
            X = ((r00 * x + r01 * y + r02 * z) >> 12) + TX
            Y = ((r10 * x + r11 * y + r12 * z) >> 12) + TY
            Z = ((r20 * x + r21 * y + r22 * z) >> 12) + TZ
            o = j * 5
            w[o] = X
            w[o + 1] = Y
            w[o + 2] = Z
            if Z > near:
                w[o + 3] = cx + (foc * X) // Z
                w[o + 4] = cy - (foc * Y) // Z
            j += 1
        j = 0
        while j < ne:
            h = oe + j * 4
            j += 1
            f1 = M[h + 2]
            if f1 == -1:
                col = bright
            elif f1 == -2:
                col = dim
            else:
                s1 = w[fo + f1]
                s2 = w[fo + M[h + 3]]
                if s1 == 0 and s2 == 0:
                    if xr == 0:
                        continue
                    col = xr
                elif s1 == 2 or s2 == 2:
                    col = bright
                else:
                    col = dim
            va = M[h] * 5
            vb = M[h + 1] * 5
            za = w[va + 2]
            zb = w[vb + 2]
            if za <= near and zb <= near:
                continue
            if za > near and zb > near:
                x0 = w[va + 3]
                y0 = w[va + 4]
                x1 = w[vb + 3]
                y1 = w[vb + 4]
            else:
                # one end is behind the eye: cut the edge at the near plane
                if za > near:
                    fr = va
                    bk = vb
                else:
                    fr = vb
                    bk = va
                fz = w[fr + 2]
                num = fz - near
                den = fz - w[bk + 2]
                xn = w[fr] + (w[bk] - w[fr]) * num // den
                yn = w[fr + 1] + (w[bk + 1] - w[fr + 1]) * num // den
                x0 = w[fr + 3]
                y0 = w[fr + 4]
                x1 = cx + (foc * xn) // near
                y1 = cy - (foc * yn) // near
            # clip to the window (Cohen-Sutherland)
            while True:
                c0 = 0
                if x0 < xmin:
                    c0 = 1
                elif x0 > xmax:
                    c0 = 2
                if y0 < ymin:
                    c0 |= 4
                elif y0 > ymax:
                    c0 |= 8
                c1 = 0
                if x1 < xmin:
                    c1 = 1
                elif x1 > xmax:
                    c1 = 2
                if y1 < ymin:
                    c1 |= 4
                elif y1 > ymax:
                    c1 |= 8
                if (c0 | c1) == 0:
                    break
                if (c0 & c1) != 0:
                    c0 = -1
                    break
                c = c0
                if c == 0:
                    c = c1
                if c & 1:
                    y = y0 + (y1 - y0) * (xmin - x0) // (x1 - x0)
                    x = xmin
                elif c & 2:
                    y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
                    x = xmax
                elif c & 4:
                    x = x0 + (x1 - x0) * (ymin - y0) // (y1 - y0)
                    y = ymin
                else:
                    x = x0 + (x1 - x0) * (ymax - y0) // (y1 - y0)
                    y = ymax
                if c == c0:
                    x0 = x
                    y0 = y
                else:
                    x1 = x
                    y1 = y
            if c0 == -1:
                continue
            ddx = x1 - x0
            stx = 1
            if ddx < 0:
                ddx = 0 - ddx
                stx = -1
            ddy = y1 - y0
            sty = 1
            if ddy < 0:
                ddy = 0 - ddy
                sty = -1
            ddy = 0 - ddy
            err = ddx + ddy
            while True:
                fb[y0 * W + x0] = col
                if x0 == x1 and y0 == y1:
                    break
                e2 = err * 2
                if e2 >= ddy:
                    err += ddy
                    x0 += stx
                if e2 <= ddx:
                    err += ddx
                    y0 += sty
            drawn += 1
    return drawn


@micropython.viper
def segs(fb: ptr32, sg: ptr32, cam: ptr32, T: ptr32) -> int:
    # 3D line segments: count, then x0, y0, z0, x1, y1, z1 (x16), ink for each
    ex = cam[0]
    ey = cam[1]
    ez = cam[2]
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    near = cam[13]
    c10 = ((0 - sq) * sa) >> 12
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c22 = (cq * ca) >> 12
    n = sg[0]
    drawn = 0
    i = 0
    while i < n:
        k = 1 + i * 7
        i += 1
        col = sg[k + 6]
        dx = sg[k] - ex
        dy = sg[k + 1] - ey
        dz = sg[k + 2] - ez
        xa = (ca * dx - sa * dz) >> 12
        ya = (c10 * dx + cq * dy + c12 * dz) >> 12
        za = (c20 * dx + sq * dy + c22 * dz) >> 12
        dx = sg[k + 3] - ex
        dy = sg[k + 4] - ey
        dz = sg[k + 5] - ez
        xb = (ca * dx - sa * dz) >> 12
        yb = (c10 * dx + cq * dy + c12 * dz) >> 12
        zb = (c20 * dx + sq * dy + c22 * dz) >> 12
        if za <= near and zb <= near:
            continue
        if za <= near:
            xa = xb + (xa - xb) * (zb - near) // (zb - za)
            ya = yb + (ya - yb) * (zb - near) // (zb - za)
            za = near
        elif zb <= near:
            xb = xa + (xb - xa) * (za - near) // (za - zb)
            yb = ya + (yb - ya) * (za - near) // (za - zb)
            zb = near
        x0 = cx + (foc * xa) // za
        y0 = cy - (foc * ya) // za
        x1 = cx + (foc * xb) // zb
        y1 = cy - (foc * yb) // zb
        while True:
            c0 = 0
            if x0 < xmin:
                c0 = 1
            elif x0 > xmax:
                c0 = 2
            if y0 < ymin:
                c0 |= 4
            elif y0 > ymax:
                c0 |= 8
            c1 = 0
            if x1 < xmin:
                c1 = 1
            elif x1 > xmax:
                c1 = 2
            if y1 < ymin:
                c1 |= 4
            elif y1 > ymax:
                c1 |= 8
            if (c0 | c1) == 0:
                break
            if (c0 & c1) != 0:
                c0 = -1
                break
            c = c0
            if c == 0:
                c = c1
            if c & 1:
                y = y0 + (y1 - y0) * (xmin - x0) // (x1 - x0)
                x = xmin
            elif c & 2:
                y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
                x = xmax
            elif c & 4:
                x = x0 + (x1 - x0) * (ymin - y0) // (y1 - y0)
                y = ymin
            else:
                x = x0 + (x1 - x0) * (ymax - y0) // (y1 - y0)
                y = ymax
            if c == c0:
                x0 = x
                y0 = y
            else:
                x1 = x
                y1 = y
        if c0 == -1:
            continue
        ddx = x1 - x0
        stx = 1
        if ddx < 0:
            ddx = 0 - ddx
            stx = -1
        ddy = y1 - y0
        sty = 1
        if ddy < 0:
            ddy = 0 - ddy
            sty = -1
        ddy = 0 - ddy
        err = ddx + ddy
        while True:
            fb[y0 * W + x0] = col
            if x0 == x1 and y0 == y1:
                break
            e2 = err * 2
            if e2 >= ddy:
                err += ddy
                x0 += stx
            if e2 <= ddx:
                err += ddx
                y0 += sty
        drawn += 1
    return drawn


@micropython.viper
def circles(fb: ptr32, cs: ptr32, cam: ptr32, T: ptr32):
    # flat rings on (or above) the ground: count, then x, y, z, radius (x16), ink,
    # points round (up to 32) for each. a side that reaches behind the eye is skipped
    ex = cam[0]
    ey = cam[1]
    ez = cam[2]
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    near = cam[13]
    c10 = ((0 - sq) * sa) >> 12
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c22 = (cq * ca) >> 12
    n = cs[0]
    i = 0
    while i < n:
        k = 1 + i * 6
        i += 1
        ox = cs[k]
        oy = cs[k + 1] - ey
        oz = cs[k + 2]
        rr = cs[k + 3]
        col = cs[k + 4]
        pts = cs[k + 5]
        step = 1024 // pts
        x0 = 0
        y0 = 0
        ok0 = 0
        j = 0
        while j <= pts:
            ang = j * step
            dx = ox + ((rr * T[ang & 1023]) >> 12) - ex
            dz = oz + ((rr * T[(ang + 256) & 1023]) >> 12) - ez
            X = (ca * dx - sa * dz) >> 12
            Y = (c10 * dx + cq * oy + c12 * dz) >> 12
            Z = (c20 * dx + sq * oy + c22 * dz) >> 12
            j += 1
            if Z <= near:
                ok0 = 0
                continue
            x1 = cx + (foc * X) // Z
            y1 = cy - (foc * Y) // Z
            if ok0 == 0:
                ok0 = 1
                x0 = x1
                y0 = y1
                continue
            px = x1
            py = y1
            while True:
                c0 = 0
                if x0 < xmin:
                    c0 = 1
                elif x0 > xmax:
                    c0 = 2
                if y0 < ymin:
                    c0 |= 4
                elif y0 > ymax:
                    c0 |= 8
                c1 = 0
                if x1 < xmin:
                    c1 = 1
                elif x1 > xmax:
                    c1 = 2
                if y1 < ymin:
                    c1 |= 4
                elif y1 > ymax:
                    c1 |= 8
                if (c0 | c1) == 0:
                    break
                if (c0 & c1) != 0:
                    c0 = -1
                    break
                c = c0
                if c == 0:
                    c = c1
                if c & 1:
                    y = y0 + (y1 - y0) * (xmin - x0) // (x1 - x0)
                    x = xmin
                elif c & 2:
                    y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
                    x = xmax
                elif c & 4:
                    x = x0 + (x1 - x0) * (ymin - y0) // (y1 - y0)
                    y = ymin
                else:
                    x = x0 + (x1 - x0) * (ymax - y0) // (y1 - y0)
                    y = ymax
                if c == c0:
                    x0 = x
                    y0 = y
                else:
                    x1 = x
                    y1 = y
            if c0 != -1:
                ddx = x1 - x0
                stx = 1
                if ddx < 0:
                    ddx = 0 - ddx
                    stx = -1
                ddy = y1 - y0
                sty = 1
                if ddy < 0:
                    ddy = 0 - ddy
                    sty = -1
                ddy = 0 - ddy
                err = ddx + ddy
                while True:
                    fb[y0 * W + x0] = col
                    if x0 == x1 and y0 == y1:
                        break
                    e2 = err * 2
                    if e2 >= ddy:
                        err += ddy
                        x0 += stx
                    if e2 <= ddx:
                        err += ddx
                        y0 += sty
            x0 = px
            y0 = py


@micropython.viper
def ground(fb: ptr32, g: ptr32, cam: ptr32, T: ptr32, ramp: ptr32):
    # specks on the plain, in a square tile that repeats round the eye so there are
    # always some about. g: count, tile size (x16), ramp family, then x, z for each
    ex = cam[18]
    ey = cam[1]
    ez = cam[19]
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    near = cam[13]
    c10 = ((0 - sq) * sa) >> 12
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c22 = (cq * ca) >> 12
    n = g[0]
    cell = g[1]
    half = cell >> 1
    fam = g[2] * 8
    dy = 0 - ey
    yy = (cq * dy) >> 12
    yz = (sq * dy) >> 12
    i = 0
    while i < n:
        k = 3 + i * 2
        i += 1
        dx = g[k] - ex
        if dx < 0 - half:
            dx += cell
        elif dx >= half:
            dx -= cell
        dz = g[k + 1] - ez
        if dz < 0 - half:
            dz += cell
        elif dz >= half:
            dz -= cell
        Z = ((c20 * dx + c22 * dz) >> 12) + yz
        if Z <= near * 2:
            continue
        X = (ca * dx - sa * dz) >> 12
        Y = ((c10 * dx + c12 * dz) >> 12) + yy
        sx = cx + (foc * X) // Z
        sy = cy - (foc * Y) // Z
        if sx < xmin or sx >= xmax or sy < ymin or sy > ymax:
            continue
        lv = 7 - (Z * 8) // half
        if lv < 1:
            continue
        col = ramp[fam + lv]
        fb[sy * W + sx] = col
        if lv >= 6:
            fb[sy * W + sx + 1] = col


@micropython.viper
def sky(fb: ptr32, s: ptr32, cam: ptr32, T: ptr32, dots: int):
    # things at the horizon or above, as directions: count, then azimuth (1024ths),
    # height (tan of the elevation, x4096) and ink for each. a line joins each point to
    # the one before it unless its ink is 0 (or, with dots, each is a single pixel)
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    c10 = ((0 - sq) * sa) >> 12
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c22 = (cq * ca) >> 12
    n = s[0]
    px = 0
    py = 0
    pok = 0
    i = 0
    while i < n:
        k = 1 + i * 3
        i += 1
        az = s[k]
        h = s[k + 1]
        col = s[k + 2]
        dx = T[az & 1023]
        dz = T[(az + 256) & 1023]
        Z = (c20 * dx + sq * h + c22 * dz) >> 12
        if Z < 900:
            pok = 0
            continue
        X = (ca * dx - sa * dz) >> 12
        Y = (c10 * dx + cq * h + c12 * dz) >> 12
        x1 = cx + (foc * X) // Z
        y1 = cy - (foc * Y) // Z
        if dots:
            if x1 >= xmin and x1 <= xmax and y1 >= ymin and y1 <= ymax:
                fb[y1 * W + x1] = col
            continue
        if col == 0 or pok == 0:
            px = x1
            py = y1
            pok = 1
            continue
        x0 = px
        y0 = py
        px = x1
        py = y1
        while True:
            c0 = 0
            if x0 < xmin:
                c0 = 1
            elif x0 > xmax:
                c0 = 2
            if y0 < ymin:
                c0 |= 4
            elif y0 > ymax:
                c0 |= 8
            c1 = 0
            if x1 < xmin:
                c1 = 1
            elif x1 > xmax:
                c1 = 2
            if y1 < ymin:
                c1 |= 4
            elif y1 > ymax:
                c1 |= 8
            if (c0 | c1) == 0:
                break
            if (c0 & c1) != 0:
                c0 = -1
                break
            c = c0
            if c == 0:
                c = c1
            if c & 1:
                y = y0 + (y1 - y0) * (xmin - x0) // (x1 - x0)
                x = xmin
            elif c & 2:
                y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
                x = xmax
            elif c & 4:
                x = x0 + (x1 - x0) * (ymin - y0) // (y1 - y0)
                y = ymin
            else:
                x = x0 + (x1 - x0) * (ymax - y0) // (y1 - y0)
                y = ymax
            if c == c0:
                x0 = x
                y0 = y
            else:
                x1 = x
                y1 = y
        if c0 == -1:
            continue
        ddx = x1 - x0
        stx = 1
        if ddx < 0:
            ddx = 0 - ddx
            stx = -1
        ddy = y1 - y0
        sty = 1
        if ddy < 0:
            ddy = 0 - ddy
            sty = -1
        ddy = 0 - ddy
        err = ddx + ddy
        while True:
            fb[y0 * W + x0] = col
            if x0 == x1 and y0 == y1:
                break
            e2 = err * 2
            if e2 >= ddy:
                err += ddy
                x0 += stx
            if e2 <= ddx:
                err += ddx
                y0 += sty


@micropython.viper
def aurora(fb: ptr32, au: ptr32, cam: ptr32, T: ptr32):
    # curtains of light: au: columns, first azimuth, azimuth step, foot and top height
    # (x4096), sway (1024ths), phase, then 4 inks from the foot up. each column is a
    # dotted upright line that sways and stretches with the phase
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    c10 = ((0 - sq) * sa) >> 12
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c22 = (cq * ca) >> 12
    n = au[0]
    az0 = au[1]
    step = au[2]
    foot = au[3]
    top = au[4]
    sway = au[5]
    ph = au[6]
    i = 0
    while i < n:
        az = az0 + i * step + ((sway * T[(ph + i * 41) & 1023]) >> 12)
        h1 = top + (((top - foot) >> 1) * T[(ph * 2 + i * 97) & 1023] >> 12)
        h0 = foot + (((top - foot) >> 3) * T[(ph + i * 61 + 300) & 1023] >> 12)
        i += 1
        dx = T[az & 1023]
        dz = T[(az + 256) & 1023]
        Z0 = (c20 * dx + sq * h0 + c22 * dz) >> 12
        Z1 = (c20 * dx + sq * h1 + c22 * dz) >> 12
        if Z0 < 900 or Z1 < 900:
            continue
        X0 = (ca * dx - sa * dz) >> 12
        x0 = cx + (foc * X0) // Z0
        if x0 < xmin or x0 > xmax:
            continue
        y0 = cy - (foc * ((c10 * dx + cq * h0 + c12 * dz) >> 12)) // Z0
        x1 = cx + (foc * X0) // Z1
        y1 = cy - (foc * ((c10 * dx + cq * h1 + c12 * dz) >> 12)) // Z1
        span = y0 - y1
        if span < 4:
            continue
        y = y0
        while y > y1:
            if y >= ymin and y <= ymax:
                f = ((y0 - y) * 4) // span
                if f > 3:
                    f = 3
                x = x0 + ((x1 - x0) * (y0 - y)) // span
                if ((y + i) & 1) == 0 and x >= xmin and x <= xmax:
                    fb[y * W + x] = au[7 + f]
            y -= 1


@micropython.viper
def motes(fb: ptr32, ps: ptr32, cam: ptr32, T: ptr32, dt: int):
    # sparks in the world: they fly, fall, bounce off the ground and fade. ps: count,
    # then x, y, z (x16), vx, vy, vz (x16 a second), ms left, colour (r | g << 8 | b << 16)
    # for each (stride 8). spent ones are dropped
    ex = cam[0]
    ey = cam[1]
    ez = cam[2]
    a = cam[3]
    q = cam[4]
    sa = T[a & 1023]
    ca = T[(a + 256) & 1023]
    sq = T[q & 1023]
    cq = T[(q + 256) & 1023]
    foc = cam[5]
    cx = cam[6]
    cy = cam[7]
    xmin = cam[8]
    xmax = cam[9]
    ymin = cam[10]
    ymax = cam[11]
    W = cam[12]
    near = cam[13]
    c10 = ((0 - sq) * sa) >> 12
    c12 = ((0 - sq) * ca) >> 12
    c20 = (cq * sa) >> 12
    c22 = (cq * ca) >> 12
    fall = (157 * dt) // 1000
    n = ps[0]
    out = 0
    i = 0
    while i < n:
        b = 1 + i * 8
        i += 1
        life = ps[b + 6] - dt
        if life <= 0:
            continue
        vx = ps[b + 3]
        vy = ps[b + 4] - fall
        vz = ps[b + 5]
        x = ps[b] + (vx * dt) // 1000
        y = ps[b + 1] + (vy * dt) // 1000
        z = ps[b + 2] + (vz * dt) // 1000
        if y < 0:
            y = 0
            vy = (0 - vy) >> 2
            vx = (vx * 3) >> 2
            vz = (vz * 3) >> 2
        c = ps[b + 7]
        o = 1 + out * 8
        out += 1
        ps[o] = x
        ps[o + 1] = y
        ps[o + 2] = z
        ps[o + 3] = vx
        ps[o + 4] = vy
        ps[o + 5] = vz
        ps[o + 6] = life
        ps[o + 7] = c
        dx = x - ex
        dy = y - ey
        dz = z - ez
        Z = (c20 * dx + sq * dy + c22 * dz) >> 12
        if Z <= near:
            continue
        X = (ca * dx - sa * dz) >> 12
        Y = (c10 * dx + cq * dy + c12 * dz) >> 12
        sx = cx + (foc * X) // Z
        sy = cy - (foc * Y) // Z
        if sx < xmin or sx >= xmax or sy < ymin or sy > ymax:
            continue
        k = life >> 1
        if k > 256:
            k = 256
        r = ((c & 255) * k) >> 8
        g = (((c >> 8) & 255) * k) >> 8
        bb = (((c >> 16) & 255) * k) >> 8
        col = r | (g << 8) | (bb << 16) | (0 - 16777216)
        fb[sy * W + sx] = col
        if Z < 320:
            fb[sy * W + sx + 1] = col
    ps[0] = out


@micropython.viper
def rain(fb: ptr32, rd: ptr32, clip: ptr32, dx: int, dy: int, ln: int, col: int):
    # streaks across the window: rd: count, then x, y (x16 px) for each. each moves by
    # dx, dy (x16 px) and wraps round the clip; it is drawn ln pixels long along its path
    xmin = clip[0]
    xmax = clip[1]
    ymin = clip[2]
    ymax = clip[3]
    W = clip[4]
    w16 = (xmax - xmin + 1) << 4
    h16 = (ymax - ymin + 1) << 4
    n = rd[0]
    adx = dx
    if adx < 0:
        adx = 0 - adx
    ady = dy
    if ady < 0:
        ady = 0 - ady
    big = adx
    if ady > big:
        big = ady
    if big < 1:
        big = 1
    i = 0
    while i < n:
        k = 1 + i * 2
        i += 1
        x = rd[k] + dx
        y = rd[k + 1] + dy
        if x < xmin << 4:
            x += w16
        elif x > (xmax << 4) + 15:
            x -= w16
        if y > (ymax << 4) + 15:
            y -= h16
        elif y < ymin << 4:
            y += h16
        rd[k] = x
        rd[k + 1] = y
        j = 0
        while j < ln:
            px = (x - (dx * j * 16) // big) >> 4
            py = (y - (dy * j * 16) // big) >> 4
            if px >= xmin and px <= xmax and py >= ymin and py <= ymax:
                fb[py * W + px] = col
            j += 1


@micropython.viper
def line(fb: ptr32, clip: ptr32, x0: int, y0: int, x1: int, y1: int, col: int):
    # one line on the screen, clipped
    xmin = clip[0]
    xmax = clip[1]
    ymin = clip[2]
    ymax = clip[3]
    W = clip[4]
    while True:
        c0 = 0
        if x0 < xmin:
            c0 = 1
        elif x0 > xmax:
            c0 = 2
        if y0 < ymin:
            c0 |= 4
        elif y0 > ymax:
            c0 |= 8
        c1 = 0
        if x1 < xmin:
            c1 = 1
        elif x1 > xmax:
            c1 = 2
        if y1 < ymin:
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
            y = y0 + (y1 - y0) * (xmin - x0) // (x1 - x0)
            x = xmin
        elif c & 2:
            y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
            x = xmax
        elif c & 4:
            x = x0 + (x1 - x0) * (ymin - y0) // (y1 - y0)
            y = ymin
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
        fb[y0 * W + x0] = col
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
def lines(fb: ptr32, clip: ptr32, ls: ptr32, ox: int, oy: int):
    # many flat lines, moved by ox, oy: count, then x0, y0, x1, y1, ink for each
    xmin = clip[0]
    xmax = clip[1]
    ymin = clip[2]
    ymax = clip[3]
    W = clip[4]
    n = ls[0]
    i = 0
    while i < n:
        k = 1 + i * 5
        i += 1
        x0 = ls[k] + ox
        y0 = ls[k + 1] + oy
        x1 = ls[k + 2] + ox
        y1 = ls[k + 3] + oy
        col = ls[k + 4]
        while True:
            c0 = 0
            if x0 < xmin:
                c0 = 1
            elif x0 > xmax:
                c0 = 2
            if y0 < ymin:
                c0 |= 4
            elif y0 > ymax:
                c0 |= 8
            c1 = 0
            if x1 < xmin:
                c1 = 1
            elif x1 > xmax:
                c1 = 2
            if y1 < ymin:
                c1 |= 4
            elif y1 > ymax:
                c1 |= 8
            if (c0 | c1) == 0:
                break
            if (c0 & c1) != 0:
                c0 = -1
                break
            c = c0
            if c == 0:
                c = c1
            if c & 1:
                y = y0 + (y1 - y0) * (xmin - x0) // (x1 - x0)
                x = xmin
            elif c & 2:
                y = y0 + (y1 - y0) * (xmax - x0) // (x1 - x0)
                x = xmax
            elif c & 4:
                x = x0 + (x1 - x0) * (ymin - y0) // (y1 - y0)
                y = ymin
            else:
                x = x0 + (x1 - x0) * (ymax - y0) // (y1 - y0)
                y = ymax
            if c == c0:
                x0 = x
                y0 = y
            else:
                x1 = x
                y1 = y
        if c0 == -1:
            continue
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
            fb[y0 * W + x0] = col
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
def ring(fb: ptr32, clip: ptr32, cx: int, cy: int, r: int, col: int):
    # a circle's outline (midpoint algorithm), clipped a pixel at a time
    xmin = clip[0]
    xmax = clip[1]
    ymin = clip[2]
    ymax = clip[3]
    W = clip[4]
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
            if px >= xmin and px <= xmax and py >= ymin and py <= ymax:
                fb[py * W + px] = col
            j += 1
        y += 1
        if err < 0:
            err += 2 * y + 1
        else:
            x -= 1
            err += 2 * (y - x) + 1


@micropython.viper
def rect(fb: ptr32, clip: ptr32, x0: int, y0: int, w: int, h: int, col: int):
    # a filled rectangle, clipped
    W = clip[4]
    x1 = x0 + w - 1
    y1 = y0 + h - 1
    if x0 < clip[0]:
        x0 = clip[0]
    if x1 > clip[1]:
        x1 = clip[1]
    if y0 < clip[2]:
        y0 = clip[2]
    if y1 > clip[3]:
        y1 = clip[3]
    y = y0
    while y <= y1:
        o = y * W
        x = x0
        while x <= x1:
            fb[o + x] = col
            x += 1
        y += 1


@micropython.viper
def sprite(fb: ptr32, bits: ptr32, ox: int, oy: int, col: int):
    # a little picture: bits: width, height, then a row of bits for each line (the
    # leftmost pixel is the highest bit). unclipped: keep it on the screen
    w = bits[0]
    h = bits[1]
    y = 0
    while y < h:
        row = bits[2 + y]
        o = (oy + y) * 128 + ox
        x = 0
        while x < w:
            if (row >> (w - 1 - x)) & 1:
                fb[o + x] = col
            x += 1
        y += 1


@micropython.viper
def fade(fb: ptr32, start: int, n: int, keep: int):
    # the afterglow: each pixel's colour times keep/256
    i = start
    end = start + n
    while i < end:
        c = fb[i]
        if c & 0xFFFFFF:
            r = ((c & 0xFF) * keep) >> 8
            g = (((c >> 8) & 0xFF) * keep) >> 8
            b = (((c >> 16) & 0xFF) * keep) >> 8
            fb[i] = (0 - 16777216) | (b << 16) | (g << 8) | r
        i += 1


@micropython.viper
def fill(fb: ptr32, start: int, n: int, col: int):
    i = start
    end = start + n
    while i < end:
        fb[i] = col
        i += 1


@micropython.viper
def mask(fb: ptr32, img: ptr32, spans: ptr32, y0: int, y1: int):
    # the visor: rows y0..y1 get the frame picture outside the window's span
    y = y0
    while y <= y1:
        a = spans[y * 2]
        b = spans[y * 2 + 1]
        o = y * 128
        if a > 128:
            a = 128
        x = 0
        while x < a:
            fb[o + x] = img[o + x]
            x += 1
        x = b + 1
        if x < a:
            x = a
        while x < 128:
            fb[o + x] = img[o + x]
            x += 1
        y += 1


@micropython.viper
def blips(fb: ptr32, bl: ptr32):
    # small filled boxes: count, then x, y, width, height, ink for each, kept on screen
    n = bl[0]
    i = 0
    while i < n:
        k = 1 + i * 5
        i += 1
        x0 = bl[k]
        y0 = bl[k + 1]
        x1 = x0 + bl[k + 2] - 1
        y1 = y0 + bl[k + 3] - 1
        col = bl[k + 4]
        if x0 < 0:
            x0 = 0
        if y0 < 0:
            y0 = 0
        if x1 > 127:
            x1 = 127
        if y1 > 127:
            y1 = 127
        y = y0
        while y <= y1:
            x = x0
            while x <= x1:
                fb[y * 128 + x] = col
                x += 1
            y += 1


@micropython.viper
def copy(dst: ptr32, at: int, src: ptr32, n: int):
    # n words of src into dst from position at
    i = 0
    while i < n:
        dst[at + i] = src[i]
        i += 1
