# CheerLights Scenes: a fountain. A stone fountain in a town square at night, lit from under
# the water in the CheerLights colour. Eight jets round the basin and one on top play a slow
# show that changes every few seconds: all together, a wave running round the ring, a tall
# centre jet, pulses. The water spills over both bowls. Droplets fly in 3D, brightest near the
# lights, and splash and ripple where they fall back; the water shimmers. A new colour sets
# every jet off at once in it. Made in Blender by tools/fountain3d.py, see tools/art_fountain.py.
import math
from array import array

import micropython
from micropython import const

DIR = __name__.rsplit("/", 1)[0]
C = __import__(DIR + "/common")
A = __import__(DIR + "/fountainart")

N = const(900)  # droplets, splashes and ripple points, 8 words each: x, y, z (1/256 of a
# unit), vx, vy, vz (1/256 of a unit a second), life (ms) << 8 | kind | colour slot << 4 (0:
# free), where it was drawn last frame (x << 15 | y in 1/256 px, 0: nowhere)
NJ = const(11)  # emitters: the ring's 8 jets, the top jet, the two bowls' spill
TOPJ = const(8)
G = const(2048)  # gravity, 8 units a second a second
MODE_MS = 9000
BURST_MS = 3400
LIFT = 110  # the droplets' colour lifted towards white
RING_V = (1275, 92)  # a ring jet at full power: up, in (1/256 unit a second)
TOP_V = 1448

MASK = bytearray(16384)  # how far away each pixel is: a droplet farther away is hidden
WIDX = bytearray(2 * A.NWATER)  # the lit water's pixels
WPH = bytearray(3 * A.NWATER)  # and their wave phases
F = array("i", [0] * (N * 8))
JET = array("i", [0] * (NJ * 8))  # x, y, z, vx, vy, vz at full power, drops a second, type
POW = array("i", [0] * (NJ * 3))  # power (256 full), colour slot, drops owed (1/1000)
P = array("i", [0] * 32)  # the camera and the fountain's sizes, for the kernels
COL = array("i", [0] * 12)  # the colour slots, lifted: now, the newest, two recent
SIN = array("i", [int(127 * math.sin(i * math.pi / 128)) for i in range(256)])
RNG = array("i", [4321])
CUR = array("i", [0])
TARGET = [0] * 9
loaded = False
seen = -1
t = 0  # ms into the show, which repeats every 4 parts
ts = 0  # ms for the shimmer, wrapping where its waves line up again
burst = 0
burst_slot = 1


@micropython.viper
def shimmer(fb: ptr32, widx: ptr16, wph: ptr8, n: int, light: ptr8, sn: ptr32, o1: int, o2: int, o3: int,
            hr: int, hg: int, hb: int, cr: int, cg: int, cb: int):
    # the lit water: three waves (two across, one spreading out from the column) brighten
    # their crests towards hr, hg, hb and darken the troughs, by how lit the water is there
    k = 0
    while k < n:
        i = widx[k]
        j = k * 3
        w = sn[(wph[j] + o1) & 255] + sn[(wph[j + 1] + o2) & 255] + sn[(wph[j + 2] - o3) & 255]
        if w > 80 or w < -110:
            L = light[i]
            q = fb[i]
            vr = q & 255
            vg = (q >> 8) & 255
            vb = (q >> 16) & 255
            if w > 80:
                a = ((w - 80) * L) >> 8
                vr += (a * hr) >> 8
                vg += (a * hg) >> 8
                vb += (a * hb) >> 8
                if vr > 255:
                    vr = 255
                if vg > 255:
                    vg = 255
                if vb > 255:
                    vb = 255
            else:
                a = ((-110 - w) * L) >> 9
                vr -= (a * cr) >> 8
                vg -= (a * cg) >> 8
                vb -= (a * cb) >> 8
                if vr < 0:
                    vr = 0
                if vg < 0:
                    vg = 0
                if vb < 0:
                    vb = 0
            fb[i] = vr | (vg << 8) | (vb << 16) | -16777216
        k += 1


