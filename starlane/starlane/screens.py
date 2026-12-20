# the docked screens, all pictures and no words: the trade (crates leaving the hold for
# the market and new ones coming in, with a money gauge), the star chart (the galaxy,
# then the neighbourhood and the route), and the hangar (the ship turning slowly with
# its fittings lit). also the launch tube
import math

wire = None
G = None  # galaxy.py
MK = None  # market.py
S = None  # ships.py
H = None  # hulls.py
MAP = None  # starmap.MAP

GREEN = (90, 255, 130)
DIM = (24, 120, 56)
FAINT = (10, 52, 26)
WHITE = (215, 255, 225)
AMBER = (255, 176, 48)
RED = (255, 64, 44)
CYAN = (90, 235, 215)

# 5x5 pictures of the goods, one row of five bits each, left bit first
GLYPHS = (
    (0b00100, 0b01110, 0b00100, 0b01110, 0b00100),  # grain
    (0b10101, 0b01010, 0b10101, 0b01010, 0b10101),  # textiles
    (0b01000, 0b00010, 0b10000, 0b00101, 0b01000),  # spices
    (0b00100, 0b00100, 0b11111, 0b00100, 0b00100),  # medicine
    (0b01010, 0b11111, 0b11011, 0b11111, 0b01010),  # machinery
    (0b10101, 0b11111, 0b10001, 0b11111, 0b10101),  # electronics
    (0b00000, 0b01110, 0b11111, 0b11111, 0b00000),  # alloys
    (0b01100, 0b11110, 0b11111, 0b01111, 0b00110),  # ore
    (0b00100, 0b01110, 0b01010, 0b01110, 0b01110),  # fuel cells
    (0b00100, 0b01010, 0b10001, 0b01010, 0b00100),  # luxuries
    (0b11111, 0b10101, 0b11111, 0b01010, 0b11111),  # robots
    (0b00000, 0b11111, 0b11100, 0b10000, 0b00000),  # arms
    (0b01110, 0b00100, 0b01110, 0b11111, 0b01110),  # relics
)
# 7x7 pictures of the fittings, in ships.EQUIPMENT order
KIT = {
    "pod": (0b0011100, 0b0111110, 0b1110111, 0b1100011, 0b1110111, 0b0111110, 0b0011100),
    "bay": (0b1111111, 0b1000001, 0b1011101, 0b1011101, 0b1011101, 0b1000001, 0b1111111),
    "decoys": (0b0001000, 0b0100010, 0b0001000, 0b1010101, 0b0001000, 0b0100010, 0b0001000),
    "scoop": (0b1000001, 0b1000001, 0b0100010, 0b0100010, 0b0011100, 0b0001000, 0b0001000),
    "beam": (0b0000000, 0b0000000, 0b1110000, 0b1111111, 0b1110000, 0b0000000, 0b0000000),
    "booster": (0b0011100, 0b0100010, 0b1001001, 0b1011101, 0b1001001, 0b0100010, 0b0011100),
    "autodock": (0b1111111, 0b1000001, 0b1001001, 0b1011101, 0b1001001, 0b1000001, 0b1111111),
    "tanks": (0b0110110, 0b1111111, 0b1111111, 0b1111111, 0b1111111, 0b1111111, 0b0110110),
    "lance": (0b0000000, 0b1100000, 0b1111000, 0b1111111, 0b1111000, 0b1100000, 0b0000000),
}
KIT_ORDER = ("pod", "bay", "decoys", "scoop", "beam", "booster", "autodock", "tanks", "lance")
DANGER = ((24, 140, 64), (90, 255, 130), (255, 176, 48), (255, 64, 44))
SAFE = DANGER[:2]  # the phosphor's end of the scale, which takes the CheerLights colour


def setup(wire_module, galaxy, market, ships, hulls, starmap):
    global wire, G, MK, S, H, MAP
    wire, G, MK, S, H, MAP = wire_module, galaxy, market, ships, hulls, starmap.MAP


