# Coast Road's look. Fills the camera block and colour tables, then hands the work to
# vec.py's kernels: road() paints the ground, backdrop() the sky and hills above it,
# place() and run_jobs() the tunnels, bridges, gates, roadside things and traffic.
# Then the roadster, sparks and the HUD (bars and pips only, no words)
import math
import random
from array import array

V = None  # vec.py
G = None  # game.py
T = None  # track.py
A = None  # atlas.py

N = 80  # segments drawn
HZ = 50  # horizon row
D = 90  # focal length, px
CAM_H = 2.33  # camera height, segments
RWU = 2048
CAR_Y = 121  # where the roadster's wheels touch the road

# ground colours by slot (see vec.road), day
GROUND = (
    (98, 100, 110), (88, 90, 100), (232, 232, 226), (58, 62, 76), (238, 236, 222),
    (88, 156, 60), (76, 140, 52), (150, 140, 120), (134, 124, 106), (240, 248, 255),
    (40, 112, 182), (32, 96, 166), (228, 206, 150), (214, 192, 138), (122, 128, 62),
    (110, 114, 54), (40, 92, 42), (32, 78, 34), (160, 150, 140), (146, 136, 128),
    (172, 162, 150), (152, 144, 136), (152, 172, 62), (132, 152, 52), (50, 122, 172),
    (42, 106, 156), (62, 58, 54), (205, 205, 195), (92, 82, 72), (70, 62, 56),
    (255, 186, 80), (112, 102, 90),
)
GROUND_GLOW = (28, 29, 30)  # tunnel walls and lamps light themselves
# terrain strips: width (x256 of the road half width), light and dark slot, three
# times, then the rest's slots and which strip waves
TERRAIN = (
    (40, 5, 6, 0, 5, 6, 0, 5, 6, 5, 6, 0),  # grass
    (110, 7, 8, 40, 26, 26, 45, 9, 9, 10, 11, 3),  # cliff top, cliff, surf, sea
    (40, 5, 6, 0, 5, 6, 0, 5, 6, 14, 15, 0),  # heath
    (190, 12, 13, 60, 9, 9, 0, 9, 9, 10, 11, 2),  # beach, surf, sea
    (90, 12, 13, 0, 5, 6, 0, 5, 6, 14, 15, 0),  # dunes
    (120, 18, 19, 22, 26, 26, 0, 9, 9, 10, 11, 0),  # quay
    (110, 20, 21, 0, 5, 6, 0, 5, 6, 5, 6, 0),  # town
    (40, 5, 6, 0, 5, 6, 0, 5, 6, 22, 23, 0),  # fields
    (50, 5, 6, 0, 5, 6, 0, 5, 6, 16, 17, 0),  # forest
    (30, 27, 27, 0, 24, 25, 0, 24, 25, 24, 25, 0),  # water under a bridge
    (45, 27, 27, 0, 28, 29, 0, 28, 29, 28, 29, 0),  # tunnel
)
# the sky through the day: phase, top, middle, horizon, daylight, sun or moon, halo
SKY = (
    (0.00, (28, 40, 96), (200, 110, 130), (255, 180, 110), (0.80, 0.66, 0.62), (255, 196, 120), (90, 40, 10)),
    (0.10, (50, 110, 210), (120, 175, 235), (215, 225, 235), (0.95, 0.93, 0.90), (255, 250, 220), (60, 50, 20)),
    (0.25, (24, 90, 220), (80, 150, 240), (180, 215, 250), (1.0, 1.0, 1.0), (255, 255, 235), (50, 50, 30)),
    (0.38, (36, 96, 205), (110, 160, 230), (225, 210, 185), (1.0, 0.95, 0.86), (255, 240, 190), (60, 40, 10)),
    (0.48, (40, 30, 100), (220, 80, 90), (255, 150, 60), (0.92, 0.62, 0.48), (255, 120, 50), (110, 40, 0)),
    (0.56, (14, 14, 50), (70, 36, 90), (170, 70, 80), (0.42, 0.32, 0.45), (255, 90, 40), (40, 10, 0)),
    (0.66, (2, 4, 14), (6, 10, 34), (16, 24, 60), (0.20, 0.22, 0.36), (230, 235, 255), (20, 24, 40)),
    (0.88, (2, 4, 14), (6, 10, 34), (16, 24, 60), (0.20, 0.22, 0.36), (230, 235, 255), (20, 24, 40)),
    (0.95, (12, 16, 50), (50, 40, 95), (130, 80, 110), (0.38, 0.36, 0.48), (255, 160, 120), (30, 10, 10)),
    (1.00, (28, 40, 96), (200, 110, 130), (255, 180, 110), (0.80, 0.66, 0.62), (255, 196, 120), (90, 40, 10)),
)
# backdrops: far ridge colour, near ridge colour, ground below the horizon
THEMES = (
    ((96, 120, 140), (70, 104, 70), (36, 100, 170)),  # sea
    ((90, 130, 110), (60, 120, 60), (60, 110, 50)),  # hills
    ((110, 120, 150), (24, 70, 40), (34, 80, 40)),  # peaks
)
TAIL = (255, 60, 150)
MINT = (120, 244, 206)


