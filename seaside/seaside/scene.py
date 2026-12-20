# Seaside's scenes: picking a random one, building its pictures and tables a step at a
# time (build() is a generator, one step per frame, each a few ms on the board), and
# running it: the waves, the drifting ripples and clouds, a gull, a sail.
#
# Every colour comes from the scene's own picks and the light (sun.py): the midday look,
# or the real day's. When the light moves on, relight() works the colours out again the
# same way, a step a frame, and keeps everything else about the scene.
import math
import random
from array import array

K = None  # kern, handed over by __init__
TEX = None
SUN = None  # sun.py
LIGHT = None  # the light now, a sun.Light, kept up to date by __init__
SPARE = None  # a sky's worth of picture and a cloud band's, to relight the scene showing
SPARE_CL = None

BANDMAX = 84  # most rows the shore band can have
CLOUDMAX = 20  # most rows of cloud
SKYMAX = 42  # most rows of sky
A = 27.0  # the sea's perspective
F = 110.0
PX_DEG = 2.5  # how many pixels a degree of the sky's height is, near the horizon
MOON_R = 3.6
MOON_LIGHT = (232, 234, 220)
MOON_DARK = (36, 42, 66)
MOON_GLOW = (120, 138, 186)
DAY_MOON = 0.35  # how much the moon shows by day, when it's up and not too thin; more
DUSK_MOON = 0.85  # with the sun low
DAY_MOON_C = (238, 242, 250)
LOW_MOON_C = (255, 200, 140)  # low over the sea, it's yellow to orange
# the moon's path on the water: its glitter, and the glow it lends the water
MOON_GLIT = ((150, 166, 202), (204, 214, 238), (240, 244, 252))
MOON_PATH = (92, 110, 152)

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


def setup(kern, tex, sun):
    global K, TEX, SUN, LIGHT
    K = kern
    TEX = tex
    SUN = sun
    LIGHT = sun.DAY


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


def lit(c, v):
    # a colour in the light v: times the light, plus the ambient. the midday light gives
    # back the same numbers
    m = v[SUN.LIT]
    a = v[SUN.AMB]
    return (c[0] * m[0] + a[0], c[1] * m[1] + a[1], c[2] * m[2] + a[2])


def mul(c, m):
    return (c[0] * m[0], c[1] * m[1], c[2] * m[2])


def pack3(c):
    # three small numbers in a word, rounded
    return int(c[0] + 0.5) | (int(c[1] + 0.5) << 8) | (int(c[2] + 0.5) << 16)