def ease(t):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return t * t * (3 - 2 * t)


class Screens:
    def __init__(self, view):
        self.view = view
        self.glyph_cache = {}
        self.galaxy_img = None
        self.floor_img = None
        self.local = None
        self.local_key = None

    def repaint(self):
        # the phosphor's colour changed: forget the pictures drawn in the old one
        self.glyph_cache = {}
        self.galaxy_img = None
        self.floor_img = None

    def pen(self, c, k=1.0):
        return self.view.pen(c, k)

    def glyph(self, rows, c, size=5):
        key = (rows, c)
        img = self.glyph_cache.get(key)
        if img is None:
            img = image(size, size)
            img.pen = color.black
            img.clear()
            img.pen = self.pen(c)
            for y in range(size):
                bits = rows[y]
                for x in range(size):
                    if bits & (1 << (size - 1 - x)):
                        img.put(x, y)
            self.glyph_cache[key] = img
        return img

    # --------------------------------------------------------------- trade
    def trade(self, t, visit, career, system, length):
        # 0-35%: the cargo sold leaves for the market; 35-50%: costs; 50-85%: the new
        # cargo comes aboard; then a pause
        screen.pen = color.black
        screen.clear()
        day = career.day
        # the market: a row per good, its price here against the usual
        for g in range(len(MK.GOODS)):
            y = 4 + g * 9
            base = MK.GOODS[g][1]
            here = MK.price(system, g, day)
            k = here / base
            col = GREEN if k < 0.92 else AMBER if k > 1.08 else DIM
            if MK.illegal(g, system):
                col = RED
            screen.blit(self.glyph(GLYPHS[g], DIM), 3, y)
            screen.pen = self.pen(FAINT)
            screen.rectangle(11, y + 2, 34, 1)
            screen.pen = self.pen(col)
            screen.rectangle(11, y + 1, min(48, int(22 * k)), 3)
        # the hold
        cap = career.capacity()
        x0, y0, cols = 72, 4, 7
        for i in range(cap):
            x, y = x0 + (i % cols) * 6, y0 + (i // cols) * 6
            screen.pen = self.pen(FAINT)
            screen.rectangle(x + 2, y + 2, 1, 1)
        sold = []
        for g, n, price, profit in visit["sold"]:
            sold.extend([g] * n)
        bought = []
        for g, n, price in visit["bought"]:
            bought.extend([g] * n)
        f = t / length
        a = ease(f / 0.35)
        for i, g in enumerate(sold):
            start = x0 + (i % cols) * 6, y0 + (i // cols) * 6
            end = 50, 4 + g * 9
            k = ease(a * 1.6 - (i / max(1, len(sold))) * 0.6)
            if k >= 1.0:
                continue
            x = start[0] + (end[0] - start[0]) * k
            y = start[1] + (end[1] - start[1]) * k
            screen.blit(self.glyph(GLYPHS[g], WHITE if k > 0 else GREEN), int(x), int(y))
        b = ease((f - 0.5) / 0.35)
        for i, g in enumerate(bought):
            start = 50, 4 + g * 9
            end = x0 + (i % cols) * 6, y0 + (i // cols) * 6
            k = ease(b * 1.6 - (i / max(1, len(bought))) * 0.6)
            if k <= 0.0:
                continue
            x = start[0] + (end[0] - start[0]) * k
            y = start[1] + (end[1] - start[1]) * k
            screen.blit(self.glyph(GLYPHS[g], GREEN if k >= 1 else WHITE), int(x), int(y))
        # money: a gauge with a log scale, from 10 to 100,000
        start = visit["start"]
        income = sum(n * price for g, n, price, _ in visit["sold"])
        costs = visit["repair"] + visit["fuel_cost"] + sum(c for _, c in visit["kit"]) + visit["fine"]
        if f < 0.35:
            money = start + income * a
        elif f < 0.5:
            money = start + income - costs * ease((f - 0.35) / 0.15)
        else:
            money = start + income - costs + (visit["end"] - (start + income - costs)) * b
        self.gauge(119, 4, 120, money, start)
        if 0.35 < f < 0.5 and costs and int(t * 8) & 1:
            screen.pen = self.pen(AMBER)
            screen.rectangle(117, 2, 8, 1)

    def gauge(self, x, y, h, money, mark=None):
        def level(v):
            v = max(10.0, v)
            return min(1.0, (math.log(v) / 2.302585 - 1.0) / 4.0)
        screen.pen = self.pen(FAINT)
        screen.rectangle(x, y, 5, h)
        for k in range(5):
            screen.pen = self.pen(DIM)
            screen.rectangle(x - 2, y + h - 1 - int(h * k / 4), 2, 1)
        n = int(h * level(money))
        screen.pen = self.pen(GREEN)
        screen.rectangle(x, y + h - n, 5, n)
        if mark is not None:
            m = int(h * level(mark))
            screen.pen = self.pen(WHITE)
            screen.rectangle(x - 1, y + h - m, 7, 1)

    # --------------------------------------------------------------- chart
    def galaxy_image(self):
        img = image(128, 128)
        img.pen = color.black
        img.clear()
        m = MAP
        for i in range(0, len(m), 4):
            img.pen = self.pen(DANGER[m[i + 3]], 0.5 if m[i + 2] < 3 else 0.8)
            img.put(m[i], m[i + 1])
        return img

    def chart(self, t, here, dest, career, length):
        if self.galaxy_img is None:
            self.galaxy_img = self.galaxy_image()
        screen.pen = color.black
        screen.clear()
        R = G.RADIUS
        gx = int((here.x + R) / (2 * R) * 127.99)
        gy = int((R - here.y) / (2 * R) * 127.99)
        first = length * 0.3
        blink = int(t * 6) & 1
        if t < first:
            # the whole galaxy, and where we are in it
            screen.blit(self.galaxy_img, 0, 0)
            k = ease(t / first)
            box = int(40 - 30 * k)
            screen.pen = self.pen(WHITE)
            for x0, y0, w, h in ((gx - box, gy - box, box * 2, 1), (gx - box, gy + box, box * 2 + 1, 1),
                                 (gx - box, gy - box, 1, box * 2), (gx + box, gy - box, 1, box * 2)):
                screen.rectangle(x0, y0, w, h)
            if blink:
                screen.rectangle(gx - 1, gy - 1, 3, 3)
            return
        # the neighbourhood: stars by danger, the reach of a jump, the route
        mx, my = (here.x + dest.x) * 0.5, (here.y + dest.y) * 0.5
        if self.local_key != (here.key, dest.key):
            self.local = G.around(mx, my, 24.0)
            self.local_key = (here.key, dest.key)
        scale = 2.7
        cx, cy = 64, 64

        def at(s):
            return int(cx + (s.x - mx) * scale), int(cy - (s.y - my) * scale)
        wire.frame(128, 128)
        hx, hy = at(here)
        dx, dy = at(dest)
        wire.ring(screen, wire.params, hx, hy, int(career.jump_range() * scale), self.view.ink(DIM))
        for s in self.local:
            x, y = at(s)
            if not (0 <= x < 128 and 0 <= y < 128):
                continue
            screen.pen = self.pen(DANGER[min(3, int(s.danger * 4))], 0.9 if s.star < 3 else 0.6)
            if s.star < 2:
                screen.rectangle(x, y, 2, 2)
            else:
                screen.put(x, y)
            if s.key in career.visited:
                wire.ring(screen, wire.params, x, y, 3, self.view.ink(FAINT, 1.8))
        k = ease((t - first) / (length * 0.35))
        ex, ey = int(hx + (dx - hx) * k), int(hy + (dy - hy) * k)
        wire.line(screen, wire.params, hx, hy, ex, ey, self.view.ink(WHITE))
        wire.ring(screen, wire.params, hx, hy, 4, self.view.ink(GREEN))
        if k >= 1.0:
            r = 4 + int((t * 8) % 5)
            wire.ring(screen, wire.params, dx, dy, r, self.view.ink(AMBER))
        # a little picture of the destination's world type and danger at the foot
        screen.pen = self.pen(DANGER[min(3, int(dest.danger * 4))])
        screen.rectangle(4, 122, int(40 * dest.danger) + 2, 2)
        screen.pen = self.pen(CYAN)
        screen.rectangle(84, 122, int(40 * dest.police) + 2, 2)

    # --------------------------------------------------------------- hangar
    def floor(self):
        img = image(128, 128)
        img.pen = color.black
        img.clear()
        wire.frame(128, 128)
        ink = self.view.ink(FAINT, 1.6)
        horizon = 78
        for k in range(-8, 9):
            wire.line(img, wire.params, 64 + k * 6, horizon, 64 + k * 40, 127, ink)
        z = 1.0
        while z < 12:
            y = horizon + int(50 / z)
            if y < 128:
                wire.line(img, wire.params, 0, y, 127, y, ink)
            z *= 1.5
        wire.line(img, wire.params, 0, horizon, 127, horizon, self.view.ink(DIM))
        return img

    def hangar(self, t, career, visit, new_kit):
        if self.floor_img is None:
            self.floor_img = self.floor()
        screen.blit(self.floor_img, 0, 0)
        hull = H.HULLS[career.ship]
        g = self.view.model(career.ship)
        a = t * 0.6
        rad = hull["r"]
        d = rad * 3.1
        ex, ey, ez = math.sin(a) * d, rad * 0.9, math.cos(a) * d
        cam = self.view.hangar_cam
        cam.look(ex, ey, ez, 0.0, -rad * 0.15, 0.0)
        wire.frame(128, 128)
        wire.params[21] = 56
        wire.colours(self.view.ink(GREEN), self.view.ink(DIM))
        wire.place((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0),
                   (ex, ey, ez), cam.r, cam.u, cam.f, (0.4, 0.8, 0.45), near=1.0)
        wire.draw(screen, g, wire.params, wire.work)
        # fittings along the foot: lit when owned, flashing when just bought
        blink = int(t * 5) & 1
        for i, key in enumerate(KIT_ORDER):
            owned = key in career.equipment
            col = WHITE if (key in new_kit and blink) else GREEN if owned else FAINT
            screen.blit(self.glyph(KIT[key], col, 7), 2 + i * 14, 112)
        # missiles and decoys as pips, rank as chevrons
        screen.pen = self.pen(WHITE)
        for i in range(career.missiles):
            screen.rectangle(4 + i * 4, 4, 2, 5)
        screen.pen = self.pen(CYAN)
        for i in range(career.decoys):
            screen.rectangle(4 + i * 4, 11, 2, 2)
        level = 0
        for i, (need, name) in enumerate(S.RANKS):
            if career.kills >= need:
                level = i
        for i in range(level):
            x, y = 120, 4 + i * 5
            screen.pen = self.pen(AMBER)
            screen.rectangle(x - 3, y, 1, 1)
            screen.rectangle(x - 2, y + 1, 1, 1)
            screen.rectangle(x - 1, y + 2, 2, 1)
            screen.rectangle(x + 1, y + 1, 1, 1)
            screen.rectangle(x + 2, y, 1, 1)
        # hull and law lamps
        screen.pen = self.pen((GREEN, AMBER, RED)[career.legal])
        screen.rectangle(60, 4, 8, 3)

    # ------------------------------------------------------------ memorial
    def memorial(self, t, length, ship, kills, generations):
        # a commander whose pod was caught: their last ship turning slowly in the dark,
        # fading, their rank beneath, and a light for each commander so far
        screen.pen = color.black
        screen.clear()
        fade = min(1.0, t / 1.2) * min(1.0, (length - t) / 1.5)
        fade = max(0.0, fade)
        # a few faint stars
        rnd = G.Rand(generations * 7 + 3)
        for _ in range(26):
            x, y = rnd.randrange(128), rnd.randrange(100)
            tw = 0.5 + 0.5 * math.sin(t * 1.7 + x * 0.3 + y)
            screen.pen = self.pen(DIM, 0.4 + 0.6 * tw * fade)
            screen.put(x, y)
        hull = H.HULLS[ship]
        g = self.view.model(ship)
        a = 0.7 + t * 0.35
        rad = hull["r"]
        d = rad * 3.3
        ex, ey, ez = math.sin(a) * d, rad * 0.7, math.cos(a) * d
        cam = self.view.hangar_cam
        cam.look(ex, ey, ez, 0.0, 0.0, 0.0)
        wire.frame(128, 128)
        wire.params[21] = 52
        wire.colours(self.view.ink(DIM, 0.3 + 0.9 * fade), self.view.ink(FAINT, 0.4 + 0.8 * fade))
        wire.place((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0),
                   (ex, ey, ez), cam.r, cam.u, cam.f, (0.4, 0.8, 0.45), near=1.0)
        wire.draw(screen, g, wire.params, wire.work)
        # their rank, as on the hangar wall
        level = 0
        for i, (need, name) in enumerate(S.RANKS):
            if kills >= need:
                level = i
        x0 = 64 - level * 4
        screen.pen = self.pen(AMBER, 0.25 + 0.6 * fade)
        for i in range(level):
            x, y = x0 + i * 8 + 3, 90
            screen.rectangle(x - 3, y, 1, 1)
            screen.rectangle(x - 2, y + 1, 1, 1)
            screen.rectangle(x - 1, y + 2, 2, 1)
            screen.rectangle(x + 1, y + 1, 1, 1)
            screen.rectangle(x + 2, y, 1, 1)
        # one light per commander: the last one flares, then dims to join the rest
        n = min(generations, 12)
        x0 = 64 - (n * 9 - 3) // 2
        for i in range(n):
            x, y = x0 + i * 9, 108
            last = i == n - 1
            if last:
                k = max(0.0, 1.0 - t / (length * 0.6))
                col = WHITE if k > 0.5 else GREEN
                bright = (0.35 + 0.65 * k) * max(0.2, fade)
            else:
                col, bright = DIM, 0.8 * max(0.2, fade)
            screen.pen = self.pen(col, bright)
            screen.rectangle(x + 1, y, 1, 3)
            screen.rectangle(x, y + 1, 3, 1)
        if n < generations:
            screen.pen = self.pen(FAINT, max(0.2, fade))
            screen.rectangle(x0 - 6, y + 1, 2, 1)

    # --------------------------------------------------------------- launch
    def tube(self, t, angle, length):
        # the launch tube: slot-shaped frames rushing past, opening on to space
        screen.pen = color.black
        screen.clear()
        wire.frame(128, 128)
        k = t / length
        speed = 0.5 + k * 2.5
        c, s = math.cos(angle), math.sin(angle)
        for i in range(9):
            z = ((i / 9.0) - t * speed) % 1.0
            z = 0.12 + z * 3.0
            hw, hh = 46 / z, 18 / z
            if hw > 300:
                continue
            shade = max(0.15, min(1.0, 1.2 - z * 0.3))
            ink = self.view.ink(GREEN, round(shade, 1))
            pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
            q = [(int(64 + x * c - y * s), int(64 + x * s + y * c)) for x, y in pts]
            for j in range(4):
                a, b = q[j], q[(j + 1) % 4]
                wire.line(screen, wire.params, a[0], a[1], b[0], b[1], ink)
        # the way out at the far end
        hw, hh = 46 / 3.1, 18 / 3.1
        if k > 0.5:
            hw *= 1 + (k - 0.5) * 6
            hh *= 1 + (k - 0.5) * 6
        pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        q = [(int(64 + x * c - y * s), int(64 + x * s + y * c)) for x, y in pts]
        for j in range(4):
            a, b = q[j], q[(j + 1) % 4]
            wire.line(screen, wire.params, a[0], a[1], b[0], b[1], self.view.ink(WHITE))
