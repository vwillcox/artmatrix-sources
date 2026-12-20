# the wireframe renderer: everything is drawn as green lines, the way vector screens
# drew space. each object is packed once into whole numbers (pack), and draw() turns,
# culls, clips, projects and draws all its lines in one viper call. faces that point
# away from the eye are hidden, and edges of faces lit by the sun are drawn bright while
# those in shadow are dim, which gives the shapes depth without filling anything in.
#
# fixed point: model and camera coordinates are units x16, rotations x4096, normals
# and the sun's direction x256
import math
from array import array

SCALE = 16
TURN = 4096
NORMAL = 256
FOCAL = 91.4  # px: 128 px across a 70 degree view
FOV = 70.0


def pack(hull, scale=1.0):
    # a design from hulls.py as one int32 array: counts and offsets, then vertices,
    # face normals, each face's plane distance, and edges (a, b, face, face)
    v = hull["v"]
    nv = len(v) // 3
    faces = hull["f"]
    edges = {}
    for fi, face in enumerate(faces):
        ids = face[5]
        for k in range(len(ids)):
            a, b = ids[k], ids[(k + 1) % len(ids)]
            key = (a, b) if a < b else (b, a)
            edges.setdefault(key, []).append(fi)
    return pack_raw([c * scale for c in v],
                    [(f[2], f[3], f[4], f[5][0]) for f in faces],
                    [(a, b, fs[0], fs[1] if len(fs) > 1 else fs[0]) for (a, b), fs in edges.items()])


def pack_raw(coords, faces, edges):
    # coords: x, y, z ...; faces: (nx, ny, nz, a vertex on it); edges: (a, b, f1, f2)
    nv, nf, ne = len(coords) // 3, len(faces), len(edges)
    ov = 7
    on = ov + nv * 3
    od = on + nf * 3
    oe = od + nf
    g = array("i", [0] * (oe + ne * 4))
    g[0], g[1], g[2], g[3], g[4], g[5], g[6] = nv, nf, ne, ov, on, od, oe
    for i in range(nv * 3):
        g[ov + i] = int(round(coords[i] * SCALE))
    for i, (nx, ny, nz, at) in enumerate(faces):
        a, b, c = int(round(nx * NORMAL)), int(round(ny * NORMAL)), int(round(nz * NORMAL))
        g[on + i * 3], g[on + i * 3 + 1], g[on + i * 3 + 2] = a, b, c
        g[od + i] = a * g[ov + at * 3] + b * g[ov + at * 3 + 1] + c * g[ov + at * 3 + 2]
    for i, (a, b, f1, f2) in enumerate(edges):
        g[oe + i * 4], g[oe + i * 4 + 1], g[oe + i * 4 + 2], g[oe + i * 4 + 3] = a, b, f1, f2
    return g


def ink(r, g, b):
    # a colour as the framebuffer holds it (RGBA bytes), as a signed 32-bit number
    v = r | (g << 8) | (b << 16) | 0xFF000000
    return v - 0x100000000


