# Rock Clock's time: four big seven-segment digits, each segment an outlined hexagon with
# a dim core, and the loose pieces they shatter into and are rebuilt from. all in screen
# pixels. a digit is either solid (drawn from its shape) or loose (its pieces are drawn)
import math
import random

TOP = 44  # the digits' top edge: they fill rows 44 to 84
LEFTS = (10, 36, 70, 96)  # each digit's left edge (they are 23 pixels wide)
DW, DH = 22, 40
COLON = (64, 57, 71)  # its x, and its two dots' y

# each segment's centre line in a digit's box
SEG = {
    "a": (3, 2, 19, 2), "b": (20, 3, 20, 19), "c": (20, 21, 20, 37), "d": (3, 38, 19, 38),
    "e": (2, 21, 2, 37), "f": (2, 3, 2, 19), "g": (3, 20, 19, 20),
}
CHARS = {
    "0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg",
    "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": "",
}
CORE = 0.32  # the core line's brightness
FLY = 0.5  # pieces fly apart this long before heading back
SPREAD = 0.3  # and set off up to this much apart
GATHER = 0.7  # each piece's trip to its place
FADE = 1.1  # pieces not needed fade out over this long


def segment(x0, y0, x1, y1, w=2.0):
    # a segment's outline (six lines) and its core, as (x0, y0, x1, y1, brightness)
    dx, dy = x1 - x0, y1 - y0
    d = math.sqrt(dx * dx + dy * dy)
    ux, uy = dx / d, dy / d
    nx, ny = -uy, ux
    pts = (
        (x0, y0),
        (x0 + (ux + nx) * w, y0 + (uy + ny) * w),
        (x1 + (nx - ux) * w, y1 + (ny - uy) * w),
        (x1, y1),
        (x1 - (ux + nx) * w, y1 - (uy + ny) * w),
        (x0 + (ux - nx) * w, y0 + (uy - ny) * w),
    )
    out = []
    for k in range(6):
        a, b = pts[k], pts[(k + 1) % 6]
        out.append((a[0], a[1], b[0], b[1], 1.0))
    out.append((x0 + ux * 2.5, y0 + uy * 2.5, x1 - ux * 2.5, y1 - uy * 2.5, CORE))
    return out


_shapes = {}


def shape(i, ch):
    # the lines of character ch in digit place i, on screen
    key = (i, ch)
    v = _shapes.get(key)
    if v is None:
        x, y = LEFTS[i], TOP
        if ch == "1" and i in (1, 3):
            x -= 18  # a one leans towards the digit it pairs with
        v = []
        for name in CHARS.get(ch, ""):
            x0, y0, x1, y1 = SEG[name]
            for (a, b, c, d, k) in segment(x0, y0, x1, y1):
                v.append((x + a, y + b, x + c, y + d, k))
        _shapes[key] = v
    return v


def shuffle(xs):
    for k in range(len(xs) - 1, 0, -1):
        j = random.randrange(k + 1)
        xs[k], xs[j] = xs[j], xs[k]


def angle_near(a, target):
    # target's direction, or the opposite one (a line looks the same both ways), whichever
    # is the smaller turn from a
    d = (target - a + math.pi) % (2 * math.pi) - math.pi
    if d > math.pi / 2:
        d -= math.pi
    elif d < -math.pi / 2:
        d += math.pi
    return a + d


class Piece:
    def __init__(self, line):
        x0, y0, x1, y1, k = line
        self.x = (x0 + x1) * 0.5
        self.y = (y0 + y1) * 0.5
        dx, dy = x1 - x0, y1 - y0
        self.a = math.atan2(dy, dx)
        self.h = math.sqrt(dx * dx + dy * dy) * 0.5
        self.k = k
        self.vx = self.vy = self.va = 0.0
        self.t = 0.0
        self.go = FLY
        self.to = None  # where it goes: x, y, angle, half-length, brightness
        self.start = None
        self.home = False

    def aim(self, line, go):
        x0, y0, x1, y1, k = line
        dx, dy = x1 - x0, y1 - y0
        self.to = ((x0 + x1) * 0.5, (y0 + y1) * 0.5, math.atan2(dy, dx), math.sqrt(dx * dx + dy * dy) * 0.5, k)
        self.go = go

    def step(self, dt):
        self.t += dt
        if self.to is None or self.t < self.go:
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.a += self.va * dt
            drag = 1.0 - min(0.9, 2.4 * dt)
            self.vx *= drag
            self.vy *= drag
            self.va *= 1.0 - min(0.9, 1.2 * dt)
            return
        if self.start is None:
            tx, ty, ta, th, tk = self.to
            self.to = (tx, ty, angle_near(self.a, ta), th, tk)
            self.start = (self.x, self.y, self.a, self.h, self.k)
        u = (self.t - self.go) / GATHER
        if u >= 1.0:
            self.x, self.y, self.a, self.h, self.k = self.to
            self.home = True
            return
        e = u * u * (3.0 - 2.0 * u)
        sx, sy, sa, sh, sk = self.start
        tx, ty, ta, th, tk = self.to
        self.x = sx + (tx - sx) * e
        self.y = sy + (ty - sy) * e
        self.a = sa + (ta - sa) * e
        self.h = sh + (th - sh) * e
        self.k = sk + (tk - sk) * e


