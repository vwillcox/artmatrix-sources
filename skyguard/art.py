# Skyguard's look, with no words: a glowing alien planet in layers (stars, a ringed moon,
# a far range, the ground's ridge and its coloured strata, dark rocks in front), little
# pixel sprites for the pods, the foes and the ship, the twisting lance, sparks, and a
# minimap strip across the top that curves like a planet's edge. lives are little ships
# bottom left, shockwaves are pips bottom right
import math
import random
from array import array

V = None  # vec.py
G = None  # game.py
P = None  # planet.py

BLACK = (0, 0, 0)
WHITE = (240, 245, 255)
MAX_SPARKS = 360
# the tables in one array, see vec.backdrop()
SKY, FLASH, RED, FAR, STRATA, LAVA, STAR1, STAR2, SPACE = 0, 128, 256, 384, 432, 496, 560, 688, 816
STRATA_LEN = 64

# looks: sky top and horizon, far range top and foot and its ridge, the ridge's glow and
# the row under it, the layers, the rocks in front and their edge, the moon lit and dark,
# and its ring
LOOKS = (
    ("violet", (8, 0, 20), (40, 8, 60), (52, 18, 88), (18, 6, 36), (130, 60, 200), (255, 120, 240), (150, 50, 150),
     ((200, 40, 170), (130, 24, 140), (70, 22, 120), (34, 44, 130), (16, 16, 70), (6, 6, 26)),
     (8, 2, 14), (90, 34, 110), (255, 210, 160), (60, 30, 50), (170, 130, 220)),
    ("emerald", (0, 6, 10), (4, 34, 40), (8, 52, 56), (2, 20, 24), (40, 160, 140), (140, 255, 120), (40, 140, 70),
     ((60, 200, 90), (20, 140, 110), (10, 90, 120), (20, 50, 110), (10, 24, 60), (2, 8, 22)),
     (2, 10, 8), (30, 110, 70), (230, 255, 220), (30, 60, 50), (120, 220, 200)),
    ("ember", (10, 0, 0), (60, 12, 4), (80, 22, 12), (30, 6, 6), (200, 70, 30), (255, 190, 60), (170, 70, 20),
     ((240, 110, 20), (190, 50, 20), (120, 24, 30), (70, 14, 40), (34, 8, 30), (12, 2, 10)),
     (12, 2, 2), (120, 40, 10), (255, 240, 200), (70, 40, 30), (240, 170, 90)),
    ("ice", (0, 2, 12), (10, 30, 70), (30, 50, 100), (10, 18, 44), (110, 160, 230), (200, 250, 255), (70, 140, 190),
     ((120, 220, 255), (60, 150, 230), (40, 90, 190), (40, 50, 150), (22, 24, 90), (6, 8, 30)),
     (2, 4, 14), (60, 100, 160), (255, 250, 230), (40, 50, 80), (200, 220, 255)),
    ("coral", (6, 0, 8), (50, 10, 30), (70, 20, 50), (26, 6, 22), (220, 90, 120), (255, 150, 130), (170, 60, 80),
     ((255, 110, 110), (220, 60, 110), (40, 150, 160), (20, 100, 130), (12, 40, 70), (4, 10, 24)),
     (10, 2, 8), (120, 40, 60), (220, 255, 250), (40, 60, 60), (255, 190, 200)),
    ("acid", (2, 4, 0), (24, 30, 4), (40, 46, 10), (14, 18, 4), (170, 190, 40), (230, 255, 60), (130, 150, 20),
     ((210, 230, 40), (150, 170, 30), (110, 60, 140), (70, 30, 120), (30, 14, 60), (8, 4, 20)),
     (4, 6, 2), (90, 100, 20), (255, 230, 255), (60, 40, 70), (220, 160, 255)),
)
LOOK_NAMES = tuple(l[0] for l in LOOKS)

# sprites: rows of letters, each a colour below, '.' for none
INKS = {
    # the ship
    "s": (190, 210, 240), "d": (90, 110, 170), "c": (70, 230, 255), "W": (255, 255, 255),
    "m": (235, 50, 140), "e": (255, 160, 60),
    # raider
    "A": (160, 70, 255), "B": (215, 180, 255), "C": (255, 230, 60), "D": (255, 70, 190),
    # hunter
    "h": (200, 30, 30), "i": (255, 80, 30), "j": (255, 170, 40),
    # sower and mines
    "g": (50, 200, 90), "G": (160, 255, 170), "k": (30, 110, 50), "l": (190, 255, 60),
    "n": (150, 230, 40), "N": (210, 255, 120),
    # hive and motes
    "o": (230, 140, 20), "O": (255, 200, 60), "q": (255, 250, 200),
    # brute
    "t": (80, 120, 220), "T": (40, 60, 140), "u": (255, 130, 30), "v": (255, 40, 40),
    # pods
    "p": (70, 220, 255), "P": (20, 120, 170), "r": (255, 225, 160), "R": (255, 140, 50),
    # shots
    "x": (255, 60, 170), "y": (255, 120, 0), "Y": (255, 200, 80),
    "w": (255, 255, 255),
}
SHIP = ("...mm.......",
        "e.dssscc....",
        "edsssssssswW",
        "e.ddddsss...",
        "..mmm.......")
