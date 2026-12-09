# the game, with no drawing. things fall out of the night sky onto a harbour town; three
# lighthouses send up flares that climb to a point and bloom into rings of light, and
# anything a ring touches bursts (and its burst can catch others). a building that's hit
# goes dark; when every window in town is dark, the game is over. screen pixels are the
# units: x across, y down, the quay at town.QUAY
import math
import random

T = None  # town.py, set by setup()


def setup(town):
    global T
    T = town


FRAGMENT, SPLITTER, HEAVY, STREAK, GLIDER, EMBER = range(6)
KIND_NAMES = ("fragment", "splitter", "heavy", "streak", "glider", "ember")
INTRO, PLAY, TALLY, LOST, OVER = range(5)
STATE_NAMES = ("intro", "play", "tally", "lost", "over")

FLARES = 10  # each lighthouse's flares for a wave
FLARE_SPEED = 115.0  # px a second
RELOAD = 0.25  # s between one lighthouse's flares
BLOOM_R = 11.0
CEILING = 24.0  # flares can't climb higher than this row
GROW = 0.3  # s for a flare's ring to open
HOLD = 0.3  # s it stays deadly at full size after that
FADE = 0.5  # s it takes to fade
CHAIN_R = (6.0, 7.0, 10.0, 5.0, 9.0, 4.0)  # the burst each kind makes when caught
HIT_PAD = (1.0, 1.5, 2.0, 0.5, 2.5, 0.5)  # how big each kind is, for being caught
INTRO_TIME = 1.6
FIRST_INTRO = 2.4
LOST_TIME = 4.2
OVER_TIME = 0.6
TALLY_RATE = 70.0  # things counted a second
RELIGHT_EVERY = 3  # a dark building is relit after every third wave
SKY_TOP = -3.0


def wave_speed(n):
    # how fast a plain fragment falls in wave n (px a second)
    return min(40.0, 12.0 + 1.5 * (n - 1))


class Threat:
    def __init__(self, g, kind, x, y, target, tx, ty, speed):
        g.ids += 1
        self.id = g.ids
        self.kind = kind
        self.x = x
        self.y = y
        self.ox = x  # where it came from, for its trail
        self.oy = y
        self.tx = tx
        self.ty = ty
        self.target = target  # a building, -1 - a lighthouse, or None for bare quay
        d = math.sqrt((tx - x) ** 2 + (ty - y) ** 2) or 1.0
        self.ux = (tx - x) / d  # which way it's going (for its trail)
        self.uy = (ty - y) / d
        self.vx = self.ux * speed
        self.vy = self.uy * speed
        self.speed = speed
        self.hp = 2 if kind == HEAVY else 1
        self.hit_by = 0  # the last bloom that hit it, so one bloom hits once
        self.age = 0.0
        self.alive = True
        self.split_y = 999.0
        self.base = y  # gliders: the height they fly at
        self.drops = 0  # gliders: embers still to drop
        self.drop_t = 0.0
        # the pilot's notes
        self.seen = -1.0  # when the pilot notices it
        self.lead = 1.0  # how well it judges this one's speed
        self.claim = 0.0  # until when a flare is on its way for it
        self.claims = 0
        self.soft = 0.0  # until when it may be caught by a burst beside it


class Flare:
    def __init__(self, g, k, tx, ty):
        g.ids += 1
        self.id = g.ids
        self.k = k
        self.x0 = float(T.BEACONS[k])
        self.y0 = float(T.LAUNCH_Y)
        self.x = self.x0
        self.y = self.y0
        self.tx = tx
        self.ty = ty
        self.t = 0.0
        self.T = math.sqrt((tx - self.x0) ** 2 + (ty - self.y0) ** 2) / FLARE_SPEED


class Bloom:
    def __init__(self, g, x, y, R, depth, kind=-1):
        g.ids += 1
        self.id = g.ids
        self.x = x
        self.y = y
        self.R = R
        self.r = 0.0
        self.age = 0.0
        self.depth = depth  # 0: a flare's; 1 and on: a burst caught by another
        self.kind = kind  # what burst to make it (-1: a flare)
        self.grow = GROW if depth == 0 else GROW * 0.75
        self.hold = HOLD if depth == 0 else HOLD * 0.7
        self.live = True  # still deadly
        self.kills = 0