def tint(c, rgb, k=1.0):
    # a phosphor green moved to another hue (rgb, a vivid colour with a channel at 255):
    # its white part and its peak stay, so the shading still reads. blue is lifted a
    # little towards white or its dim lines go dark; k dims the whole colour
    if rgb is None:
        return c
    w, v = min(c), max(c)
    w += (v - w) * max(0, 80 - (4 * rgb[0] + 5 * rgb[1] + rgb[2]) // 10) / 150
    return (int((w + (v - w) * rgb[0] / 255) * k), int((w + (v - w) * rgb[1] / 255) * k),
            int((w + (v - w) * rgb[2] / 255) * k))


# draw()'s settings, filled in by place(): rotation (9), translation (3), eye in model
# space (3), sun in model space (3), near, focal x16, centre x, centre y, width,
# height, bright colour, dim colour
params = array("i", [0] * 32)
work = array("i", [0] * 6000)


def place(obj_pos, r, u, f, eye, cr, cu, cf, sun, near=8.0, scale=1.0):
    # work out where an object sits in front of the camera. r, u, f are the object's
    # right, up and forward (its nose, model -z); cr, cu, cf the camera's. returns the
    # depth of its middle (how far in front of the eye), and fills params
    dx, dy, dz = obj_pos[0] - eye[0], obj_pos[1] - eye[1], obj_pos[2] - eye[2]
    crx, cry, crz = cr
    cux, cuy, cuz = cu
    cfx, cfy, cfz = cf
    rx, ry, rz = r
    ux, uy, uz = u
    fx, fy, fz = f
    p = params
    k = TURN * scale
    p[0] = int((rx * crx + ry * cry + rz * crz) * k)
    p[1] = int((ux * crx + uy * cry + uz * crz) * k)
    p[2] = int(-(fx * crx + fy * cry + fz * crz) * k)
    p[3] = int((rx * cux + ry * cuy + rz * cuz) * k)
    p[4] = int((ux * cux + uy * cuy + uz * cuz) * k)
    p[5] = int(-(fx * cux + fy * cuy + fz * cuz) * k)
    p[6] = int(-(rx * cfx + ry * cfy + rz * cfz) * k)
    p[7] = int(-(ux * cfx + uy * cfy + uz * cfz) * k)
    p[8] = int((fx * cfx + fy * cfy + fz * cfz) * k)
    p[9] = int((dx * crx + dy * cry + dz * crz) * SCALE)
    p[10] = int((dx * cux + dy * cuy + dz * cuz) * SCALE)
    depth = dx * cfx + dy * cfy + dz * cfz
    p[11] = int(-depth * SCALE)
    s = SCALE / scale
    p[12] = int(-(dx * rx + dy * ry + dz * rz) * s)
    p[13] = int(-(dx * ux + dy * uy + dz * uz) * s)
    p[14] = int((dx * fx + dy * fy + dz * fz) * s)
    sx, sy, sz = sun
    p[15] = int((sx * rx + sy * ry + sz * rz) * NORMAL)
    p[16] = int((sx * ux + sy * uy + sz * uz) * NORMAL)
    p[17] = int(-(sx * fx + sy * fy + sz * fz) * NORMAL)
    p[18] = int(near * SCALE)
    return depth


def aim(cr, cu, cf):
    # params' rotation set straight from a camera's axes, for things at infinity (stars)
    # or already relative to the camera (dust)
    p = params
    p[0], p[1], p[2] = int(cr[0] * TURN), int(cr[1] * TURN), int(cr[2] * TURN)
    p[3], p[4], p[5] = int(cu[0] * TURN), int(cu[1] * TURN), int(cu[2] * TURN)
    p[6], p[7], p[8] = int(-cf[0] * TURN), int(-cf[1] * TURN), int(-cf[2] * TURN)


def points(directions, cell=0.0):
    # an array for dots(): directions (stars, x4096) when cell is 0, or positions inside a
    # cube of that size (dust, x16) that repeats through space. each entry x, y, z, ink
    n = len(directions)
    a = array("i", [0] * (8 + n * 4))
    a[0], a[1], a[2] = n, 1 if cell else 0, int(cell * SCALE)
    k = SCALE if cell else TURN
    for i, (x, y, z, c) in enumerate(directions):
        j = 8 + i * 4
        a[j], a[j + 1], a[j + 2], a[j + 3] = int(x * k), int(y * k), int(z * k), c
    return a


def frame(width, height, focal=FOCAL):
    params[19] = int(focal * 16)
    params[20] = width // 2
    params[21] = height // 2
    params[22] = width
    params[23] = height


def colours(bright, dim):
    params[24] = bright
    params[25] = dim


@micropython.viper
def draw(fb: ptr32, g: ptr32, p: ptr32, w: ptr32) -> int:
    nv = g[0]
    nf = g[1]
    ne = g[2]
    ov = g[3]
    on = g[4]
    od = g[5]
    oe = g[6]
    r00 = p[0]
    r01 = p[1]
    r02 = p[2]
    r10 = p[3]
    r11 = p[4]
    r12 = p[5]
    r20 = p[6]
    r21 = p[7]
    r22 = p[8]
    tx = p[9]
    ty = p[10]
    tz = p[11]
    mx = p[12]
    my = p[13]
    mz = p[14]
    lx = p[15]
    ly = p[16]
    lz = p[17]
    near = p[18]
    f16 = p[19]
    cx0 = p[20]
    cy0 = p[21]
    W = p[22]
    H = p[23]
    bright = p[24]
    dim = p[25]
    xmax = W - 1
    ymax = H - 1
    fo = nv * 6
    # which faces face the eye (1), and of those which face the sun too (2)
    i = 0
    while i < nf:
        k = on + i * 3
        a = g[k]
        b = g[k + 1]
        c = g[k + 2]
        if a * mx + b * my + c * mz > g[od + i]:
            if a * lx + b * ly + c * lz > 0:
                w[fo + i] = 2
            else:
                w[fo + i] = 1
        else:
            w[fo + i] = 0
        i += 1
    # every vertex into camera space, and onto the screen if it is in front
    i = 0
    while i < nv:
        k = ov + i * 3
        x = g[k]
        y = g[k + 1]
        z = g[k + 2]
        X = ((r00 * x + r01 * y + r02 * z) >> 12) + tx
        Y = ((r10 * x + r11 * y + r12 * z) >> 12) + ty
        Z = ((r20 * x + r21 * y + r22 * z) >> 12) + tz
        o = i * 6
        w[o] = X
        w[o + 1] = Y
        w[o + 2] = Z
        if Z < 0 - near:
            d = (0 - Z) * 16
            w[o + 3] = cx0 + (f16 * X) // d
            w[o + 4] = cy0 - (f16 * Y) // d
        i += 1
    drawn = 0
    i = 0
    while i < ne:
        k = oe + i * 4
        fa = w[fo + g[k + 2]]
        fb2 = w[fo + g[k + 3]]
        i += 1
        if fa == 0 and fb2 == 0:
            continue
        ink = dim
        if fa == 2 or fb2 == 2:
            ink = bright
        a = g[k] * 6
        b = g[k + 1] * 6
        za = w[a + 2]
        zb = w[b + 2]
        nz = 0 - near
        if za >= nz and zb >= nz:
            continue
        if za < nz and zb < nz:
            x0 = w[a + 3]
            y0 = w[a + 4]
            x1 = w[b + 3]
            y1 = w[b + 4]
        else:
            # one end is behind the eye: cut the edge where it crosses the near plane
            if za < nz:
                front = a
                back = b
            else:
                front = b
                back = a
            fz = w[front + 2]
            num = nz - fz
            den = w[back + 2] - fz
            xn = w[front] + (w[back] - w[front]) * num // den
            yn = w[front + 1] + (w[back + 1] - w[front + 1]) * num // den
            x0 = w[front + 3]
            y0 = w[front + 4]
            d = near * 16
            x1 = cx0 + (f16 * xn) // d
            y1 = cy0 - (f16 * yn) // d
        # clip to the screen (Cohen-Sutherland)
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
                c0 = -1
                break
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
        if c0 == -1:
            continue
        # Bresenham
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
        drawn += 1
    return drawn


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
def dots(fb: ptr32, pts: ptr32, p: ptr32, extra: int) -> int:
    # stars (pts[1] 0: directions, no distance) or dust (pts[1] 1: points in a repeating
    # cube about the camera, with a streak along pts[3..5] to show speed). stars inside
    # the planet's disc (params 26-28: x, y, radius squared) are skipped
    n = pts[0]
    dust = pts[1]
    cell = pts[2]
    half = cell >> 1
    sdx = pts[3]
    sdy = pts[4]
    sdz = pts[5]
    r00 = p[0]
    r01 = p[1]
    r02 = p[2]
    r10 = p[3]
    r11 = p[4]
    r12 = p[5]
    r20 = p[6]
    r21 = p[7]
    r22 = p[8]
    near = p[18]
    f16 = p[19]
    cx0 = p[20]
    cy0 = p[21]
    W = p[22]
    H = p[23]
    dcx = p[26]
    dcy = p[27]
    dr2 = p[28]
    ox = p[29]
    oy = p[30]
    oz = p[31]
    drawn = 0
    i = 0
    while i < n:
        k = 8 + i * 4
        x = pts[k]
        y = pts[k + 1]
        z = pts[k + 2]
        ink = pts[k + 3]
        i += 1
        if dust:
            x = x - ox + cell
            if x >= cell:
                x -= cell
            x -= half
            y = y - oy + cell
            if y >= cell:
                y -= cell
            y -= half
            z = z - oz + cell
            if z >= cell:
                z -= cell
            z -= half
        X = (r00 * x + r01 * y + r02 * z) >> 12
        Y = (r10 * x + r11 * y + r12 * z) >> 12
        Z = (r20 * x + r21 * y + r22 * z) >> 12
        if dust:
            if Z > 0 - near * 4:
                continue
        elif Z >= 0 - 400:
            continue
        d = (0 - Z) * 16
        sx = cx0 + (f16 * X) // d
        sy = cy0 - (f16 * Y) // d
        if sx < 0 or sy < 0 or sx >= W or sy >= H:
            continue
        if dr2 > 0 and not dust:
            ex = sx - dcx
            ey = sy - dcy
            if ex * ex + ey * ey < dr2:
                continue
        fb[sy * W + sx] = ink
        drawn += 1
        if dust and (sdx or sdy or sdz):
            X2 = X + sdx
            Y2 = Y + sdy
            Z2 = Z + sdz
            if Z2 > 0 - near * 4:
                continue
            d2 = (0 - Z2) * 16
            tx = cx0 + (f16 * X2) // d2
            ty = cy0 - (f16 * Y2) // d2
            ddx = tx - sx
            ddy = ty - sy
            steps = ddx if ddx > 0 else 0 - ddx
            ay = ddy if ddy > 0 else 0 - ddy
            if ay > steps:
                steps = ay
            if steps > 30:
                steps = 30
            j = 1
            while j <= steps:
                px = sx + (ddx * j) // steps
                py = sy + (ddy * j) // steps
                if px >= 0 and py >= 0 and px < W and py < H:
                    fb[py * W + px] = ink
                j += 1
    return drawn