class Face:
    def __init__(self, chars="----"):
        self.chars = list(chars)  # what each place shows, or is being rebuilt into
        self.loose = [[], [], [], []]  # pieces heading for each place
        self.dust = []  # pieces that are not needed, fading
        self.flash = [0.0] * 4
        self.shake = [0.0] * 4
        self.waiting = []  # [seconds, place, new character, x, y, power]: shatters to come

    def text(self):
        return "".join(self.chars)

    def busy(self):
        return bool(self.waiting) or any(self.loose) or bool(self.dust)

    def box(self, i):
        return LEFTS[i], TOP, LEFTS[i] + DW, TOP + DH

    def hit_point(self, i, below):
        # where a shot from below (or above) first meets digit place i
        lines = shape(i, self.chars[i])
        if not lines:
            return LEFTS[i] + DW * 0.5, TOP + (DH if below else 0)
        best = None
        for (x0, y0, x1, y1, k) in lines:
            if k < 1.0:
                continue
            for (x, y) in ((x0, y0), (x1, y1)):
                key = y if below else -y
                if best is None or key > best[0] + 0.01:
                    best = (key, x, y, 1)
                elif abs(key - best[0]) <= 0.01:
                    best = (key, best[1] + x, y, best[3] + 1)
        return best[1] / best[3], best[2]

    def shatter(self, i, new, hx, hy, power, delay=0.0):
        if delay > 0:
            self.waiting.append([delay, i, new, hx, hy, power])
            return
        old = []
        for p in self.loose[i]:
            p.to = None  # pieces already on their way: send them off too
            p.start = None
            p.t = 0.0
            old.append(p)
        if not self.loose[i]:
            old = [Piece(line) for line in shape(i, self.chars[i])]
        for p in old:
            dx, dy = p.x - hx, p.y - hy
            d = math.sqrt(dx * dx + dy * dy) + 2.0
            sp = power * random.uniform(0.45, 1.25)
            p.vx = dx / d * sp + random.uniform(-14, 14)
            p.vy = dy / d * sp + random.uniform(-14, 14)
            p.va = random.uniform(-10, 10)
        self.chars[i] = new
        self.flash[i] = 0.0
        shuffle(old)
        target = shape(i, new)
        keep = []
        for n, line in enumerate(target):
            if n < len(old):
                p = old[n]
            else:
                # more lines than the old digit had: from the blast itself
                p = Piece(line)
                p.x, p.y, p.h = hx, hy, 1.0
                a = random.uniform(0, 6.283)
                sp = power * random.uniform(0.3, 0.9)
                p.vx, p.vy = math.cos(a) * sp, math.sin(a) * sp
                p.va = random.uniform(-10, 10)
            p.aim(line, FLY + random.uniform(0.0, SPREAD))
            keep.append(p)
        for p in old[len(target):]:
            p.go = FADE
            self.dust.append(p)
        self.loose[i] = keep

    def assemble(self, chars):
        # back on screen: every digit flies in from all round
        for i in range(4):
            self.chars[i] = chars[i]
            pieces = []
            for line in shape(i, chars[i]):
                p = Piece(line)
                a = random.uniform(0, 6.283)
                r = random.uniform(14, 36)
                p.x = (line[0] + line[2]) * 0.5 + math.cos(a) * r
                p.y = (line[1] + line[3]) * 0.5 + math.sin(a) * r
                p.a = random.uniform(0, 6.283)
                p.aim(line, random.uniform(0.0, 0.3))
                pieces.append(p)
            self.loose[i] = pieces
        self.dust = []
        self.waiting = []

    def ping(self, i, strength=1.0):
        # a hit that doesn't break it: it flashes and shakes
        self.flash[i] = max(self.flash[i], strength)
        self.shake[i] = max(self.shake[i], 0.25 * strength)

    def step(self, dt):
        for w in self.waiting:
            w[0] -= dt
        for w in [w for w in self.waiting if w[0] <= 0]:
            self.waiting.remove(w)
            self.shatter(w[1], w[2], w[3], w[4], w[5])
        for i in range(4):
            if self.flash[i] > 0:
                self.flash[i] = max(0.0, self.flash[i] - dt * 2.2)
            if self.shake[i] > 0:
                self.shake[i] = max(0.0, self.shake[i] - dt)
            ps = self.loose[i]
            if not ps:
                continue
            home = True
            for p in ps:
                if not p.home:
                    p.step(dt)
                    home = home and p.home
            if home:
                self.loose[i] = []
                self.flash[i] = 0.8  # it locks together with a flash
        if self.dust:
            for p in self.dust:
                p.step(dt)
            self.dust = [p for p in self.dust if p.t < p.go]
