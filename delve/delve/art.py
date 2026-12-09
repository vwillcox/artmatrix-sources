# Delve's drawing: the cave scrolling under a camera that follows the digger, things
# sliding smoothly between ticks, dust, sparkles and explosions, the digger's lamp in the
# dark caves, a strip along the top with lives, gems still needed and the time left (all
# little pictures and bars, no words), and an iris for the moments between caves
import math
import random
from array import array

V = None  # vec.py
T = None  # tiles.py
C = None  # cave.py
G = None  # game.py

TOP = 8  # the cave fills the screen below the strip along the top
VIEW_H = 128 - TOP
MAXS = 150  # sparks
LAMP0, LAMP1 = 22, 50  # the digger's lamp in a dark cave: full light within, darkest beyond
LAMP_FADE = (224 << 16) // (LAMP1 * LAMP1 - LAMP0 * LAMP0) + 1  # exact for 22, 50: as 224 * d // 2016


def setup(vec, tiles, cave, game):
    global V, T, C, G
    V, T, C, G = vec, tiles, cave, game
    T.V = vec


def made(theme, t):
    # a theme's tiles a step at a time, then (the last step) the same tiles dimmed to an
    # eighth after them, for the dark caves
    for _ in T.build_steps(theme, t):
        yield
    V.dimmed(t, 64 * T.NT)


