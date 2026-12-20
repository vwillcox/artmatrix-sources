# Rock Clock's look: glowing vector lines and sparks only, no words. the digits are drawn
# last so the time always reads clearly
import math
import random
from array import array

V = None  # vec.py
F = None  # face.py
G = None  # world.py

LOOKS = {
    "neon": {
        "digit": (110, 215, 255), "rock": (225, 172, 110), "ship": (110, 255, 140), "shot": (255, 250, 200),
        "saucer": (255, 90, 215), "enemy": (255, 95, 60), "white": (240, 244, 255),
    },
    "white": {
        "digit": (235, 240, 255), "rock": (175, 182, 200), "ship": (235, 240, 255), "shot": (255, 255, 255),
        "saucer": (235, 240, 255), "enemy": (255, 255, 255), "white": (255, 255, 255),
    },
}
MAX_SPARKS = 320
SHIP = ((6.0, 0.0), (-4.0, -3.6), (-2.0, 0.0), (-4.0, 3.6), (6.0, 0.0))
SAUCER = (((-7, 0), (-3, -2), (3, -2), (7, 0), (3, 2.5), (-3, 2.5), (-7, 0), (7, 0)),
          ((-2.5, -2), (-1.5, -4.5), (1.5, -4.5), (2.5, -2)))


def setup(vec, face, world):
    global V, F, G
    V, F, G = vec, face, world


def copies(x, y, r):
    # where to draw something near an edge: it shows on the other side too
    xs = (x,) if r <= x <= 128 - r else ((x, x + 128) if x < r else (x, x - 128))
    ys = (y,) if r <= y <= 128 - r else ((y, y + 128) if y < r else (y, y - 128))
    return [(a, b) for a in xs for b in ys]


