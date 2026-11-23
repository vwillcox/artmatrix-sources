# Vortex's look: lines and dots only, no words. the tube is drawn end-on: the rim
# outline, a small copy at the far end round the vanishing point, and the lane edges
# joining them. things are drawn across their lane, facing into the tube
import math
import random
from array import array

V = None  # vec.py
G = None  # game.py

CX, CY, R = 64, 67, 57
WHITE = (235, 240, 255)
SHOT = (255, 255, 200)
COLOURS = (
    (255, 60, 80),  # climber
    (255, 70, 230),  # crawler
    (70, 255, 120),  # weaver
    (190, 110, 255),  # splitter
    (255, 150, 40),  # layer
    (255, 255, 255),  # charger
    (80, 230, 255),  # orb
)
THREAD = (90, 255, 140)
PELLET = (255, 230, 120)
DANGER = (255, 40, 40)

# shapes across a lane: a from -0.5 (one edge) to 0.5 (the other), b into the tube
BOWTIE = ((-0.45, 0.0), (0.45, 0.34), (0.45, 0.0), (-0.45, 0.34), (-0.45, 0.0))
SPLIT = ((0.0, 0.02), (0.44, 0.26), (0.0, 0.5), (-0.44, 0.26), (0.0, 0.02))
SPLIT_IN = ((0.0, 0.14), (0.22, 0.26), (0.0, 0.38), (-0.22, 0.26), (0.0, 0.14))
ARROW = ((-0.42, 0.5), (0.0, 0.04), (0.42, 0.5), (0.0, 0.3), (-0.42, 0.5))
CLAW = ((-0.5, 0.0), (-0.34, 0.44), (-0.16, 0.12), (0.0, 0.3), (0.16, 0.12), (0.34, 0.44), (0.5, 0.0),
        (0.0, -0.16), (-0.5, 0.0))
CROSS = ((-0.16, 0.12), (0.16, 0.12), (0.0, -0.02), (0.0, 0.26))

ICON_CLAW = ((0, 4), (1, 1), (2, 3), (3, 2), (4, 3), (5, 1), (6, 4), (3, 5), (0, 4))
MAX_SPARKS = 320
STARS = 48


def arr(pts):
    # a shape as vec.poly() takes it: the count, then each point x256
    out = array("i", [0] * (1 + 2 * len(pts)))
    out[0] = len(pts)
    for i, (a, b) in enumerate(pts):
        out[1 + i * 2] = int(a * 256)
        out[2 + i * 2] = int(b * 256)
    return out


BOWTIE, SPLIT, SPLIT_IN, ARROW, CLAW, CROSS = (arr(q) for q in (BOWTIE, SPLIT, SPLIT_IN, ARROW, CLAW, CROSS))


def rgb(c):
    return c[0] | (c[1] << 8) | (c[2] << 16)


def setup(vec, game):
    global V, G
    V, G = vec, game