@micropython.viper
def emit(f: ptr32, n: int, jet: ptr32, nj: int, pw: ptr32, dt: int, boost: int, rng: ptr32, cur: ptr32,
         sn: ptr32):
    # new drops from each emitter that is on, as many as its rate owes, each started a little
    # way along its path so a frame's drops spread along the stream. Type 0 is a nozzle,
    # type 1 a bowl's lip (x its radius, vx outwards), the drop leaving at a random angle.
    j = 0
    while j < nj:
        o = j * 8
        q = j * 3
        p = pw[q]
        if p <= 0:
            pw[q + 2] = 0
            j += 1
            continue
        acc = pw[q + 2] + ((jet[o + 6] * dt * boost) >> 8)
        kind = pw[q + 1] << 4
        while acc >= 1000:
            acc -= 1000
            s = cur[0]
            tries = 0
            while tries < 64 and f[s * 8 + 6] > 0:
                s += 1
                if s >= n:
                    s = 0
                tries += 1
            if tries >= 64:
                acc = 0
                break
            cur[0] = s
            r = (rng[0] * 25173 + 13849) & 0xffff
            r2 = (r * 25173 + 13849) & 0xffff
            rng[0] = r2
            sub = ((r & 63) * dt) >> 6
            b = s * 8
            if jet[o + 7] == 0:
                vx = ((jet[o + 3] * p) >> 8) + (((((r >> 6) & 63) - 32) * p) >> 8)
                vy = ((jet[o + 4] * p) >> 8) + (((((r2 >> 3) & 63) - 32) * p) >> 8)
                vz = (jet[o + 5] * p) >> 8
                vz += (vz * (((r2 >> 10) & 15) - 8)) >> 8
                x = jet[o]
                y = jet[o + 1]
                z = jet[o + 2]
            else:
                a = (r >> 8) & 255
                c = sn[(a + 64) & 255]
                si = sn[a]
                rad = jet[o]
                vr = jet[o + 3] + ((r2 >> 9) & 31)
                x = (rad * c) >> 7
                y = (rad * si) >> 7
                z = jet[o + 2]
                vx = (vr * c) >> 7
                vy = (vr * si) >> 7
                vz = 0 - ((r2 >> 3) & 63)
            vz -= (2048 * sub) >> 10
            f[b] = x + ((vx * sub) >> 10)
            f[b + 1] = y + ((vy * sub) >> 10)
            f[b + 2] = z + ((vz * sub) >> 10)
            f[b + 3] = vx
            f[b + 4] = vy
            f[b + 5] = vz
            f[b + 6] = (6000 << 8) | kind
            f[b + 7] = 0
        pw[q + 2] = acc
        j += 1


