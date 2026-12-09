# Ridgeline's look: the plain seen through the tank's periscope, all in lines and dots,
# no words. an octagonal visor frames the view; round its edge a ring of sensor dots
# lights up where the enemies are. below it: life pips, the reload bar, rank chevrons
# for battles won and a little tank for every kill. each battle has its own sky and
# colours: dusk mesas and a low sun, a storm with lightning and rain, ice under an
# aurora, or ember spires below a ringed planet
import math
import random
from array import array

V = None  # vec.py
G = None  # game.py
S = None  # shapes.py
M = None  # the models, as one array

TAU = 6.2831853
BRAD = 1024 / TAU
# the visor: an octagon about its middle, and where the view's middle (the horizon) sits
WX, WY = 63.5, 56.5
HALF_W, HALF_H, CUT = 60.0, 49.5, 97.0
TOP, BOTTOM = 7, 106  # the window's rows
CX, CY = 64, 52
FOCAL = 86
NEAR = 16  # x16: one unit
FAR = 110 * 16
WIN_START = TOP * 128
WIN_N = (BOTTOM - TOP + 1) * 128
CLIP = None  # the window, for flat drawing
PANEL = 109  # the instrument panel's top row

PALETTES = ("dusk", "storm", "ice", "ember")
# per palette: far sky, near sky, sky feature, horizon, ground, obstacles, three enemy
# colours, drone, shots and fire, instruments, wrecks, frame tint
COLOURS = {
    "dusk": dict(far=(120, 40, 90), near=(235, 95, 120), feat=(255, 165, 60), horizon=(170, 70, 60),
                 ground=(210, 120, 60), obstacle=(255, 165, 45), foe=(60, 210, 255), foe2=(120, 255, 235),
                 foe3=(130, 150, 255), drone=(255, 255, 255), hot=(255, 90, 40), hud=(80, 215, 255),
                 wreck=(170, 100, 60), frame=(26, 18, 22)),
    "storm": dict(far=(70, 70, 140), near=(125, 135, 230), feat=(235, 225, 255), horizon=(80, 95, 170),
                  ground=(80, 140, 175), obstacle=(60, 235, 200), foe=(255, 200, 50), foe2=(255, 240, 130),
                  foe3=(255, 140, 50), drone=(255, 255, 255), hot=(255, 90, 90), hud=(255, 200, 60),
                  wreck=(70, 120, 120), frame=(16, 20, 28)),
    "ice": dict(far=(70, 120, 180), near=(160, 215, 255), feat=(60, 255, 160), horizon=(90, 150, 210),
                ground=(110, 160, 220), obstacle=(175, 230, 255), foe=(255, 70, 180), foe2=(255, 150, 225),
                foe3=(225, 90, 255), drone=(255, 255, 255), hot=(255, 130, 60), hud=(255, 95, 195),
                wreck=(110, 130, 170), frame=(16, 22, 30)),
    "ember": dict(far=(120, 35, 25), near=(235, 75, 45), feat=(255, 195, 125), horizon=(190, 60, 35),
                  ground=(195, 80, 40), obstacle=(255, 115, 50), foe=(190, 125, 255), foe2=(150, 175, 255),
                  foe3=(235, 140, 255), drone=(255, 255, 255), hot=(255, 230, 120), hud=(195, 135, 255),
                  wreck=(140, 70, 45), frame=(26, 16, 16)),
}
WHITE = (255, 255, 255)
CRACK = (200, 225, 255)
RED = (255, 40, 30)
ROUND = (255, 245, 200)

# families of inks in the ramp: 8 shades each, picked by distance
F_OBSTACLE, F_HEAVY, F_SKIMMER, F_WALKER, F_DRONE, F_WRECK, F_FLASH, F_GROUND = range(8)
FOE_FAMILY = (F_HEAVY, F_SKIMMER, F_WALKER, F_DRONE)

# little pictures: width, height, then rows of bits
PIP = array("i", [5, 5, 0b11111, 0b11111, 0b11111, 0b01110, 0b00100])
PIP_EMPTY = array("i", [5, 5, 0b11111, 0b10001, 0b10001, 0b01010, 0b00100])
TANK = array("i", [7, 4, 0b0111000, 0b0111111, 0b1111110, 0b0101010])
MEDAL = array("i", [5, 5, 0b00100, 0b01110, 0b11111, 0b01110, 0b00100])
CHEVRON = array("i", [5, 3, 0b00100, 0b01010, 0b10001])
STAR = array("i", [5, 5, 0b00100, 0b11111, 0b01110, 0b01010, 0b10001])

MAX_MOTES = 220
MAX_DEBRIS = 12
MAX_CRACKS = 5
SPRAY_EACH = 24
STATIC = 32  # obstacles
DYNAMIC = 40  # enemies, shells, debris
SPECKS = 150
TILE = 48.0


def setup(vec, game, shapes):
    global V, G, S, M, CLIP
    V, G, S = vec, game, shapes
    M = array("i", S.DATA)
    CLIP = array("i", [4, 123, TOP, BOTTOM, 128])
    tables()


class Rand:
    # a small seeded generator (the board's random module has no Random class), so
    # each palette's skyline comes out the same every time
    def __init__(self, seed):
        self.s = seed & 0x7FFFFFFF or 1

    def random(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return self.s / 2147483648.0

    def uniform(self, a, b):
        return a + (b - a) * self.random()

    def randrange(self, a, b=None):
        if b is None:
            a, b = 0, a
        return a + int(self.random() * (b - a))


def rgb(c, k=1.0):
    return int(c[0] * k) | (int(c[1] * k) << 8) | (int(c[2] * k) << 16)


def spans():
    # the window's left and right edge on each row (a row outside it: 128, -1)
    out = array("i", [0] * 256)
    for y in range(128):
        dy = abs(y - WY)
        if dy > HALF_H:
            out[y * 2], out[y * 2 + 1] = 128, -1
            continue
        h = min(HALF_W, CUT - dy)
        out[y * 2] = int(math.ceil(WX - h))
        out[y * 2 + 1] = int(math.floor(WX + h))
    return out


def outline():
    # the window's eight edges, a pixel outside it, as flat lines (ink filled in later)
    a, b, c = HALF_W + 1, HALF_H + 1, CUT + 1.5
    pts = ((WX - a, WY - (c - a)), (WX - (c - b), WY - b), (WX + (c - b), WY - b), (WX + a, WY - (c - a)),
           (WX + a, WY + (c - a)), (WX + (c - b), WY + b), (WX - (c - b), WY + b), (WX - a, WY + (c - a)))
    out = array("i", [8] + [0] * 40)
    for i in range(8):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % 8]
        k = 1 + i * 5
        out[k], out[k + 1], out[k + 2], out[k + 3] = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    return out


# ------------------------------------------------------------------ the skies
def sky_array(pts):
    a = array("i", [0] * (1 + 3 * len(pts)))
    a[0] = len(pts)
    for i, (az, h, ink) in enumerate(pts):
        a[1 + i * 3] = int(az)
        a[2 + i * 3] = int(h * 4096)
        a[3 + i * 3] = ink
    return a