class Art:
    def __init__(self, glow=True):
        self.glow = glow
        self.inks = {}
        self.sparks = array("i", [0] * (1 + 6 * MAX_SPARKS))  # see vec.sparks()
        self.stars = array("i", [0] * (1 + 3 * STARS))  # see vec.stars()
        self.stars[0] = STARS
        for i in range(STARS):
            self.stars[1 + i * 3] = random.randrange(-4096, 4096)
            self.stars[2 + i * 3] = random.randrange(-4096, 4096)
            self.stars[3 + i * 3] = random.randrange(200, 4096)
        self.star_info = array("i", [0] * 13)
        self.star_info[4] = random.randrange(65536)
        for lv in range(8):
            self.star_info[5 + lv] = V.ink(WHITE[0] * (lv + 1) // 8, WHITE[1] * (lv + 1) // 8, WHITE[2] * (lv + 1) // 8)
        self.m = array("i", [0] * 7)  # a lane's place on screen, for vec.poly()
        self.dyn = array("i", [0] * 11)  # a shape worked out each frame
        self.level_seen = None
        self.shake = 0.0
        self.red = 0.0
        self.dragged = False
        self.white = 0.0
        self.t = 0.0
        self.bx = []
        self.by = []

    def ink(self, c, k=1.0):
        k = int(k * 10 + 0.5) / 10
        key = (c, k)
        v = self.inks.get(key)
        if v is None:
            v = V.ink(c[0] * k, c[1] * k, c[2] * k)
            self.inks[key] = v
        return v

    # ------------------------------------------------------------- the tube
    def prepare(self, g):
        # the rim's boundary points on screen, for this level's tube
        self.level_seen = g.level
        self.bx = [CX + x * R for x, y in g.rim]
        self.by = [CY + y * R for x, y in g.rim]
        self.vx0 = CX + g.vp[0] * R
        self.vy0 = CY + g.vp[1] * R
        self.K = 1.0 / g.far - 1.0
        self.closed = g.closed
        self.n = len(g.rim)

    def edge(self, u):
        # the rim point at lane position u (lane k spans k-0.5 .. k+0.5)
        b = u + 0.5
        i = int(math.floor(b))
        f = b - i
        n = self.n
        if self.closed:
            i0 = i % n
            i1 = (i + 1) % n
        else:
            if i < 0:
                i, f = 0, 0.0
            if i >= n - 1:
                i, f = n - 2, 1.0
            i0, i1 = i, i + 1
        return self.bx[i0] + (self.bx[i1] - self.bx[i0]) * f, self.by[i0] + (self.by[i1] - self.by[i0]) * f

    def scale(self, z):
        zr = z - self.cam
        d = 1.0 + self.K * zr
        if d < 0.08:
            return None
        return 1.0 / d

    def at(self, x, y, z):
        s = self.scale(z)
        if s is None:
            return None
        return self.vx + (x - self.vx) * s, self.vy + (y - self.vy) * s

    def shape(self, fb, pts, u, z, col, flip=1.0, size=1.0):
        # a shape across lane u at depth z, a little bigger than the lane when deep
        size *= 1.0 + 0.35 * min(1.0, max(0.0, z - self.cam))
        s = self.scale(z)
        if s is None:
            return
        x0, y0 = self.edge(u - 0.5)
        x1, y1 = self.edge(u + 0.5)
        vx, vy = self.vx, self.vy
        x0, y0 = vx + (x0 - vx) * s, vy + (y0 - vy) * s
        x1, y1 = vx + (x1 - vx) * s, vy + (y1 - vy) * s
        dx, dy = x1 - x0, y1 - y0
        nx, ny = -dy, dx
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        if nx * (vx - mx) + ny * (vy - my) < 0:
            nx, ny = -nx, -ny
        k = flip * size * 16
        m = self.m
        m[0] = int(mx * 16)
        m[1] = int(my * 16)
        m[2] = int(dx * size * 16)
        m[3] = int(dy * size * 16)
        m[4] = int(nx * k)
        m[5] = int(ny * k)
        m[6] = col
        V.poly(fb, V.params, pts, m)

    def fill(self, pts):
        # a shape that changes every frame, into the scratch array
        d = self.dyn
        d[0] = len(pts)
        for i, (a, b) in enumerate(pts):
            d[1 + i * 2] = int(a * 256)
            d[2 + i * 2] = int(b * 256)
        return d

    def centre(self, u, z, lift=0.12):
        # the middle of lane u at depth z, a little into the tube
        s = self.scale(z)
        if s is None:
            return None
        x0, y0 = self.edge(u - 0.5)
        x1, y1 = self.edge(u + 0.5)
        vx, vy = self.vx, self.vy
        x0, y0 = vx + (x0 - vx) * s, vy + (y0 - vy) * s
        x1, y1 = vx + (x1 - vx) * s, vy + (y1 - vy) * s
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        return mx + (vx - mx) * lift * 0.25, my + (vy - my) * lift * 0.25

    # ------------------------------------------------------------------ frame
    def draw(self, fb, g, dt):
        self.t += dt
        if self.level_seen != g.level:
            self.prepare(g)
        if self.glow:
            V.fade(fb, 128 * 128, 120)
        else:
            fb_clear(fb)
        st = g.state
        self.cam = g.cam
        # the camera leans a little towards the ship, and shakes when hit
        sx, sy = self.edge(g.pos)
        lean = 0.06
        self.vx = self.vx0 + (sx - CX) * lean
        self.vy = self.vy0 + (sy - CY) * lean
        if self.shake > 0:
            self.shake -= dt
            k = self.shake * 10
            self.vx += random.uniform(-k, k)
            self.vy += random.uniform(-k, k)
        self.events(g)
        self.draw_stars(fb, g, dt)
        if st == G.HYPER:
            self.draw_parts(fb, dt)
            return
        if st == G.OVER:
            self.collapse(fb, g)
            self.draw_parts(fb, dt)
            return
        self.draw_tube(fb, g)
        for t in g.things:
            self.draw_thing(fb, g, t)
        self.draw_threads(fb, g)
        self.draw_shots(fb, g)
        if st != G.DYING:
            self.draw_ship(fb, g)
        elif g.catcher is not None:
            # dragged down the lane, flashing, and blown apart at the bottom
            z = g.drag_depth()
            col = self.ink(g.colours[1] if int(self.t * 14) & 1 else WHITE)
            self.shape(fb, CLAW, g.pos, z, col)
            if z >= 0.97 and not self.dragged:
                self.dragged = True
                self.burst(g.pos, 1.0, g.colours[1], 36, speed=70)
                self.burst(g.pos, 1.0, WHITE, 16, speed=40)
                self.red = 0.35
        if self.red > 0:
            self.red -= dt
        self.draw_parts(fb, dt)
        self.hud(fb, g)

    def draw_tube(self, fb, g):
        line = V.line
        p = V.params
        col = g.colours[0]
        lit = g.colours[1]
        if g.flash_t > 0:
            col = WHITE
        if self.red > 0:
            col = DANGER
        rim = self.ink(col)
        far = self.ink(col, 0.45)
        side = self.ink(col, 0.6)
        n = self.n
        sr = self.scale(0.0)
        sf = self.scale(1.0)
        vx, vy = self.vx, self.vy
        rx = [0] * n
        ry = [0] * n
        fx = [0] * n
        fy = [0] * n
        for i in range(n):
            x, y = self.bx[i], self.by[i]
            if sr is not None:
                rx[i] = int(vx + (x - vx) * sr)
                ry[i] = int(vy + (y - vy) * sr)
            if sf is not None:
                fx[i] = int(vx + (x - vx) * sf)
                fy[i] = int(vy + (y - vy) * sf)
        danger = [False] * g.lanes
        for t in g.things:
            if t.kind == G.CHARGER:
                danger[t.lane] = True
        ship = g.ship_lane()
        edges = n if self.closed else n - 1
        for i in range(edges):
            j = (i + 1) % n
            if sf is not None:
                line(fb, p, fx[i], fy[i], fx[j], fy[j], far)
            if sr is not None:
                c = rim
                if i == ship and g.state in (G.PLAY, G.WARP, G.ARRIVE):
                    c = self.ink(lit)
                line(fb, p, rx[i], ry[i], rx[j], ry[j], c)
        if sr is None or sf is None:
            return
        for i in range(n):
            c = side
            left = (i - 1) % g.lanes if self.closed else i - 1
            right = i if i < g.lanes else -1
            if (right >= 0 and danger[right]) or (left >= 0 and danger[left]):
                c = self.ink(DANGER, 0.5 + 0.5 * (int(self.t * 12) & 1))
            elif right == ship or left == ship:
                c = self.ink(lit, 0.7)
            line(fb, p, rx[i], ry[i], fx[i], fy[i], c)

    def draw_thing(self, fb, g, t):
        k = t.kind
        col = self.ink(COLOURS[k], 0.55 + 0.45 * min(1.0, (1.2 - t.z)))
        if k == G.CLIMBER:
            self.shape(fb, BOWTIE, t.u, t.z, col)
        elif k == G.CRAWLER:
            flip = 1.0
            if t.state == 1:
                f = min(1.0, t.timer / G.FLIP_TIME * min(g.speed, 2.6))
                flip = math.cos(f * math.pi)
                if abs(flip) < 0.15:
                    flip = 0.15 if flip >= 0 else -0.15
            self.shape(fb, BOWTIE, t.u, t.z, col, flip=flip)
        elif k == G.WEAVER:
            a = t.age * 6.0
            pts = [(0.3 * math.cos(a + q * 1.5708), 0.24 + 0.2 * math.sin(a + q * 1.5708)) for q in range(5)]
            self.shape(fb, self.fill(pts), t.u, t.z, col)
        elif k == G.SPLITTER:
            self.shape(fb, SPLIT, t.u, t.z, col)
            self.shape(fb, SPLIT_IN, t.u, t.z, self.ink(WHITE, 0.6))
        elif k == G.LAYER:
            a = t.age * 7.0
            for q in range(3):
                c, s = math.cos(a + q * 2.094), math.sin(a + q * 2.094)
                pts = ((0.0, 0.24), (0.32 * c, 0.24 + 0.24 * s), (0.2 * c - 0.12 * s, 0.24 + 0.15 * s + 0.08 * c))
                self.shape(fb, self.fill(pts), t.u, t.z, col)
        elif k == G.CHARGER:
            if t.state == 0:
                col = self.ink(DANGER if int(self.t * 10) & 1 else WHITE)
            self.shape(fb, ARROW, t.u, t.z, col)
        elif k == G.ORB:
            c = self.centre(t.u, t.z, 1.0)
            s = self.scale(t.z)
            if c is not None and s is not None:
                r = max(1, int(3 * s + 0.7 * math.sin(self.t * 9)))
                V.ring(fb, V.params, int(c[0]), int(c[1]), r, self.ink(COLOURS[G.ORB]))
                V.ring(fb, V.params, int(c[0]), int(c[1]), max(1, r - 2), self.ink(WHITE, 0.7))

    def draw_threads(self, fb, g):
        line = V.line
        p = V.params
        dim = self.ink(THREAD, 0.6)
        tip = self.ink(THREAD)
        for lane in range(g.lanes):
            top = g.threads[lane]
            if top >= 1.0:
                continue
            a = self.centre(lane, top, 0.0)
            b = self.centre(lane, 1.0, 0.0)
            if a is None or b is None:
                continue
            line(fb, p, int(a[0]), int(a[1]), int(b[0]), int(b[1]), dim)
            line(fb, p, int(a[0]) - 1, int(a[1]), int(a[0]) + 1, int(a[1]), tip)
        pc = self.ink(PELLET)
        for lane, z in g.pellets:
            self.shape(fb, CROSS, lane, z, pc, size=0.9)

    def draw_shots(self, fb, g):
        line = V.line
        p = V.params
        col = self.ink(SHOT)
        for lane, z in g.shots:
            a = self.centre(lane, z, 0.6)
            b = self.centre(lane, z + 0.07, 0.6)
            if a is None or b is None:
                continue
            line(fb, p, int(a[0]), int(a[1]), int(b[0]), int(b[1]), col)

    def draw_ship(self, fb, g):
        z = g.cam if g.state == G.WARP else 0.0
        lit = g.colours[1]
        self.shape(fb, CLAW, g.pos, z + 0.001, self.ink(lit))
        if g.powers[G.SHIELD]:
            c = self.centre(g.pos, z + 0.001, 0.4)
            if c is not None:
                V.ring(fb, V.params, int(c[0]), int(c[1]), 6 + int(self.t * 8) % 2, self.ink(COLOURS[G.ORB], 0.6))
        if g.powers[G.DRONE] and g.state == G.PLAY:
            self.shape(fb, CLAW, g.drone_pos, 0.001, self.ink(lit, 0.5), size=0.8)

    # ------------------------------------------------------------- effects
    def events(self, g):
        for e in g.events:
            kind = e[0]
            if kind == "kill":
                self.burst(e[2], e[3], COLOURS[e[1]], 14)
            elif kind == "power":
                self.burst(e[2], e[3], COLOURS[G.ORB], 20, speed=70)
            elif kind == "burst":
                self.burst(e[1], e[2], WHITE, 10)
            elif kind == "thread":
                self.burst(e[1], e[2], THREAD, 3, speed=25)
            elif kind == "pop":
                self.burst(e[1], e[2], PELLET, 4, speed=25)
            elif kind == "dead":
                self.dragged = False
                self.shake = 0.5
                self.red = 0.35
                if e[1] == "crawler":
                    self.burst(e[2], 0.0, WHITE, 10, speed=40)
                else:
                    z = g.cam if e[1] == "warp" else 0.0
                    self.burst(e[2], z, g.colours[1], 40, speed=90)
                    self.burst(e[2], z, WHITE, 20, speed=50)
            elif kind == "flash":
                self.white = 0.3
            elif kind == "shield":
                self.burst(g.pos, 0.0, COLOURS[G.ORB], 16, speed=60)
        g.events = []

    def burst(self, u, z, colour, n, speed=45):
        c = self.centre(u, max(z, self.cam), 0.5)
        if c is None:
            return
        x, y = int(c[0] * 16), int(c[1] * 16)
        sp = self.sparks
        col = rgb(colour)
        for _ in range(n):
            k = sp[0]
            if k >= MAX_SPARKS:
                return
            a = random.random() * 6.283
            v = random.uniform(0.3, 1.0) * speed * 16
            b = 1 + k * 6
            sp[b] = x
            sp[b + 1] = y
            sp[b + 2] = int(math.cos(a) * v)
            sp[b + 3] = int(math.sin(a) * v)
            sp[b + 4] = random.randrange(300, 900)
            sp[b + 5] = col
            sp[0] = k + 1

    def draw_parts(self, fb, dt):
        V.sparks(fb, V.params, self.sparks, int(dt * 1000))

    def draw_stars(self, fb, g, dt):
        st = g.state
        rate = 0.05
        if st == G.WARP:
            rate = 0.2 + 1.5 * g.state_t / G.WARP_TIME
        elif st == G.HYPER:
            rate = 1.8
        elif st == G.ARRIVE:
            rate = 1.6 * (1.0 - g.state_t / G.ARRIVE_TIME) + 0.05
        self.starfield(fb, self.vx, self.vy, rate, dt)
        if self.white > 0:
            self.white -= dt

    def starfield(self, fb, vx, vy, rate, dt):
        info = self.star_info
        info[0] = int(vx * 16)
        info[1] = int(vy * 16)
        info[2] = int(rate * dt * 4096)
        info[3] = 1 if rate > 0.5 else 0
        V.stars(fb, V.params, self.stars, info)

    def collapse(self, fb, g):
        # game over: the tube spins down into the vanishing point
        k = min(1.0, g.state_t / G.OVER_TIME)
        if k >= 1.0:
            return
        a = k * 3.0
        c, s = math.cos(a), math.sin(a)
        sc = (1.0 - k) ** 2
        col = self.ink(g.colours[0], 1.0 - k * 0.6)
        n = self.n
        pts = []
        for i in range(n):
            x, y = self.bx[i] - CX, self.by[i] - CY
            pts.append((int(self.vx0 + (x * c - y * s) * sc), int(self.vy0 + (x * s + y * c) * sc)))
        edges = n if self.closed else n - 1
        for i in range(edges):
            j = (i + 1) % n
            V.line(fb, V.params, pts[i][0], pts[i][1], pts[j][0], pts[j][1], col)

    def ladder(self, fb, history, t, length, colours):
        # after a game: a bar for each recent game's level, the new one growing in, the
        # best marked with a bright cap
        if self.glow:
            V.fade(fb, 128 * 128, 120)
        else:
            fb_clear(fb)
        self.cam = 0.0
        self.vx, self.vy = CX, CY
        self.starfield(fb, CX, CY, 0.05, 0.033)
        if not history:
            return
        shown = history[-10:]
        best = max(history)
        top = max(10, best)
        w = 128 // max(len(shown), 4)
        bw = max(3, w - 4)
        x0 = (128 - w * len(shown)) // 2
        grow = min(1.0, t / (length * 0.45))
        line = V.line
        p = V.params
        for i, lv in enumerate(shown):
            last = i == len(shown) - 1
            h = int(100 * lv / top * (grow if last else 1.0))
            x = x0 + i * w + (w - bw) // 2
            c = self.ink(colours[1] if last else colours[0], 1.0 if last else 0.75)
            y = 118 - h
            line(fb, p, x, 118, x, y, c)
            line(fb, p, x + bw - 1, 118, x + bw - 1, y, c)
            line(fb, p, x, y, x + bw - 1, y, c)
            if last:
                hatch = self.ink(colours[1], 0.45)
                for yy in range(116, y, -3):
                    line(fb, p, x + 1, yy, x + bw - 2, yy, hatch)
            if lv == best and (not last or grow >= 1.0):
                cap = self.ink(WHITE, 0.6 + 0.4 * (int(t * 6) & 1) if last else 0.8)
                line(fb, p, x - 1, 116 - h, x + bw, 116 - h, cap)
        # a tick for every ten levels up the side
        for lv in range(10, top + 1, 10):
            y = 118 - int(100 * lv / top)
            line(fb, p, 0, y, 2, y, self.ink(WHITE, 0.4))

    # ------------------------------------------------------------------- HUD
    def hud(self, fb, g):
        line = V.line
        p = V.params
        # lives: little claws, top right
        col = self.ink(g.colours[1], 0.8)
        for i in range(max(0, g.lives - 1)):
            ox, oy = 120 - i * 9, 1
            for q in range(len(ICON_CLAW) - 1):
                a, b = ICON_CLAW[q], ICON_CLAW[q + 1]
                line(fb, p, ox + a[0], oy + a[1], ox + b[0], oy + b[1], col)
        # level: a dot each, a bar for each ten, top left
        tens, ones = divmod(g.level, 10)
        x = 1
        dim = self.ink(WHITE, 0.6)
        for i in range(tens):
            line(fb, p, x, 1, x, 5, dim)
            line(fb, p, x + 1, 1, x + 1, 5, dim)
            x += 4
        for i in range(ones):
            line(fb, p, x, 3, x + 1, 3, dim)
            line(fb, p, x, 4, x + 1, 4, dim)
            x += 3
        # the flash, ready: a small ring, top middle
        if g.flash_ready:
            V.ring(fb, p, 64, 3, 2, self.ink(WHITE, 0.8))
        # powers
        x = 74
        if g.powers[G.SPREAD]:
            c = self.ink(COLOURS[G.ORB])
            line(fb, p, x, 5, x, 1, c)
            line(fb, p, x - 2, 5, x - 1, 2, c)
            line(fb, p, x + 2, 5, x + 1, 2, c)
            x += 7
        for i in range(g.powers[G.SHIELD]):
            V.ring(fb, p, x + 1, 3, 2, self.ink(COLOURS[G.ORB], 0.8))
            x += 6


def fb_clear(fb):
    screen.pen = color.black
    screen.clear()