class Game:
    def __init__(self, wave=1):
        self.events = []
        self.ids = 0
        self.time = 0.0
        self.lit = [True] * T.COUNT
        self.kills = 0
        self.score = 0
        self.flares_used = 0
        self.lost_to = [0] * 6  # buildings put out, by what did it
        self.doused = 0
        self.chains = 0  # the longest chain of bursts
        self.wasted = 0  # flares whose bloom caught nothing
        self.changes = 0  # counts every building going dark or being relit
        self.threats = []
        self.flares = []
        self.blooms = []
        self.state = INTRO
        self.state_t = 0.0
        self.tally = (0, 0)
        self.tally_time = 0.0
        self.relit = False
        self.wave = wave - 1
        self.next_wave(first=True)

    # ------------------------------------------------------------------ waves
    def next_wave(self, first=False):
        self.wave += 1
        n = self.wave
        self.ammo = [FLARES] * 3
        self.beacon_lit = [True] * 3
        self.reload = [0.0] * 3
        self.queue = self.plan(n)
        self.qi = 0
        self.wave_t = 0.0
        self.base_speed = wave_speed(n)
        self.set_state(INTRO)
        self.intro_time = FIRST_INTRO if first else INTRO_TIME
        self.events.append(("wave", n))

    def plan(self, n):
        # what falls this wave and when: a list of (time, kind), in order
        count = min(40, 6 + int(2.5 * n))
        kinds = [(FRAGMENT, 5.0)]
        if n >= 2:
            kinds.append((SPLITTER, 1.0 + 0.1 * n))
        if n >= 3:
            kinds.append((STREAK, 0.8 + 0.08 * n))
        if n >= 4:
            kinds.append((HEAVY, 0.6 + 0.05 * n))
        total = sum(w for k, w in kinds)
        span = min(30.0, 10.0 + 1.0 * n)
        biggest = min(5, 1 + n // 3)
        out = []
        t = 0.6
        left = count
        while left > 0:
            # a shower: a few at once, out of the same patch of sky
            group = min(left, random.randint(1, biggest))
            rx = random.uniform(20.0, 108.0)
            fx = min(112.0, max(16.0, rx + random.uniform(-40.0, 40.0)))
            for _ in range(group):
                r = random.random() * total
                kind = FRAGMENT
                for k, w in kinds:
                    r -= w
                    if r <= 0:
                        kind = k
                        break
                out.append((t + random.uniform(0.0, 0.5), kind, rx, fx))
            left -= group
            t += span * group / count * random.uniform(0.6, 1.4)
        gliders = 0 if n < 3 else 1 if n < 9 else 2
        for _ in range(gliders):
            out.append((random.uniform(2.0, max(3.0, t * 0.8)), GLIDER, 0.0, 0.0))
        out.sort()
        return out

    def remaining(self):
        # how many things are still to come or still up, splitters counting extra
        n = len(self.queue) - self.qi
        for t in self.threats:
            n += 3 if (t.kind == SPLITTER and t.y < t.split_y) else 2 if t.kind == HEAVY else 1
            n += t.drops
        return n

    def set_state(self, s):
        self.state = s
        self.state_t = 0.0

    # ---------------------------------------------------------------- targets
    def pick_target(self, fx, spread):
        # somewhere in town, likelier near fx: mostly lit buildings and the lighthouses,
        # sometimes a dark building or bare quay (a stray: no harm done)
        choices = []
        total = 0.0
        for b in range(T.COUNT):
            bx, bw, bh, roof = T.BUILDINGS[b]
            d = (bx + bw * 0.5 - fx) / spread
            w = (3.0 if self.lit[b] else 0.35) / (1.0 + d * d)
            choices.append((w, b))
            total += w
        for k in range(3):
            d = (T.BEACONS[k] - fx) / spread
            w = (1.0 if self.beacon_lit[k] else 0.3) / (1.0 + d * d)
            choices.append((w, -1 - k))
            total += w
        choices.append((0.12, None))
        total += 0.12
        r = random.random() * total
        target = None
        for w, c in choices:
            r -= w
            if r <= 0:
                target = c
                break
        if target is None:
            x = random.choice(T.GAPS) + random.uniform(-0.4, 0.4)
            return None, x, float(T.QUAY + 1)
        if target < 0:
            k = -1 - target
            return target, float(T.BEACONS[k]) + random.uniform(-1.0, 1.0), float(T.LAMP_Y - 2)
        bx, w, h, roof = T.BUILDINGS[target]
        x = bx + random.uniform(0.6, w - 1.6)
        return target, x, float(T.roof_at(target, int(x + 0.5)))

    def spawn(self, kind, rx=64.0, fx=64.0):
        n = self.wave
        v = self.base_speed
        if kind == GLIDER:
            left = random.random() < 0.5
            y = random.uniform(24.0, 46.0)
            x = -6.0 if left else 134.0
            sp = min(26.0, 10.0 + 0.5 * n)
            t = Threat(self, GLIDER, x, y, None, 134.0 if left else -6.0, y, sp)
            t.vy = 0.0
            t.drops = min(5, 2 + n // 4)
            t.drop_t = random.uniform(0.6, 1.4)
            self.threats.append(t)
            return t
        target, tx, ty = self.pick_target(fx, 22.0)
        fall = ty - SKY_TOP
        x = rx + random.uniform(-8.0, 8.0)
        if x < tx - fall:
            x = tx - fall
        elif x > tx + fall:
            x = tx + fall
        x = 2.0 if x < 2.0 else 125.0 if x > 125.0 else x
        speed = v * (2.3 if kind == STREAK else 0.55 if kind == HEAVY else 0.9 if kind == SPLITTER else 1.0)
        t = Threat(self, kind, x, SKY_TOP, target, tx, ty, speed)
        if kind == SPLITTER:
            t.split_y = random.uniform(30.0, 58.0)
        self.threats.append(t)
        return t

    def child(self, kind, x, y, speed, fx):
        # a thing that starts in mid-air: a splitter's pieces, a glider's embers
        target, tx, ty = self.pick_target(fx, 26.0)
        if ty <= y + 8:
            ty = y + 8
        t = Threat(self, kind, x, y, target, tx, ty, speed)
        self.threats.append(t)
        return t

    # --------------------------------------------------------------- controls
    def can_launch(self, k):
        return (self.state == PLAY and self.beacon_lit[k] and self.ammo[k] > 0
                and self.reload[k] <= 0.0)

    def launch(self, k, x, y):
        if not self.can_launch(k):
            return None
        x = 2.0 if x < 2.0 else 125.0 if x > 125.0 else x
        y = CEILING if y < CEILING else float(T.QUAY - 6) if y > T.QUAY - 6 else y
        self.ammo[k] -= 1
        self.reload[k] = RELOAD
        self.flares_used += 1
        f = Flare(self, k, x, y)
        self.flares.append(f)
        self.events.append(("launch", k))
        return f

    def lights(self):
        return sum(1 for b in self.lit if b)

    # ------------------------------------------------------------------- step
    def step(self, dt):
        self.time += dt
        self.state_t += dt
        s = self.state
        if s == INTRO:
            if self.state_t >= self.intro_time:
                self.set_state(PLAY)
            return
        if s == OVER:
            return
        if s == TALLY:
            self.step_tally()
            return
        if s == PLAY:
            self.wave_t += dt
            q = self.queue
            while self.qi < len(q) and q[self.qi][0] <= self.wave_t:
                e = q[self.qi]
                self.spawn(e[1], e[2], e[3])
                self.qi += 1
            for k in range(3):
                if self.reload[k] > 0:
                    self.reload[k] -= dt
        self.move(dt)
        if s == PLAY:
            if not any(self.lit):
                self.set_state(LOST)
            elif self.qi >= len(self.queue) and not self.threats and not self.flares and not any(
                    b.live for b in self.blooms):
                self.start_tally()
        elif s == LOST and self.state_t >= LOST_TIME:
            self.set_state(OVER)
            self.events.append(("over", self.wave))

    def move(self, dt):
        dead = False
        # flares climb, and bloom where they were sent
        if self.flares:
            keep = False
            for f in self.flares:
                f.t += dt
                if f.t >= f.T:
                    self.blooms.append(Bloom(self, f.tx, f.ty, BLOOM_R, 0))
                    self.events.append(("bloom", f.tx, f.ty))
                    f.t = -1.0
                    keep = True
                else:
                    a = f.t / f.T
                    a = a * (1.5 - 0.5 * a)  # slowing a little towards the top
                    f.x = f.x0 + (f.tx - f.x0) * a
                    f.y = f.y0 + (f.ty - f.y0) * a
            if keep:
                self.flares = [f for f in self.flares if f.t >= 0]
        # things fall
        for t in self.threats:
            if not t.alive:
                continue
            t.age += dt
            if t.kind == GLIDER:
                t.x += t.vx * dt
                t.y = t.base + 3.0 * math.sin(t.age * 2.2)
                if t.drops > 0 and 10.0 < t.x < 118.0:
                    t.drop_t -= dt
                    if t.drop_t <= 0:
                        t.drops -= 1
                        t.drop_t = random.uniform(0.9, 1.6)
                        self.child(EMBER, t.x, t.y + 2.0, self.base_speed * 1.15, t.x + t.vx * 2.0)
                        self.events.append(("drop", t.x, t.y))
                if t.x < -8.0 or t.x > 136.0:
                    t.alive = False
                    dead = True
                continue
            t.x += t.vx * dt
            t.y += t.vy * dt
            if t.y >= t.split_y:
                # a splitter breaks into pieces that go their own ways
                t.alive = False
                dead = True
                pieces = 2 if self.wave < 6 else 3
                for _ in range(pieces):
                    self.child(FRAGMENT, t.x, t.y, self.base_speed * 1.1, t.tx)
                self.events.append(("split", t.x, t.y))
                continue
            if t.y >= t.ty:
                t.alive = False
                dead = True
                self.impact(t)
        # blooms open, then fade; while deadly, anything touching one is hit
        if self.blooms:
            gone = False
            blooms = self.blooms
            i = 0
            while i < len(blooms):  # chain bursts join the list as it's walked
                b = blooms[i]
                i += 1
                b.age += dt
                a = b.age
                if a < b.grow:
                    u = 1.0 - a / b.grow
                    b.r = b.R * (1.0 - u * u)
                elif a < b.grow + b.hold:
                    b.r = b.R
                else:
                    b.live = False
                    b.r = b.R + (a - b.grow - b.hold) * 5.0
                    if a > b.grow + b.hold + FADE:
                        gone = True
                    continue
                for t in self.threats:
                    if not t.alive or t.hit_by == b.id:
                        continue
                    r = b.r + HIT_PAD[t.kind]
                    dx = t.x - b.x
                    if dx > r or dx < -r:
                        continue
                    dy = t.y - b.y
                    if dy > r or dy < -r:
                        continue
                    if dx * dx + dy * dy <= r * r:
                        if self.hit(t, b):
                            dead = True
            if gone:
                keep = []
                for b in self.blooms:
                    if b.age <= b.grow + b.hold + FADE:
                        keep.append(b)
                    elif b.depth == 0 and b.kills == 0:
                        self.wasted += 1
                self.blooms = keep
        if dead:
            self.threats = [t for t in self.threats if t.alive]

    def hit(self, t, b):
        # a thing caught by a bloom: a heavy one takes two
        t.hit_by = b.id
        t.hp -= 1
        b.kills += 1
        if t.hp > 0:
            if t.claims > 0:
                t.claims -= 1  # (the pilot's note: that flare has done its part)
            self.events.append(("crack", t.x, t.y))
            return False
        t.alive = False
        self.kills += 1
        depth = b.depth + 1
        if depth > self.chains:
            self.chains = depth
        self.blooms.append(Bloom(self, t.x, t.y, CHAIN_R[t.kind], depth, t.kind))
        self.events.append(("kill", t.kind, t.x, t.y, depth))
        return True

    def impact(self, t):
        target = t.target
        if target is None:
            self.events.append(("thud", t.x, t.y, t.kind))
        elif target < 0:
            k = -1 - target
            if self.beacon_lit[k]:
                self.beacon_lit[k] = False
                self.doused += 1
                self.events.append(("doused", k, t.kind))
            else:
                self.events.append(("thud", t.x, t.y, t.kind))
        elif self.lit[target]:
            self.lit[target] = False
            self.changes += 1
            self.lost_to[t.kind] += 1
            self.events.append(("dark", target, t.kind, t.x, t.y))
        else:
            self.events.append(("thud", t.x, t.y, t.kind))

    # ------------------------------------------------------------------ tally
    def start_tally(self):
        flares = sum(self.ammo[k] for k in range(3) if self.beacon_lit[k])
        windows = sum(T.LIGHTS[b] for b in range(T.COUNT) if self.lit[b])
        self.tally = (flares, windows)
        self.score += flares + windows
        self.count_time = max(0.6, (flares + windows) / TALLY_RATE)
        self.relight_due = self.wave % RELIGHT_EVERY == 0 and not all(self.lit)
        self.relit = False
        self.tally_time = 0.5 + self.count_time + 0.9 + (1.3 if self.relight_due else 0.0)
        self.set_state(TALLY)
        self.events.append(("tally", flares, windows))

    def step_tally(self):
        if self.relight_due and not self.relit and self.state_t >= 0.5 + self.count_time + 0.7:
            dark = [b for b in range(T.COUNT) if not self.lit[b]]
            if dark:
                b = random.choice(dark)
                self.lit[b] = True
                self.changes += 1
                self.events.append(("relight", b))
            self.relit = True
        if self.state_t >= self.tally_time:
            self.next_wave()