RAIDER = (("...AAA...", ".ABBBBBA.", "ABCBCBCBA", ".AAAAAAA.", "..D...D..", ".D.....D.", "D.......D"),
          ("...AAA...", ".ABBBBBA.", "ABCBCBCBA", ".AAAAAAA.", "..D...D..", "..D...D..", "...D.D..."))
HUNTER = (("h...h...h", ".i..i..i.", "..ijjji..", "hijjwjjih", "..ijjji..", ".i..i..i.", "h...h...h"),
          ("....h....", "..i.i.i..", "...jjj...", "hijjwjjih", "...jjj...", "..i.i.i..", "....h...."))
SOWER = (("...ggggg...", ".gGGGGGGGg.", "gGwGwGwGwGg", ".ggggggggg.", "..k..k..k..", "..l..l..l.."),
         ("...ggggg...", ".gGGGGGGGg.", "gGkGkGkGkGg", ".ggggggggg.", "..k..k..k..", "..l..l..l.."))
MINE = (("..n..", ".nNn.", "nNwNn", ".nNn.", "..n.."),
        (".....", "..n..", ".nwn.", "..n..", "....."))
HIVE = (("..oo.oo..", ".oOOooOOo", ".oOqoOqOo", "oo.ooo.oo", "oOOooOOo.", "oOqooOqo.", ".oo..oo.."),
        ("..oo.oo..", ".oqqooqqo", ".oqOoqOqo", "oo.ooo.oo", "oqqooqqo.", "oqOooqOo.", ".oo..oo.."))
MOTE = ((".O.", "OqO", ".O."), ("O.O", ".q.", "O.O"))
BRUTE = (("....ttttt....", "..ttTTTTTtt..", ".tTTTuuuTTTt.", "ttTTuvvvuTTtt", "tTTTvvwvvTTTt",
          "ttTTuvvvuTTtt", ".tTTTuuuTTTt.", "..ttTTTTTtt..", "....ttttt...."),
         ("....ttttt....", "..ttTTTTTtt..", ".tTTTuuuTTTt.", "ttTTuuvuuTTtt", "tTTTuvwvuTTTt",
          "ttTTuuvuuTTtt", ".tTTTuuuTTTt.", "..ttTTTTTtt..", "....ttttt...."))
POD = ((".ppp.", "pPwPp", "rrrrr", "R...R"), (".ppp.", "pPwPp", "rrrrr", ".R.R."))
BOLT = (".x.", "xwx", ".x.")
BIG_BOLT = ("yYy", "YwY", "yYy")
LIFE = (".mm....", "ssssccW", ".mm....")
PIP = (".c.", "cWc", ".c.")

FLAME = ((255, 255, 255), (200, 240, 255), (120, 210, 255), (60, 150, 255), (60, 90, 230), (80, 50, 200),
         (70, 30, 150), (40, 15, 80))
CORE = ((255, 255, 255), (220, 255, 255), (170, 240, 255), (120, 220, 255), (80, 190, 255), (60, 150, 240),
        (40, 110, 210), (30, 70, 160))
STRAND_A = ((255, 120, 255), (240, 90, 240), (210, 70, 230), (180, 60, 220), (150, 50, 200), (110, 40, 170),
            (80, 30, 140), (50, 20, 100))
STRAND_B = ((120, 255, 220), (90, 240, 210), (70, 220, 200), (50, 200, 190), (40, 170, 170), (30, 130, 140),
            (20, 100, 110), (10, 60, 70))
# a colour for each foe on the minimap and in its explosion
FOE_COLOURS = ((200, 120, 255), (255, 110, 40), (90, 230, 110), (255, 180, 40), (255, 230, 120), (110, 150, 255))
POD_COLOUR = (90, 230, 255)