def profile(fn, ink, step=10):
    # a line right round the horizon at heights fn(azimuth)
    pts = []
    az = 0
    while az <= 1024:
        pts.append((az, fn(az), 0 if az == 0 else ink))
        az += step
    return pts


def mesas(r, ink, far_ink):
    # flat-topped buttes with steep sides, and low far hills behind
    far = profile(lambda a: 0.012 + 0.012 * math.sin(a * 0.031 + 1.3) + 0.008 * math.sin(a * 0.083), far_ink, 16)
    pts = []
    a = 0
    while a < 1024:
        gap = r.randrange(40, 160)
        pts.append((a, 0.0, ink if pts else 0))
        a0 = a + gap
        if a0 > 990:
            break
        w = r.randrange(30, 110)
        h = r.uniform(0.045, 0.11)
        pts.append((a0, 0.0, ink))
        pts.append((a0 + 4, h, ink))
        x = a0 + 4
        while x < a0 + w - 4:
            x += r.randrange(8, 20)
            if x > a0 + w - 4:
                x = a0 + w - 4
            pts.append((x, h + r.uniform(-0.006, 0.004), ink))
            if r.random() < 0.3 and x < a0 + w - 16:
                h2 = h - r.uniform(0.012, 0.025)  # a step down
                pts.append((x + 2, h2, ink))
                h = h2
        pts.append((a0 + w, 0.0, ink))
        a = a0 + w
    pts.append((1024, 0.0, ink))
    return far + pts


def ridges(r, ink):
    pts = []
    h = 0.04
    a = 0
    while a <= 1024:
        pts.append((a, h, ink if pts else 0))
        a += r.randrange(7, 18)
        h = max(0.012, min(0.1, h + r.uniform(-0.03, 0.03)))
        if r.random() < 0.15:
            h = r.uniform(0.07, 0.11)  # a peak
    pts.append((1024, pts[0][1], ink))
    return pts


def clouds(r, ink, h0):
    p1, p2 = r.uniform(0, 6), r.uniform(0, 6)
    return profile(lambda a: h0 + 0.03 * math.sin(a * 0.025 + p1) + 0.015 * math.sin(a * 0.07 + p2), ink, 14)


def domes(r, ink, far_ink):
    p = [r.uniform(0, 6) for _ in range(4)]
    near = profile(lambda a: 0.008 + 0.035 * max(0.0, math.sin(a * 0.0184 + p[0])) ** 0.6 +
                   0.02 * max(0.0, math.sin(a * 0.043 + p[1])) ** 0.7, ink, 10)
    far = profile(lambda a: 0.02 + 0.03 * max(0.0, math.sin(a * 0.012 + p[2])) +
                  0.012 * math.sin(a * 0.06 + p[3]), far_ink, 16)
    return far + near


def spires(r, ink, far_ink):
    pts = []
    a = 0
    while a <= 1024:
        pts.append((a, r.uniform(0.008, 0.025), ink if pts else 0))
        step = r.randrange(10, 26)
        if r.random() < 0.35 and a + step < 1015:
            # a needle, sometimes with a twin
            h = r.uniform(0.09, 0.2)
            w = r.randrange(2, 5)
            pts.append((a + step - w, 0.03, ink))
            pts.append((a + step, h, ink))
            pts.append((a + step + w, 0.03, ink))
            if r.random() < 0.4:
                pts.append((a + step + w + 2, h * 0.6, ink))
                pts.append((a + step + w * 2 + 2, 0.02, ink))
        a += step + 6
    pts.append((1024, pts[0][1], ink))
    far = profile(lambda a: 0.015 + 0.01 * math.sin(a * 0.05), far_ink, 16)
    return far + pts


def crack_shape(big):
    # a star of cracks about (0, 0): rays that kink and sometimes branch, round a
    # small broken ring; as line sets for lines(), bright and dim
    out = []
    rays = random.randrange(5, 8) + (3 if big else 0)
    for i in range(rays):
        a = TAU * i / rays + random.uniform(-0.3, 0.3)
        px, py = 0, 0
        length = random.uniform(8, 26) * (1.6 if big else 1.0)
        steps = random.randrange(2, 4)
        for s in range(steps):
            a += random.uniform(-0.5, 0.5)
            seg = length / steps
            nx, ny = int(px + math.cos(a) * seg), int(py + math.sin(a) * seg)
            out.append((px, py, nx, ny))
            if s == 0 and random.random() < 0.4:
                b = a + random.choice((-0.8, 0.8))
                out.append((nx, ny, int(nx + math.cos(b) * seg * 0.6), int(ny + math.sin(b) * seg * 0.6)))
            px, py = nx, ny
    for i in range(6):
        a = TAU * i / 6
        out.append((int(math.cos(a) * 3), int(math.sin(a) * 3), int(math.cos(a + 1.05) * 3), int(math.sin(a + 1.05) * 3)))
    sets = []
    for c in (WHITE, (CRACK[0] * 0.55, CRACK[1] * 0.55, CRACK[2] * 0.55)):
        ink = V.ink(int(c[0]), int(c[1]), int(c[2]))
        a = array("i", [len(out)] + [0] * (5 * len(out)))
        for i, ln in enumerate(out):
            k = 1 + i * 5
            a[k], a[k + 1], a[k + 2], a[k + 3], a[k + 4] = ln[0], ln[1], ln[2], ln[3], ink
        sets.append(a)
    return sets


def stars(r, n, ink_lo, ink_hi, lo=0.12, hi=0.62):
    pts = []
    for _ in range(n):
        pts.append((r.randrange(1024), r.uniform(lo, hi), ink_hi if r.random() < 0.3 else ink_lo))
    return sky_array(pts)


def bolt(r, az):
    # a lightning stroke from the clouds to the ridges, with a fork
    pts = [(az, 0.44, 0)]
    a, h = az, 0.44
    fork = None
    while h > 0.05:
        h -= r.uniform(0.05, 0.09)
        a += r.randrange(-6, 7)
        pts.append((a, max(0.03, h), 1))
        if fork is None and h < 0.3:
            fork = (a, h)
    if fork:
        a, h = fork
        pts.append((a, h, 0))
        for _ in range(2):
            h -= r.uniform(0.04, 0.07)
            a += r.randrange(3, 9)
            pts.append((a, h, 1))
    return pts