@micropython.viper
def fly(fb: ptr32, f: ptr32, n: int, dt: int, mask: ptr8, p: ptr32, col: ptr32, rng: ptr32, cur: ptr32,
        sn: ptr32):
    # moves every drop (gravity), splash (gravity, short-lived) and ripple point (out across
    # the water), lands drops on the water, the bowls, the rim or the cobbles, splashing and
    # rippling in the water, and draws each over the 2 x 2 pixels it overlaps, with a tail
    # back to where it was drawn last frame if it moved fast, unless something nearer is
    # there (mask): its colour slot lifted, and whiter the brighter it is (near the lights)
    m0 = p[0]
    m1 = p[1]
    m2 = p[2]
    m3 = p[3]
    m4 = p[4]
    m5 = p[5]
    m6 = p[6]
    m7 = p[7]
    m8 = p[8]
    m9 = p[9]
    m10 = p[10]
    m11 = p[11]
    fu = p[12]
    dn = p[13]
    qm = p[14]
    zw = p[16]
    zrim = p[17]
    rin2 = p[18]
    rout2 = p[19]
    rlb2 = p[20]
    zlb = p[21]
    rub2 = p[22]
    zub = p[23]
    rcol2 = p[24]
    k = 0
    while k < n:
        o = k << 3
        w6 = f[o + 6]
        if w6 <= 0:
            k += 1
            continue
        life = (w6 >> 8) - dt
        kind = w6 & 255
        kd = kind & 15
        x = f[o]
        y = f[o + 1]
        z = f[o + 2]
        x += (f[o + 3] * dt) >> 10
        y += (f[o + 4] * dt) >> 10
        r2 = (x * x + y * y) >> 8
        if kd == 2:
            if life <= 0 or r2 >= rin2 or r2 < rcol2:
                f[o + 6] = 0
                k += 1
                continue
        else:
            vz = f[o + 5] - ((2048 * dt) >> 10)
            z += (vz * dt) >> 10
            f[o + 5] = vz
            sp = 0
            if r2 < rub2:
                fl = zub
                sp = 1
            elif r2 < rlb2:
                fl = zlb
                sp = 1
            elif r2 < rin2:
                fl = zw
                sp = 2
            elif r2 < rout2:
                fl = zrim
            else:
                fl = 0
            if life <= 0 or (z < fl and vz < 0):
                f[o + 6] = 0
                if kd == 0 and sp:
                    # a splash: now and then a droplet thrown up, and in the basin a ripple
                    r = (rng[0] * 25173 + 13849) & 0xffff
                    m = 0
                    if (r & 3) == 0:
                        m = 1
                    rip = 0
                    if sp == 2 and ((r >> 2) & 63) < 3:
                        rip = 5
                    e = 0
                    while e < m + rip:
                        s = cur[0]
                        tries = 0
                        while tries < 48 and f[s * 8 + 6] > 0:
                            s += 1
                            if s >= n:
                                s = 0
                            tries += 1
                        if tries >= 48:
                            break
                        cur[0] = s
                        b = s * 8
                        f[b] = x
                        f[b + 1] = y
                        f[b + 2] = fl + 3
                        f[b + 7] = 0
                        r = (r * 25173 + 13849) & 0xffff
                        if e < m:
                            f[b + 3] = (r & 127) - 64
                            f[b + 4] = ((r >> 7) & 127) - 64
                            f[b + 5] = 170 + ((r >> 4) & 255)
                            f[b + 6] = (420 << 8) | (kind & 0xf0) | 1
                        else:
                            a = (((r >> 8) & 31) + (e - m) * 51) & 255
                            f[b + 3] = (78 * sn[(a + 64) & 255]) >> 7
                            f[b + 4] = (78 * sn[a]) >> 7
                            f[b + 5] = 0
                            f[b + 6] = (900 << 8) | (kind & 0xf0) | 2
                        e += 1
                    rng[0] = r
                k += 1
                continue
        f[o] = x
        f[o + 1] = y
        f[o + 2] = z
        f[o + 6] = (life << 8) | kind
        # where on the screen, and how far
        xv = (m0 * x + m1 * y + m2 * z + m3) >> 12
        yv = (m4 * x + m5 * y + m6 * z + m7) >> 12
        d = (m8 * x + m9 * y + m10 * z + m11) >> 12
        if d < 256:
            f[o + 7] = 0
            k += 1
            continue
        nu = fu * xv + 16384 * d
        nv = 16384 * d - fu * yv
        if nu < 0 or nv < 0:
            f[o + 7] = 0
            k += 1
            continue
        u = nu // d
        v = nv // d
        px = u >> 8
        py = v >> 8
        if px > 126 or py > 126:
            f[o + 7] = 0
            k += 1
            continue
        prev = f[o + 7]
        f[o + 7] = (u << 15) | v
        # how bright: a ripple or a splash fades out; a drop is brightest near the lights,
        # under the water and in the bowls
        if kd == 2:
            a0 = (life * 150) >> 10
        elif kd == 1:
            a0 = (life * 230) >> 9
        else:
            h = z - zw
            if h < 0:
                h = 0
            a0 = 255 - ((h * 105) >> 8)
            if r2 < 160:
                h = z - zub
                if h < 0:
                    h = 0 - h
                a1 = 255 - ((h * 140) >> 8)
                if a1 > a0:
                    a0 = a1
            if a0 < 95:
                a0 = 95
        dq = ((d - dn) * qm) >> 16
        if dq < 0:
            dq = 0
        c = ((kind >> 4) & 3) * 3
        wh = a0 - 140  # the brightest lifted towards white
        if wh < 0:
            wh = 0
        cr = col[c] + wh
        cg = col[c + 1] + wh
        cb = col[c + 2] + wh
        fx = u & 255
        fy = v & 255
        j = 0
        while j < 4:
            jx = j & 1
            jy = j >> 1
            i = (py + jy) * 128 + px + jx
            if mask[i] > dq:
                a = 256 - fx
                if jx:
                    a = fx
                if jy:
                    a = (a * fy) >> 8
                else:
                    a = (a * (256 - fy)) >> 8
                a = (a * a0) >> 7
                if a > 256:
                    a = 256
                q = fb[i]
                vr = (q & 255) + ((a * cr) >> 8)
                vg = ((q >> 8) & 255) + ((a * cg) >> 8)
                vb = ((q >> 16) & 255) + ((a * cb) >> 8)
                if vr > 255:
                    vr = 255
                if vg > 255:
                    vg = 255
                if vb > 255:
                    vb = 255
                fb[i] = vr | (vg << 8) | (vb << 16) | -16777216
            j += 1
        # the tail: one to three more single pixels back towards last frame's place
        if prev and kd != 2:
            du = u - (prev >> 15)
            dv = v - (prev & 32767)
            ad = du
            if ad < 0:
                ad = 0 - ad
            if dv > ad:
                ad = dv
            elif 0 - dv > ad:
                ad = 0 - dv
            ns = 0
            sh = 1
            if ad >= 768 and ad < 1792:
                ns = 3
                sh = 2
            elif ad >= 256 and ad < 768:
                ns = 1
            ae = (a0 * 5) >> 3
            e = 1
            while e <= ns:
                sx = (u - ((du * e) >> sh) + 128) >> 8
                sy = (v - ((dv * e) >> sh) + 128) >> 8
                if sx >= 0 and sx < 128 and sy >= 0 and sy < 128:
                    i = sy * 128 + sx
                    if mask[i] > dq:
                        q = fb[i]
                        vr = (q & 255) + ((ae * cr) >> 8)
                        vg = ((q >> 8) & 255) + ((ae * cg) >> 8)
                        vb = ((q >> 16) & 255) + ((ae * cb) >> 8)
                        if vr > 255:
                            vr = 255
                        if vg > 255:
                            vg = 255
                        if vb > 255:
                            vb = 255
                        fb[i] = vr | (vg << 8) | (vb << 16) | -16777216
                e += 1
        k += 1