def far(a, b):
    # whether two lights (scene keys) are too far apart to move between on screen
    if a == 0 or b == 0:
        return a != b
    if abs(a[0] - b[0]) > 5:
        return True
    for i in (3, 5):
        if a[i] and b[i] and (abs(a[i] - b[i]) > 4 or abs(a[i + 1] - b[i + 1]) > 4):
            return True
    return False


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
        self.moon_px = None
        self.ready = False
        self.lit_key = None  # the light its colours are for
        self.checked = -1  # which light it was last checked against
        self.sky_dirty = False  # its sky was relit: the screen's sky rows need it
        self.night = False
        self.path_moon = False
        T = self.T
        for i in range(256):
            T[K.SINE + i] = int(math.sin(i * math.pi / 128) * 1024)

    # ------------------------------------------------------------------ the light
    def up(self, e):
        # how many pixels above the horizon a disc's centre stands at elevation e (negative
        # below it). at sunrise and sunset by the clock (-0.83 degrees, the refraction
        # allowed for) it sits half in the sea. it climbs PX_DEG a degree at first, and
        # never above the top of the sky
        s = self.H - 7.0
        u = e + 0.83
        if u <= 0:
            return PX_DEG * u
        return s * (1 - math.exp(-PX_DEG * u / s))

    def positions(self, L):
        # the sun's x, y (half pixels) and radius, and the moon's x, y (0, 0 when hidden)
        if not L.real:
            return self.sx * 2, self.sy * 2, self.sun_r, 0, 0
        v = L.v
        H = self.H
        r = self.sun_r * v[SUN.SUNR]
        sx2 = int((64 + 50 * L.sxf) * 2)
        sy2 = int((H - self.up(L.e)) * 2)
        if sy2 > (H + 70) * 2:
            sy2 = (H + 70) * 2
        mx2 = my2 = 0
        if self.moon_vis(L) > 0.02:
            my = H - self.up(L.me)
            if my < H + MOON_R + 0.5:  # not yet set
                mx2 = int((64 + 50 * L.mxf) * 2)
                my2 = int(my * 2)
        return sx2, sy2, r, mx2, my2

    def moon_vis(self, L):
        # how much the moon shows: all of it at night, faintly by day, more as the sun gets
        # low; a thin one less, and a new one not at all
        m = min(1.0, L.v[SUN.MOON])
        d = (10 - L.e) / 12
        d = DAY_MOON + (DUSK_MOON - DAY_MOON) * (0.0 if d < 0 else 1.0 if d > 1 else d)
        f = L.frac
        return (m + (1 - m) * d * min(1.0, 3 * f)) * min(1.0, 15 * f)

    def key(self, L):
        # what this scene's colours depend on, in whole numbers: 0 for the midday look
        if not L.real:
            return 0
        sx2, sy2, _, mx2, my2 = self.positions(L)
        e = L.e
        twilight = -14 < e < 14
        e = -14 if e < -14 else 14 if e > 14 else e
        if L.e < -10:
            sx2 = sy2 = 0  # set too far to matter
        return (int(e * 8), int(L.wd * 40) if twilight else 0,
                int(L.glow * 20) if L.v[SUN.STARS] > 0 else 0, sx2, sy2, mx2, my2,
                int(L.frac * 40) if mx2 else 0)

    def hor_e(self, L):
        # the horizon's colour in this light
        v = L.v
        return mix(self.hor, v[SUN.HOR], v[SUN.SKYW])

    def twilight(self, v, y):
        # the sky's own colour at row y around sunset, sunrise and at night: the zenith's
        # colour high up, a band low down, the horizon's along the bottom
        u = y / (self.H - 1)
        if u < 0.6:
            return mix(v[SUN.ZEN], v[SUN.BAND], (u / 0.6) ** 1.7)
        return mix(v[SUN.BAND], v[SUN.HOR], ((u - 0.6) / 0.4) ** 1.4)

    def sky_rows(self, L, y0, y1):
        # the sky's colour row by row, and the clouds' colour at each row
        T = self.T
        H = self.H
        zen = self.zen
        hor = self.hor
        hazy = self.hazy
        v = L.v
        skyw = v[SUN.SKYW]
        hor_e = self.hor_e(L)
        for y in range(y0, y1):
            t = y / (H - 1)
            t = t ** 1.5
            c = mix(zen, hor, t)
            if hazy:
                c = mix(c, hor, 0.25 * t)
            if skyw > 0:
                c = mix(c, self.twilight(v, y), skyw)
            T[y * 16 + K.R_CR] = int(c[0] * 16)
            T[y * 16 + K.R_CG] = int(c[1] * 16)
            T[y * 16 + K.R_CB] = int(c[2] * 16)
            cl = mix((255, 255, 252), (222, 228, 238), min(1.0, y / H * 1.3))
            if not L.day:
                cl = mix(lit(cl, v), v[SUN.CG], v[SUN.CGW])
            T[y * 16 + K.R_AUX] = rgb(mix(cl, hor_e, 0.18 if hazy else 0.08))

    def sky_params(self, L, pos):
        # the sun, its glare, the moon's glow and the stars, for fill_sky
        T = self.T
        P = K.P
        H = self.H
        v = L.v
        sx2, sy2, r, mx2, my2 = pos
        glare = self.glare
        T[P + K.P_H] = H
        T[P + K.P_SX] = sx2
        T[P + K.P_SY] = sy2
        T[P + K.P_SR2] = int(r * r * 4)
        T[P + K.P_A1] = int(430 * glare * v[SUN.A1])
        T[P + K.P_W1] = int((self.w1r * v[SUN.W1] * 2) ** 2)
        T[P + K.P_A2] = int(1500 * glare * v[SUN.A2])
        T[P + K.P_W2] = int((self.w2r * 2) ** 2)
        T[P + K.P_GC] = rgb(v[SUN.GC])
        T[P + K.P_CORE] = rgb(v[SUN.CORE])
        T[P + K.P_HAZE] = rgb(self.hor_e(L))
        T[P + K.P_FROM] = 0
        T[P + K.P_TO] = H // 2
        # (brighter with no moon: see sun.darker)
        T[P + K.P_STARS] = min(255, int(175 * v[SUN.STARS]))
        if my2:
            T[P + K.P_MX] = mx2
            T[P + K.P_MY] = my2
            T[P + K.P_MGA] = int(150 * min(1.0, v[SUN.MOON]) * (0.2 + 0.8 * L.frac))
            T[P + K.P_MGW] = 15 * 15 * 4
            T[P + K.P_MGC] = rgb(MOON_GLOW)
        else:
            T[P + K.P_MGA] = 0

    def moon(self, dst, L, pos):
        # the moon's disc into the sky: its phase, a soft edge, faint markings
        mx2, my2 = pos[3], pos[4]
        if not my2:
            return
        H = self.H
        if self.moon_px is None:
            self.moon_px = array("i", [0] * (3 * 144 + 1))
        px = self.moon_px
        mx = mx2 / 2
        my = my2 / 2
        R = MOON_R
        side = 1 if L.waxing else -1  # lit on the right while it waxes, seen from the north
        if L.south:
            side = -side
        c = 1 - 2 * L.frac  # where the light ends across it
        night = min(1.0, L.v[SUN.MOON])
        vis = self.moon_vis(L)
        dark = 0.4 * night  # the unlit part shows faintly against the night sky only
        light = mix(DAY_MOON_C, MOON_LIGHT, night)
        low = 1 - (L.me + 0.83) / 7
        if low > 0:
            light = mix(light, LOW_MOON_C, min(1.0, low) * (0.4 + 0.6 * night))
        n = 0
        for y in range(int(my - R - 1), int(my + R + 2)):
            if y < 0 or y >= H:
                continue
            dy = y + 0.5 - my
            w2 = R * R - dy * dy
            w = math.sqrt(w2) if w2 > 0 else 0.0
            for x in range(int(mx - R - 1), int(mx + R + 2)):
                if x < 0 or x > 127:
                    continue
                dx = x + 0.5 - mx
                cover = R + 0.5 - math.sqrt(dx * dx + dy * dy)
                if cover <= 0:
                    continue
                if cover > 1:
                    cover = 1.0
                t = side * dx - c * w + 0.5
                t = 0.0 if t < 0 else 1.0 if t > 1 else t
                shade = 0.8 + 0.2 * TEX[K.FBM + ((y * 3 + 17) & 127) * 128 + ((x * 3 + 40) & 127)] / 255
                col = mix(MOON_DARK, mul(light, (shade, shade, shade)), t)
                a = int(255 * cover * vis * (dark + (1 - dark) * t))
                word = rgb(col) | (a << 24)
                px[n] = x
                px[n + 1] = y
                px[n + 2] = word - 4294967296 if word > 2147483647 else word
                n += 3
        px[n] = -1000
        K.blend(dst, px, H)

    def land_colour(self, L):
        v = L.v
        refl = mix(self.hor_e(L), v[SUN.REFL], v[SUN.REFLW])
        return rgb(mix(lit(self.lc, v), refl, self.lmix))

    def path_setup(self, L, pos):
        # the sun's path on the water, or the moon's, or none
        v = L.v
        H = self.H
        sx2, sy2, _, mx2, my2 = pos
        self.path_moon = False
        if v[SUN.PK] > 0:
            px = sx2 // 2
            ys = sy2 / 2
            pk = v[SUN.PK]
        elif my2 and v[SUN.MOON] > 0 and L.frac > 0.01:
            # moonlight on the water: brighter the fuller it is, fading as it sets
            px = mx2 // 2
            ys = my2 / 2
            h = (L.me + 1.5) / 3
            pk = min(1.0, v[SUN.MOON]) * L.frac ** 0.7 * (0.0 if h < 0 else 1.0 if h > 1 else h)
            self.path_moon = True
        else:
            return (0,)
        yg = H + (H - ys) * self.kg
        return (pk, px, yg, self.gh * v[SUN.PH], self.gw * v[SUN.PW], v[SUN.PB], v[SUN.PC])

    def path_row(self, pp, y):
        # the path on row y: a broad glare under the sun, narrowing to the horizon
        T = self.T
        o = y * 16
        pk = pp[0]
        if pk == 0:
            T[o + K.R_GX] = 0
            T[o + K.R_GPK] = 0
            T[o + K.R_GSL] = 0
            return
        H = self.H
        f = min(1.0, (y - H) / (self.ymid - H))
        core = 1 - ((y - pp[2]) / pp[3]) ** 2
        core = core if core > 0 else 0.0
        persp = 0.35 + 0.65 * f
        half = (3.0 + pp[4] * (0.25 + 0.75 * core)) * persp
        peak = 256 * (pp[5] + pp[6] * core) * (0.55 + 0.45 * f) * pk
        T[o + K.R_GX] = pp[1]
        T[o + K.R_GPK] = int(peak)
        T[o + K.R_GSL] = int(peak * 256 / half)

    def palettes(self, L):
        # the sea's colours per band of distance, trough to crest; the path's glitter and
        # glow; the wet sand's look; foam
        T = self.T
        P = K.P
        v = L.v
        sea = v[SUN.SEA]
        deep = mul(self.deep, sea)
        mid = mul(self.mid, sea)
        shallow = mul(self.shallow, sea)
        hor = self.hor_e(L)
        refl = mix(hor, v[SUN.REFL], v[SUN.REFLW])
        low = mul((0, 20, 40), sea)
        white = lit((255, 255, 255), v)
        for band in range(16):
            f = band / 15
            haze = (1 - f) ** 2.2
            body = mix(deep, mid, f ** 1.3)
            body = mix(body, shallow, max(0.0, f - 0.7) * 0.6)
            body = mix(body, hor, 0.55 * haze)
            trough = mix(body, low, 0.22 * (0.4 + 0.6 * f))
            crest = mix(body, refl, 0.42 + 0.1 * (1 - f))
            crest = mix(crest, white, 0.1 * f)
            crest = mix(crest, body, 0.45 * haze)
            trough = mix(trough, body, 0.6 * haze)
            K.ramp(T, K.PAL + band * 64, pix(trough), pix(body), pix(crest))
        if self.path_moon:
            g = MOON_GLIT
            glow = MOON_PATH
        else:
            g = (v[SUN.GLIT0], v[SUN.GLIT1], v[SUN.GLIT2])
            glow = v[SUN.GLOW]
        K.ramp(T, K.GLIT, pix(g[0]), pix(g[1]), pix(g[2]))
        K.wet_table(T, self.dark, rgb(mix(refl, white, 0.15)) >> 1 & 0x7f7f7f)
        T[P + K.P_FOAM] = pix(v[SUN.FOAM])
        T[P + K.P_GLOW] = pix(glow)
        T[P + K.P_FACE] = pix(mix(shallow, lit((235, 255, 245), v), 0.35))
        T[P + K.P_GTS] = pack3(v[SUN.GTS])
        T[P + K.P_GLC] = pack3(v[SUN.GLC])

    def sand_rows(self, L):
        # the dry sand's colour row by row (a generator, a step every 26 rows)
        T = self.T
        H = self.H
        y0 = self.y0
        v = L.v
        sand = lit(self.sand, v)
        hor = self.hor_e(L)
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
        T[K.P + K.P_WRACK] = rgb(lit((112, 96, 64), v))
        T[K.P + K.P_SHELL] = rgb(lit((255, 248, 236), v))

    def sprites(self, L):
        # the sail's and the gull's looks
        v = L.v
        sail = self.sail_px
        n = 0
        tall = self.tall
        light = pix(lit((246, 246, 240), v))
        shade = pix(lit((214, 216, 214), v))
        for k in range(tall):
            wdt = 1 + k * 3 // tall
            for dx in range(wdt):
                sail[n] = dx
                sail[n + 1] = -tall + k
                sail[n + 2] = light if dx < wdt - 1 or wdt == 1 else shade
                n += 3
        sail[n] = -1000
        hull = self.hull_px
        a = pix(lit((70, 66, 70), v))
        b = pix(lit((60, 58, 64), v))
        hull[0], hull[1], hull[2] = -1, 0, a
        hull[3], hull[4], hull[5] = 0, 0, b
        hull[6], hull[7], hull[8] = 1, 0, b
        hull[9], hull[10], hull[11] = 2, 0, a
        hull[12] = -1000
        light = pix(lit((150, 156, 170), v))
        tip = pix(lit((70, 72, 86), v))
        for f in range(3):
            g = self.gull_px[f]
            n = 0
            for dx, dy, shade in GULL[f]:
                g[n], g[n + 1], g[n + 2] = dx, dy, tip if shade else light
                n += 3
            g[n] = -1000
        self.night = v[SUN.STARS] > 0.3  # no gulls about

    # ------------------------------------------------------------------ building
    def build(self, pace):
        # a generator: each next() does one step
        self.ready = False
        L = LIGHT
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
        self.zen = jitter(mix(a[0], b[0], sky_t), 6)
        hor = jitter(mix(a[1], b[1], sky_t), 5)
        self.hazy = sky_i == 2 or (sky_i == 1 and sky_t > 0.5)
        sea_i = r.randint(0, 3)
        s0 = SEAS[sea_i]
        s1 = SEAS[(sea_i + r.choice((1, 3))) % 4]
        st_ = r.random() * 0.45
        self.deep = jitter(mix(s0[0], s1[0], st_), 5)
        self.mid = jitter(mix(s0[1], s1[1], st_), 6)
        self.shallow = jitter(mix(s0[2], s1[2], st_), 6)
        self.sand = jitter(mix(SAND_PALE, SAND_DEEP, r.random()), 4)
        self.hor = hor
        # the sun, high, and its glare
        self.sun_r = sun_r = r.uniform(3.0, 4.4)
        self.sx = r.randint(14, 113)
        self.sy = r.randint(6, max(8, int(H * 0.5)))
        self.glare = glare = r.uniform(0.8, 1.25)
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
        self.has_land = land != "none"
        self.has_sail = r.random() < 0.3
        self.has_gull = r.random() < 0.5
        # where the sun is: where it was picked for the midday look, else where it really is
        pos = self.positions(L)
        self.lit_key = self.key(L)
        sx = pos[0] // 2
        sy = pos[1] / 2 if L.real else self.sy
        yield

        # ---- sky rows, and the params the sky fill needs
        self.sky_rows(L, 0, H // 2)
        yield
        self.sky_rows(L, H // 2, H)
        self.w1r = r.uniform(18, 28)
        self.w2r = r.uniform(3.2, 4.6)
        self.sky_params(L, pos)
        yield
        K.fill_sky(self.bg, T, TEX)
        yield
        T[P + K.P_FROM] = H // 2
        T[P + K.P_TO] = H
        K.fill_sky(self.bg, T, TEX)
        self.moon(self.bg, L, pos)
        yield

        # ---- distant land on the horizon
        top = 0
        for x in range(128):
            T[K.COL + x * 8 + K.C_LAND] = 0
        if land != "none":
            self.lc = r.choice(((66, 98, 78), (92, 88, 104), (80, 96, 88)))
            self.lmix = r.uniform(0.45, 0.62)
            T[P + K.P_LANDC] = self.land_colour(L)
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

        # ---- clouds in a band above the land and, at midday, below the sun (the real sun
        # moves, and may go behind them)
        self.cy0 = self.cy1 = 0
        if clouds != "none":
            cy1 = H - top - 1
            if L.real:
                cy0 = max(cy1 - 16, 2)
            else:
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
        ymid = (lo + hi) / 2
        self.ymid = ymid
        self.kg = r.uniform(0.9, 1.15)
        self.gh = r.uniform(13, 21)
        self.gw = r.uniform(16, 26) * glare
        uo1 = r.randint(0, 32767)
        uo2 = r.randint(0, 32767)
        vo2 = r.randint(0, 32767)
        lam = r.uniform(20, 32)
        pp = self.path_setup(L, pos)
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
                self.path_row(pp, y)
            yield

        # ---- palettes: per band of distance, trough to crest; glitter; water opacity
        dr, dg, db = r.uniform(58, 70), r.uniform(70, 82), r.uniform(86, 100)
        self.dark = rgb((dr, dg, db))
        T[P + K.P_DRY] = r.randint(56, 96)
        self.palettes(L)
        for th in range(64):
            T[K.ALPHA + th] = int(256 - 226 * math.exp(-th / 24.0))
        T[P + K.P_UWR] = int(256 - dr * 0.5)
        T[P + K.P_UWG] = int(256 - dg * 0.5)
        T[P + K.P_UWB] = int(256 - db * 0.5)
        T[P + K.P_FDW] = 4
        T[P + K.P_FDS] = 7
        T[P + K.P_FW] = 40
        T[P + K.P_FACEW] = 56
        T[P + K.P_DEEP] = 32
        T[P + K.P_GLINT] = 240
        yield

        # ---- sand rows, then the sand itself in three steps
        yield from self.sand_rows(L)
        T[P + K.P_SOX] = r.randint(0, 127)
        T[P + K.P_SOY] = r.randint(0, 127)
        T[P + K.P_SRA] = r.randint(60, 160)
        T[P + K.P_SPA] = r.randint(14, 24)
        yield
        step = (128 - y0 + 2) // 3
        for k in range(3):
            T[P + K.P_FROM] = y0 + k * step
            T[P + K.P_TO] = min(128, y0 + (k + 1) * step)
            K.fill_sand(self.bg, T, TEX)
            yield

        # ---- the sail and the gull's looks
        self.tall = r.randint(4, 6)
        self.sprites(L)
        yield

        # ---- the band's state: wet below the backwash line and drying above
        K.init_state(self.st, T, TEX)
        self.ready = True

    # ------------------------------------------------------------------ relighting
    def relight(self, L, live):
        # a generator: the scene's colours again for the light L, a step at a time. live:
        # it's on screen, so the sky is built aside and swapped in whole (the clouds are
        # drawn over it every few frames), and the screen's dry sand is kept up to date
        global SPARE, SPARE_CL
        T = self.T
        P = K.P
        H = self.H
        pos = self.positions(L)
        key = self.key(L)
        self.sky_rows(L, 0, H)
        self.sky_params(L, pos)
        if live and SPARE is None:
            SPARE = bytearray(SKYMAX * 512)
            SPARE_CL = bytearray(CLOUDMAX * 512)
        dst = SPARE if live else self.bg
        yield
        K.fill_sky(dst, T, TEX)
        yield
        T[P + K.P_FROM] = H // 2
        T[P + K.P_TO] = H
        K.fill_sky(dst, T, TEX)
        self.moon(dst, L, pos)
        yield
        if self.has_land:
            T[P + K.P_LANDC] = self.land_colour(L)
            K.fill_land(dst, T, TEX)
        cy0, cy1 = self.cy0, self.cy1
        if cy1:
            to = SPARE_CL if live else self.sky
            memoryview(to)[0:(cy1 - cy0) * 512] = memoryview(dst)[cy0 * 512:cy1 * 512]
        if live:
            yield
            memoryview(self.bg)[0:H * 512] = memoryview(SPARE)[0:H * 512]
            self.sky, SPARE_CL = SPARE_CL, self.sky
            self.sky_dirty = True
        if cy1:
            K.sky_comp(self.bg, self.sky, self.cl, T)
        yield
        pp = self.path_setup(L, pos)
        mid = (H + self.y1) // 2
        for y in range(H, mid):
            self.path_row(pp, y)
        yield
        for y in range(mid, self.y1):
            self.path_row(pp, y)
        yield
        self.palettes(L)
        self.sprites(L)
        yield
        yield from self.sand_rows(L)
        yield
        y0 = self.y0
        step = (128 - y0 + 2) // 3
        for k in range(3):
            a = y0 + k * step
            b = min(128, y0 + (k + 1) * step)
            T[P + K.P_FROM] = a
            T[P + K.P_TO] = b
            K.fill_sand(self.bg, T, TEX)
            if live:
                K.copy_dry(memoryview(screen), self.bg, self.st, T, a, b)
            if k < 2:
                yield
        self.lit_key = key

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
        self.gull_new = False  # set as a gull sets off, for the sounds
        self.events = []  # each wave as it starts, for the sounds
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
        # for the sounds: ms until it breaks, its run up and slide back, how far and how big
        self.events.append((200 if first else ta, tu, td, reach, amp))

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