def lerp(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def setup(vec, game, track, atlas):
    global V, G, T, A
    V, G, T, A = vec, game, track, atlas


def ridge(rng, kind):
    # 256 heights round the horizon for a backdrop
    out = bytearray(256)
    ph = [rng.uniform(0, 6.3) for _ in range(4)]
    for i in range(256):
        a = i * 6.2832 / 256
        if kind == 0:  # far: low islands on the sea; near: headlands
            h = 4 + 5 * math.sin(a * 2 + ph[0]) + 3 * math.sin(a * 5 + ph[1])
            h = max(0.0, h - 3)
        elif kind == 1:
            h = 2 + 6 * (math.sin(a * 3 + ph[0]) + 1) + 2 * math.sin(a * 11 + ph[1])
        elif kind == 2:  # rolling hills
            h = 6 + 5 * math.sin(a * 2 + ph[0]) + 3 * math.sin(a * 6 + ph[1])
        elif kind == 3:
            h = 3 + 3 * math.sin(a * 5 + ph[0]) + 1.5 * math.sin(a * 13 + ph[2])
        elif kind == 4:  # mountains
            t = (i * 7 % 64) / 64
            h = 12 + 9 * math.sin(a * 3 + ph[0]) + 6 * abs(math.sin(a * 9 + ph[1])) + 3 * abs(t - 0.5) * 4
        else:  # a treeline
            h = 5 + 2 * math.sin(a * 4 + ph[0]) + (3 if (i // 3) % 2 else 0) + (i * 37 % 5) * 0.5
        out[i] = max(0, min(60, int(h)))
    return out


class Art:
    def __init__(self, rng=None):
        rng = rng or random
        self.cam = array("i", [0] * V.CAM_SIZE)
        self.proj = array("i", [0] * ((N + 3) * 6))
        self.pal = array("i", [0] * V.PAL_SIZE)
        self.pal_lit = memoryview(self.pal)[V.LIT:]
        self.pal_lit2 = memoryview(self.pal)[V.LIT + 32:]
        self.pal_spr = memoryview(self.pal)[V.SPRITES:]
        self.terr = array("i", [v for t in TERRAIN for v in t] + [0] * 12 * (16 - len(TERRAIN)))
        self.scratch = array("i", [0] * 112)
        self.jobs = array("i", [0] * (2 + 520 * 10))
        self.jobs[0] = 520
        self.mine = array("i", [0] * (2 + 8 * 10))  # the roadster and its effects
        self.mine[0] = 8
        self.cars = array("i", [0] * (1 + G.MAX_CARS * 5))
        self.bg = array("i", [0] * 100)
        self.grad = array("i", [0] * 128)
        self.stab = array("i", A.TABLE)
        self.atlas = bytearray(A.DATA)  # a writable copy: viper takes it as ptr8 on any build
        self.sparks = array("i", [0] * (1 + 6 * 160))
        self.gsrc = array("i", [V.rgb(c) for c in GROUND])
        self.gout = array("i", [0] * 32)
        self.gglow = bytearray(32)
        for i in GROUND_GLOW:
            self.gglow[i] = 1
        self.ssrc = array("i", [0] * 64)
        self.sout = array("i", [0] * 64)
        self.sglow = bytearray(64)
        self.nolit = bytearray(64)
        self.ridges = [ridge(rng, k) for k in range(6)]
        self.far = bytearray(self.ridges[0])
        self.near = bytearray(self.ridges[1])
        self.stars = bytearray(128)
        for x in range(128):
            self.stars[x] = rng.randrange(0, HZ - 6) if rng.random() < 0.35 else 255
        self.foff = 0.0
        self.noff = 0.0
        self.pal_t = 99.0
        self.phase_seen = -1.0
        self.theme = -1
        self.light = 1.0
        self.night = 0.0
        self.t = 0.0
        self.tick = 0
        self.shake = 0.0
        self.gate_flash = 0.0
        self.sun = (0, 0)
        self.sr_seen = -1
        self.far_goal = self.far
        self.near_goal = self.near
        self.fogc = (0, 0, 0)
        cam = self.cam
        cam[4] = HZ
        cam[5] = D * 16
        cam[6] = N
        cam[7] = T.MASK
        cam[9] = RWU
        cam[10] = 24 * 1024
        cam[11] = 56 * 1024
        cam[14] = 150
        cam[15] = 64 * 16
        cam[17] = int(1.32 * RWU)
        cam[18] = int(1.45 * RWU)
        cam[19] = int(1.22 * RWU)
        cam[20] = int(1.55 * RWU)
        cam[21] = int(0.3 * RWU)
        cam[22] = 128
        cam[25] = 1700
        cam[27] = 7 * RWU
        cam[31] = 9 * RWU

    # --------------------------------------------------------------- colours
    def sky_at(self, phase):
        for i in range(len(SKY) - 1):
            a, b = SKY[i], SKY[i + 1]
            if a[0] <= phase <= b[0]:
                k = (phase - a[0]) / (b[0] - a[0])
                return [lerp(a[j], b[j], k) for j in range(1, 7)]
        return list(SKY[0][1:])

    def colours(self, g, theme, tunnel):
        # the whole colour table for this time of day: a few dozen numbers in Python,
        # the rest in viper
        top, mid, hor, lit, sun, halo = self.sky_at(g.phase)
        self.night = night = max(0.0, min(1.0, (0.6 - lit[0]) / 0.35))
        V.gradient(self.grad, 128, V.rgb(top), V.rgb(mid), V.rgb(hor), HZ - 22)
        fog = V.rgb(hor)
        lr, lg, lb = int(lit[0] * 256), int(lit[1] * 256), int(lit[2] * 256)
        pal = self.pal
        V.light(self.gout, self.gsrc, 32, lr, lg, lb, self.gglow)
        V.fogtab(pal, self.gout, 32, fog, 8, 235, self.gglow)
        # headlights: two levels of near-daylight on the road ahead
        V.light(self.gout, self.gsrc, 32, 235, 225, 200, self.gglow)
        V.fogtab(self.pal_lit, self.gout, 32, 0, 1, 0, self.gglow)
        V.light(self.gout, self.gsrc, 32, 150, 140, 120, self.gglow)
        V.fogtab(self.pal_lit2, self.gout, 32, 0, 1, 0, self.gglow)
        # sprites: windows and lamps come on at night
        src = self.ssrc
        glow = self.sglow
        cols = A.COLOURS
        for i in range(64):
            c = cols[i]
            glow[i] = A.GLOW[i]
            if night > 0.5 and i in A.NIGHT:
                c = A.NIGHT[i]
                glow[i] = 1
            src[i] = c[0] | (c[1] << 8) | (c[2] << 16)
        V.light(self.sout, src, 64, lr, lg, lb, glow)
        V.fogtab(self.pal_spr, self.sout, 64, fog, 8, 235, glow)
        # the backdrop
        far, near, ground = THEMES[theme]
        k = 0.55
        bg = self.bg
        bg[10] = V.ink(*lerp(hor, (far[0] * lit[0], far[1] * lit[1], far[2] * lit[2]), k))
        n = (near[0] * lit[0], near[1] * lit[1], near[2] * lit[2])
        bg[11] = V.ink(*lerp(hor, n, 0.8))
        bg[12] = V.ink(*lerp(hor, n, 0.6))
        gr = (ground[0] * lit[0], ground[1] * lit[1], ground[2] * lit[2])
        bg[13] = V.ink(*lerp(hor, gr, 0.75))
        bg[14] = V.ink(*lerp(sun, hor, 0.3)) if theme == T.SEA and lit[0] > 0.3 else 0
        if night > 0.3:
            s = int(160 * night)
            bg[15] = V.ink(s, s, min(255, s + 30))
        else:
            bg[15] = 0
        self.sun = (V.ink(*sun), V.rgb(halo))
        self.fogc = hor

    def sun_place(self, phase):
        # where the sun (or moon) is: x on the far ridge's scroll, height by time of day
        if phase < 0.56:
            t = phase / 0.5
            up = math.sin(math.pi * max(0.0, min(1.0, t)))
            return HZ - 3 - int(up * 38), 6 if up < 0.4 else 5
        if 0.62 < phase < 0.95:
            t = (phase - 0.62) / 0.33
            return HZ - 10 - int(math.sin(math.pi * t) * 26), 4
        return 0, 0

    def chords(self, base, r):
        bg = self.bg
        for d in range(r + 1):
            bg[base + d] = int((r * r - d * d) ** 0.5 + 0.5)

    # ----------------------------------------------------------------- frame
    def draw(self, fb, g, dt):
        self.t += dt
        self.tick += 1
        tr = g.track
        camz = g.z - G.CAR_Z
        base = int(camz)
        seg = int(g.z)
        look = tr.look(seg)
        theme = (look >> 13) & 7
        tunnel = (look & T.TUNNEL) != 0
        # colours: when the time of day moves on, and when the backdrop changes
        self.pal_t += dt
        if self.pal_t > 0.5 or theme != self.theme:
            self.pal_t = 0.0
            if theme != self.theme:
                self.theme = theme
                self.far_goal = self.ridges[(0, 2, 4)[theme]]
                self.near_goal = self.ridges[(1, 3, 5)[theme]]
            self.colours(g, theme, tunnel)
        if self.tick & 1:
            V.morph(self.far, self.far_goal, 256, 1)
            V.morph(self.near, self.near_goal, 256, 1)
        # the camera
        cam = self.cam
        cam[0] = base & T.MASK
        cam[1] = int((camz - base) * 1024)
        cam[2] = int(g.x * RWU)
        f = g.z - seg
        y0 = tr.height(seg)
        cam[3] = int(y0 + (tr.height(seg + 1) - y0) * f + CAM_H * 1024)
        hz = HZ
        if self.shake > 0:
            self.shake -= dt
            hz += random.randint(-2, 2)
        elif g.rough and g.v > 4:
            hz += self.tick & 1
        cam[4] = hz
        cam[8] = base
        lights = self.night > 0.45 or tunnel
        cam[12] = 22 * 1024 if lights else 0
        cam[13] = self.tick
        V.road(fb, V.params, tr.seg, self.proj, cam, self.pal, self.terr, self.scratch)
        # the backdrop scrolls round as the road bends
        c = tr.curve(seg)
        self.foff = (self.foff + c * g.v * dt * 0.004) % 256
        self.noff = (self.noff + c * g.v * dt * 0.010) % 256
        bg = self.bg
        bg[0] = cam[16]
        bg[1] = hz
        bg[2] = int(self.foff)
        bg[3] = int(self.noff)
        sy, sr = self.sun_place(g.phase)
        bg[4] = ((150 + int(self.foff)) & 255) - 64
        bg[5] = sy - (HZ - hz)
        bg[6] = sr
        bg[7] = sr + 4 if sr else 0
        bg[8], bg[9] = self.sun
        bg[16] = self.tick
        if sr != self.sr_seen:
            self.sr_seen = sr
            self.chords(20, sr)
            self.chords(60, sr + 4)
        V.backdrop(fb, V.params, self.grad, bg, self.far, self.near, self.stars)
        # traffic, then everything on the road far to near
        cars = self.cars
        n = 0
        for v in g.cars:
            if not v.on:
                continue
            rel = int(v.z) - base
            if rel < 0 or rel >= N:
                continue
            q = 1 + n * 5
            cars[q] = rel
            cars[q + 1] = int((v.z - int(v.z)) * 1024)
            cars[q + 2] = int(g.lateral(v))
            cars[q + 3] = v.sprite
            cars[q + 4] = 0
            n += 1
        cars[0] = n
        self.gate_colour(g)
        V.place(tr.seg, self.proj, cam, self.stab, cars, self.jobs, self.pal)
        V.run_jobs(fb, V.params, self.jobs, self.atlas, self.stab, self.pal)
        self.draw_me(fb, g, hz)
        V.sparks(fb, V.params, self.sparks, int(dt * 1000), 260)
        if g.state == G.OVER:
            k = max(70, 256 - int(186 * g.state_t / G.OVER_TIME))
            self.shade(fb, k)
        self.hud(fb, g)

    def gate_colour(self, g):
        # the gate lamps: red, amber, green at the start, then a slow cyan pulse
        if g.state == G.START:
            t = g.state_t
            c = (255, 40, 30) if t < 1.1 else (255, 170, 20) if t < 2.2 else (60, 255, 90)
        else:
            k = 0.65 + 0.35 * math.sin(self.t * 5)
            c = (int(90 * k), int(255 * k), int(220 * k))
        v = V.ink(*c)
        pal = self.pal
        for l in range(8):
            pal[V.SPRITES + l * 64 + 58] = v

    def draw_me(self, fb, g, hz):
        ids = A.IDS
        flip = 0
        if g.spin > 0:
            k = int((1 - g.spin / G.SPIN_TIME) * 8 * (1 if g.spin_dir > 0 else -1)) % 4
            sid = (ids["me"], ids["me_side"], ids["me_front"], ids["me_side"])[k]
            flip = 1 if k == 3 else 0
        elif g.steer > 0.35 and g.v > 3:
            sid = ids["me_r"]
        elif g.steer < -0.35 and g.v > 3:
            sid = ids["me_l"]
        else:
            sid = ids["me"]
        e = sid * 8
        w = self.stab[e + 1]
        h = self.stab[e + 2]
        y = CAR_Y + (hz - HZ)
        if g.v > 6 and (self.tick >> 2) & 1 and (self.tick & 15) < 3:
            y -= 1
        # the tail-light strip glows, brighter on the brakes
        b = 1.0 if g.brake > 0.2 else 0.62 + 0.18 * math.sin(self.t * 6)
        self.pal[V.SPRITES + 35] = V.ink(TAIL[0] * b, TAIL[1] * b, TAIL[2] * b)
        m = self.mine
        m[1] = 0
        if g.spin <= 0:
            # its glow on the road below
            gk = 0.25 + 0.3 * self.night + (0.25 if g.brake > 0.2 else 0)
            self.job(m, V.GLOW, 64 - w // 2 + 2, y - 4, 64 + w // 2 - 2, y + 2,
                     V.rgb((TAIL[0] * gk * 0.5, TAIL[1] * gk * 0.3, TAIL[2] * gk * 0.4)), 128)
        q = 2 + m[1] * 10
        m[q] = V.SPRITE
        m[q + 1] = sid
        m[q + 2] = 64
        m[q + 3] = y
        m[q + 4] = w
        m[q + 5] = h
        m[q + 6] = 128
        m[q + 7] = V.SPRITES
        m[q + 8] = flip
        m[1] += 1
        # a lighthouse's beam at night
        lx = self.cam[28]
        if self.night > 0.5 and self.cam[30] > 0:
            ly = self.cam[29]
            a = self.t * 2.2
            r = 30 + self.cam[30]
            for s in (0, 3.1416):
                self.job(m, V.LINE, lx, ly, lx + int(math.cos(a + s) * r), ly + int(math.sin(a + s) * r * 0.25),
                         V.ink(255, 236, 160), self.cam[16] if self.cam[16] > ly else ly + 1)
        V.run_jobs(fb, V.params, m, self.atlas, self.stab, self.pal)

    def job(self, m, kind, a, b, c, d, e, clip):
        q = 2 + m[1] * 10
        m[q] = kind
        m[q + 1] = a
        m[q + 2] = b
        m[q + 3] = c
        m[q + 4] = d
        m[q + 5] = e
        m[q + 6] = clip
        m[1] += 1

    def shade(self, fb, k):
        m = self.mine
        m[1] = 0
        self.job(m, V.SHADE, 0, 0, 128, 128, k, 128)
        V.run_jobs(fb, V.params, m, self.atlas, self.stab, self.pal)

    # ------------------------------------------------------------- effects
    def events(self, g):
        for e in g.events:
            if e[0] == "hit":
                self.shake = 0.3
                x = 64 + int(e[1] * 60)
                self.burst(x, CAR_Y - 6, (255, 220, 120), 22, 90)
                self.burst(x, CAR_Y - 6, (255, 255, 255), 8, 60)
            elif e[0] == "gate":
                self.gate_flash = 0.6
                for x in (24, 104):
                    self.burst(x, 20, (90, 255, 220), 14, 70)
        if g.rough and g.v > 6 and self.tick & 1:
            self.burst(64 + random.randint(-12, 12), CAR_Y, (190, 160, 110), 1, 30)

    def burst(self, x, y, colour, n, speed):
        ps = self.sparks
        c = colour[0] | (colour[1] << 8) | (colour[2] << 16)
        for _ in range(n):
            k = ps[0]
            if k >= 160:
                return
            o = 1 + k * 6
            a = random.uniform(0, 6.2832)
            s = random.uniform(0.3, 1.0) * speed * 16
            ps[o] = x * 16
            ps[o + 1] = y * 16
            ps[o + 2] = int(math.cos(a) * s)
            ps[o + 3] = int(math.sin(a) * s) - speed * 8
            ps[o + 4] = random.randint(350, 900)
            ps[o + 5] = c
            ps[0] = k + 1

    # ------------------------------------------------------------------ HUD
    def hud(self, fb, g):
        fill = V.fill
        p = V.params
        ink = V.ink
        # the time bar along the top
        k = min(1.0, g.time / G.TIME_CAP)
        w = int(122 * k)
        if self.gate_flash > 0:
            self.gate_flash -= 0.033
            c = ink(220, 255, 250)
        elif k > 0.45:
            c = ink(60, 220, 235)
        elif k > 0.22:
            c = ink(255, 180, 40)
        else:
            c = ink(255, 50, 40) if g.time > 6 or (self.tick >> 3) & 1 else ink(120, 20, 20)
        fill(fb, p, 3, 1, 125, 4, ink(22, 24, 34))
        fill(fb, p, 3, 1, 3 + w, 4, c)
        # stages done: pips under it, a taller one every five
        x = 3
        for i in range(min(g.stage, 30)):
            tall = (i % 5) == 4
            fill(fb, p, x, 6, x + 2, 9 if tall else 8, ink(255, 230, 120) if tall else ink(235, 235, 245))
            x += 4 if tall else 3
        # speed: a stacked bar up the right edge
        h = int(36 * g.v / G.VMAX)
        for i in range(0, h, 3):
            t = i / 36
            fill(fb, p, 123, 125 - i - 2, 126, 125 - i, ink(80 + 175 * t, 230 - 120 * t, 120 + 60 * t))

    # ------------------------------------------------------------ scoreboard
    def ladder(self, fb, history, t, length):
        # after a game: a bar for each recent game's stages, the newest growing in, the
        # best with a little gate arch on top
        V.fill(fb, V.params, 0, 0, 128, 128, V.ink(8, 10, 22))
        for y in range(0, HZ + 40):
            V.fill(fb, V.params, 0, y, 128, y + 1, self.grad[min(127, y * 2 // 3)])
        V.fill(fb, V.params, 0, 116, 128, 128, V.ink(60, 62, 70))
        if not history:
            return
        shown = history[-10:]
        best = max(history)
        top = max(8, best)
        w = 128 // max(len(shown), 5)
        bw = max(4, w - 4)
        x0 = (128 - w * len(shown)) // 2
        grow = min(1.0, t / (length * 0.45))
        for i, s in enumerate(shown):
            last = i == len(shown) - 1
            h = int(86 * s / top * (grow if last else 1.0))
            x = x0 + i * w + (w - bw) // 2
            col = MINT if last else (70, 150, 140)
            V.fill(fb, V.params, x, 116 - h, x + bw, 116, V.ink(*col))
            for k in range(3, h, 4):
                V.fill(fb, V.params, x, 116 - k, x + bw, 115 - k, V.ink(col[0] // 2, col[1] // 2, col[2] // 2))
            if s == best and (not last or grow >= 1.0):
                gy = 116 - h - 8
                gc = V.ink(90, 255, 220) if not last or int(t * 6) & 1 else V.ink(255, 255, 255)
                V.fill(fb, V.params, x - 1, gy, x + bw + 1, gy + 2, gc)
                V.fill(fb, V.params, x - 1, gy, x + 1, gy + 7, gc)
                V.fill(fb, V.params, x + bw - 1, gy, x + bw + 1, gy + 7, gc)