class Art:
    def __init__(self, look="neon", glow=True):
        self.c = dict(LOOKS.get(look, LOOKS["neon"]))  # a copy: tint() changes it
        self.glow = glow
        self.inks = {}
        self.sparks = array("i", [0] * (1 + 6 * MAX_SPARKS))
        self.solid = {}  # (place, character): its lines, ready for vec.lines()
        self.buf = array("i", [0] * (1 + 5 * 400))
        self.arrive = []  # [x, y, age]: the ship coming back

    def ink(self, name, k=1.0, white=0.0):
        k = int(k * 10 + 0.5) / 10
        white = int(white * 10 + 0.5) / 10
        key = (name, k, white)
        v = self.inks.get(key)
        if v is None:
            c = self.c[name]
            w = self.c["white"]
            v = V.ink((c[0] + (w[0] - c[0]) * white) * k, (c[1] + (w[1] - c[1]) * white) * k,
                      (c[2] + (w[2] - c[2]) * white) * k)
            self.inks[key] = v
        return v

    def tint(self, rgb):
        # the time in another colour (the CheerLights one): True if it changed
        if rgb is None or rgb == self.c["digit"]:
            return False
        self.c["digit"] = rgb
        self.inks = {k: v for k, v in self.inks.items() if k[0] != "digit"}
        self.solid = {}
        return True

    def rgb(self, name):
        c = self.c[name]
        return c[0] | (c[1] << 8) | (c[2] << 16)

    # ------------------------------------------------------------- each frame
    def draw(self, fb, world, face, dt, frac):
        if self.glow:
            V.fade(fb, 128 * 128, 150)
        else:
            fb.pen = color.black
            fb.clear()
        self.effects(world)
        p = V.params
        ring = world.ring
        if ring is not None:
            k = max(0.15, 1.0 - ring[2] / 190.0)
            V.ring(fb, p, int(ring[0]), int(ring[1]), int(ring[2]), self.ink("white", k))
            if ring[2] > 4:
                V.ring(fb, p, int(ring[0]), int(ring[1]), int(ring[2]) - 3, self.ink("saucer", k * 0.6))
        for r in world.rocks:
            self.rock(fb, r)
        self.wreck(fb, world)
        self.shots(fb, world)
        if world.saucer is not None:
            self.saucer(fb, world.saucer)
        self.ship(fb, world.ship, dt)
        V.sparks(fb, p, self.sparks, int(dt * 1000))
        self.digits(fb, face)
        self.colon(fb, frac, world)

    def effects(self, world):
        for e in world.fx:
            if e[0] == "burst":
                self.burst(e[1], e[2], e[3], e[4], e[5])
            elif e[0] in ("arrive", "leave"):
                self.arrive.append([e[1], e[2], 0.0, e[0] == "arrive"])
        world.fx = []

    def burst(self, x, y, name, n, speed):
        sp = self.sparks
        col = self.rgb(name)
        x, y = int(x * 16), int(y * 16)
        for _ in range(n):
            k = sp[0]
            if k >= MAX_SPARKS:
                return
            a = random.random() * 6.283
            v = random.uniform(0.25, 1.0) * speed * 16
            b = 1 + k * 6
            sp[b] = x
            sp[b + 1] = y
            sp[b + 2] = int(math.cos(a) * v)
            sp[b + 3] = int(math.sin(a) * v)
            sp[b + 4] = random.randrange(250, 800)
            sp[b + 5] = col
            sp[0] = k + 1

    # ------------------------------------------------------------- the game
    def outline(self, fb, pts, x, y, ca, sa, ink):
        line = V.line
        p = V.params
        px = py = None
        for (a, b) in pts:
            qx = int(x + a * ca - b * sa + 0.5)
            qy = int(y + a * sa + b * ca + 0.5)
            if px is not None:
                line(fb, p, px, py, qx, qy, ink)
            px, py = qx, qy

    def rock(self, fb, r):
        y = G.to_y(r.s)
        ink = self.ink("rock")
        line = V.line
        p = V.params
        ca, sa = math.cos(r.a), math.sin(r.a)
        for (x0, y0) in copies(r.x, y, r.r + 1):
            pts = [(int(x0 + a * ca - b * sa + 0.5), int(y0 + a * sa + b * ca + 0.5)) for (a, b) in r.shape]
            px, py = pts[-1]
            for (qx, qy) in pts:
                line(fb, p, px, py, qx, qy, ink)
                px, py = qx, qy

    def ship(self, fb, sh, dt):
        # coming back (or leaving by hyperspace): dashes closing in (or flying out)
        for a in self.arrive:
            a[2] += dt
            u = min(1.0, a[2] / 0.45)
            r = 16.0 * (1.0 - u) if a[3] else 3.0 + 16.0 * u
            ink = self.ink("ship", 1.0 - 0.6 * u)
            for k in range(8):
                ca, sa = math.cos(k * 0.785 + 0.39), math.sin(k * 0.785 + 0.39)
                V.line(fb, V.params, int(a[0] + ca * r), int(a[1] + sa * r), int(a[0] + ca * (r + 3)),
                       int(a[1] + sa * (r + 3)), ink)
        self.arrive = [a for a in self.arrive if a[2] < 0.45]
        if not sh.alive():
            return
        if sh.safe > 0 and int(sh.safe * 8) & 1:
            return  # blinking
        y = G.to_y(sh.s)
        ca, sa = math.cos(sh.a), math.sin(sh.a)
        ink = self.ink("ship")
        for (x0, y0) in copies(sh.x, y, 9):
            self.outline(fb, SHIP, x0, y0, ca, sa, ink)
            if sh.shield:
                # a deflector: a bright arc ahead, a few faint dots round the rest
                R = G.SHIELD_R
                bright = self.ink("ship", 0.6 + 0.3 * random.random())
                px = py = None
                for k in range(-3, 4):
                    a = sh.a + k * 0.32
                    qx, qy = int(x0 + math.cos(a) * R + 0.5), int(y0 + math.sin(a) * R + 0.5)
                    if px is not None:
                        V.line(fb, V.params, px, py, qx, qy, bright)
                    px, py = qx, qy
                dim = self.ink("ship", 0.35)
                for k in range(5):
                    a = sh.a + 1.57 + k * 0.785
                    V.line(fb, V.params, int(x0 + math.cos(a) * R + 0.5), int(y0 + math.sin(a) * R + 0.5),
                           int(x0 + math.cos(a) * R + 0.5), int(y0 + math.sin(a) * R + 0.5), dim)
            if sh.thrust and random.random() < 0.8:
                tip = -6.0 - random.uniform(0, 3)
                self.outline(fb, ((-3.0, -1.6), (tip, 0.0), (-3.0, 1.6)), x0, y0, ca, sa, self.ink("enemy", 0.9))

    def saucer(self, fb, sc):
        y = G.to_y(sc.s)
        pulse = sc.charge * (0.5 + 0.5 * math.sin(sc.t * 18))
        ink = self.ink("saucer", 1.0, pulse * 0.8)
        for (x0, y0) in copies(sc.x, y, 9):
            for part in SAUCER:
                self.outline(fb, part, x0, y0, 1.0, 0.0, ink)
            if sc.flash > 0:
                V.ring(fb, V.params, int(x0), int(y0), 9, self.ink("white", min(1.0, sc.flash * 5)))
            if sc.charge > 0.05:
                r = int(4 + 6 * pulse)
                V.ring(fb, V.params, int(x0), int(y0), r, self.ink("saucer", 0.3 + 0.5 * pulse))

    def shots(self, fb, world):
        line = V.line
        p = V.params
        for b in world.shots:
            y = G.to_y(b.s)
            if b.goal is not None:
                k, ink = 0.045, self.ink("white")
            elif b.own:
                k, ink = 0.022, self.ink("shot")
            else:
                k, ink = 0.03, self.ink("enemy")
            x0, y0 = int(b.x), int(y)
            line(fb, p, x0, y0, int(b.x - b.vx * k), int(y - b.vs * k), ink)
            if not b.own:
                line(fb, p, x0 - 1, y0, x0 + 1, y0, ink)
                line(fb, p, x0, y0 - 1, x0, y0 + 1, ink)

    def wreck(self, fb, world):
        line = V.line
        p = V.params
        for w in world.wreck:
            k = min(1.0, w[7])
            x, y = w[0], G.to_y(w[1])
            dx, dy = math.cos(w[4]) * w[6], math.sin(w[4]) * w[6]
            line(fb, p, int(x - dx), int(y - dy), int(x + dx), int(y + dy), self.ink("ship", k))

    # ------------------------------------------------------------- the time
    def digits(self, fb, face):
        p = V.params
        buf = self.buf
        for i in range(4):
            if face.loose[i]:
                continue
            ch = face.chars[i]
            f = face.flash[i]
            sh = face.shake[i]
            if f <= 0.05 and sh <= 0:
                key = (i, ch)
                arr = self.solid.get(key)
                if arr is None:
                    arr = self.pack(F.shape(i, ch), 0, 0, 0.0)
                    self.solid[key] = arr
                V.lines(fb, p, arr)
            else:
                ox = random.randrange(-1, 2) if sh > 0 else 0
                oy = random.randrange(-1, 2) if sh > 0 else 0
                self.pack(F.shape(i, ch), ox, oy, min(1.0, f), buf)
                V.lines(fb, p, buf)
        # the pieces in flight
        n = 0
        cap = (len(buf) - 1) // 5
        ink = self.ink
        for group in face.loose + [face.dust]:
            for q in group:
                if n >= cap:
                    break
                k = q.k
                if q.to is None:
                    k *= max(0.0, 1.0 - q.t / q.go)
                dx = math.cos(q.a) * q.h
                dy = math.sin(q.a) * q.h
                b = 1 + n * 5
                buf[b] = int(q.x - dx + 0.5)
                buf[b + 1] = int(q.y - dy + 0.5)
                buf[b + 2] = int(q.x + dx + 0.5)
                buf[b + 3] = int(q.y + dy + 0.5)
                buf[b + 4] = ink("digit", k, 0.5 if q.home else 0.0)
                n += 1
        buf[0] = n
        if n:
            V.lines(fb, p, buf)

    def pack(self, lines, ox, oy, white, into=None):
        arr = into if into is not None else array("i", [0] * (1 + 5 * len(lines)))
        n = 0
        for (x0, y0, x1, y1, k) in lines:
            b = 1 + n * 5
            arr[b] = int(x0 + ox + 0.5)
            arr[b + 1] = int(y0 + oy + 0.5)
            arr[b + 2] = int(x1 + ox + 0.5)
            arr[b + 3] = int(y1 + oy + 0.5)
            arr[b + 4] = self.ink("digit", min(1.0, k + white), white)
            n += 1
        arr[0] = n
        return arr

    def colon(self, fb, frac, world):
        # two small diamonds that glow on each second
        k = 1.0 - 0.6 * min(1.0, frac / 0.7)
        ink = self.ink("digit", k)
        x, ya, yb = F.COLON
        line = V.line
        p = V.params
        for y in (ya, yb):
            line(fb, p, x - 2, y, x, y - 2, ink)
            line(fb, p, x, y - 2, x + 2, y, ink)
            line(fb, p, x + 2, y, x, y + 2, ink)
            line(fb, p, x, y + 2, x - 2, y, ink)