class Art:
    def __init__(self, dark):
        self.dark = dark  # "never", "some", "always"
        self.sets = {}  # each theme's tiles, made as needed
        self.coming = None  # the next theme's, being made: (theme, tiles, steps)
        self.tmap = bytearray(C.KINDS * 8)
        self.anim = bytearray(C.KINDS)
        T.table(self.tmap, self.anim)
        self.v = array("i", [0] * 17)
        self.sv = array("i", [0] * 5)
        self.ps = array("i", [0] * (1 + 6 * MAXS))
        self.sp = array("i", [0] * 256)
        self.pts = array("i", [0] * (1 + 3 * 64))
        self.theme = -1
        self.camx = self.camy = 0.0
        self.shake = 0.0
        self.flash = 0
        self.frame = 0
        self.fr = 0  # the animation frame, a few a second
        self.anim_ms = 0
        self.hud_flash = 0
        self.life_flash = 0
        self.inks = {}

    # ------------------------------------------------------------- set up
    def tiles(self, theme):
        t = self.sets.get(theme)
        if t is None:
            c = self.coming
            if c is not None and c[0] == theme:
                for _ in c[2]:  # half made: the rest all at once
                    pass
                t = c[1]
                self.coming = None
            else:
                t = array("i", [0] * (128 * T.NT))
                for _ in made(theme, t):
                    pass
            self.sets[theme] = t
        return t

    def prefetch(self, theme):
        # a theme's tiles a tile a frame, before they're needed: True once they're ready
        theme %= len(T.THEMES)
        if theme in self.sets:
            return True
        c = self.coming
        if c is None or c[0] != theme:
            t = array("i", [0] * (128 * T.NT))
            c = self.coming = (theme, t, made(theme, t))
        try:
            next(c[2])
        except StopIteration:
            self.sets[theme] = c[1]
            self.coming = None
            return True
        return False

    def use(self, theme):
        if theme == self.theme:
            return
        self.theme = theme
        self.tset = self.tiles(theme)
        th = T.THEMES[theme % len(T.THEMES)]
        self.th = th
        self.bg = V.ink(*th["bg"])
        self.gem_ink = V.ink(*th["gem"][0])
        self.gem_hi = V.ink(*th["gem"][1])
        self.gem_dim = V.ink(*T.mix(th["gem"][2], th["bg"], 0.6))
        self.dirt_rgb = th["dirt"][1]
        self.gem_rgb = th["gem"][0]
        self.exit_rgb = th["exit"]

    def snap(self, g):
        # the camera straight onto the digger (a new cave)
        s = g.s
        self.camx, self.camy = self.aim(s, s.px * 8.0, s.py * 8.0)
        self.ps[0] = 0

    def aim(self, s, x, y):
        cx = x + 4 - 64
        cy = y + 4 - VIEW_H / 2
        mx = s.W * 8 - 128
        my = s.H * 8 - VIEW_H
        cx = 0 if cx < 0 else (mx if cx > mx else cx)
        cy = 0 if cy < 0 else (my if cy > my else cy)
        return cx, cy

    # ------------------------------------------------------------- effects
    def spark(self, x, y, vx, vy, ms, rgb):
        ps = self.ps
        n = ps[0]
        if n >= MAXS:
            return
        b = 1 + n * 6
        ps[b] = int(x * 16)
        ps[b + 1] = int(y * 16)
        ps[b + 2] = int(vx * 16)
        ps[b + 3] = int(vy * 16)
        ps[b + 4] = int(ms)
        ps[b + 5] = int(rgb[0]) | (int(rgb[1]) << 8) | (int(rgb[2]) << 16)
        ps[0] = n + 1

    def burst(self, x, y, n, speed, ms, rgbs, up=0.0):
        rnd = random.random
        for k in range(n):
            a = rnd() * 6.283
            v = speed * (0.4 + 0.6 * rnd())
            self.spark(x + rnd() * 6 - 3, y + rnd() * 6 - 3, math.cos(a) * v, math.sin(a) * v - up,
                       ms * (0.6 + 0.4 * rnd()), rgbs[k % len(rgbs)])

    def events(self, g):
        s = g.s
        W = s.W
        for kind, c, d in g.fx:
            x = (c % W) * 8 + 4
            y = (c // W) * 8 + 4
            if kind == "dig":
                self.burst(x, y, 2, 30, 380, (self.dirt_rgb,), 10)
            elif kind == "gem":
                self.burst(x, y, 7, 45, 650, (self.gem_rgb, (255, 255, 255)), 25)
                self.hud_flash = 3
            elif kind == "land":
                if d == C.BOULDER:
                    self.spark(x - 4, y + 3, -22, -12, 300, self.dirt_rgb)
                    self.spark(x + 4, y + 3, 22, -12, 300, self.dirt_rgb)
                    self.shake = max(self.shake, 0.8)
                else:
                    self.spark(x, y - 2, 0, -25, 350, (255, 255, 255))
            elif kind == "push":
                self.burst(x, y + 3, 2, 18, 300, (self.dirt_rgb,))
            elif kind == "boom":
                if d:
                    self.burst(x, y, 10, 70, 900, (self.gem_rgb, (255, 255, 255), self.gem_rgb))
                else:
                    self.burst(x, y, 10, 75, 700, ((255, 230, 150), (255, 140, 40), (200, 60, 20)))
                self.shake = max(self.shake, 3.0)
            elif kind == "open":
                self.flash = 4
                self.burst(x, y, 16, 50, 1000, (self.exit_rgb, (255, 255, 255)))
            elif kind == "clear":
                self.burst(x, y, 24, 60, 1300, (self.exit_rgb, self.gem_rgb, (255, 255, 255)), 10)
            elif kind == "died":
                self.shake = max(self.shake, 4.5)
            elif kind == "life":
                self.life_flash = 24
                self.burst(x, y, 14, 55, 1000, ((120, 255, 140), (255, 255, 255)), 20)
            elif kind == "moss":
                self.flash = 3
            elif kind == "start":
                self.snap(g)
                for k in range(16):
                    a = k * 0.3927
                    self.spark(x, y, math.cos(a) * 55, math.sin(a) * 55, 600, (255, 255, 255))
        g.fx = []

    # ------------------------------------------------------------- each frame
    def draw(self, fb, g, frac, dt_ms):
        s = g.s
        self.use(g.theme())
        self.prefetch(g.level)  # the next cave's colours, ready before they're needed
        self.events(g)
        self.frame += 1
        self.anim_ms += dt_ms
        if self.anim_ms >= 110:
            self.anim_ms -= 110
            self.fr = (self.fr + 1) & 255
        fk = int(frac * 256)
        # where the digger is between ticks, and the camera easing after it
        if s.alive:
            dx = s.lx * 8 + (s.px - s.lx) * 8 * frac
            dy = s.ly * 8 + (s.py - s.ly) * 8 * frac
            self.dxy = (dx, dy)
        else:
            dx, dy = getattr(self, "dxy", (s.px * 8.0, s.py * 8.0))
        tx, ty = self.aim(s, dx, dy)
        k = min(1.0, dt_ms / 140)
        self.camx += (tx - self.camx) * k
        self.camy += (ty - self.camy) * k
        cx, cy = int(self.camx), int(self.camy)
        if self.shake > 0.2:
            cx += int((random.random() - 0.5) * self.shake * 2)
            cy += int((random.random() - 0.5) * self.shake * 2)
            self.shake *= 0.82
            mx, my = s.W * 8 - 128, s.H * 8 - VIEW_H
            cx = 0 if cx < 0 else (mx if cx > mx else cx)
            cy = 0 if cy < 0 else (my if cy > my else cy)
        v = self.v
        v[0], v[1], v[2], v[3] = s.W, s.H, cx, cy
        v[4], v[5], v[6], v[7] = TOP, 128, self.fr, fk
        bg = self.bg
        if self.flash > 0:
            self.flash -= 1
            bg = V.ink(*T.mix(self.exit_rgb, (255, 255, 255), 0.5)) if self.flash & 1 else V.ink(*T.mix(self.th["bg"], self.exit_rgb, 0.4))
        v[8] = bg
        if self.dark_cave(g):
            # lit only by the digger's lamp: full light near, an eighth far off
            v[9], v[10], v[11] = 1, int(dx) - cx + 4, int(dy) - cy + TOP + 4
            v[12], v[13], v[14] = LAMP0 * LAMP0, LAMP1 * LAMP1, ((bg >> 3) & 0x1F1F1F) - 16777216
            v[15], v[16] = LAMP_FADE, 64 * T.NT
        else:
            v[9] = 0
        V.cave(fb, self.tset, s.g, s.f, self.tmap, self.anim, v)
        tset = self.tset
        # creatures and the digger
        for m in s.mons:
            mx = int(m[5] * 8 + (m[1] - m[5]) * 8 * frac) - cx
            my = int(m[6] * 8 + (m[2] - m[6]) * 8 * frac) - cy + TOP
            if m[0] == C.GLOW:
                idx = T.GLOW_T + ((self.fr >> 1) & 1) + (2 if (self.fr >> 4) & 1 else 0)
            else:
                idx = T.HUNTER_T + ((self.fr >> 1) & 1)
            V.lsprite(fb, tset, idx, mx, my, v)
        if s.alive and g.state != G.OPEN or (g.state == G.OPEN and (g.state_t > 4 or self.frame & 2)):
            if s.alive:
                base = T.DIGGER_T + (0 if s.face == C.RIGHT else 3)
                if s.walked:
                    idx = base + ((self.fr) & 1)
                else:
                    idx = base + 2
                sx, sy = int(dx) - cx, int(dy) - cy + TOP
                V.lsprite(fb, tset, idx, sx, sy, v)
                self.beam(fb, sx, sy, s.face == C.RIGHT)
        sv = self.sv
        sv[0], sv[1], sv[2], sv[3], sv[4] = cx, cy, TOP, 128, 160
        V.sparks(fb, self.ps, dt_ms, sv)
        self.hud(fb, g)
        self.moment(fb, g, frac, cx, cy)

    def beam(self, fb, sx, sy, right):
        # the helmet lamp's warm beam, spreading out ahead of the digger
        pts = self.pts
        n = 0
        flick = 6 if (self.fr & 3) == 0 else 0
        for k in range(1, 7):
            x = sx + 7 + k if right else sx - k
            spread = k >> 1
            for dy in range(-spread, spread + 1):
                a = 70 - k * 9 - abs(dy) * 14 + flick
                if a > 4:
                    b = 1 + n * 3
                    pts[b], pts[b + 1], pts[b + 2] = x, sy + 1 + dy, a
                    n += 1
        pts[0] = n
        V.glow(fb, pts, TOP)

    def dark_cave(self, g):
        if self.dark == "always":
            return True
        if self.dark == "never":
            return False
        return g.level % 4 == 3

    # ------------------------------------------------------------- the strip along the top
    def ink(self, rgb, k=1.0):
        key = (rgb, k)
        c = self.inks.get(key)
        if c is None:
            c = V.ink(rgb[0] * k, rgb[1] * k, rgb[2] * k)
            if len(self.inks) > 200:
                self.inks = {}
            self.inks[key] = c
        return c

    def hud(self, fb, g):
        s = g.s
        rect = V.rect
        rect(fb, 0, 0, 128, TOP, V.BLACK)
        # lives: little miners' helmets with lamps
        lit = self.life_flash > 0 and (self.life_flash >> 2) & 1
        if self.life_flash > 0:
            self.life_flash -= 1
        lives = g.lives if g.state != G.DEAD else g.lives - 1
        helmet = self.ink(T.HELMET) if not lit else self.ink((140, 255, 160))
        lampc = self.ink(T.LAMP)
        coat = self.ink(T.DIGGER_PAL["c"])
        for k in range(max(0, lives)):
            x = 1 + k * 6
            rect(fb, x + 1, 0, 3, 1, helmet)
            rect(fb, x, 1, 5, 2, helmet)
            rect(fb, x + 4, 1, 1, 1, lampc)
            rect(fb, x + 1, 3, 3, 2, coat)
        # gems: a little gem, then a bar filling as they're collected
        gx = 38
        gi = self.gem_ink
        rect(fb, gx + 1, 1, 2, 1, self.gem_hi)
        rect(fb, gx, 2, 4, 1, gi)
        rect(fb, gx + 1, 3, 2, 1, gi)
        bx, bw = 44, 40
        quota = max(1, g.quota)
        got = min(s.got, quota)
        fill = bw * got // quota
        met = s.got >= quota
        rect(fb, bx, 1, bw, 4, self.gem_dim)
        if met:
            c = self.ink((255, 255, 255)) if (self.fr >> 1) & 1 else gi
            rect(fb, bx, 1, bw, 4, c)
        else:
            rect(fb, bx, 1, fill, 4, self.gem_hi if self.hud_flash > 0 else gi)
            # a notch for every five gems
            dim = self.ink((0, 0, 0))
            for q in range(5, quota, 5):
                rect(fb, bx + bw * q // quota, 4, 1, 1, dim)
        if self.hud_flash > 0:
            self.hud_flash -= 1
        # time: a little hourglass, then a bar draining away, red and blinking near the end
        hx = 89
        sand = self.ink((230, 200, 120))
        glass = self.ink((150, 150, 170))
        rect(fb, hx, 0, 5, 1, glass)
        rect(fb, hx + 1, 1, 3, 1, sand)
        rect(fb, hx + 2, 2, 1, 1, sand)
        rect(fb, hx + 1, 3, 3, 1, sand)
        rect(fb, hx, 4, 5, 1, glass)
        tx, tw = 96, 31
        left = max(0, g.time) / max(1, g.time_max)
        if left > 0.5:
            rgb = T.mix((240, 220, 60), (60, 220, 90), (left - 0.5) * 2)
        else:
            rgb = T.mix((240, 40, 30), (240, 220, 60), left * 2)
        rect(fb, tx, 1, tw, 4, self.ink((40, 40, 48)))
        if left > 0.15 or (self.fr >> 1) & 1:
            rect(fb, tx, 1, int(tw * left + 0.99), 4, self.ink((int(rgb[0]), int(rgb[1]), int(rgb[2]))))
        # the cave's number: a dot for each, along the bottom of the strip
        pip = self.ink(self.gem_rgb, 0.7)
        pip10 = self.ink((255, 255, 255), 0.85)
        lv = g.level
        x = 1
        tens = lv // 10
        for k in range(tens):
            rect(fb, x, 6, 3, 1, pip10)
            x += 4
        for k in range(lv % 10):
            rect(fb, x, 6, 1, 1, pip)
            x += 2

    # ------------------------------------------------------------- the moments between
    def moment(self, fb, g, frac, cx, cy):
        st, t = g.state, g.state_t + frac
        s = g.s
        r = None
        if st == G.OPEN:
            r = 8 + (t / G.OPEN_T) * 110
            ox, oy = s.px * 8 + 4 - cx, s.py * 8 + 4 - cy + TOP
        elif st == G.CLEAR:
            k = (t - G.CLEAR_T * 0.45) / (G.CLEAR_T * 0.55)
            if k > 0:
                r = (1 - k) * 110
                ox, oy = (s.exit % s.W) * 8 + 4 - cx, (s.exit // s.W) * 8 + 4 - cy + TOP
            if (int(t * 3) & 1) and t < G.CLEAR_T * 0.5:
                self.burst((s.exit % s.W) * 8 + 4, (s.exit // s.W) * 8 + 4, 2, 50, 700,
                           (self.exit_rgb, (255, 255, 255)), 15)
        elif st == G.DEAD:
            k = (t - G.DEAD_T * 0.6) / (G.DEAD_T * 0.4)
            if k > 0 and g.lives > 1:
                r = (1 - k) * 110
                ox, oy = s.px * 8 + 4 - cx, s.py * 8 + 4 - cy + TOP
        elif st == G.OVER:
            k = (t - G.OVER_T * 0.7) / (G.OVER_T * 0.3)
            if k > 0:
                r = (1 - k) * 110
                ox, oy = 64, 68
        if r is None:
            return
        if r < 0:
            r = 0
        sp = self.sp
        r2 = r * r
        for y in range(128):
            d = y - oy
            if d * d <= r2:
                sp[y] = int(math.sqrt(r2 - d * d))
                sp[128 + y] = int(ox)
            else:
                sp[y] = -1
        V.iris(fb, sp, TOP, V.BLACK)

    # ------------------------------------------------------------- after a game
    def ladder(self, fb, history, t, length):
        # a bar for each recent game: the caves it cleared, the newest growing in, the best
        # with a bright cap, each in its cave's colours
        V.rect(fb, 0, 0, 128, 128, V.BLACK)
        if not history:
            return
        shown = history[-10:]
        best = max(history)
        top = max(5, best)
        w = 128 // max(len(shown), 4)
        bw = max(3, w - 4)
        x0 = (128 - w * len(shown)) // 2
        grow = min(1.0, t / (length * 0.45))
        for i, lv in enumerate(shown):
            last = i == len(shown) - 1
            h = int(100 * lv / top * (grow if last else 1.0))
            x = x0 + i * w + (w - bw) // 2
            # stacked bands, one for each cave, in that cave's gem colour
            y = 118
            for c in range(lv):
                hh = int(100 * (c + 1) / top) - int(100 * c / top)
                if 118 - int(100 * (c + 1) / top) < 118 - h:
                    break
                th = T.THEMES[c % len(T.THEMES)]
                rgb = th["gem"][0] if last else T.mix(th["gem"][0], (0, 0, 0), 0.45)
                V.rect(fb, x, y - hh + 1, bw, max(1, hh - 1), self.ink(rgb))
                y -= hh
            if lv == 0:
                V.rect(fb, x, 117, bw, 1, self.ink((90, 90, 90)))
            if lv == best and (not last or grow >= 1.0):
                cap = self.ink((255, 255, 255), 0.6 + 0.4 * (int(t * 6) & 1) if last else 0.8)
                V.rect(fb, x - 1, 116 - h, bw + 2, 1, cap)
        for lv in range(5, top + 1, 5):
            y = 118 - int(100 * lv / top)
            V.rect(fb, 0, y, 3 if lv % 10 else 5, 1, self.ink((255, 255, 255), 0.4))