def mix(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def scale(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def rgb(c):
    return int(c[0]) | (int(c[1]) << 8) | (int(c[2]) << 16)


def setup(vec, game, planet):
    global V, G, P
    V, G, P = vec, game, planet


def sprite(rows):
    w, h = len(rows[0]), len(rows)
    out = array("i", [0] * (2 + w * h))
    out[0] = w
    out[1] = h
    for j, line in enumerate(rows):
        for i, mark in enumerate(line):
            if mark != ".":
                c = INKS[mark]
                out[2 + j * w + i] = V.ink(c[0], c[1], c[2])
    return out


class Art:
    def __init__(self, trails=True, look="varied"):
        self.trails = trails
        self.look = look
        self.inks = {}
        self.ship = sprite(SHIP)
        self.raider = [sprite(r) for r in RAIDER]
        self.hunter = [sprite(r) for r in HUNTER]
        self.sower = [sprite(r) for r in SOWER]
        self.mine = [sprite(r) for r in MINE]
        self.hive = [sprite(r) for r in HIVE]
        self.mote = [sprite(r) for r in MOTE]
        self.brute = [sprite(r) for r in BRUTE]
        self.pod = [sprite(r) for r in POD]
        self.bolt = sprite(BOLT)
        self.big_bolt = sprite(BIG_BOLT)
        self.life = sprite(LIFE)
        self.pip = sprite(PIP)
        self.kinds = (self.raider, self.hunter, self.sower, self.hive, self.mote, self.brute)
        self.flame_inks = array("i", [V.ink(*c) for c in FLAME])
        self.lance_inks = array("i", [V.ink(*c) for c in CORE] + [V.ink(*c) for c in STRAND_A] +
                                [V.ink(*c) for c in STRAND_B] + [V.ink(255, 255, 255)])
        self.sparks = array("i", [0] * (1 + 7 * MAX_SPARKS))
        self.tabs = array("i", [0] * 944)
        self.info = array("i", [0] * 16)
        self.sp_info = array("i", [0] * 4)
        self.moon_info = array("i", [0] * 12)
        self.map_info = array("i", [0] * 6)
        self.lance_info = array("i", [0] * 6)
        self.dots = array("i", [0] * (1 + 3 * 64))
        self.far = bytearray(512)
        self.rocks = bytearray(256)
        self.wave = bytearray(1024)
        self.prof = bytearray(128)
        self.spec = P.new_spec()
        self.ring_pts = array("i", [0] * (1 + 2 * 48))
        self.ring_pts[0] = 48
        for i in range(48):
            a = i * 2 * math.pi / 48
            self.ring_pts[1 + i * 2] = int(math.cos(a) * 256)
            self.ring_pts[2 + i * 2] = int(math.sin(a) * 256)
        for i in range(128):
            self.tabs[STAR1 + i] = random.randrange(14, 96) if random.random() < 0.3 else 255
            self.tabs[STAR2 + i] = random.randrange(14, 100) if random.random() < 0.18 else 255
        self.world_seen = -1
        self.pal = LOOKS[0]
        self.t = 0.0
        self.shake = 0.0
        self.shake_k = 0.0
        self.flash = 0.0
        self.red = 0.0
        self.cracks = []  # each: [world x, y, then dx, dy steps...]
        self.warp_in = 0.0
        self.taken = 0.0
        self.cheer = 0.0
        self.moon_x = random.randrange(128)
        self.dead_at = None

    def ink(self, c, k=1.0):
        k = int(k * 10 + 0.5) / 10
        key = (c, k)
        v = self.inks.get(key)
        if v is None:
            v = V.ink(c[0] * k, c[1] * k, c[2] * k)
            self.inks[key] = v
        return v

    # ------------------------------------------------------------- the planet's look
    def prepare(self, g):
        # the tables and shapes for this planet: the moment a new one appears
        self.world_seen = g.world
        if self.look in LOOK_NAMES:
            pal = LOOKS[LOOK_NAMES.index(self.look)]
        else:
            pal = LOOKS[(g.world - 1) % len(LOOKS)]
        self.pal = pal
        (name, sky_top, sky_low, far_top, far_low, far_rim, rim, halo, layers, rock, rock_rim,
         moon_lit, moon_dark, ring) = pal
        tabs = self.tabs
        ink = V.ink
        for y in range(128):
            if y < 13:
                c = BLACK
            else:
                c = mix(sky_top, sky_low, min(1.0, (y - 13) / 90.0))
            tabs[SKY + y] = ink(*c)
            f = mix(c, (110, 110, 140), 0.55)
            tabs[FLASH + y] = ink(*f)
            r = mix(c, (110, 14, 0), 0.6 if y >= 13 else 0.0)
            tabs[RED + y] = ink(*r)
            tabs[SPACE + y] = ink(*scale(sky_top, 0.6 + 0.6 * y / 128))
        tabs[FAR] = ink(*far_rim)
        tabs[FAR + 1] = ink(*mix(far_rim, far_top, 0.6))
        for d in range(2, 48):
            tabs[FAR + d] = ink(*mix(far_top, far_low, min(1.0, (d - 2) / 30.0)))
        # the ground's layers: the ridge, its glow, then bands, each with a lit top row
        tabs[STRATA] = ink(*rim)
        tabs[STRATA + 1] = ink(*halo)
        lava = ((255, 240, 120), (255, 160, 40), (230, 70, 10), (160, 30, 10), (90, 10, 10), (40, 4, 4))
        d = 2
        band = 0
        thick = (3, 4, 5, 6, 7, 8, 9, 10)
        while d < STRATA_LEN:
            n = thick[band] if band < len(thick) else 12
            c = layers[min(band, len(layers) - 1)]
            l = lava[min(band, len(lava) - 1)]
            for j in range(n):
                if d >= STRATA_LEN:
                    break
                k = 1.25 if j == 0 else 1.0 - 0.25 * j / n
                tabs[STRATA + d] = ink(*scale(c, k))
                tabs[LAVA + d] = ink(*scale(l, k))
                d += 1
            band += 1
        tabs[LAVA] = ink(255, 255, 200)
        tabs[LAVA + 1] = ink(255, 180, 60)
        self.star1 = ink(80, 80, 110)
        self.star2 = ink(170, 170, 210)
        # the shapes: the far range, the rocks in front, the waves in the layers, the minimap
        P.make(self.far, self.spec, 512, 104, 58, 100, (
            ((1, 2), (6, 12), 0), ((3, 6), (8, 16), 1), ((7, 12), (4, 8), 1), ((15, 22), (1, 3), 1)))
        P.make(self.rocks, self.spec, 256, -6, 0, 14, (((3, 5), (-12, -8), 1), ((9, 13), (-6, -3), 1)))
        P.make(self.wave, self.spec, 1024, 3, 0, 7, (((2, 4), (2, 3), 0), ((9, 14), (1, 2), 0)))
        P.squeeze(g.near, 1024, self.prof, 76, 44)
        self.rim = rim
        self.rock_rim = ink(*rock_rim)
        self.rock = ink(*rock)
        self.moon_lit = ink(*moon_lit)
        self.moon_dark = ink(*moon_dark)
        self.moon_ring = ink(*ring)
        self.map_ground = ink(*scale(rim, 0.45))
        self.map_arc = ink(*scale(far_rim, 0.5))
        self.map_lit = ink(*rim)

    # ------------------------------------------------------------------ frame
    def draw(self, fb, g, dt):
        self.t += dt
        if self.world_seen != g.world:
            self.prepare(g)
        self.events(g)
        if self.shake > 0:
            self.shake -= dt
            k = self.shake_k * min(1.0, self.shake * 3)
            jx = int(random.uniform(-k, k))
            V.params[24] = int(random.uniform(-k, k))
        else:
            jx = 0
            V.params[24] = 0
        cam = (int(g.cam) + jx) & 1023
        self.cam = cam
        self.backdrop(fb, g, cam)
        st = g.state
        self.draw_pods(fb, g, cam)
        self.draw_foes(fb, g, cam)
        self.draw_shots(fb, g, cam)
        if st != G.DYING and st != G.OVER:
            self.draw_ship(fb, g, cam, dt)
        self.draw_sparks(fb, dt, cam)
        self.draw_shock(fb, g, cam)
        if g.planet or g.fall_t >= 0:
            self.draw_rocks(fb, g, cam)
        if self.cracks:
            self.draw_cracks(fb, g, cam)
        V.params[24] = 0
        self.hud(fb, g, cam)

    def backdrop(self, fb, g, cam):
        info = self.info
        ground = g.planet or g.fall_t >= 0
        drop = int(g.drop)
        info[0] = cam
        info[1] = (cam >> 1) & 511
        info[2] = (cam >> 3) & 127
        info[3] = (cam >> 2) & 127
        info[4] = drop
        info[5] = int(drop * 0.6)
        sky = SKY if ground else SPACE
        if self.flash > 0:
            sky = FLASH
        elif self.red > 0 or (g.cracking() and int(self.t * 12) & 1 and g.crack_t > 1.0):
            sky = RED
        info[6] = sky
        info[7] = FAR
        lava = g.cracking() and g.crack_t > 0.8 and (g.crack_t > 1.8 or int(self.t * 10) & 1)
        if not g.planet and g.fall_t >= 0:
            lava = True
        info[8] = LAVA if lava else STRATA
        info[9] = STRATA_LEN
        info[10] = STAR1
        info[11] = STAR2
        info[12] = self.star1
        info[13] = self.star2
        info[14] = 1 if ground else 0
        info[15] = 1 if ground else 0
        # the moon, drifting very slowly as the ship goes round
        mi = self.moon_info
        r = 9 if ground else 13
        mx = (self.moon_x - (cam >> 4)) % 176 - 24
        my = 36 if ground else 50
        mi[0] = mx
        mi[1] = my
        mi[2] = r
        mi[3] = -4
        mi[4] = self.moon_lit
        mi[5] = self.moon_dark
        mi[7] = info[1]
        mi[8] = info[5]
        mi[9] = info[15]
        V.backdrop(fb, V.params, g.near, self.far, self.wave, self.tabs, info)
        if -2 * r < mx < 128 + 2 * r:
            V.moon(fb, V.params, self.far, mi)
            V.ellipse(fb, V.params, self.ring_pts, mx, my, r * 2, r // 3 + 1, self.moon_ring, r)

    def draw_rocks(self, fb, g, cam):
        si = self.sp_info
        si[0] = (cam * 3 >> 1) & 255
        si[1] = int(g.drop * 1.4)
        si[2] = self.rock_rim
        si[3] = self.rock
        V.spires(fb, V.params, self.rocks, si)

    def screen_x(self, x, cam):
        sx = (int(x) - cam) & 1023
        return sx - 1024 if sx > 1000 else sx

    def draw_pods(self, fb, g, cam):
        blit = V.blit
        p_ = V.params
        step = int(self.t * 6) & 1
        for p in g.pods:
            if p.state == G.GONE:
                continue
            sx = self.screen_x(p.x, cam)
            if sx < -6 or sx > 133:
                continue
            y = int(p.y) - 2
            if p.state == G.WALK and p.t < 0:
                # beamed down: a column of light, and the pod coming together in it
                k = 1.0 + p.t / 0.9
                beam = self.ink(POD_COLOUR, 0.25 + 0.3 * k)
                V.line(fb, p_, sx, G.TOP, sx, y, beam)
                V.gather(fb, p_, self.pod[0], sx - 2, y, 0, int(max(0.0, k) * 256), int(p.x * 7) & 65535)
                continue
            if self.cheer > 0 and p.state == G.WALK:
                y -= int(abs(math.sin(self.t * 9 + p.x)) * 4)
            frame = step if (p.state == G.WALK and p.vx) else 1
            if p.state == G.HELD or p.state == G.FALL:
                frame = (int(self.t * 10) & 1)
            blit(fb, p_, self.pod[frame], sx - 2, y, 0, 0)

    def draw_foes(self, fb, g, cam):
        blit = V.blit
        p_ = V.params
        anim = int(self.t * 5) & 1
        fast = int(self.t * 12) & 1
        white = self.ink(WHITE)
        for f in g.foes:
            if not f.alive:
                continue
            sx = self.screen_x(f.x, cam)
            if sx < -10 or sx > 137:
                continue
            k = f.kind
            frames = self.kinds[k]
            fr = frames[fast if (k == G.HUNTER or k == G.MOTE) else anim]
            if k == G.RAIDER and f.state == G.LIFT:
                fr = frames[1]
            w = fr[0]
            h = fr[1]
            x = sx - (w >> 1)
            y = int(f.y) - (h >> 1)
            if f.state == G.COME:
                V.gather(fb, p_, fr, x, y, 0, int(min(1.0, f.t / 0.8) * 256), int(f.ph * 9999) & 65535)
            else:
                blit(fb, p_, fr, x, y, 1 if f.vx < 0 and k == G.BRUTE else 0, white if f.flash > 0 else 0)
            if k == G.RAIDER and f.state == G.LIFT and f.y < G.TOP + 14 and fast:
                # nearly away with a pod: it flashes
                blit(fb, p_, fr, x, y, 0, self.ink((255, 60, 60)))
        mines = self.mine
        for m in g.mines:
            sx = self.screen_x(m[0], cam)
            if -4 < sx < 132:
                fr = mines[(int(self.t * 4 + m[0]) & 1) if m[2] > 3 else fast]
                blit(fb, p_, fr, sx - 2, int(m[1]) - 2, 0, 0)

    def draw_shots(self, fb, g, cam):
        blit = V.blit
        p_ = V.params
        for b in g.bolts:
            sx = self.screen_x(b[0], cam)
            if -3 < sx < 131:
                blit(fb, p_, self.big_bolt if b[5] else self.bolt, sx - 1, int(b[1]) - 1, 0, 0)
        li = self.lance_info
        ph = int(self.t * 60)
        for L in g.lances:
            li[0] = self.screen_x(L[0], cam)
            li[1] = int(L[1])
            li[2] = L[2]
            li[3] = int(L[3])
            li[4] = int(L[4])
            li[5] = ph
            V.lance(fb, V.params, li, self.lance_inks)

    def draw_ship(self, fb, g, cam, dt):
        if g.warp_t >= 0:
            return
        sx = self.screen_x(g.sx, cam)
        sy = int(g.sy)
        face = g.face
        if g.state == G.ARRIVE:
            k = min(1.0, g.state_t / (G.ARRIVE_TIME * 0.8))
            V.gather(fb, V.params, self.ship, sx - 6, sy - 2, 1 if face < 0 else 0, int(k * 256), 4321)
            return
        if self.warp_in > 0:
            self.warp_in -= dt
            k = 1.0 - self.warp_in / 0.35
            V.gather(fb, V.params, self.ship, sx - 6, sy - 2, 1 if face < 0 else 0, int(max(0.0, k) * 256), 777)
            return
        if g.safe_t > 0 and int(self.t * 14) & 1:
            return
        thrust = g.throttle if g.turn_t <= 0 else 0.0
        length = int(3 + thrust * 17 + abs(g.svx) * 0.04)
        V.flame(fb, V.params, sx - face * 7, sy, face, length, int(self.t * 1000) & 65535, self.flame_inks)
        V.blit(fb, V.params, self.ship, sx - 6, sy - 2, 1 if face < 0 else 0, 0)
        if self.trails and thrust > 0.2:
            self.spark(g.sx - face * (8 + length * 0.6), g.sy + random.uniform(-1, 1), 0.0, random.uniform(-3, 3),
                       (60, 150, 255), random.randrange(250, 500), flags=2)

    def draw_sparks(self, fb, dt, cam):
        V.sparks(fb, V.params, self.sparks, int(dt * 1000), cam)
        if self.flash > 0:
            self.flash -= dt
        if self.red > 0:
            self.red -= dt
        if self.cheer > 0:
            self.cheer -= dt
        if self.taken > 0:
            self.taken -= dt

    def draw_shock(self, fb, g, cam):
        if g.shock_t < 0:
            return
        k = min(1.0, g.shock_t / G.SHOCK_TIME)
        r = int(G.SHOCK_REACH * k)
        x = self.screen_x(g.shock_x, cam)
        y = int(g.shock_y)
        V.ring(fb, V.params, x, y, r, self.ink(WHITE, 1.0 - 0.5 * k))
        if r > 4:
            V.ring(fb, V.params, x, y, r - 3, self.ink((80, 220, 255), 0.9 - 0.6 * k))
        if r > 10:
            V.ring(fb, V.params, x, y, r - 8, self.ink((80, 120, 255), 0.6 - 0.5 * k))

    def draw_cracks(self, fb, g, cam):
        # the ground splitting: jagged glowing lines growing down from the ridge
        if not g.cracking():
            if g.fall_t < 0:
                self.cracks = []
                return
        prog = min(1.0, g.crack_t / (G.CRACK_TIME * 0.8)) if g.crack_t >= 0 else 1.0
        hot = self.ink((255, 230, 120) if int(self.t * 16) & 1 else (255, 140, 30))
        drop = int(g.drop)
        for c in self.cracks:
            x = self.screen_x(c[0], cam)
            if x < -40 or x > 168:
                continue
            y = c[1] + drop
            n = (len(c) - 2) // 2
            shown = int(n * prog + 0.999)
            for i in range(shown):
                nx = x + c[2 + i * 2]
                ny = y + c[3 + i * 2]
                V.line(fb, V.params, x, y, nx, ny, hot)
                x, y = nx, ny

    # ------------------------------------------------------------- effects
    def spark(self, x, y, vx, vy, colour, life, flags=0):
        sp = self.sparks
        k = sp[0]
        if k >= MAX_SPARKS:
            return
        b = 1 + k * 7
        sp[b] = int(x * 16) & 16383
        sp[b + 1] = int(y * 16)
        sp[b + 2] = int(vx * 16)
        sp[b + 3] = int(vy * 16)
        sp[b + 4] = life
        sp[b + 5] = rgb(colour)
        sp[b + 6] = flags
        sp[0] = k + 1

    def burst(self, x, y, colour, n, speed=45, flags=0, life=(300, 900)):
        for _ in range(n):
            a = random.random() * 6.283
            v = random.uniform(0.25, 1.0) * speed
            self.spark(x, y, math.cos(a) * v, math.sin(a) * v, colour, random.randrange(life[0], life[1]), flags)

    def kick(self, t, k):
        # the screen shakes for t seconds, up to k px
        self.shake_k = k if self.shake <= 0 else max(self.shake_k, k)
        self.shake = max(self.shake, t)

    def events(self, g):
        for e in g.events:
            kind = e[0]
            if kind == "boom":
                c = FOE_COLOURS[e[1]]
                big = e[1] == G.BRUTE
                self.burst(e[2], e[3], c, 26 if big else 14, 70 if big else 48)
                self.burst(e[2], e[3], WHITE, 8 if big else 4, 30)
                if big:
                    self.kick(0.25, 2)
            elif kind == "hit":
                self.burst(e[2], e[3], WHITE, 5, 30)
            elif kind == "pop":
                self.burst(e[1], e[2], (190, 255, 60), 5, 25)
            elif kind == "drop":
                self.burst(e[1], e[2], POD_COLOUR, 6, 20)
            elif kind == "catch":
                self.burst(e[1], e[2], (120, 255, 160), 10, 30)
            elif kind == "saved" or kind == "land":
                self.burst(e[1], e[2], (120, 255, 160), 12 if kind == "saved" else 5, 26)
                for _ in range(6 if kind == "saved" else 0):
                    self.spark(e[1] + random.uniform(-3, 3), e[2], 0, random.uniform(-40, -15), WHITE, 700, 2)
            elif kind == "taken":
                self.taken = 0.8
                self.burst(e[1], e[2], (255, 60, 60), 18, 40)
            elif kind == "splat":
                self.burst(e[1], e[2], (255, 140, 50), 14, 35, flags=1)
                self.burst(e[1], e[2], POD_COLOUR, 8, 25, flags=1)
            elif kind == "mutate":
                self.burst(e[1], e[2], (255, 60, 30), 20, 50)
            elif kind == "grab":
                self.burst(e[1], e[2], (255, 70, 190), 6, 20)
            elif kind == "dead":
                self.burst(e[2], e[3], (255, 255, 255), 30, 90, life=(400, 1300))
                self.burst(e[2], e[3], (255, 150, 40), 40, 70, life=(400, 1400))
                self.burst(e[2], e[3], (60, 150, 255), 24, 50, flags=1, life=(500, 1500))
                self.kick(0.6, 3)
                self.red = 0.15
            elif kind == "shock":
                self.flash = 0.12
                self.kick(0.3, 2)
            elif kind == "warp_out":
                self.burst(e[1], e[2], (200, 120, 255), 24, 60)
                self.burst(e[1], e[2], WHITE, 10, 30)
            elif kind == "warp_in":
                self.warp_in = 0.35
                self.burst(e[1], e[2], (200, 120, 255), 16, 40)
            elif kind == "respawn":
                self.warp_in = 0.5
            elif kind == "crack":
                self.make_cracks(g)
                self.kick(G.CRACK_TIME, 1)
            elif kind == "shatter":
                self.flash = 0.25
                self.kick(1.2, 4)
                self.shatter(g)
            elif kind == "planet":
                self.kick(0.4, 1)
            elif kind == "clear":
                self.cheer = 1.6
            elif kind == "sow":
                self.spark(e[1], e[2], 0, 0, (190, 255, 60), 250)
            elif kind == "blast":
                self.burst(e[1], e[2], (255, 140, 30), 6, 30)
        g.events = []

    def make_cracks(self, g):
        cracks = []
        for i in range(9):
            x = (self.cam + random.uniform(-60, 188)) % 1024
            y = g.near[int(x) & 1023]
            pts = [x, y]
            dx = random.choice((-1, 1))
            for j in range(random.randrange(5, 9)):
                pts.append(int(dx * random.uniform(1, 7)))
                pts.append(int(random.uniform(2, 6)))
                if random.random() < 0.4:
                    dx = -dx
            cracks.append(pts)
        self.cracks = cracks

    def shatter(self, g):
        # the ground in view breaks into pieces that fall away
        rim = self.rim
        layers = self.pal[8]
        for i in range(110):
            x = self.cam + random.uniform(0, 128)
            gy = g.near[int(x) & 1023]
            y = gy + random.uniform(0, 30)
            c = rim if y - gy < 3 else layers[min(len(layers) - 1, int((y - gy) / 6))]
            if random.random() < 0.3:
                c = (255, 160, 40)
            self.spark(x, y, random.uniform(-25, 25), random.uniform(-60, 10), c, random.randrange(900, 2200),
                       1 | (4 if random.random() < 0.5 else 0))

    # ------------------------------------------------------------------- HUD
    def hud(self, fb, g, cam):
        # the minimap: the whole planet, 8 px of world to a column
        d = self.dots
        n = 0
        ground = g.planet and g.drop < 20
        if ground and g.pods:
            for p in g.pods:
                if p.state != G.GONE and n < 60:
                    b = 1 + n * 3
                    d[b] = (int(p.x) & 1023) >> 3
                    d[b + 1] = 9 if p.state == G.WALK else self.map_y(p.y)
                    d[b + 2] = self.ink(POD_COLOUR)
                    n += 1
        blink = int(self.t * 8) & 1
        for f in g.foes:
            if f.alive and n < 62:
                b = 1 + n * 3
                d[b] = (int(f.x) & 1023) >> 3
                d[b + 1] = self.map_y(f.y)
                c = FOE_COLOURS[f.kind]
                if f.kind == G.RAIDER and f.state == G.LIFT:
                    c = (255, 255, 255) if blink else (255, 40, 40)
                d[b + 2] = self.ink(c, 0.6 if f.state == G.COME else 1.0)
                n += 1
        if g.state in (G.PLAY, G.CLEAR, G.ARRIVE) and g.warp_t < 0:
            b = 1 + n * 3
            d[b] = (int(g.sx) & 1023) >> 3
            d[b + 1] = self.map_y(g.sy)
            d[b + 2] = self.ink(WHITE)
            n += 1
            d[b + 3] = (d[b] + 1) & 127
            d[b + 4] = d[b + 1]
            d[b + 5] = d[b + 2]
            n += 1
        d[0] = n
        mi = self.map_info
        mi[0] = 1 if ground else 0
        mi[1] = self.map_ground
        red = self.taken > 0 and blink
        mi[2] = self.ink((255, 40, 40), 0.8) if red else self.map_arc
        mi[3] = self.map_lit
        mi[4] = self.ink(WHITE, 0.55)
        mi[5] = cam >> 3
        V.minimap(fb, V.params, self.prof, d, mi)
        # spare ships, bottom left; shockwaves, bottom right
        for i in range(min(5, max(0, g.lives - 1))):
            V.blit(fb, V.params, self.life, 2 + i * 9, 123, 0, 0)
        for i in range(g.shocks):
            V.blit(fb, V.params, self.pip, 123 - i * 5, 123, 0, 0)

    def map_y(self, y):
        r = int((y - G.TOP) * 9 / 106)
        return 0 if r < 0 else 9 if r > 9 else r

    # ------------------------------------------------------------ after a game
    def ladder(self, fb, g, history, t, length):
        # a bar for each recent game's last wave, the new one growing in and the best
        # capped in white, over the planet drifting by
        if self.world_seen != g.world:
            self.prepare(g)
        V.params[24] = 0
        cam = int(self.t * 12) & 1023
        self.t += 0.033
        self.backdrop(fb, g, cam)
        if g.planet or g.fall_t >= 0:
            self.draw_rocks(fb, g, cam)
        if not history:
            return
        shown = history[-10:]
        best = max(history)
        top = max(10, best)
        w = 120 // max(len(shown), 4)
        bw = max(3, w - 4)
        x0 = (128 - w * len(shown)) // 2
        grow = min(1.0, t / (length * 0.45))
        rim = self.rim
        dim = scale(rim, 0.55)
        for i, lv in enumerate(shown):
            last = i == len(shown) - 1
            h = int(88 * lv / top * (grow if last else 1.0))
            x = x0 + i * w + (w - bw) // 2
            y = 112 - h
            V.bar(fb, V.params, x, y, bw, h, self.ink((0, 0, 0)))
            c = self.ink(rim if last else dim)
            V.line(fb, V.params, x, 112, x, y, c)
            V.line(fb, V.params, x + bw - 1, 112, x + bw - 1, y, c)
            V.line(fb, V.params, x, y, x + bw - 1, y, c)
            if last:
                hatch = self.ink(rim, 0.45)
                for yy in range(110, y, -3):
                    V.line(fb, V.params, x + 1, yy, x + bw - 2, yy, hatch)
            if lv == best and (not last or grow >= 1.0):
                cap = self.ink(WHITE, 0.6 + 0.4 * (int(t * 6) & 1) if last else 0.85)
                V.line(fb, V.params, x - 1, y - 2, x + bw, y - 2, cap)
        # a tick for every ten waves up the side
        for lv in range(10, top + 1, 10):
            y = 112 - int(88 * lv / top)
            V.line(fb, V.params, 0, y, 2, y, self.ink(WHITE, 0.4))