def load():
    global loaded
    with C.open_bin(C.DIR + "/fountain_data.bin") as fh:
        fh.readinto(MASK)
        fh.readinto(WIDX)
        fh.readinto(WPH)
    for i, v in enumerate(A.MAT):
        P[i] = v
    P[12], P[13], P[14] = A.FU, A.DN, A.QM
    P[16], P[17] = A.ZW, A.Z_RIM
    P[18], P[19], P[20] = A.R_IN * A.R_IN >> 8, A.R_OUT * A.R_OUT >> 8, A.R_LB * A.R_LB >> 8
    P[21], P[22], P[23] = A.Z_LB, A.R_UB * A.R_UB >> 8, A.Z_UB
    P[24] = A.R_COL * A.R_COL >> 8
    rows = []
    for x, y, z in A.JETS:
        # each ring jet leans in towards the column
        r = math.sqrt(x * x + y * y)
        rows.append((x, y, z, int(-RING_V[1] * x / r), int(-RING_V[1] * y / r), RING_V[0], 48, 0))
    rows.append((0, 0, A.Z_TOP, 0, 0, TOP_V, 64, 0))
    rows.append((A.R_LB + 18, 0, A.Z_LB_RIM, 70, 0, 0, 85, 1))  # spilling over the lower bowl
    rows.append((A.R_UB + 10, 0, A.Z_UB + 10, 55, 0, 0, 55, 1))  # and the upper
    for j, row in enumerate(rows):
        for i, v in enumerate(row):
            JET[j * 8 + i] = v
    loaded = True


