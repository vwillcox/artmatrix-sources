# Seaside's scenes: picking a random one, building its pictures and tables a step at a
# time (build() is a generator, one step per frame, each a few ms on the board), and
# running it: the waves, the drifting ripples and clouds, a gull, a sail.
import math
import random
from array import array

K = None  # kern, handed over by __init__
TEX = None

BANDMAX = 84  # most rows the shore band can have
CLOUDMAX = 20  # most rows of cloud

# skies: zenith, horizon. clear and deep, summer, soft and hazy
SKIES = (
    ((16, 66, 172), (132, 190, 234)),
    ((30, 100, 204), (168, 212, 242)),
    ((76, 132, 202), (206, 222, 232)),
)
# seas: deep, mid, shallow. turquoise, azure, aegean, deep blue-green
SEAS = (
    ((0, 104, 142), (10, 160, 172), (84, 220, 204)),
    ((4, 58, 136), (14, 106, 178), (66, 182, 210)),
    ((6, 80, 116), (20, 134, 148), (92, 204, 192)),
    ((6, 64, 82), (18, 112, 114), (84, 182, 160)),
)
# sand, pale to deep gold
SAND_PALE = (242, 216, 154)
SAND_DEEP = (230, 164, 76)

# a gull's wings in three poses: dx, dy, shade (0 light, 1 dark tip)
GULL = (
    ((-3, -1, 1), (-2, 0, 0), (-1, 0, 0), (0, 0, 0), (1, 0, 0), (2, 0, 0), (3, -1, 1)),
    ((-3, -2, 1), (-2, -1, 0), (-1, 0, 0), (0, 0, 0), (1, 0, 0), (2, -1, 0), (3, -2, 1)),
    ((-3, 1, 1), (-2, 0, 0), (-1, 0, 0), (0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 1, 1)),
)


def setup(kern, tex):
    global K, TEX
    K = kern
    TEX = tex


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def clamp8(v):
    v = int(v)
    return 0 if v < 0 else 255 if v > 255 else v


def rgb(c):
    # r | g << 8 | b << 16, without alpha
    return clamp8(c[0]) | (clamp8(c[1]) << 8) | (clamp8(c[2]) << 16)


def pix(c):
    # a framebuffer word, signed as array("i") holds it
    return rgb(c) - 16777216


def jitter(c, amount):
    return (c[0] + random.uniform(-amount, amount), c[1] + random.uniform(-amount, amount),
            c[2] + random.uniform(-amount, amount))