class Art:
    def __init__(self, glow=True, palette="shifting"):
        self.glow = glow
        self.palette_choice = palette
        self.pal = None
        self.t = 0.0
        self.inks = {}
        self.ramp = array("i", [0] * 64)
        self.work = array("i", [0] * 400)
        self.cam = V.CAM
        c = self.cam
        c[5], c[6], c[7] = FOCAL, CX, CY
        c[8], c[9], c[10], c[11], c[12] = 4, 123, TOP, BOTTOM, 128
        c[13], c[14] = NEAR, FAR
        c[15], c[16], c[17] = 120, 200, -110
        self.spans = spans()
        self.edge = outline()
        self.frame = array("i", [0] * 16384)
        self.panel_base = None  # the panel's rows with nothing lit, to redraw it from
        self.panel_key = None
        self.blip = array("i", [0] * (1 + 24 * 5))
        self.reticle = array("i", [4] + [0] * 20)
        for i, (x0, y0, x1, y1) in enumerate(((-9, 1, -4, 1), (4, 1, 9, 1), (-2, 4, 0, 2), (2, 4, 0, 2))):
            r = self.reticle
            k = 1 + i * 5
            r[k], r[k + 1], r[k + 2], r[k + 3] = x0, y0, x1, y1
        self.brackets = []  # by size: corner brackets round a point
        for sz in range(4, 25):
            b = array("i", [8] + [0] * 40)
            k = 1
            for ax, ay in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                for x0, y0, x1, y1 in ((ax * sz, ay * sz, ax * (sz - 3), ay * sz), (ax * sz, ay * sz, ax * sz, ay * (sz - 3))):
                    b[k], b[k + 1], b[k + 2], b[k + 3] = x0, y0, x1, y1
                    k += 5
            self.brackets.append(b)
        self.static = array("i", [0] * (1 + STATIC * 10))
        self.dyn = array("i", [0] * (1 + DYNAMIC * 10))
        self.segs = array("i", [0] * (1 + 48 * 7))
        self.rings = array("i", [0] * (1 + 20 * 6))
        self.motes = array("i", [0] * (1 + MAX_MOTES * 8))
        # star cracks in the glass, made now so a hit costs little: (bright, dim) line
        # sets about their middle, 6 small and 2 big
        self.crack_shapes = [crack_shape(i >= 6) for i in range(8)]
        self.cracks = []  # [shape, x, y, time bright]
        self.motes_due = []  # sparks still to come: [x, y, z, n, rgb, speed, life, up]
        self.battle_wait = False
        self.specks = array("i", [0] * (3 + SPECKS * 2))
        self.specks[0], self.specks[1], self.specks[2] = SPECKS, int(TILE * 16), F_GROUND
        for i in range(SPECKS):
            self.specks[3 + i * 2] = random.randrange(int(TILE * 16))
            self.specks[4 + i * 2] = random.randrange(int(TILE * 16))
        self.rain = array("i", [0] * (1 + 18 * 2))
        self.rain[0] = 18
        for i in range(18):
            self.rain[1 + i * 2] = random.randrange(4 * 16, 124 * 16)
            self.rain[2 + i * 2] = random.randrange(TOP * 16, BOTTOM * 16)
        self.au = array("i", [44, 0, 7, 700, 1700, 9, 0, 0, 0, 0, 0])
        self.skies = {}
        self.debris = []
        self.beams = []  # spawn beams: [x, z, time left, family]
        self.blasts = []  # rings on the ground: [x, z, radius, growth, time left, ink key]
        self.field_key = None
        self.battle_seen = None
        self.shake = 0.0
        self.red = 0.0
        self.flash = 0.0
        self.muzzle = 0.0
        self.shutter = 1.0
        self.bolt = None
        self.bolt_t = 0.0
        self.next_bolt = 3.0
        self.blink = [0.0] * 128  # sensor dots that flash where a blow came from
        self.blink_list = []
        self.last_yaw = 0.0
        self.sink = 0.0
        self.pip_flash = 0.0
        self.sky_az = 0
        self.sun_az = 0
        self.planet = None

    # ---------------------------------------------------------------- colours
    def ink(self, c, k=1.0):
        k = int(k * 16 + 0.5) / 16
        key = (c, k)
        v = self.inks.get(key)
        if v is None:
            v = V.ink(c[0] * k, c[1] * k, c[2] * k)
            if len(self.inks) > 400:
                self.inks.clear()
            self.inks[key] = v
        return v

    def use_palette(self, name):
        self.pal_name = name
        p = COLOURS[name]
        self.pal = p
        fams = (p["obstacle"], p["foe"], p["foe2"], p["foe3"], p["drone"], p["wreck"], WHITE, p["ground"])
        for f, c in enumerate(fams):
            for lv in range(8):
                k = 0.0 if lv == 0 else 0.16 + 0.84 * (lv / 7.0) ** 1.4
                self.ramp[f * 8 + lv] = V.ink(c[0] * k, c[1] * k, c[2] * k)
        self.foe_rgb = (rgb(p["foe"]), rgb(p["foe2"]), rgb(p["foe3"]), rgb(p["drone"]))
        self.hot_rgb = rgb(p["hot"])
        # the inks drawn every frame, worked out once
        ink = self.ink
        hud = p["hud"]
        self.i_white = ink(WHITE)
        self.i_red = ink(RED)
        self.i_round = ink(ROUND)
        self.i_hot = ink(p["hot"])
        self.i_hot_dim = ink(p["hot"], 0.6)
        self.i_ready = ink(WHITE, 0.9)
        self.i_loading = ink(p["hot"], 0.8)
        self.i_fleck = ink(WHITE, 0.8)
        self.i_sights = (ink(hud, 0.6), ink(hud))
        self.i_bracket = ink(hud, 0.8)
        for b in self.brackets:
            for k in range(8):
                b[5 + k * 5] = self.i_bracket
        self.i_rain = ink(COLOURS["storm"]["far"], 1.1)
        self.i_feat = (ink(p["feat"], 0.3), ink(p["feat"], 0.6), ink(p["feat"]), ink(p["feat"], 0.7))
        self.i_plate = (ink(p["frame"], 1.4), ink(hud, 0.6))
        au = self.au
        au[7], au[8] = ink(p["feat"], 0.85), ink(p["feat"], 0.55)
        au[9], au[10] = ink((150, 90, 255), 0.55), ink((150, 90, 255), 0.3)
        self.build_frame()
        if name not in self.skies:
            self.skies[name] = self.build_sky(name)
        self.sky = self.skies[name]

    def build_sky(self, name):
        seed = 7 + 31 * PALETTES.index(name)
        rr = Rand(seed)
        p = COLOURS[name]
        near, far = self.ink(p["near"]), self.ink(p["far"])
        out = {"horizon": sky_array(profile(lambda a: 0.0, self.ink(p["horizon"], 0.7), 32))}
        if name == "dusk":
            out["line"] = sky_array(mesas(rr, near, far))
        elif name == "storm":
            out["line"] = sky_array(ridges(rr, near))
            out["lit"] = sky_array(ridges(Rand(seed), self.ink(WHITE)))
            out["clouds"] = sky_array(clouds(rr, self.ink(p["far"], 1.3), 0.44) + clouds(rr, far, 0.58))
        elif name == "ice":
            out["line"] = sky_array(domes(rr, near, far))
            out["stars"] = stars(rr, 40, self.ink(p["near"], 0.35), self.ink(p["near"], 0.8))
        else:
            out["line"] = sky_array(spires(rr, near, far))
            out["stars"] = stars(rr, 34, self.ink(p["feat"], 0.3), self.ink(p["feat"], 0.7), 0.15)
        return out

    def build_frame(self):
        # the visor's metal and the instrument panel: drawn once per palette
        p = self.pal
        img = self.frame
        base = self.ink(p["frame"])
        V.fill(img, 0, 16384, base)
        full = array("i", [0, 127, 0, 127, 128])
        rim = self.ink(p["hud"], 0.35)
        n = self.edge[0]
        for i in range(n):
            self.edge[5 + i * 5] = rim
        V.lines(img, full, self.edge, 0, 0)
        dark = self.ink(p["frame"], 0.4)
        lite = self.ink(p["frame"], 2.2)
        # the panel: a seam, rivets, the pip slots and the reload bar's well
        V.line(img, full, 0, PANEL, 127, PANEL, lite)
        V.line(img, full, 0, PANEL + 1, 127, PANEL + 1, dark)
        for x, y in ((2, 111), (125, 111), (2, 125), (125, 125), (46, 125), (81, 125), (46, 111), (81, 111)):
            V.rect(img, full, x, y, 1, 1, lite)
        slot = self.ink(p["hud"], 0.22)
        for i in range(G.MAX_PIPS):
            V.sprite(img, PIP_EMPTY, 5 + i * 7, 112, slot)
        V.rect(img, full, 49, 112, 30, 6, dark)
        V.line(img, full, 49, 111, 78, 111, slot)
        V.line(img, full, 49, 118, 78, 118, slot)
        V.line(img, full, 48, 112, 48, 117, slot)
        V.line(img, full, 79, 112, 79, 117, slot)
        V.line(img, full, 4, 120, 123, 120, dark)
        # the sensor's resting dots round the visor
        dot = self.ink(p["hud"], 0.3)
        for k in range(0, 128, 4):
            x, y = S.RIM[k * 2], S.RIM[k * 2 + 1]
            V.rect(img, full, x, y, 1, 1, dot)
        V.rect(img, full, S.RIM[0] - 1, S.RIM[1], 3, 1, self.ink(p["hud"], 0.6))  # dead ahead
        self.panel_base = img[PANEL * 128:]
        self.panel_key = None

    # ------------------------------------------------------------------ setup
    def new_battle(self, g):
        self.battle_seen = g.battle
        if self.palette_choice in PALETTES:
            name = self.palette_choice
        else:
            name = PALETTES[(g.battle - 1) % len(PALETTES)]
        self.use_palette(name)
        self.sky_az = random.randrange(1024)
        self.sun_az = random.randrange(1024)
        self.cracks = []
        self.debris = []
        self.beams = []
        self.blasts = []
        self.motes[0] = 0
        self.motes_due = []
        self.field_key = None
        self.shutter = 1.0
        self.sink = 0.0
        self.bolt = None
        if name == "ember":
            self.planet = self.build_planet()

    def build_planet(self):
        # a ringed planet: band chords across the disc and the ring's ellipse, with the
        # part of the ring behind the disc left out, as flat lines about its middle
        p = self.pal
        R = 12
        lines = []
        band = self.ink(p["feat"], 0.5)
        for y, k in ((-5, 0.5), (3, 0.6)):
            w = int(math.sqrt(R * R - y * y))
            lines.append((-w + 1, y, w - 1, y + (1 if y > 0 else 0), band))
        ring_c = self.ink((255, 130, 70))
        tilt = 0.3
        n = 40
        prev = None
        for k in range(n + 1):
            a = TAU * k / n
            x, y = 24 * math.cos(a), 6 * math.sin(a)
            x, y = x * math.cos(tilt) - y * math.sin(tilt), x * math.sin(tilt) + y * math.cos(tilt)
            behind = math.sin(a) < 0 and x * x + y * y < (R + 1) ** 2
            pt = (int(round(x)), int(round(y)))
            if prev is not None and not behind:
                lines.append((prev[0], prev[1], pt[0], pt[1], ring_c))
            prev = pt
        out = array("i", [len(lines)] + [0] * (5 * len(lines)))
        for i, ln in enumerate(lines):
            for j in range(5):
                out[1 + i * 5 + j] = ln[j]
        return out

    # ------------------------------------------------------------------ frame
    def draw(self, fb, g, dt, target=None):
        self.t += dt
        if self.battle_seen != g.battle or self.pal is None:
            if self.pal is not None and not self.battle_wait:
                # the game laid the new field this frame: the new sky waits for the
                # next one (the shutter is shut), so neither frame is slow
                self.battle_wait = True
            else:
                self.battle_wait = False
                self.new_battle(g)
        self.events(g)
        st = g.state
        # the visor's shutter: open as a battle starts, shut as it ends
        if st == G.ARRIVE:
            self.shutter = max(0.0, 1.0 - g.state_t / 0.9)
        elif st == G.CLEAR:
            self.shutter = max(0.0, min(1.0, (g.state_t - (G.CLEAR_TIME - 0.8)) / 0.7))
        else:
            self.shutter = 0.0
        if st == G.DYING:
            self.sink = min(1.0, g.state_t / G.DYING_TIME)
        # the camera
        cam = self.cam
        bob = 0.04 * math.sin(self.t * 9.0) * min(1.0, abs(g.pv) / G.FORWARD)
        eye = G.EYE + bob - 0.8 * self.sink
        cam[0] = int(g.px * 16)
        cam[1] = int(eye * 16)
        cam[2] = int(g.pz * 16)
        yaw = int(g.ph * BRAD)
        cam[3] = yaw
        pitch = int(g.recoil * g.recoil * 10 + bob * 40 - 40 * self.sink * self.sink)
        cam[4] = pitch
        cx, cy = CX, CY
        if self.shake > 0:
            self.shake -= dt
            k = int(self.shake * 8) + 1
            cx += random.randint(-k, k)
            cy += random.randint(-k, k)
        cam[6] = cx
        cam[7] = cy
        tile = int(TILE * 16)
        cam[18] = int(g.px * 16) % tile
        cam[19] = int(g.pz * 16) % tile
        # the afterglow, or a clean slate
        if self.glow:
            # a short afterglow; shorter still while turning hard, or it smears
            turning = abs(g.turn) > 0.5 and abs(g.ph - self.last_yaw) > 0.02
            V.fade(fb, WIN_START, WIN_N, 40 if turning else 88)
        else:
            V.fill(fb, WIN_START, WIN_N, -16777216)
        if self.muzzle > 0:
            self.muzzle -= dt
        if self.shutter < 1.0:
            self.draw_sky(fb, g, dt, yaw, pitch, cy)
            V.ground(fb, self.specks, cam, V.TRIG, self.ramp)
            self.draw_rings(fb, g, dt)
            self.draw_field(fb, g)
            self.draw_things(fb, g, dt)
            self.draw_shots(fb, g)
            due = self.motes_due
            if due:
                d = due[0]
                n = min(d[3], SPRAY_EACH)
                self.emit(d[0], d[1], d[2], n, d[4], d[5], d[6], d[7])
                d[3] -= n
                if d[3] <= 0:
                    due.pop(0)
                if len(due) > 12:
                    del due[:-12]
            V.motes(fb, self.motes, cam, V.TRIG, int(dt * 1000))
            if self.pal_name == "storm":
                turn = (g.ph - self.last_yaw)
                turn = (turn + 3.14159) % TAU - 3.14159
                V.rain(fb, self.rain, CLIP, int(-turn * FOCAL * 16) - 3, int(dt * 2600), 3, self.i_rain)
            self.sights(fb, g, target, cx, cy)
        self.last_yaw = g.ph
        self.draw_cracks(fb, dt)
        if self.shutter > 0:
            self.draw_shutter(fb)
        if self.red > 0:
            self.red -= dt
            for i in range(self.edge[0]):
                self.edge[5 + i * 5] = self.ink(RED, min(1.0, self.red * 4))
            V.lines(fb, V.SCREEN, self.edge, 0, 0)
            V.lines(fb, V.SCREEN, self.edge, 0, 1)
        V.mask(fb, self.frame, self.spans, 0, 127)
        self.hud(fb, g)

    def draw_sky(self, fb, g, dt, yaw, pitch, cy):
        sky = self.sky
        cam = self.cam
        sa = self.sky_az
        save = cam[3]
        cam[3] = yaw - sa  # the skyline is turned a different way each battle
        V.sky(fb, sky["horizon"], cam, V.TRIG, 0)
        name = self.pal_name
        p = self.pal
        if "stars" in sky:
            V.sky(fb, sky["stars"], cam, V.TRIG, 1)
        if name == "dusk":
            self.sun(fb, yaw, pitch)
        elif name == "ember" and self.planet is not None:
            at = self.sky_point(yaw, pitch, self.sun_az, 0.3)
            if at is not None:
                x, y = at
                V.ring(fb, CLIP, x, y, 12, self.i_feat[2])
                V.ring(fb, CLIP, x, y, 11, self.i_feat[0])
                V.lines(fb, CLIP, self.planet, x, y)
        elif name == "ice":
            au = self.au
            au[1] = self.sun_az - 150
            au[6] = int(self.t * 30)
            cam[3] = yaw
            V.aurora(fb, au, cam, V.TRIG)
            cam[3] = yaw - sa
        elif name == "storm":
            V.sky(fb, sky["clouds"], cam, V.TRIG, 0)
            self.storm(fb, dt, yaw)
            cam[3] = yaw - sa
        if name == "storm" and self.bolt is not None and self.bolt_t > 0.18:
            V.sky(fb, sky["lit"], cam, V.TRIG, 0)
        else:
            V.sky(fb, sky["line"], cam, V.TRIG, 0)
        cam[3] = save

    def sky_point(self, yaw, pitch, az, h):
        # where a direction in the sky lands on the screen, or None
        a = (az - yaw) * (TAU / 1024)
        x, z = math.sin(a), math.cos(a)
        q = pitch * (TAU / 1024)
        cq, sq = math.cos(q), math.sin(q)
        Z = h * sq + z * cq
        if Z < 0.3:
            return None
        Y = h * cq - z * sq
        return int(self.cam[6] + FOCAL * x / Z), int(self.cam[7] - FOCAL * Y / Z)

    def sun(self, fb, yaw, pitch):
        at = self.sky_point(yaw, pitch, self.sun_az, 0.03)
        if at is None:
            return
        x, y = at
        hz = self.sky_point(yaw, pitch, self.sun_az, 0.0)
        horizon = hz[1] if hz else y
        clip = self.sun_clip
        clip[3] = min(BOTTOM, horizon - 1)
        f = self.i_feat
        V.ring(fb, clip, x, y, 11, f[0])
        V.ring(fb, clip, x, y, 8, f[1])
        V.ring(fb, clip, x, y, 5, f[2])
        band = f[3]
        for dy, w in ((-2, 4), (1, 4), (4, 3)):
            V.line(fb, clip, x - w, y + dy, x + w, y + dy, band)

    sun_clip = array("i", [4, 123, TOP, BOTTOM, 128])

    def storm(self, fb, dt, yaw):
        self.next_bolt -= dt
        if self.bolt is None and self.next_bolt <= 0:
            az = yaw - self.sky_az + random.randrange(-90, 90)
            pts = bolt(random, az)
            lit = self.ink(self.pal["feat"])
            self.bolt = sky_array([(a, h, lit if k else 0) for a, h, k in pts])
            self.bolt_t = 0.35
            self.next_bolt = random.uniform(3.0, 7.0)
        if self.bolt is not None:
            self.bolt_t -= dt
            if self.bolt_t <= 0:
                self.bolt = None
            elif int(self.bolt_t * 20) % 3 != 1:
                V.sky(fb, self.bolt, self.cam, V.TRIG, 0)

    # ------------------------------------------------------------- the world
    def draw_field(self, fb, g):
        key = (len(g.obstacles), g.obstacles[-1] if g.obstacles else None)
        if key != self.field_key:
            self.field_key = key
            a = self.static
            n = 0
            for o in g.obstacles[:STATIC]:
                k = 1 + n * 10
                a[k] = OB_MODEL[o.kind]
                a[k + 1] = int(o.x * 16)
                a[k + 2] = 0
                a[k + 3] = int(o.z * 16)
                a[k + 4] = int(o.yaw * BRAD)
                a[k + 5] = int(o.pitch * BRAD)
                a[k + 6] = int(o.roll * BRAD)
                a[k + 7] = int(o.scale * 256)
                a[k + 8] = F_WRECK if o.kind in (G.WRECK, G.HULK) else F_OBSTACLE
                n += 1
            a[0] = n
        V.world(fb, M, self.static, self.cam, self.work, V.TRIG, self.ramp)

    def draw_things(self, fb, g, dt):
        a = self.dyn
        n = 0
        t = self.t
        for f in g.foes:
            if n >= DYNAMIC:
                break
            k = 1 + n * 10
            kind = f.kind
            a[k] = FOE_MODEL[kind]
            a[k + 1] = int(f.x * 16)
            a[k + 3] = int(f.z * 16)
            yaw = int(f.h * BRAD)
            pitch = 0
            roll = 0
            y = f.y
            if kind == G.SKIMMER:
                y = 0.35 + 0.12 * math.sin(t * 5 + f.age)
                roll = int(f.dir * 40) if f.state == 0 else 0
            elif kind == G.DRONE:
                yaw = int(t * 700) & 1023
                y = f.y - 0.1
            elif kind == G.WALKER and f.state == 1:
                pitch = 30
            elif kind == G.HEAVY and f.v < -0.2:
                pitch = -8
            a[k + 2] = int(y * 16)
            a[k + 4] = yaw
            a[k + 5] = pitch
            a[k + 6] = roll
            a[k + 7] = 256
            a[k + 8] = F_FLASH if f.hit_t > 0 and int(t * 20) & 1 else FOE_FAMILY[kind]
            if kind == G.DRONE and f.aiming and int(t * 8) & 1:
                a[k + 8] = F_FLASH
            n += 1
        for sh in g.shots:
            if n >= DYNAMIC:
                break
            if sh.kind == G.SHELL:
                model, spin, roll = S.SHELL, int(math.atan2(sh.vx, sh.vz) * BRAD), int(t * 900)
            elif sh.kind == G.MORTAR:
                model, spin, roll = S.MORTAR, int(t * 600), int(t * 800)
            else:
                continue
            k = 1 + n * 10
            a[k] = model
            a[k + 1] = int(sh.x * 16)
            a[k + 2] = int(sh.y * 16)
            a[k + 3] = int(sh.z * 16)
            a[k + 4] = spin & 1023
            a[k + 5] = 0
            a[k + 6] = roll & 1023
            a[k + 7] = 384
            a[k + 8] = F_FLASH
            n += 1
        keep = False
        for d in self.debris:
            d[13] -= dt
            if d[13] <= 0:
                keep = True
                continue
            d[5] -= G.GRAVITY * dt
            d[1] += d[4] * dt
            d[2] += d[5] * dt
            d[3] += d[6] * dt
            if d[2] < 0.15:
                d[2] = 0.15
                d[5] = -d[5] * 0.35
                d[4] *= 0.6
                d[6] *= 0.6
                d[10] *= 0.6
                d[11] *= 0.6
                d[12] *= 0.6
            d[7] += d[10] * dt
            d[8] += d[11] * dt
            d[9] += d[12] * dt
            if n >= DYNAMIC:
                continue
            k = 1 + n * 10
            a[k] = d[0]
            a[k + 1] = int(d[1] * 16)
            a[k + 2] = int(d[2] * 16)
            a[k + 3] = int(d[3] * 16)
            a[k + 4] = int(d[7]) & 1023
            a[k + 5] = int(d[8]) & 1023
            a[k + 6] = int(d[9]) & 1023
            a[k + 7] = 256
            a[k + 8] = F_FLASH if d[13] > d[15] - 0.12 else d[14]
            n += 1
        if keep:
            self.debris = [d for d in self.debris if d[13] > 0]
        a[0] = n
        if n:
            V.world(fb, M, a, self.cam, self.work, V.TRIG, self.ramp)

    def draw_shots(self, fb, g):
        s = self.segs
        n = 0
        mine = self.i_round
        hot = self.i_hot
        for sh in g.shots:
            if n >= 40:
                break
            if sh.kind == G.ROUND or sh.kind == G.BOLT:
                k = 1 + n * 7
                # a streak: from a little behind it to where it is
                back = 0.06 if sh.kind == G.ROUND else 0.08
                s[k] = int((sh.x - sh.vx * back) * 16)
                s[k + 1] = int(sh.y * 16)
                s[k + 2] = int((sh.z - sh.vz * back) * 16)
                s[k + 3] = int(sh.x * 16)
                s[k + 4] = int(sh.y * 16)
                s[k + 5] = int(sh.z * 16)
                s[k + 6] = mine if sh.kind == G.ROUND and sh.team != G.WILD else hot
                n += 1
        for b in self.beams:
            if n >= 46:
                break
            k = 1 + n * 7
            x, z = int(b[0] * 16), int(b[1] * 16)
            life = b[2]
            top = int((14.0 - 10.0 * (1.2 - life)) * 16) if life < 1.2 else 224
            s[k], s[k + 1], s[k + 2] = x, 0, z
            s[k + 3], s[k + 4], s[k + 5] = x, max(16, top), z
            s[k + 6] = self.ramp[F_HEAVY * 8 + max(1, min(7, int(life * 7)))]
            n += 1
        s[0] = n
        if n:
            V.segs(fb, s, self.cam, V.TRIG)

    def draw_rings(self, fb, g, dt):
        # mortar marks closing on where each will land, blast rings, spawn rings
        r = self.rings
        n = 0
        for sh in g.shots:
            if sh.kind != G.MORTAR or n >= 20:
                continue
            left = max(0.0, sh.flight - sh.t)
            k = 1 + n * 6
            r[k] = int(sh.tx * 16)
            r[k + 1] = 2
            r[k + 2] = int(sh.tz * 16)
            r[k + 3] = int((G.BLAST * (0.4 + 0.6 * min(1.0, left / 2.5))) * 16)
            blink = left < 0.6 and int(self.t * 12) & 1
            r[k + 4] = self.i_hot if blink else self.i_hot_dim
            r[k + 5] = 16
            n += 1
        keep = []
        for b in self.blasts:
            b[4] -= dt
            if b[4] <= 0:
                continue
            keep.append(b)
            b[2] += b[3] * dt
            if n >= 20:
                continue
            k = 1 + n * 6
            r[k] = int(b[0] * 16)
            r[k + 1] = 2
            r[k + 2] = int(b[1] * 16)
            r[k + 3] = int(b[2] * 16)
            r[k + 4] = self.ink(b[5], min(1.0, b[4] * 2))
            r[k + 5] = 16
            n += 1
        self.blasts = keep
        keep = []
        for b in self.beams:
            b[2] -= dt
            if b[2] > 0:
                keep.append(b)
                if n < 20:
                    k = 1 + n * 6
                    r[k], r[k + 1], r[k + 2] = int(b[0] * 16), 2, int(b[1] * 16)
                    r[k + 3] = int((1.0 + 2.5 * (1.4 - b[2])) * 16)
                    r[k + 4] = self.ramp[F_HEAVY * 8 + max(1, min(7, int(b[2] * 7)))]
                    r[k + 5] = 12
                    n += 1
        self.beams = keep
        r[0] = n
        if n:
            V.circles(fb, r, self.cam, V.TRIG)

    def sights(self, fb, g, target, cx, cy):
        ready = g.reload_t <= 0 and g.state == G.FIGHT
        c = self.i_sights[1 if ready else 0]
        r = self.reticle
        if r[5] != c:
            r[5] = r[10] = r[15] = r[20] = c
        V.lines(fb, CLIP, r, cx, cy)
        line = V.line
        if self.muzzle > 0:
            # the gun's flash below the sights
            k = self.muzzle / 0.12
            fc = self.ink(ROUND, k)
            for dx, dy in ((-7, -3), (7, -3), (0, -7), (-4, -6), (4, -6)):
                line(fb, CLIP, 64, 104, 64 + int(dx * (2 - k)), 104 + int(dy * (2 - k)), fc)
        # brackets round what the pilot is after
        if target is not None and target.alive:
            at = self.project(target.x, target.y + 1.0, target.z, cx, cy)
            if at is not None:
                x, y, z = at
                s = min(24, max(4, int(FOCAL * 2.6 / z)))
                V.lines(fb, CLIP, self.brackets[s - 4], x, y)

    def project(self, x, y, z, cx, cy):
        a = self.cam[3] * (TAU / 1024)
        q = self.cam[4] * (TAU / 1024)
        sa, ca = math.sin(a), math.cos(a)
        sq, cq = math.sin(q), math.cos(q)
        dx, dy, dz = x - self.cam[0] / 16, y - self.cam[1] / 16, z - self.cam[2] / 16
        X = dx * ca - dz * sa
        Z1 = dx * sa + dz * ca
        Y = dy * cq - Z1 * sq
        Z = dy * sq + Z1 * cq
        if Z < 1.0:
            return None
        return int(cx + FOCAL * X / Z), int(cy - FOCAL * Y / Z), Z

    def draw_shutter(self, fb):
        # two plates closing on the horizon
        k = self.shutter
        h = int((BOTTOM - TOP + 1) * 0.5 * k)
        if h <= 0:
            return
        plate, edge = self.i_plate
        V.rect(fb, CLIP, 0, TOP, 128, h, plate)
        V.rect(fb, CLIP, 0, BOTTOM - h + 1, 128, h, plate)
        V.line(fb, CLIP, 0, TOP + h - 1, 127, TOP + h - 1, edge)
        V.line(fb, CLIP, 0, BOTTOM - h + 1, 127, BOTTOM - h + 1, edge)

    def draw_cracks(self, fb, dt):
        for c in self.cracks:
            if c[3] > 0:
                c[3] -= dt
            V.lines(fb, CLIP, c[0][0 if c[3] > 0 else 1], c[1], c[2])

    def crack(self, bearing, big=False):
        # a star of cracks in the glass, on the side the blow came from
        x = int(WX + math.sin(bearing) * 38 + random.uniform(-14, 14))
        y = int(WY - math.cos(bearing) * 22 + random.uniform(-14, 14))
        x = max(14, min(113, x))
        y = max(TOP + 10, min(BOTTOM - 10, y))
        if len(self.cracks) >= MAX_CRACKS:
            self.cracks.pop(0)  # the oldest goes
        shape = self.crack_shapes[random.randrange(6, 8) if big else random.randrange(6)]
        self.cracks.append([shape, x, y, 0.25])

    # ---------------------------------------------------------------- effects
    def events(self, g):
        for e in g.events:
            kind = e[0]
            if kind == "fire":
                self.muzzle = 0.12
                self.spray(e[1], G.GUN_Y, e[2], 6, rgb(ROUND), 6.0, 250)
            elif kind == "efire":
                self.spray(e[2], e[3], e[4], 5, self.hot_rgb, 5.0, 300)
            elif kind == "kill":
                self.kill(e)
            elif kind == "hit":
                self.spray(e[1], e[2], e[3], 14, rgb(WHITE), 9.0, 500)
            elif kind == "rico":
                self.spray(e[1], e[2], e[3], 12, rgb((255, 250, 170)), 12.0, 450)
                self.blasts.append([e[1], e[3], 0.3, 4.0, 0.3, WHITE])
            elif kind == "puff":
                self.spray(e[1], e[2], e[3], 10, self.hot_rgb, 6.0, 500)
            elif kind == "boom":
                self.spray(e[1], 0.3, e[2], 22, self.hot_rgb, 9.0, 800, up=8.0)
                self.spray(e[1], 0.2, e[2], 10, rgb(self.pal["ground"]), 5.0, 900, up=6.0)
                self.blasts.append([e[1], e[2], 0.5, 9.0, 0.45, self.pal["hot"]])
                d2 = (e[1] - g.px) ** 2 + (e[2] - g.pz) ** 2
                if d2 < 100:
                    self.shake = max(self.shake, 0.2)
            elif kind == "burst":
                self.spray(e[1], e[2], e[3], 26, rgb(WHITE), 10.0, 700)
                self.spray(e[1], e[2], e[3], 12, self.hot_rgb, 7.0, 800)
                self.blasts.append([e[1], e[3], 0.4, 8.0, 0.4, WHITE])
            elif kind == "land":
                self.blasts.append([e[1], e[2], 1.2, 5.0, 0.35, self.pal["ground"]])
            elif kind == "spawn":
                self.beams.append([e[2], e[3], 1.4])
            elif kind == "hurt":
                self.shake = 0.45
                self.red = 0.3
                self.crack(e[2])
                idx = int(e[2] / TAU * 128) & 127
                self.blink_list.append([idx, 0.8])
            elif kind == "dead":
                self.shake = 0.9
                self.red = 0.6
                for _ in range(2):
                    self.crack(random.uniform(-3, 3), big=True)
            elif kind == "pip":
                self.pip_flash = 0.8
        g.events = []

    def spray(self, x, y, z, n, col, speed, life, up=3.0):
        # sparks are let out SPRAY_EACH a frame, so a blast doesn't make one slow frame
        self.motes_due.append([x, y, z, n, col, speed, life, up])

    def emit(self, x, y, z, n, col, speed, life, up):
        ps = self.motes
        for _ in range(n):
            k = ps[0]
            if k >= MAX_MOTES:
                return
            b = 1 + k * 8
            a = random.random() * TAU
            v = random.uniform(0.3, 1.0) * speed
            ps[b] = int(x * 16)
            ps[b + 1] = int(y * 16)
            ps[b + 2] = int(z * 16)
            ps[b + 3] = int(math.sin(a) * v * 16)
            ps[b + 4] = int(random.uniform(0.2, 1.0) * up * 16)
            ps[b + 5] = int(math.cos(a) * v * 16)
            ps[b + 6] = int(life * random.uniform(0.6, 1.2))
            ps[b + 7] = col
            ps[0] = k + 1

    def kill(self, e):
        kind, x, y, z, h, vx, vz = e[1], e[2], e[3], e[4], e[5], e[6], e[7]
        fam = FOE_FAMILY[kind]
        col = self.foe_rgb[kind]
        self.spray(x, y + 1.0, z, 30, self.hot_rgb, 10.0, 900, up=9.0)
        self.spray(x, y + 1.0, z, 18, col, 8.0, 1100, up=7.0)
        self.spray(x, y + 1.0, z, 10, rgb(WHITE), 13.0, 500, up=6.0)
        self.blasts.append([x, z, 1.0, 12.0, 0.5, self.pal["hot"]])
        push = 0.08
        if kind == G.HEAVY:
            self.debris_piece(S.TURRET, x, y + 1.4, z, h, vx * push, 9.0, vz * push, fam, 3.0)
            parts = 3
        else:
            parts = 4
        for _ in range(parts):
            self.debris_piece(random.choice((S.PLATE, S.SHARD)), x, y + 1.0, z, random.random() * TAU,
                              vx * push + random.uniform(-5, 5), random.uniform(4.0, 9.0),
                              vz * push + random.uniform(-5, 5), fam, random.uniform(1.6, 2.6))

    def debris_piece(self, model, x, y, z, h, vx, vy, vz, fam, life):
        if len(self.debris) >= MAX_DEBRIS:
            self.debris.pop(0)
        self.debris.append([model, x, y, z, vx, vy, vz, h * BRAD, 0.0, 0.0,
                            random.uniform(-500, 500), random.uniform(-700, 700), random.uniform(-600, 600),
                            life, fam, life])

    # -------------------------------------------------------------------- HUD
    def hud(self, fb, g):
        p = self.pal
        hud = p["hud"]
        if self.pip_flash > 0:
            self.pip_flash -= 0.033
        flash = self.pip_flash > 0 and int(self.t * 10) & 1
        low = g.pips == 1 and int(self.t * 4) & 1
        key = (g.pips, flash, low, g.battle, g.kills)
        if key != self.panel_key:
            # the pips, rank and kill tally only change now and then: they're drawn
            # into the frame picture, which mask() copies every frame
            self.panel_key = key
            img = self.frame
            V.copy(img, PANEL * 128, self.panel_base, len(self.panel_base))
            lit = self.ink(hud)
            for i in range(g.pips):
                c = lit
                if i == g.pips - 1 and flash:
                    c = self.i_white
                if low:
                    c = self.i_red
                V.sprite(img, PIP, 5 + i * 7, 112, c)
            # rank: a chevron for each battle won, a star for each ten
            won = g.battle - 1
            stars, chevrons = divmod(won, 10)
            x = 122
            gold = self.ink((255, 215, 90))
            for i in range(min(stars, 3)):
                V.sprite(img, STAR, x - 4, 112, gold)
                x -= 7
            for i in range(chevrons):
                V.sprite(img, CHEVRON, x - 4, 113 + (i & 1), self.ink(hud, 0.85))
                x -= 5 if i & 1 else 4
            # kills: a medal for each ten, a little tank for each other one
            tens, ones = divmod(g.kills, 10)
            x = 5
            for i in range(min(tens, 8)):
                V.sprite(img, MEDAL, x, 122, gold)
                x += 7
            tank = self.ink(hud, 0.9)
            for i in range(ones):
                if x > 116:
                    break
                V.sprite(img, TANK, x, 122, tank)
                x += 9
        # the reload bar
        if g.state == G.FIGHT or g.state == G.ARRIVE:
            k = 1.0 - max(0.0, g.reload_t) / G.RELOAD
            w = int(28 * max(0.0, min(1.0, k)))
            if w >= 28:
                V.rect(fb, V.SCREEN, 50, 113, 28, 4, self.i_ready)
            elif w > 0:
                V.rect(fb, V.SCREEN, 50, 113, w, 4, self.i_loading)
        self.sensor(fb, g)

    def sensor(self, fb, g):
        # the ring of dots round the visor: enemies light the dot at their bearing,
        # brighter and bigger the closer they are; shots coming in are white flecks
        if g.state not in (G.FIGHT, G.ARRIVE, G.DYING):
            return
        px, pz, ph = g.px, g.pz, g.ph
        rim = S.RIM
        blink = int(self.t * 6) & 1
        bl = self.blip
        bl[0] = 0

        def add(x, y, size, ink):
            n = bl[0]
            if n < 24:
                k = 1 + n * 5
                bl[k], bl[k + 1], bl[k + 2], bl[k + 3], bl[k + 4] = x, y, size, size, ink
                bl[0] = n + 1
        for f in g.foes:
            dx, dz = f.x - px, f.z - pz
            b = math.atan2(dx, dz) - ph
            idx = int(b * (128 / TAU) + 0.5) & 127
            x, y = rim[idx * 2], rim[idx * 2 + 1]
            d = dx * dx + dz * dz
            c = self.foe_rgb[f.kind]
            if f.aiming and blink:
                c = rgb(RED)
            if d < 400:
                ink, size = c, 2
            elif d < 2025:
                ink, size = c, 1
            else:
                ink, size = ((c & 0xFF) >> 1) | (((c >> 8) & 0xFF) >> 1 << 8) | (((c >> 16) & 0xFF) >> 1 << 16), 1
            ink = ink | -16777216
            add(x - (size >> 1), y - (size >> 1), size, ink)
        fleck = self.i_fleck
        for sh in g.shots:
            if sh.team == G.PLAYER:
                continue
            dx, dz = sh.x - px, sh.z - pz
            if dx * dx + dz * dz > 1600:
                continue
            idx = int((math.atan2(dx, dz) - ph) * (128 / TAU) + 0.5) & 127
            add(rim[idx * 2], rim[idx * 2 + 1], 1, fleck)
        if self.blink_list:
            keep = []
            for b in self.blink_list:
                b[1] -= 0.033
                if b[1] > 0:
                    keep.append(b)
                    if int(b[1] * 10) & 1:
                        for j in (-1, 0, 1):
                            i = (b[0] + j) & 127
                            add(rim[i * 2], rim[i * 2 + 1], 1, self.i_red)
            self.blink_list = keep
        V.blips(fb, bl)

    # -------------------------------------------------------------- after a game
    def ladder(self, fb, history, t, length):
        # a bar for each recent game's kills over a slowly turning skyline, the newest
        # rising, the best capped with a little tank
        if self.pal is None:
            self.use_palette(PALETTES[0])
        if self.glow:
            V.fade(fb, WIN_START, WIN_N, 96)
        else:
            V.fill(fb, WIN_START, WIN_N, -16777216)
        cam = self.cam
        cam[3] = int(t * 20)
        cam[4] = 0
        cam[6], cam[7] = CX, 92
        V.sky(fb, self.sky["horizon"], cam, V.TRIG, 0)
        V.sky(fb, self.sky["line"], cam, V.TRIG, 0)
        cam[7] = CY
        p = self.pal
        if history:
            shown = history[-10:]
            best = max(k for b, k in history)
            top = max(10, best)
            w = 112 // max(len(shown), 5)
            bw = max(3, w - 3)
            x0 = 64 - (w * len(shown)) // 2
            grow = min(1.0, t / (length * 0.45))
            base = 100
            for i, (battles, kills) in enumerate(shown):
                last = i == len(shown) - 1
                h = int(80 * kills / top * (grow if last else 1.0))
                x = x0 + i * w + (w - bw) // 2
                c = self.ink(p["hud"] if last else p["obstacle"], 1.0 if last else 0.7)
                y = base - h
                V.line(fb, CLIP, x, base, x, y, c)
                V.line(fb, CLIP, x + bw - 1, base, x + bw - 1, y, c)
                V.line(fb, CLIP, x, y, x + bw - 1, y, c)
                if last:
                    hatch = self.ink(p["hud"], 0.4)
                    for yy in range(base - 2, y, -3):
                        V.line(fb, CLIP, x + 1, yy, x + bw - 2, yy, hatch)
                # battles reached: a dot each under the bar, up to its width
                dots = self.ink(p["near"], 0.8)
                for j in range(min(battles, 2 * bw)):
                    V.rect(fb, CLIP, x + (j % bw), base + 2 + 2 * (j // bw), 1, 1, dots)
                if kills == best and (not last or grow >= 1.0):
                    V.sprite(fb, TANK, x + bw // 2 - 3, y - 6, self.ink(WHITE, 0.9))
        V.mask(fb, self.frame, self.spans, 0, 127)


OB_MODEL = {}
FOE_MODEL = ()


def tables():
    global FOE_MODEL
    OB_MODEL.update({G.CRYSTAL: S.CRYSTAL, G.PYLON: S.PYLON, G.WRECK: S.WRECK, G.BLOCK: S.BLOCK,
                     G.HULK: S.HULL})
    FOE_MODEL = (S.HEAVY, S.SKIMMER, S.WALKER, S.DRONE)