def start(ctx, name):
    global seen
    if not loaded:
        load()
    seen = ctx.serial


def show(mode, ms):
    # the jets' powers (256 full) for one part of the show, ms into it: the ring's 8, the top
    T = TARGET
    if mode == 0:  # all together, rising and falling
        s = math.sin(ms * 0.0014)
        for i in range(8):
            T[i] = 190 + int(66 * s)
        T[8] = 150 + int(40 * s)
    elif mode == 1:  # a wave running round the ring
        for i in range(8):
            s = math.sin(ms * 0.0024 - i * 0.785)
            T[i] = 120 + int(140 * s * s * s) if s > 0 else 0
        T[8] = 130
    elif mode == 2:  # a tall centre jet over a low ring
        s = math.sin(ms * 0.0012)
        for i in range(8):
            T[i] = 100 + int(18 * math.sin(ms * 0.003 + i * 1.6))
        T[8] = 240 + int(30 * s)
    else:  # pulses, every other jet by turns
        beat = ms // 650
        on = ms % 650 < 380
        for i in range(8):
            T[i] = 250 if on and (i + beat) % 2 == 0 else 0
        T[8] = 255 if ms % 2600 < 700 else 110
    return T


def frame(ctx, fb, dt):
    global seen, t, ts, burst, burst_slot
    t = (t + dt) % (MODE_MS * 4)
    ts = (ts + dt) & 0xFFFFF
    if ctx.serial != seen:
        seen = ctx.serial
        burst, burst_slot = BURST_MS, 1
    elif ctx.back:
        burst, burst_slot = BURST_MS * 2 // 3, 0
    mode = (t // MODE_MS) % 4
    T = show(mode, t % MODE_MS)
    boost = 256
    recent = len(ctx.hist) > 2 and mode in (0, 3)
    if burst > 0:
        # every jet at full and then some, in the new colour
        burst -= dt
        k = min(256, burst * 256 // 1000)
        for i in range(9):
            T[i] = (T[i] * (256 - k) + 290 * k) >> 8
        boost = 256 + k * 3 // 4
    slew = 10000 if mode == 3 and burst <= 0 else dt * 3 // 5 + 1
    for j in range(9):
        o = j * 3
        p = POW[o]
        if p < 50:
            p = 0
        target = T[j] if T[j] >= 50 else 0
        if p < target:
            p = min(target, max(p, 50) + slew)
        elif p > target:
            p = max(target, p - slew)
        POW[o] = p
        POW[o + 1] = burst_slot if burst > 0 else (j // 4 + 2 if recent and j in (1, 5) else 0)
    for j in (9, 10):
        POW[j * 3] = 256
        POW[j * 3 + 1] = burst_slot if burst > 0 else 0

    rgb = ctx.rgb
    C.backdrop("fountain", rgb)
    fb[:] = C.BG
    h = ctx.hist
    for s, c in enumerate((rgb, ctx.target, h[1] if len(h) > 1 else rgb, h[2] if len(h) > 2 else rgb)):
        c = C.lighten(c, LIFT if s < 2 else LIFT // 3)  # the recent colours stay truer
        COL[s * 3], COL[s * 3 + 1], COL[s * 3 + 2] = c
    hi = C.lighten(rgb, 150)
    shimmer(fb, WIDX, WPH, A.NWATER, C.LIGHT, SIN, ts >> 4, (ts * 3) >> 6, ts >> 3, hi[0], hi[1], hi[2],
            rgb[0], rgb[1], rgb[2])
    emit(F, N, JET, NJ, POW, min(dt, 50), boost, RNG, CUR, SIN)
    fly(fb, F, N, dt, MASK, P, COL, RNG, CUR, SIN)
