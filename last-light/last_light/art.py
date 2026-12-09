# Last Light's look, no words anywhere. the sky, the town, its lit windows, the quay and
# the sea's reflection are painted once into a background picture (and again only where
# something changes); each frame copies that, ripples the sea, and adds everything that
# moves as glowing lines, rings and sparks on top
import math
import random
from array import array

V = None  # vec.py
G = None  # game.py
T = None  # town.py

MAX_SPARKS = 260
MAX_SMOKE = 90
STARS = 42
FRAME = 128 * 128 * 4

# colours, r g b
FLARE = (130, 255, 210)
BLOOM = (150, 255, 230)
FLASH = (255, 255, 240)
CHAIN = ((255, 205, 90), (255, 140, 50), (255, 90, 130), (190, 120, 255))
KIND = (
    (255, 140, 40),  # fragment: an orange ember
    (230, 100, 255),  # splitter: violet
    (255, 80, 30),  # heavy: deep red
    (170, 220, 255),  # streak: ice blue
    (255, 100, 60),  # glider
    (255, 180, 70),  # ember
)
HEAD = (255, 245, 210)
LAMP = (255, 232, 160)
SMOKE = (84, 84, 96)
WARM = ((255, 196, 90), (255, 170, 70), (255, 214, 120), (240, 150, 60), (255, 225, 160))
DOT_FLARE = (120, 255, 200)
DOT_WINDOW = (255, 190, 80)
RED_LIGHT = (255, 40, 30)

# each wave's sky, at the horizon (it darkens to black overhead); a family per setting
SKIES = {
    "night": ((10, 14, 58), (2, 30, 60), (20, 10, 62), (0, 36, 48), (26, 20, 74), (6, 24, 70)),
    "dusk": ((60, 12, 48), (74, 18, 26), (46, 10, 62), (78, 32, 14), (44, 8, 36), (66, 24, 58)),
    "aurora": ((0, 54, 36), (0, 42, 58), (30, 12, 66), (0, 62, 26), (36, 10, 56), (0, 50, 50)),
}
SKIES["mixed"] = tuple(SKIES[f][i] for i in range(6) for f in ("night", "dusk", "aurora"))

# sideways shifts for the sea's rows, round a loop of 64
RIPPLE = array("i", [int(round(1.2 * math.sin(i * 6.2832 / 64) + 0.45 * math.sin(i * 6.2832 * 3 / 64)))
                     for i in range(64)])


C_KIND = C_HEAD = C_FLASH = C_FLARE = C_LAMP = C_RED = C_BLOOM = C_CHAIN = None
RAMP = HAZE = MOON = C_WINDOW = None
# 32 directions round a circle (x, y, x256), for sparks
DIRS = array("i", [int(256 * f(i * 6.2832 / 32)) for i in range(32) for f in (math.cos, math.sin)])
# a lighthouse beam round a loop of 64 steps: its length, side (+1/-1), brightness, tilt,
# and whether it's facing this way (the lamp flares)
BEAM = []
for _i in range(64):
    _a = _i * 6.2832 / 64
    _c = math.cos(_a)
    _s = math.sin(_a)
    BEAM.append((int(6 + 22 * abs(_c)), 1 if _c > 0 else -1, int(60 + 120 * abs(_c)), int(_s * 2),
                 4 if _s > 0.85 else 2))
BEAM = tuple(BEAM)


def setup(vec, game, town):
    # also works out the glow colours once, as the helpers take them
    global V, G, T, C_KIND, C_HEAD, C_FLASH, C_FLARE, C_LAMP, C_RED, C_BLOOM, C_CHAIN
    V, G, T = vec, game, town
    C_KIND = tuple(rgb(c) for c in KIND)
    C_HEAD = rgb(HEAD)
    C_FLASH = rgb(FLASH)
    C_FLARE = rgb(FLARE)
    C_LAMP = rgb(LAMP)
    C_RED = rgb(RED_LIGHT)
    C_BLOOM = rgb(BLOOM)
    C_CHAIN = tuple(rgb(c) for c in CHAIN)
    global RAMP, HAZE, MOON, C_WINDOW
    C_WINDOW = rgb(DOT_WINDOW)
    RAMP = array("i", [int(256 * (y / T.QUAY) ** 1.35) for y in range(128)])
    HAZE = array("i", [int(14 * (y / T.QUAY) ** 8.1) for y in range(128)])  # town light low down
    MOON = []
    for dy in range(-4, 5):
        for dx in range(-4, 5):
            d = dx * dx + dy * dy
            e = (dx - 2) ** 2 + (dy + 1) ** 2
            if d <= 17 and e > 12:
                k = 0.55 if d > 12 else 0.8
                MOON.append((dx, dy, V.ink(220 * k, 215 * k, 170 * k)))