class Scene:
    def __init__(self):
        self.bg = bytearray(65536)
        self.T = array("i", [0] * K.TSIZE)
        self.st = bytearray(2 * BANDMAX * 128)
        self.sky = bytearray(CLOUDMAX * 512)
        self.cl = bytearray(CLOUDMAX * 256)
        self.blobs = array("i", [0] * (6 * 30 + 1))
        self.gull_px = [array("i", [0] * 22) for _ in range(3)]
        self.sail_px = array("i", [0] * 64)
        self.hull_px = array("i", [0] * 16)
        self.ready = False
        T = self.T
        for i in range(256):
            T[K.SINE + i] = int(math.sin(i * math.pi / 128) * 1024)

    # ------------------------------------------------------------------ building
    def build(self, pace):
        # a generator: each next() does one step
        self.ready = False
        T = self.T
        P = K.P
        r = random
        # ---- the shape of the scene
        H = r.randint(31, 41)
        self.H = H
        sky_i = r.randint(0, 2)
        sky_t = r.random()
        if sky_i == 2:
            sky_t *= 0.6
        a = SKIES[sky_i]
        b = SKIES[min(2, sky_i + 1)]
        zen = jitter(mix(a[0], b[0], sky_t), 6)
        hor = jitter(mix(a[1], b[1], sky_t), 5)
        hazy = sky_i == 2 or (sky_i == 1 and sky_t > 0.5)
        sea_i = r.randint(0, 3)
        s0 = SEAS[sea_i]
        s1 = SEAS[(sea_i + r.choice((1, 3))) % 4]
        st_ = r.random() * 0.45
        deep = jitter(mix(s0[0], s1[0], st_), 5)
        mid = jitter(mix(s0[1], s1[1], st_), 6)
        shallow = jitter(mix(s0[2], s1[2], st_), 6)
        sand = jitter(mix(SAND_PALE, SAND_DEEP, r.random()), 4)
        self.sand = sand
        self.hor = hor
        # the sun, high, and its glare
        sun_r = r.uniform(3.0, 4.4)
        sx = r.randint(14, 113)
        sy = r.randint(6, max(8, int(H * 0.5)))
        self.sun = (sx, sy)
        glare = r.uniform(0.8, 1.25)
        # the shore
        base = r.uniform(74, 84)
        slope = r.uniform(-0.15, 0.15)
        curve = r.uniform(-5.0, 5.0)
        wob = r.uniform(0.8, 2.6)
        size = r.uniform(0.85, 1.15)
        self.size = size
        self.r0 = r.uniform(2.5, 4.5)
        self.period = (7200 if pace == "normal" else 9800) * r.uniform(0.9, 1.12)
        self.slow = 1.0 if pace == "normal" else 1.3
        self.angle = r.uniform(-9.0, 9.0)
        # extras
        clouds = r.random()
        clouds = "none" if clouds < 0.35 else "wisps" if clouds < 0.55 else "puffs"
        land = r.random()
        land = "headland" if land < 0.35 else "islet" if land < 0.5 else "none"
        self.has_sail = r.random() < 0.3
        self.has_gull = r.random() < 0.5
        yield

        # ---- sky rows, and the params the sky fill needs
        for y in range(H):
            if y == H // 2:
                yield
            t = y / (H - 1)
            t = t ** 1.5
            c = mix(zen, hor, t)
            if hazy:
                c = mix(c, hor, 0.25 * t)
            T[y * 16 + K.R_CR] = int(c[0] * 16)
            T[y * 16 + K.R_CG] = int(c[1] * 16)
            T[y * 16 + K.R_CB] = int(c[2] * 16)
            lit = mix((255, 255, 252), (222, 228, 238), min(1.0, y / H * 1.3))
            T[y * 16 + K.R_AUX] = rgb(mix(lit, hor, 0.18 if hazy else 0.08))
        T[P + K.P_H] = H
        T[P + K.P_SX] = sx * 2
        T[P + K.P_SY] = sy * 2
        T[P + K.P_SR2] = int(sun_r * sun_r * 4)
        T[P + K.P_A1] = int(430 * glare)
        T[P + K.P_W1] = int((r.uniform(18, 28) * 2) ** 2)
        T[P + K.P_A2] = int(1500 * glare)
        T[P + K.P_W2] = int((r.uniform(3.2, 4.6) * 2) ** 2)
        T[P + K.P_GC] = rgb((255, 238, 196))
        T[P + K.P_CORE] = rgb((255, 255, 236))
        T[P + K.P_HAZE] = rgb(hor)
        T[P + K.P_FROM] = 0
        T[P + K.P_TO] = H // 2
        yield
        K.fill_sky(self.bg, T, TEX)
        yield
        T[P + K.P_FROM] = H // 2
        T[P + K.P_TO] = H
        K.fill_sky(self.bg, T, TEX)
        yield

        # ---- distant land on the horizon
        top = 0
        for x in range(128):
            T[K.COL + x * 8 + K.C_LAND] = 0
        if land != "none":
            lc = r.choice(((66, 98, 78), (92, 88, 104), (80, 96, 88)))
            T[P + K.P_LANDC] = rgb(mix(lc, hor, r.uniform(0.45, 0.62)))
            noise = r.randint(0, 127)
            if land == "headland":
                left = r.random() < 0.5
                width = r.randint(26, 58)
                high = r.uniform(4.0, 10.0)
                for k in range(width + 6):
                    t = k / width
                    hgt = high * (1 - t ** 1.6) if t < 1 else 0
                    hgt += (TEX[K.FBM + noise * 128 + (k * 2 & 127)] - 128) / 128 * 1.6 * (1 - min(t, 1))
                    if hgt > 0.2:
                        x = k if left else 127 - k
                        T[K.COL + x * 8 + K.C_LAND] = int(hgt * 16)
                        top = max(top, int(hgt) + 1)
            else:
                cx = r.randint(20, 107)
                half = r.randint(5, 12)
                high = r.uniform(1.8, 4.0)
                for x in range(max(0, cx - half), min(128, cx + half + 1)):
                    t = (x - cx) / half
                    hgt = high * (1 - t * t) * (1 - t * t)
                    if hgt > 0.2:
                        T[K.COL + x * 8 + K.C_LAND] = int(hgt * 16)
                        top = max(top, int(hgt) + 1)
            K.fill_land(self.bg, T, TEX)
        yield

        # ---- clouds in a band above the land and below the sun
        self.cy0 = self.cy1 = 0
        if clouds != "none":
            cy1 = H - top - 1
            cy0 = max(sy + int(sun_r) + 4, cy1 - CLOUDMAX, 2)
            if cy1 - cy0 >= 5:
                self.cy0, self.cy1 = cy0, cy1
                rows = cy1 - cy0
                n = 0
                bl = self.blobs
                if clouds == "puffs":
                    for _ in range(r.randint(3, 5)):
                        cx = r.uniform(0, 256)
                        cb = r.uniform(rows * 0.6, rows - 1.0)
                        w = r.uniform(6, 14)
                        for _ in range(r.randint(3, 6)):
                            if n >= 29:
                                break
                            bx = cx + r.uniform(-w, w) * 0.75
                            rx = r.uniform(0.3, 0.55) * w
                            ru = min(rx * r.uniform(0.7, 1.1), cb)
                            bl[n * 6] = int(bx * 16)
                            bl[n * 6 + 1] = int(cb * 16)
                            bl[n * 6 + 2] = int(rx * 16)
                            bl[n * 6 + 3] = max(24, int(ru * 16))
                            bl[n * 6 + 4] = 24
                            bl[n * 6 + 5] = r.randint(240, 330)
                            n += 1
                else:
                    for _ in range(r.randint(4, 8)):
                        bl[n * 6] = int(r.uniform(0, 256) * 16)
                        bl[n * 6 + 1] = int(r.uniform(1.5, rows - 1.5) * 16)
                        bl[n * 6 + 2] = int(r.uniform(14, 34) * 16)
                        bl[n * 6 + 3] = int(r.uniform(1.0, 1.8) * 16)
                        bl[n * 6 + 4] = int(r.uniform(1.0, 1.8) * 16)
                        bl[n * 6 + 5] = r.randint(110, 190)
                        n += 1
                bl[n * 6] = -1
                self.cl[:] = bytes(len(self.cl))
                memoryview(self.sky)[0:rows * 512] = memoryview(self.bg)[cy0 * 512:cy1 * 512]
                K.clouds(self.cl, bl, TEX, rows)
        T[P + K.P_CY0] = self.cy0
        T[P + K.P_CY1] = self.cy1
        self.cloud_x = r.randint(0, 4095) * 1000  # 1/16000 px
        self.cloud_v = r.randint(5, 11) * r.choice((-1, 1))  # 1/16 px a second
        T[P + K.P_COFF] = self.cloud_x // 1000
        if self.cy1:
            K.sky_comp(self.bg, self.sky, self.cl, T)
        yield

        # ---- the shoreline, the backwash line and the high water mark, per column
        noise = r.randint(0, 127) * 128
        rmax = 30.0 * size
        lo = 999
        hi = 0
        for x in range(128):
            if x == 64:
                yield
            u = (x - 64) / 64
            b = base + slope * (x - 64) + curve * u * u
            t = x / 3
            i = int(t)
            t -= i
            b += (TEX[K.FBM + noise + i] * (1 - t) + TEX[K.FBM + noise + i + 1] * t - 128) / 128 * wob
            c = K.COL + x * 8
            T[c + K.C_B] = int(b * 16)
            T[c + K.C_L] = int((b - self.r0) * 16)
            T[c + K.C_WRACK] = int((b + rmax * 0.95 + (TEX[K.LACE + noise + (x >> 1)] - 128) / 128 * 2.0) * 16)
            lo = min(lo, b)
            hi = max(hi, b)
        rmax = min(rmax, 123 - hi)
        self.rmax = rmax
        y0 = int(lo - self.r0 - 22)
        y1 = min(127, int(hi + rmax * 1.3 + 4))
        y0 = max(H + 4, y1 - BANDMAX, y0)
        self.y0, self.y1 = y0, y1
        T[P + K.P_Y0] = y0
        T[P + K.P_Y1] = y1
        T[P + K.P_R0] = int(self.r0 * 16)
        yield

        # ---- the sea, row by row: ripple texture in perspective, the swell, the sun's path
        A = 27.0
        F = 110.0
        ymid = (lo + hi) / 2
        yg = H + (H - sy) * r.uniform(0.9, 1.15)
        gh = r.uniform(13, 21)
        gw = r.uniform(16, 26) * glare
        uo1 = r.randint(0, 32767)
        uo2 = r.randint(0, 32767)
        vo2 = r.randint(0, 32767)
        lam = r.uniform(20, 32)
        self.glitter_y = yg
        for part in range(5):
            for y in range(H + part, y1, 5):
                dy = y - H + 0.6
                v = A * F / dy
                du = A / dy
                o = y * 16
                T[o + K.R_V1] = int(v * 256) & 0x3fffff
                T[o + K.R_V2] = (int(v * 0.8 * 256) + vo2) & 0x3fffff
                T[o + K.R_DU] = int(du * 256)
                T[o + K.R_U1] = (int((64 - 64 * du) * 256) + uo1) & 0x3fffff
                T[o + K.R_U2] = (int((64 + 64 * du) * 256) + uo2) & 0x3fffff
                f = min(1.0, (y - H) / (ymid - H))
                band = int(15.99 * f ** 0.55)
                T[o + K.R_PAL] = K.PAL + band * 64
                T[o + K.R_SWZ] = int(v / lam * 4096) & 0xffff
                T[o + K.R_SWA] = int(5 * 64 * min(1.0, dy / 30))
                # the sun's path: a broad glare under the sun, narrowing to the horizon
                core = 1 - ((y - yg) / gh) ** 2
                core = core if core > 0 else 0.0
                persp = 0.35 + 0.65 * f
                half = (3.0 + gw * (0.25 + 0.75 * core)) * persp
                peak = 256 * (0.3 + 0.7 * core) * (0.55 + 0.45 * f)
                T[o + K.R_GX] = sx
                T[o + K.R_GPK] = int(peak)
                T[o + K.R_GSL] = int(peak * 256 / half)
            yield

        # ---- palettes: per band of distance, trough to crest; glitter; water opacity
        for band in range(16):
            f = band / 15
            haze = (1 - f) ** 2.2
            body = mix(deep, mid, f ** 1.3)
            body = mix(body, shallow, max(0.0, f - 0.7) * 0.6)
            body = mix(body, hor, 0.55 * haze)
            trough = mix(body, (0, 20, 40), 0.22 * (0.4 + 0.6 * f))
            crest = mix(body, hor, 0.42 + 0.1 * (1 - f))
            crest = mix(crest, (255, 255, 255), 0.1 * f)
            crest = mix(crest, body, 0.45 * haze)
            trough = mix(trough, body, 0.6 * haze)
            K.ramp(T, K.PAL + band * 64, pix(trough), pix(body), pix(crest))
        K.ramp(T, K.GLIT, pix((255, 226, 160)), pix((255, 244, 206)), pix((255, 255, 250)))
        for th in range(64):
            T[K.ALPHA + th] = int(256 - 226 * math.exp(-th / 24.0))
        dr, dg, db = r.uniform(58, 70), r.uniform(70, 82), r.uniform(86, 100)
        dark = rgb((dr, dg, db))
        T[P + K.P_UWR] = int(256 - dr * 0.5)
        T[P + K.P_UWG] = int(256 - dg * 0.5)
        T[P + K.P_UWB] = int(256 - db * 0.5)
        K.wet_table(T, dark, rgb(mix(hor, (255, 255, 255), 0.15)) >> 1 & 0x7f7f7f)
        T[P + K.P_FOAM] = pix((242, 248, 244))
        T[P + K.P_GLOW] = pix((255, 242, 206))
        T[P + K.P_FACE] = pix(mix(shallow, (235, 255, 245), 0.35))
        T[P + K.P_FDW] = 4
        T[P + K.P_FDS] = 7
        T[P + K.P_FW] = 40
        T[P + K.P_FACEW] = 56
        T[P + K.P_DEEP] = 32
        T[P + K.P_DRY] = r.randint(56, 96)
        T[P + K.P_GLINT] = 240
        yield

        # ---- sand rows, then the sand itself in three steps
        for y in range(y0, 128):
            if (y - y0) % 26 == 25:
                yield
            dy = y - H + 0.6
            f = (y - y0) / (128 - y0)
            c = mix(sand, hor, 0.08 * (1 - f))
            c = (c[0] * (1.0 - 0.07 * f), c[1] * (1.0 - 0.08 * f), c[2] * (1.0 - 0.1 * f))
            o = y * 16
            T[o + K.R_CR] = int(c[0] * 16)
            T[o + K.R_CG] = int(c[1] * 16)
            T[o + K.R_CB] = int(c[2] * 16)
            T[o + K.R_AUX] = int(12 + 18 * f)
            T[o + K.R_RIP] = int(A * F / dy / 6.5 * 4096) & 0xffff
        T[P + K.P_SOX] = r.randint(0, 127)
        T[P + K.P_SOY] = r.randint(0, 127)
        T[P + K.P_SRA] = r.randint(60, 160)
        T[P + K.P_SPA] = r.randint(14, 24)
        T[P + K.P_WRACK] = rgb((112, 96, 64))
        yield
        step = (128 - y0 + 2) // 3
        for k in range(3):
            T[P + K.P_FROM] = y0 + k * step
            T[P + K.P_TO] = min(128, y0 + (k + 1) * step)
            K.fill_sand(self.bg, T, TEX)
            yield

        # ---- the sail and the gull's looks
        sail = self.sail_px
        n = 0
        tall = r.randint(4, 6)
        for k in range(tall):
            wdt = 1 + k * 3 // tall
            for dx in range(wdt):
                sail[n] = dx
                sail[n + 1] = -tall + k
                sail[n + 2] = pix((246, 246, 240) if dx < wdt - 1 or wdt == 1 else (214, 216, 214))
                n += 3
        sail[n] = -1000
        hull = self.hull_px
        hull[0], hull[1], hull[2] = -1, 0, pix((70, 66, 70))
        hull[3], hull[4], hull[5] = 0, 0, pix((60, 58, 64))
        hull[6], hull[7], hull[8] = 1, 0, pix((60, 58, 64))
        hull[9], hull[10], hull[11] = 2, 0, pix((70, 66, 70))
        hull[12] = -1000
        light = pix((150, 156, 170))
        tip = pix((70, 72, 86))
        for f in range(3):
            g = self.gull_px[f]
            n = 0
            for dx, dy, shade in GULL[f]:
                g[n], g[n + 1], g[n + 2] = dx, dy, tip if shade else light
                n += 3
            g[n] = -1000
        yield

        # ---- the band's state: wet below the backwash line and drying above
        K.init_state(self.st, T, TEX)
        self.ready = True

    # ------------------------------------------------------------------ running
    def start(self, pace):
        # just before it shows: a wave already breaking, the rest to follow
        T = self.T
        for k in range(3):
            T[K.WAVE + k * 16] = 0
        self.next_wave = 0
        self.frame = 0
        self.acc = [0, 0, 0, 0, 0, 0, 0]
        slow = self.slow
        self.speeds = (int(1500 / slow), int(1100 / slow), 300, -520, int(4096 * 16 * 1024 / self.period))
        self.sail_x = random.randint(10, 118) * 16000  # 1/16000 px
        self.sail_v = random.randint(2, 5) * random.choice((-1, 1))  # 1/16 px a second
        self.sail_at = None
        self.gull_at = None
        self.gull_wait = random.randint(3000, 15000)
        self.gull_t = 0
        self.spawn(first=True)
        self.next_wave = int(self.period * 0.55)

    def spawn(self, first=False):
        T = self.T
        r = random
        k = 0
        oldest = -1
        for i in range(3):
            if T[K.WAVE + i * 16] == 0:
                k = i
                break
            if T[K.WAVE + i * 16 + K.W_TAU] > oldest:
                oldest = T[K.WAVE + i * 16 + K.W_TAU]
                k = i
        w = K.WAVE + k * 16
        slow = self.slow
        ta = int(r.uniform(1100, 1600) * slow)
        tu = int(r.uniform(1500, 2200) * slow)
        td = int(r.uniform(2500, 3400) * slow)
        roll = r.random()
        if roll < 0.38:
            reach = r.uniform(7, 12)
        elif roll < 0.85:
            reach = r.uniform(12, 19)
        else:
            reach = r.uniform(20, 28)
        reach *= self.size
        amp = r.randint(70, 170)
        reach = min(reach, self.rmax / (1 + amp / 256))
        T[w + K.W_TAU] = ta - 200 if first else 0
        T[w + K.W_TA] = ta
        T[w + K.W_TU] = tu
        T[w + K.W_TD] = td
        T[w + K.W_IA] = 65536 // ta
        T[w + K.W_IU] = 65536 // tu
        T[w + K.W_ID] = 65536 // td
        T[w + K.W_D] = int(r.uniform(11, 16) * 16)
        T[w + K.W_R] = int(reach * 16)
        T[w + K.W_DL] = int((self.angle + r.uniform(-4, 4)) * 16 * slow)
        T[w + K.W_X0] = r.randint(0, 127)
        T[w + K.W_OFF] = r.randint(0, 16383)
        T[w + K.W_AMP] = amp
        T[w + K.W_STR] = r.randint(215, 255)
        T[w + K.W_JIT] = r.randint(22, 50)
        T[w + K.W_ON] = 1

    def step(self, dt):
        # dt in ms. waves, scrolls and drifts, all in whole numbers
        T = self.T
        P = K.P
        self.frame += 1
        T[P + K.P_FRAME] = self.frame & 0xffff
        self.next_wave -= dt
        if self.next_wave <= 0:
            self.spawn()
            self.next_wave = int(self.period * random.uniform(0.72, 1.28))
        for k in range(3):
            w = K.WAVE + k * 16
            if T[w]:
                tau = T[w + K.W_TAU] + dt
                T[w + K.W_TAU] = tau
                if tau > T[w + K.W_TA] + T[w + K.W_TU] + T[w + K.W_TD] + 2400:
                    T[w] = 0
        acc = self.acc
        sp = self.speeds
        # ripple layers drift in and across, at their own speeds (1/1024 of 1/256 texel)
        acc[0] = (acc[0] + dt * sp[0]) & 0x1ffffff
        acc[1] = (acc[1] + dt * sp[1]) & 0x1ffffff
        acc[2] = (acc[2] + dt * sp[2]) & 0x1ffffff
        acc[3] = (acc[3] + dt * sp[3]) & 0x1ffffff
        acc[4] = (acc[4] + dt * sp[4]) & 0x3fffffff
        T[P + K.P_S1] = acc[0] >> 10
        T[P + K.P_S2] = acc[1] >> 10
        T[P + K.P_O1] = acc[2] >> 10
        T[P + K.P_O2] = acc[3] >> 10
        T[P + K.P_SWP] = (acc[4] >> 10) & 0xffff
        T[P + K.P_RIPT] = (self.frame >> 2) & 255
        # the foam's bubbles drift with the water
        acc[5] = (acc[5] + dt * 3) & 0x1ffff
        T[P + K.P_LX] = (acc[5] >> 10) & 127
        T[P + K.P_LY] = (self.frame >> 4) & 127

    def clouds_move(self, dt):
        # whether the clouds have drifted to a new 1/16 px
        if not self.cy1:
            return False
        self.cloud_x = (self.cloud_x + self.cloud_v * dt) % 4096000
        off = self.cloud_x // 1000
        if off == self.T[K.P + K.P_COFF]:
            return False
        self.T[K.P + K.P_COFF] = off
        K.sky_comp(self.bg, self.sky, self.cl, self.T)
        return True