def rgb(c, k=1.0):
    return V.rgb(c[0] * k, c[1] * k, c[2] * k)


class Sky:
    # what one background picture was painted with
    def __init__(self):
        self.rows = array("i", [0] * 128)  # an ink for each row of the sky
        self.moon = array("i", [0] * (1 + 3 * len(MOON)))  # its pixels, see vec.pixels()
        self.tint = 0  # the sea's own colour (rgb)
        self.hor = (0, 0, 0)

    def set(self, hor, wave):
        rows = self.rows
        hr, hg, hb = hor
        for y in range(T.QUAY):
            f = RAMP[y]
            w = HAZE[y]
            r = (hr * f >> 8) + w
            gg = (hg * f >> 8) + (w >> 1)
            bb = hb * f >> 8
            rows[y] = (r | (gg << 8) | (bb << 16)) - 16777216  # with alpha 255, signed
        mx = 18 + (wave * 37) % 92
        my = 9 + (wave * 13) % 16
        if wave <= 0:
            mx = my = -20
        m = self.moon
        m[0] = len(MOON)
        for i, (dx, dy, c) in enumerate(MOON):
            m[1 + i * 3] = mx + dx
            m[2 + i * 3] = my + dy
            m[3 + i * 3] = c
        self.tint = V.rgb(hr * 0.25, hg * 0.3 + 3, hb * 0.4 + 8)
        self.hor = hor


class Art:
    def __init__(self, glow=True, skies="mixed"):
        self.glow = glow
        self.skies = SKIES.get(skies, SKIES["mixed"])
        self.inks = {}
        self.bg = bytearray(FRAME)
        self.bg2 = bytearray(FRAME)
        self.sky = Sky()
        self.sky2 = Sky()
        self.sparks = array("i", [0] * (1 + 6 * MAX_SPARKS))  # see vec.sparks()
        self.smoke = array("i", [0] * (1 + 6 * MAX_SMOKE))
        self.stars = array("i", [0] * (1 + 4 * STARS))  # see vec.stars()
        self.stars[0] = STARS
        for i in range(STARS):
            b = 1 + i * 4
            self.stars[b] = random.randrange(1, 127)
            self.stars[b + 1] = random.randrange(1, 70)
            v = random.randrange(70, 190)
            self.stars[b + 2] = V.rgb(v, v, min(255, v + 30))
            self.stars[b + 3] = random.randrange(2, 9)
        self.win_lit = []
        self.win_dark = []
        for b in range(T.COUNT):
            lit = array("i", [0] * (1 + 3 * len(T.WINDOWS[b])))
            dark = array("i", [0] * (1 + 3 * len(T.WINDOWS[b])))
            lit[0] = dark[0] = len(T.WINDOWS[b])
            for i, (x, y) in enumerate(T.WINDOWS[b]):
                c = WARM[(x * 7 + y * 3 + b) % len(WARM)]
                k = 0.75 + 0.25 * ((x * 5 + y * 11) % 4) / 3
                lit[1 + i * 3] = dark[1 + i * 3] = x
                lit[2 + i * 3] = dark[2 + i * 3] = y
                lit[3 + i * 3] = V.ink(c[0] * k, c[1] * k, c[2] * k)
                ember = (x * 13 + y * 7 + b * 5) % 5 == 0
                dark[3 + i * 3] = V.ink(70, 18, 6) if ember else V.ink(6, 4, 6)
            self.win_lit.append(lit)
            self.win_dark.append(dark)
        self.painted = [None] * T.COUNT  # each building as last painted (lit or not)
        self.changes = -1  # the game's count of lights going out and coming on, when looked
        self.shapes = [self.shape(b) for b in range(T.COUNT)]
        self.house = [self.lighthouse(k) for k in range(3)]
        self.walls = ((V.ink(20, 22, 40), V.ink(36, 38, 64)), (V.ink(24, 17, 20), V.ink(44, 24, 22)))
        self.quay = (V.ink(30, 28, 36), V.ink(16, 14, 22))
        self.spires = []  # where the red lights are: building, x, y
        for b in range(T.COUNT):
            bx, w, h, roof = T.BUILDINGS[b]
            if roof == T.SPIRE:
                x = bx + (w - 1) // 2
                self.spires.append((b, x, T.roof_at(b, x) - 1))
        self.pips = array("i", [0] * (1 + 3 * (3 * G.FLARES + 40)))
        self.pip_key = None
        self.wave_pips = array("i", [0] * (1 + 3 * 80))
        self.wave_key = None
        self.wave_seen = None
        self.paint_step = -1  # painting the next wave's sky: 0, 1, then the wipe
        self.wipe = -1.0
        self.shake = 0.0
        self.t = 0.0
        self.lamp_flash = [0.0, 0.0, 0.0]
        self.smoke_t = [0.0] * (T.COUNT + 3)
        self.tally_windows = []
        self.over_lamps = [0, 1, 2]
        self.lamp_out = [False, False, False]
        self.ladder_ready = False
        self.flash = 0.0

    def ink(self, c, k=1.0):
        k = int(k * 16 + 0.5)
        key = (c, k)
        v = self.inks.get(key)
        if v is None:
            if len(self.inks) > 400:
                self.inks.clear()
            v = V.ink(c[0] * k / 16, c[1] * k / 16, c[2] * k / 16)
            self.inks[key] = v
        return v

    # ------------------------------------------------------------ painting
    def paint(self, buf, sky, x0, x1, lit, part=3):
        # the background between columns x0 and x1: part 1 the sky, part 2 the town and
        # the sea, 3 both
        x0 = 0 if x0 < 0 else x0
        x1 = 128 if x1 > 128 else x1
        if x0 >= x1:
            return
        if part & 1:
            V.sky(buf, x0, x1, 0, T.QUAY, sky.rows)
            V.pixels(buf, V.params, sky.moon)
        if part & 2:
            for b in range(T.COUNT):
                bx, w, h, roof = T.BUILDINGS[b]
                if bx + w >= x0 and bx < x1:
                    self.paint_building(buf, b, lit[b], x0, x1)
            for k in range(3):
                if T.BEACONS[k] + 6 >= x0 and T.BEACONS[k] - 6 < x1:
                    for x, y, w, h, c in self.house[k]:
                        V.rect(buf, x, y, w, h, c, x0, x1)
            V.rect(buf, x0, T.QUAY, x1 - x0, 1, self.quay[0], x0, x1)
            V.rect(buf, x0, T.QUAY + 1, x1 - x0, 1, self.quay[1], x0, x1)
            V.reflect(buf, x0, x1, T.SEA, 128 - T.SEA, T.QUAY - 1, sky.tint, 120)

    def paint_building(self, buf, b, lit, x0, x1):
        body, edge = self.walls[0 if lit else 1]
        for x, y, w, h, e in self.shapes[b]:
            V.rect(buf, x, y, w, h, edge if e else body, x0, x1)
        V.pixels(buf, V.params, self.win_lit[b] if lit else self.win_dark[b])
        self.painted[b] = lit

    def shape(self, b):
        # a building as rectangles: (x, y, w, h, edge?) for its roof, body and lit edge
        bx, w, h, roof = T.BUILDINGS[b]
        top = T.QUAY - h
        out = []
        for x in range(bx, bx + w):
            r = T.roof_at(b, x)
            if r < top:
                out.append((x, r, 1, top - r, 1 if roof != T.FLAT or x == bx else 0))
        out.append((bx, top, w, h, 0))
        out.append((bx, top, 1, h, 1))
        return out

    def lighthouse(self, k):
        # a lighthouse as rectangles: (x, y, w, h, ink)
        cx = T.BEACONS[k]
        white = V.ink(200, 200, 210)
        red = V.ink(200, 30, 40)
        rock = V.ink(22, 20, 28)
        out = [(cx - 5, T.QUAY - 2, 11, 4, rock), (cx - 4, T.QUAY - 3, 9, 1, rock)]
        for y in range(T.LAMP_Y + 3, T.QUAY - 3):
            hw = 1 + (y - T.LAMP_Y - 3) // 7
            out.append((cx - hw, y, 2 * hw + 1, 1, red if ((y - T.LAMP_Y - 3) // 3) & 1 else white))
        out.append((cx - 2, T.LAMP_Y + 2, 5, 1, V.ink(60, 60, 72)))  # the gallery
        out.append((cx - 1, T.LAMP_Y - 1, 3, 3, V.ink(60, 50, 30)))  # the lamp room
        out.append((cx - 1, T.LAMP_Y - 2, 3, 1, red))  # its cap
        out.append((cx, T.LAMP_Y - 3, 1, 1, red))
        return out

    def repaint(self, b):
        # a building changed: just its columns
        bx, w, h, roof = T.BUILDINGS[b]
        self.paint(self.bg, self.sky, bx - 1, bx + w + 1, self.lit_now)

    # ---------------------------------------------------------------- frame
    def draw(self, fb, g, dt):
        self.t += dt
        self.lit_now = g.lit
        if self.wave_seen != g.wave:
            self.wave_seen = g.wave
            self.paint_step = 0
            self.over_lamps = sorted((0, 1, 2), key=lambda k: random.random())
            self.lamp_out = [False, False, False]
        self.events(g)
        if self.paint_step < 0 and self.wipe < 0 and self.changes != g.changes:
            # (while the next wave's picture is on its way it's painted as things are)
            self.changes = g.changes
            for b in range(T.COUNT):
                if self.painted[b] is not None and self.painted[b] != g.lit[b]:
                    self.repaint(b)
        # the shake: everything moving drawn a row up or down
        p = V.params
        oy = 0
        if self.shake > 0:
            self.shake -= dt
            oy = 1 if int(self.t * 40) & 1 else -1
        p[20] = oy
        self.backdrop(fb, oy, dt)
        st = g.state
        V.stars(fb, p, self.stars, int(self.t * 60))
        self.draw_lamps(fb, g, dt)
        self.draw_spires(fb, g)
        self.puff(g, dt)
        V.smoke(fb, p, self.smoke, int(dt * 1000))
        for t in g.threats:
            self.draw_threat(fb, t)
        for f in g.flares:
            self.draw_flare(fb, f)
        for b in g.blooms:
            self.draw_bloom(fb, b)
        V.sparks(fb, p, self.sparks, int(dt * 1000), 244, 6)
        self.hud(fb, g)
        if st == G.TALLY:
            self.draw_tally(fb, g)
        elif st == G.LOST:
            k = (g.state_t - (G.LOST_TIME - 1.3)) / 1.3
            if k > 0:
                V.fade(fb, 128 * 128, int(256 * (1.0 - min(1.0, k))))
        elif st == G.OVER:
            V.fade(fb, 128 * 128, 0)
        p[20] = 0

    def backdrop(self, fb, oy, dt):
        # the painted background, the next wave's sky wiped up over it from the
        # horizon, and the sea's ripple
        if self.paint_step == 0:
            self.sky2.set(self.skies[(self.wave_seen - 1) % len(self.skies)], self.wave_seen)
            self.paint(self.bg2, self.sky2, 0, 128, self.lit_now, 1)
            self.paint_step = 1
        elif self.paint_step == 1:
            self.paint(self.bg2, self.sky2, 0, 128, self.lit_now, 2)
            self.paint_step = -1
            self.wipe = 0.0
        scr = memoryview(fb)
        bg = self.bg
        sea = bg
        if self.wipe >= 0:
            self.wipe += dt
            k = self.wipe / 1.1
            if k >= 1.0:
                self.bg, self.bg2 = self.bg2, self.bg
                self.sky, self.sky2 = self.sky2, self.sky
                self.wipe = -1.0
                bg = sea = self.bg
            else:
                y = int(T.SEA * (1.0 - k * k))
                cut = y * 512
                scr[:cut] = memoryview(bg)[:cut]
                scr[cut:] = memoryview(self.bg2)[cut:]
                # the line where the new sky meets the old glows
                V.streak(fb, V.params, 0, y, 127, y, rgb(self.sky2.hor, 2.0), 90, 90)
                sea = self.bg2
                bg = None
        if bg is not None:
            if oy == 0:
                scr[:] = bg
            elif oy > 0:
                scr[512:] = memoryview(bg)[:FRAME - 512]
            else:
                scr[:FRAME - 512] = memoryview(bg)[512:]
        V.ripple(fb, sea, V.params, T.SEA, 128, int(self.t * 24), RIPPLE)

    # -------------------------------------------------------------- moving
    def draw_threat(self, fb, t):
        p = V.params
        x = int(t.x + 0.5)
        y = int(t.y + 0.5)
        kind = t.kind
        col = C_KIND[kind]
        if kind == G.GLIDER:
            self.draw_glider(fb, t, x, y)
            return
        if kind == G.STREAK:
            L = 30 if self.glow else 9
        elif kind == G.EMBER:
            L = 8 if self.glow else 3
        elif kind == G.HEAVY:
            L = 22 if self.glow else 6
        else:
            L = 20 if self.glow else 6
        gone = math.sqrt((t.x - t.ox) ** 2 + (t.y - t.oy) ** 2)
        if gone < L:
            L = gone
        tx = int(t.x - t.ux * L + 0.5)
        ty = int(t.y - t.uy * L + 0.5)
        V.streak(fb, p, tx, ty, x, y, col, 0, 230)
        if kind == G.HEAVY:
            # a big hot rock: a second trail beside the first, and a glowing head that
            # shows white once it's cracked
            V.streak(fb, p, tx + 1, ty, x + 1, y, col, 0, 140)
            hot = t.hp < 2
            V.glow(fb, p, x, y, 2, C_FLASH if hot and int(self.t * 12) & 1 else col, 230)
            if hot and random.random() < 0.5:
                self.spark(t.x, t.y, C_KIND[G.FRAGMENT], 1, 12, 400)
        elif kind == G.SPLITTER:
            # throbs faster as it nears the point where it breaks
            near = (t.split_y - t.y) / 30.0
            rate = 8 if near > 1 else 8 + int((1.0 - max(0.0, near)) * 20)
            on = int(self.t * rate) & 1
            V.glow(fb, p, x, y, 2 if on else 1, col, 255)
        else:
            if self.glow:
                V.glow(fb, p, x, y, 1, col, 200)
        V.streak(fb, p, x - int(t.ux * 1.5), y - int(t.uy * 1.5), x, y, C_HEAD, 150, 255)

    def draw_glider(self, fb, t, x, y):
        # a burning kite: two wings beating, a glow, and sparks falling off it
        p = V.params
        d = 1 if t.vx > 0 else -1
        flap = int(2.2 * math.sin(t.age * 9.0))
        c = self.ink(KIND[G.GLIDER])
        tip = self.ink(HEAD)
        V.line(fb, p, x - 4 * d, y - flap, x, y + 1, c)
        V.line(fb, p, x - 4 * d, y + 2 + flap // 2, x, y + 1, c)
        V.line(fb, p, x, y + 1, x + 2 * d, y, c)
        V.line(fb, p, x - 5 * d, y - flap - 1, x - 4 * d, y - flap, tip)
        V.glow(fb, p, x, y, 3, C_KIND[G.GLIDER], 120)
        if random.random() < 0.6:
            self.spark(t.x - 3 * d, t.y + 1, C_KIND[G.EMBER], 1, 10, 500)

    def draw_flare(self, fb, f):
        p = V.params
        x = int(f.x + 0.5)
        y = int(f.y + 0.5)
        dx = f.x - f.x0
        dy = f.y - f.y0
        d = math.sqrt(dx * dx + dy * dy) or 1.0
        L = 34.0 if self.glow else 7.0
        if d < L:
            L = d
        V.streak(fb, p, int(f.x - dx / d * L + 0.5), int(f.y - dy / d * L + 0.5), x, y, C_FLARE, 0, 220)
        V.streak(fb, p, x, y - 1, x, y + 1, C_FLASH, 220, 220)
        if self.glow:
            V.glow(fb, p, x, y, 2, C_FLARE, 160)
            if random.random() < 0.7:
                self.spark(f.x, f.y, C_FLARE, 1, 14, 380)

    def draw_bloom(self, fb, b):
        p = V.params
        x = int(b.x + 0.5)
        y = int(b.y + 0.5)
        c = C_BLOOM if b.depth == 0 else C_CHAIN[min(3, b.depth - 1)]
        r = int(b.r + 0.5)
        a = b.age
        if b.live:
            if a < 0.07:
                V.glow(fb, p, x, y, 3 + int(b.R * 0.3), C_FLASH, 255)
            V.ring(fb, p, x, y, r, c, 255)
            if r > 3:
                V.ring(fb, p, x, y, r - 2, c, 110)
            if self.glow and r > 2:
                V.glow(fb, p, x, y, r, c, 70)
        else:
            k = 1.0 - (a - b.grow - b.hold) / G.FADE
            if k <= 0:
                return
            V.ring(fb, p, x, y, r, c, int(220 * k))
            if self.glow:
                V.ring(fb, p, x, y, int(r * 0.6), c, int(110 * k))
                V.glow(fb, p, x, y, int(b.R), c, int(50 * k))

    def draw_lamps(self, fb, g, dt):
        # each lighthouse lamp glows and sweeps a beam; a launch makes it flare
        p = V.params
        out = g.state in (G.LOST, G.OVER)
        phase = int(self.t * 16.3)  # (a turn every 4 s)
        for k in range(3):
            if self.lamp_flash[k] > 0:
                self.lamp_flash[k] -= dt
            lit = g.beacon_lit[k]
            if out:
                # the lights going out one by one at the end
                order = self.over_lamps.index(k)
                if g.state == G.OVER or g.state_t > 0.9 + 0.75 * order:
                    if not self.lamp_out[k]:
                        self.lamp_out[k] = True
                        if lit:
                            self.spark(T.BEACONS[k], T.LAMP_Y, C_LAMP, 14, 35, 800)
                            self.puff_at(T.BEACONS[k], T.LAMP_Y - 2)
                    continue
            if not lit:
                continue
            bx = T.BEACONS[k]
            ly = T.LAMP_Y
            L, d, kb, tilt, r = BEAM[(phase + k * 21) & 63]
            V.streak(fb, p, bx + d * L, ly + tilt, bx + d, ly, C_LAMP, 0, kb)
            fl = self.lamp_flash[k]
            if fl > 0:
                V.glow(fb, p, bx, ly, 3 + int(fl * 10), C_FLARE, 255)
            V.glow(fb, p, bx, ly, r, C_LAMP, 230)
            # its light on the water
            V.streak(fb, p, bx, T.SEA + 1, bx, T.SEA + 7 + tilt, C_LAMP, 90, 0)

    def draw_spires(self, fb, g):
        # red lights on the two spires, blinking
        if int(self.t * 1.5) & 1:
            return
        p = V.params
        for b, x, y in self.spires:
            if g.lit[b]:
                V.glow(fb, p, x, y, 1, C_RED, 255)

    # ------------------------------------------------------------- effects
    def events(self, g):
        for e in g.events:
            kind = e[0]
            if kind == "launch":
                k = e[1]
                self.lamp_flash[k] = 0.25
                self.spark(T.BEACONS[k], T.LAUNCH_Y, C_FLARE, 6, 30, 400)
            elif kind == "bloom":
                self.spark(e[1], e[2], C_BLOOM, 10, 45, 500)
            elif kind == "kill":
                self.spark(e[2], e[3], C_KIND[e[1]], 12, 50, 700)
                self.spark(e[2], e[3], C_HEAD, 4, 30, 400)
            elif kind == "crack":
                self.spark(e[1], e[2], C_FLASH, 10, 40, 500)
            elif kind == "split":
                self.spark(e[1], e[2], C_KIND[G.SPLITTER], 14, 40, 600)
            elif kind == "drop":
                self.spark(e[1], e[2], C_KIND[G.EMBER], 4, 20, 400)
            elif kind == "thud":
                self.spark(e[1], e[2] - 1, C_KIND[e[3]], 8, 35, 500)
            elif kind == "dark":
                b = e[1]
                self.spark(e[3], e[4], C_KIND[e[2]], 18, 55, 800)
                self.spark(e[3], e[4], C_FLASH, 8, 35, 500)
                self.shake = 0.3
                bx, w, h, roof = T.BUILDINGS[b]
                for _ in range(4):
                    self.puff_at(bx + random.uniform(0, w), T.QUAY - h - 1)
            elif kind == "doused":
                k = e[1]
                self.spark(T.BEACONS[k], T.LAMP_Y, C_LAMP, 16, 45, 700)
                self.shake = 0.25
            elif kind == "relight":
                b = e[1]
                bx, w, h, roof = T.BUILDINGS[b]
                for _ in range(3):
                    self.spark(bx + w / 2, T.QUAY - h / 2, C_WINDOW, 6, 40, 700)
            elif kind == "tally":
                self.tally_windows = []
                for b in range(T.COUNT):
                    if g.lit[b]:
                        self.tally_windows.extend(T.WINDOWS[b])
        g.events = []

    def spark(self, x, y, col, n, speed, life):
        # n sparks flying out from (x, y) in colour col (rgb), at up to speed px a
        # second, lasting up to life ms; all whole numbers, from tables, for speed
        sp = self.sparks
        k = sp[0]
        if k + n > MAX_SPARKS:
            n = MAX_SPARKS - k
        x = int(x * 16)
        y = int(y * 16)
        half = life >> 1
        bits = random.getrandbits
        for _ in range(n):
            r = bits(16)
            d = (r & 31) << 1
            v = (40 + ((r >> 5) & 7) * 31) * speed >> 4  # 0.3..1 of speed, x16
            b = 1 + k * 6
            sp[b] = x
            sp[b + 1] = y
            sp[b + 2] = DIRS[d] * v >> 8
            sp[b + 3] = DIRS[d + 1] * v >> 8
            sp[b + 4] = half + ((r >> 8) * half >> 8)
            sp[b + 5] = col
            k += 1
        sp[0] = k

    def puff_at(self, x, y):
        sm = self.smoke
        k = sm[0]
        if k >= MAX_SMOKE:
            return
        b = 1 + k * 6
        sm[b] = int(x * 16)
        sm[b + 1] = int(y * 16)
        sm[b + 2] = random.randrange(24, 72)
        sm[b + 3] = -random.randrange(90, 160)
        sm[b + 4] = random.randrange(2000, 2800)
        sm[b + 5] = rgb(SMOKE, random.uniform(0.8, 1.2))
        sm[0] = k + 1

    def puff(self, g, dt):
        # dark buildings and doused lighthouses smoke
        st = self.smoke_t
        for b in range(T.COUNT):
            if g.lit[b]:
                continue
            st[b] -= dt
            if st[b] <= 0:
                st[b] = random.uniform(0.25, 0.45)
                bx, w, h, roof = T.BUILDINGS[b]
                self.puff_at(bx + random.uniform(0, w - 1), T.QUAY - h - 1)
        for k in range(3):
            if g.beacon_lit[k] or g.state in (G.INTRO, G.TALLY):
                continue
            st[T.COUNT + k] -= dt
            if st[T.COUNT + k] <= 0:
                st[T.COUNT + k] = random.uniform(0.3, 0.5)
                self.puff_at(T.BEACONS[k], T.LAMP_Y - 2)

    # ------------------------------------------------------------------ HUD
    def hud(self, fb, g):
        p = V.params
        # flares left: two rows of pips under each lighthouse, filling up as a wave
        # begins and flying off to the tally as it ends
        st = g.state
        shown = list(g.ammo)
        if st == G.INTRO:
            n = int(g.state_t / max(0.1, g.intro_time - 0.3) * G.FLARES + 0.5)
            shown = [min(G.FLARES, n)] * 3
        elif st == G.TALLY:
            counted = int((g.state_t - 0.5) * G.TALLY_RATE)
            for k in range(3):
                if not g.beacon_lit[k]:
                    continue
                take = max(0, min(shown[k], counted))
                shown[k] -= take
                counted -= take
        key = (tuple(shown), tuple(g.beacon_lit))
        if key != self.pip_key:
            self.pip_key = key
            pts = self.pips
            n = 0
            on = self.ink(DOT_FLARE)
            off = self.ink(DOT_FLARE, 0.12)
            doused = self.ink((255, 60, 40), 0.25)
            for k in range(3):
                bx = T.BEACONS[k]
                for i in range(G.FLARES):
                    b = 1 + n * 3
                    pts[b] = bx - 4 + 2 * (i % 5)
                    pts[b + 1] = 121 + 3 * (i // 5)
                    pts[b + 2] = (on if i < shown[k] else off) if g.beacon_lit[k] else doused
                    n += 1
            pts[0] = n
        V.pixels(fb, p, self.pips)
        # the wave: a gold block for every five, a dot for each one more, top left
        if self.wave_key != g.wave:
            self.wave_key = g.wave
            pts = self.wave_pips
            n = 0
            gold = self.ink((255, 200, 90), 0.85)
            dot = self.ink((200, 220, 255), 0.7)
            x = 2
            fives, ones = divmod(g.wave, 5)
            for i in range(min(fives, 16)):
                for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    b = 1 + n * 3
                    pts[b] = x + dx
                    pts[b + 1] = 2 + dy
                    pts[b + 2] = gold
                    n += 1
                x += 4
            for i in range(ones):
                b = 1 + n * 3
                pts[b] = x
                pts[b + 1] = 3
                pts[b + 2] = dot
                n += 1
                x += 2
            pts[0] = n
        V.pixels(fb, p, self.wave_pips)

    def draw_tally(self, fb, g):
        # the wave's tally: a dot for each flare left, then one for each lit window,
        # counted up in rows across the sky, the window being counted flashing
        p = V.params
        flares, windows = g.tally
        total = flares + windows
        k = g.state_t - 0.5
        if k < 0:
            return
        n = min(total, int(k * G.TALLY_RATE))
        fade = 1.0
        end = g.tally_time - 0.6
        if g.state_t > end:
            fade = max(0.0, 1.0 - (g.state_t - end) / 0.6)
        cols = 48
        x0 = 64 - cols
        y0 = 22
        if n > 0:
            V.dots(fb, p, x0, y0, cols, 0, min(n, flares), self.ink(DOT_FLARE, fade))
        if n > flares:
            V.dots(fb, p, x0, y0, cols, flares, n - flares, self.ink(DOT_WINDOW, fade))
        if 0 < n < total:
            i = n - 1
            V.glow(fb, p, x0 + (i % cols) * 2, y0 + (i // cols) * 3, 2, rgb(FLASH), 200)
            if n > flares:
                w = n - flares - 1
                if w < len(self.tally_windows):
                    wx, wy = self.tally_windows[w]
                    V.glow(fb, p, wx, wy, 2, rgb(FLASH), 255)

    # ---------------------------------------------------------- scoreboard
    def ladder(self, fb, history, t, length):
        # after a game: a tower for each recent game, as tall as the waves it lasted,
        # windows lit; the newest builds up floor by floor, the best wears a lamp
        p = V.params
        p[20] = 0
        if not self.ladder_ready:
            self.ladder_ready = True
            self.sky2.set((8, 10, 40), 0)
            self.paint(self.bg2, self.sky2, 0, 128, [False] * T.COUNT, 1)
            V.rect(self.bg2, 0, T.QUAY, 128, 1, V.ink(30, 28, 36), 0, 128)
            V.rect(self.bg2, 0, T.QUAY + 1, 128, 128 - T.QUAY - 1, V.ink(4, 6, 16), 0, 128)
        memoryview(fb)[:] = self.bg2
        V.stars(fb, p, self.stars, int(t * 60))
        if not history:
            return
        shown = history[-10:]
        best = max(history)
        top = max(10, best)
        w = 12
        bw = 9
        x0 = (128 - w * len(shown)) // 2
        grow = min(1.0, t / (length * 0.5))
        body = V.ink(22, 24, 44)
        win = V.ink(255, 196, 90)
        dark = V.ink(10, 8, 12)
        for i, wv in enumerate(shown):
            last = i == len(shown) - 1
            h = int(88 * wv / top)
            if last:
                h = int(h * grow)
            x = x0 + i * w + (w - bw) // 2
            y = T.QUAY - h
            V.tower(fb, p, x, y, bw, h, body, win, dark)
            if last and grow < 1.0 and h > 0:
                V.streak(fb, p, x, y, x + bw - 1, y, rgb(FLASH), 200, 200)
                if random.random() < 0.5:
                    self.spark(x + random.uniform(0, bw), y, C_WINDOW, 1, 25, 500)
            if wv == best and (not last or grow >= 1.0):
                V.glow(fb, p, x + bw // 2, y - 2, 3, rgb(LAMP), 160 + int(90 * math.sin(t * 5)))
        # a mark for every five waves up the left edge
        for wv in range(5, top + 1, 5):
            y = T.QUAY - int(88 * wv / top)
            V.line(fb, p, 0, y, 1 if wv % 10 else 2, y, self.ink((200, 220, 255), 0.5))
        V.sparks(fb, p, self.sparks, 33, 244, 6)
        # the water below
        V.ripple(fb, self.bg2, p, T.SEA, 128, int(t * 24), RIPPLE)

    def new_game(self):
        self.ladder_ready = False
        self.changes = -1
        self.wave_seen = None
        self.wave_key = None
        self.pip_key = None
        self.sparks[0] = 0
        self.smoke[0] = 0
