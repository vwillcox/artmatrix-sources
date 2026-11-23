# the game, with no drawing: a ship on the rim of a tube, things climbing up its lanes,
# shots going down them. depth z runs from 0 at the rim to 1 at the far end. lanes are
# numbered round the rim; a lane position u is a float so things can sit between lanes
import math
import random

T = None  # tubes.py, set by setup()


def setup(tubes):
    global T
    T = tubes


CLIMBER, CRAWLER, WEAVER, SPLITTER, LAYER, CHARGER, ORB = range(7)
KIND_NAMES = ("climber", "crawler", "weaver", "splitter", "layer", "charger", "orb")
SPREAD, SHIELD, DRONE = range(3)
ARRIVE, PLAY, WARP, HYPER, DYING, OVER = range(6)
STATE_NAMES = ("arrive", "play", "warp", "hyper", "dying", "over")

SHOT_SPEED = 2.6  # depth per second
MAX_SHOTS = 6
FIRE_GAP = 0.075
FIRE_WINDOW = 0.13  # a crawler sharing the ship's lane dies if the ship fired this recently
FLIP_TIME = 0.24
WARP_TIME = 2.3
HYPER_TIME = 1.1
ARRIVE_TIME = 1.1
DYING_TIME = 2.0
RAMP = 0.10  # how much faster each level is than the one before
OVER_TIME = 2.2


class Thing:
    # anything in the tube that isn't a shot: enemies and power orbs
    def __init__(self, kind, lane, z):
        self.kind = kind
        self.lane = lane
        self.u = float(lane)
        self.base = float(lane)
        self.z = z
        self.vz = 0.0
        self.hp = 1
        self.age = 0.0
        self.timer = 0.0
        self.state = 0
        self.dir = 0
        self.goal = 0.0
        self.fire_t = 0.0
        self.alive = True


class Game:
    def __init__(self, level=1, lives=3):
        self.events = []
        self.lives = lives
        self.kills = 0
        self.state = ARRIVE
        self.state_t = 0.0
        self.time = 0.0
        self.start_level(level)

    # ----------------------------------------------------------------- levels
    def start_level(self, n):
        self.level = n
        rim, closed, vp, far, colours = T.TUBES[(n - 1) % len(T.TUBES)]
        self.rim = rim
        self.closed = closed
        self.vp = vp
        self.far = far
        self.colours = colours
        self.lanes = len(rim) if closed else len(rim) - 1
        self.speed = min(5.5, 1.0 + RAMP * (n - 1))
        self.pos = float(self.lanes // 2)
        self.target = self.pos
        self.cam = 0.0
        self.things = []
        self.shots = []  # [lane, z]
        self.pellets = []  # [lane, z]
        self.threads = [1.0] * self.lanes  # the top of the thread in each lane (1.0: none)
        self.queue = self.plan(n)
        self.spawn_t = 1.2
        self.fire_t = 0.0
        self.fired = 9.0  # seconds since the ship last fired
        self.flash_ready = True
        self.flash_t = 0.0
        self.powers = [0, 0, 0]  # spread, shield (count), drone
        self.drone_t = 0.0
        self.drone_pos = 0.0
        self.caught = None
        self.catcher = None  # the crawler dragging the ship down, after a death

    def plan(self, n):
        # what comes up the tube this level, in order
        count = min(42, 7 + n * 2)
        kinds = [(CLIMBER, 5.0)]
        if n >= 2:
            kinds.append((WEAVER, 1.6 + n * 0.08))
        if n >= 3:
            kinds.append((SPLITTER, 1.6))
        if n >= 4:
            kinds.append((LAYER, 1.3 + n * 0.03))
        if n >= 6:
            kinds.append((CHARGER, 0.8 + n * 0.05))
        total = sum(w for k, w in kinds)
        out = []
        for _ in range(count):
            r = random.random() * total
            for k, w in kinds:
                r -= w
                if r <= 0:
                    out.append(k)
                    break
            else:
                out.append(CLIMBER)
        orbs = 0 if n < 2 else 1 if n < 8 else 2
        for _ in range(orbs):
            out.insert(random.randrange(2, len(out)), ORB)
        return out

    # ------------------------------------------------------------------ lanes
    def lane_of(self, u):
        k = int(math.floor(u + 0.5))
        if self.closed:
            return k % self.lanes
        return 0 if k < 0 else self.lanes - 1 if k >= self.lanes else k

    def gap(self, a, b):
        # how far from lane position a to b, signed, the short way round a closed tube
        d = b - a
        if self.closed:
            L = self.lanes
            d = (d + L / 2) % L - L / 2
        return d

    def ship_lane(self):
        return self.lane_of(self.pos)

    def wrap(self, u):
        if self.closed:
            return u % self.lanes
        return 0.0 if u < 0 else float(self.lanes - 1) if u > self.lanes - 1 else u

    # ----------------------------------------------------------------- controls
    def fire(self):
        if self.state not in (PLAY, WARP) or self.fire_t > 0:
            return False
        if len(self.shots) >= MAX_SHOTS + (4 if self.powers[SPREAD] else 0):
            return False
        lane = self.ship_lane()
        z = self.cam if self.state == WARP else 0.0
        self.shots.append([lane, z])
        if self.powers[SPREAD]:
            for d in (-1, 1):
                k = lane + d
                if self.closed or 0 <= k < self.lanes:
                    self.shots.append([k % self.lanes, z])
        self.fire_t = FIRE_GAP
        self.fired = 0.0
        return True

    def flash(self):
        # clears the tube once a level
        if not self.flash_ready or self.state != PLAY:
            return False
        self.flash_ready = False
        self.flash_t = 0.6
        for t in self.things:
            if t.kind != ORB:
                self.kill(t, flash=True)
        self.pellets = []
        self.events.append(("flash",))
        return True

    # -------------------------------------------------------------------- step
    def step(self, dt):
        self.time += dt
        self.state_t += dt
        if self.flash_t > 0:
            self.flash_t -= dt
        s = self.state
        if s == ARRIVE:
            self.cam = -2.2 * (1.0 - self.state_t / ARRIVE_TIME) ** 2
            if self.state_t >= ARRIVE_TIME:
                self.cam = 0.0
                self.set_state(PLAY)
            return
        if s == HYPER:
            if self.state_t >= HYPER_TIME:
                self.start_level(self.level + 1)
                if self.level % 6 == 1 and self.lives < 5:
                    self.lives += 1
                    self.events.append(("life",))
                self.events.append(("level", self.level))
                self.set_state(ARRIVE)
            return
        if s == OVER:
            return
        if s == DYING:
            # the crawler that caught the ship drags it down its lane; everything else
            # slides back down the tube to come again
            self.move_shots(dt)
            for t in self.things:
                if t is self.catcher:
                    t.z = self.drag_depth()
                else:
                    t.z = min(1.0, t.z + 0.6 * dt)
            if self.state_t >= DYING_TIME:
                self.lives -= 1
                if self.lives <= 0:
                    self.set_state(OVER)
                    self.events.append(("over", self.level))
                    return
                if self.caught == "warp":
                    self.set_state(HYPER)
                    self.events.append(("hyper",))
                else:
                    self.regroup()
                    self.set_state(PLAY)
            return
        self.move_ship(dt)
        self.fire_t -= dt
        self.fired += dt
        if s == WARP:
            k = min(1.0, self.state_t / WARP_TIME)
            self.cam = 1.25 * k * k
            self.move_shots(dt)
            lane = self.ship_lane()
            if self.threads[lane] < 1.0 and self.cam >= self.threads[lane]:
                self.die("warp")
                return
            if self.state_t >= WARP_TIME:
                self.set_state(HYPER)
                self.events.append(("hyper",))
            return
        # play
        self.spawn(dt)
        self.move_things(dt)
        self.move_shots(dt)
        self.move_pellets(dt)
        self.drone(dt)
        if self.state != PLAY:
            return
        if not self.queue and not any(t.kind != ORB for t in self.things) and not self.pellets:
            self.things = []
            self.shots = []
            self.set_state(WARP)
            self.events.append(("warp",))

    def set_state(self, s):
        self.state = s
        self.state_t = 0.0

    def move_ship(self, dt, speed=None):
        d = self.gap(self.pos, self.target)
        v = (speed or self.ship_speed) * dt
        if abs(d) <= v:
            self.pos = self.wrap(self.target)
        else:
            self.pos = self.wrap(self.pos + (v if d > 0 else -v))

    ship_speed = 9.0  # lanes a second, set by the pilot

    def spawn(self, dt):
        self.spawn_t -= dt
        if self.spawn_t > 0 or not self.queue:
            return
        live = len([t for t in self.things if t.kind != ORB])
        if live >= 6 + self.level // 2:
            self.spawn_t = 0.3
            return
        kind = self.queue.pop(0)
        lane = random.randrange(self.lanes)
        t = Thing(kind, lane, 1.0)
        sp = self.speed
        if kind == CLIMBER:
            t.vz = (0.10 + 0.07 * random.random()) * sp
            t.fire_t = random.uniform(1.0, 4.0)
        elif kind == WEAVER:
            t.vz = 0.085 * sp
            t.timer = random.random() * 6.28
            t.fire_t = random.uniform(0.8, 2.5)
        elif kind == SPLITTER:
            t.vz = 0.07 * sp
        elif kind == LAYER:
            t.vz = 0.12 * sp
            t.hp = 2
            t.goal = random.uniform(0.2, 0.5)
        elif kind == CHARGER:
            t.hp = 2
            t.timer = 1.4
            t.vz = 0.0
        elif kind == ORB:
            t.vz = 0.13
        self.things.append(t)
        self.spawn_t = max(0.35, 1.5 - 0.06 * self.level) * random.uniform(0.6, 1.4)

    def move_things(self, dt):
        sp = self.speed
        for t in self.things:
            if not t.alive:
                continue
            t.age += dt
            k = t.kind
            if k == CLIMBER or k == SPLITTER or k == ORB:
                t.z -= t.vz * dt
                if k == CLIMBER:
                    self.maybe_shoot(t, dt, 0.25)
                if t.z <= 0.0:
                    t.z = 0.0
                    if k == ORB:
                        t.alive = False
                    elif k == SPLITTER:
                        t.alive = False
                        for d in (-1, 1):
                            self.make_crawler(self.lane_of(t.lane + d))
                    else:
                        self.to_crawler(t)
            elif k == WEAVER:
                t.z -= t.vz * dt
                t.timer += dt * 2.4
                t.u = self.wrap(t.base + math.sin(t.timer) * 1.4)
                t.lane = self.lane_of(t.u)
                self.maybe_shoot(t, dt, 0.5)
                if t.z <= 0.0:
                    t.z = 0.0
                    t.u = float(t.lane)
                    self.to_crawler(t)
            elif k == LAYER:
                if t.state == 0:
                    t.z -= t.vz * dt
                    lane = t.lane
                    if t.z < self.threads[lane]:
                        self.threads[lane] = t.z
                    if t.z <= t.goal:
                        t.state = 1
                else:
                    t.z += t.vz * 1.4 * dt
                    if t.z >= 1.0:
                        t.z = 1.0
                        t.state = 0
                        t.lane = random.randrange(self.lanes)
                        t.u = float(t.lane)
                        t.goal = random.uniform(0.15, 0.5)
            elif k == CHARGER:
                if t.state == 0:
                    t.timer -= dt
                    if t.timer <= 0:
                        t.state = 1
                        t.vz = 1.05 * min(sp, 2.6)
                        self.events.append(("charge", t.lane))
                else:
                    t.z -= t.vz * dt
                    if t.z <= 0.0:
                        t.alive = False
                        self.events.append(("burst", t.u, 0.0))
                        if self.lane_of(t.u) == self.ship_lane():
                            self.die("charger")
                            return
            elif k == CRAWLER:
                if t.state == 0:
                    t.timer -= dt
                    if t.timer <= 0:
                        d = self.gap(t.lane, self.pos)
                        if abs(d) < 0.5:
                            t.timer = 0.2
                        else:
                            t.dir = 1 if d > 0 else -1
                            t.state = 1
                            t.timer = 0.0
                else:
                    t.timer += dt
                    f = min(1.0, t.timer / (FLIP_TIME / min(sp, 2.6)))
                    t.u = self.wrap(t.lane + t.dir * f)
                    if f >= 1.0:
                        t.lane = self.lane_of(t.lane + t.dir)
                        t.u = float(t.lane)
                        t.state = 0
                        t.timer = max(0.18, 0.85 / sp) * random.uniform(0.8, 1.2)
            # a crawler sharing the ship's lane: shot as it arrives, or it takes the ship
            if t.alive and k == CRAWLER and t.state == 0 and abs(self.gap(t.u, self.pos)) < 0.5:
                if self.fired < FIRE_WINDOW:
                    self.kill(t)
                else:
                    self.die("crawler", t)
                    return
        self.things = [t for t in self.things if t.alive]

    def maybe_shoot(self, t, dt, rate):
        if t.z > 0.95 or t.z < 0.15:
            return
        t.fire_t -= dt
        if t.fire_t <= 0:
            t.fire_t = random.uniform(1.5, 4.0) / (rate * 4 * min(self.speed, 3.0))
            if len(self.pellets) < 3 + self.level // 3:
                self.pellets.append([t.lane, t.z])

    def to_crawler(self, t):
        t.kind = CRAWLER
        t.state = 0
        t.timer = 0.3
        t.hp = 1
        t.u = float(t.lane)
        self.events.append(("rim", t.lane))

    def make_crawler(self, lane):
        c = Thing(CRAWLER, lane, 0.0)
        c.timer = 0.4
        self.things.append(c)

    def move_shots(self, dt):
        keep = []
        for s in self.shots:
            lane, z0 = s
            z1 = z0 + SHOT_SPEED * dt
            hit = False
            # threads
            top = self.threads[lane]
            if top < 1.0 and z1 >= top:
                self.threads[lane] = top + 0.1 if top + 0.1 < 0.98 else 1.0
                self.events.append(("thread", lane, top))
                hit = True
            if not hit:
                for t in self.things:
                    if not t.alive or t.kind == CRAWLER:
                        continue
                    if self.lane_of(t.u) != lane:
                        continue
                    if z0 - 0.03 <= t.z <= z1 + 0.03:
                        t.hp -= 1
                        if t.hp <= 0:
                            self.kill(t)
                        else:
                            self.events.append(("hit", t.u, t.z))
                        hit = True
                        break
            if not hit:
                for p in self.pellets:
                    if p[0] == lane and z0 - 0.04 <= p[1] <= z1 + 0.04:
                        self.events.append(("pop", lane, p[1]))
                        p[1] = -1.0
                        hit = True
                        break
                if hit:
                    self.pellets = [p for p in self.pellets if p[1] >= 0]
            if not hit and z1 < 1.0 + self.cam:
                s[1] = z1
                keep.append(s)
        self.shots = keep
        self.things = [t for t in self.things if t.alive]

    def move_pellets(self, dt):
        keep = []
        for p in self.pellets:
            p[1] -= 0.42 * min(self.speed, 3.0) * dt
            if p[1] <= 0.02:
                if p[0] == self.ship_lane():
                    self.die("pellet")
                    return
                continue
            keep.append(p)
        self.pellets = keep

    def drone(self, dt):
        # a helper ship opposite the player that shoots whatever is in its lane
        if not self.powers[DRONE]:
            return
        if self.closed:
            want = self.wrap(self.pos + self.lanes / 2)
        else:
            want = float(self.lanes - 1) - self.pos
        d = self.gap(self.drone_pos, want)
        self.drone_pos = self.wrap(self.drone_pos + max(-6 * dt, min(6 * dt, d)))
        self.drone_t -= dt
        if self.drone_t <= 0:
            lane = self.lane_of(self.drone_pos)
            if any(self.lane_of(t.u) == lane and t.kind not in (ORB, CRAWLER) for t in self.things) or \
                    self.threads[lane] < 1.0:
                self.shots.append([lane, 0.0])
                self.drone_t = 0.22
            else:
                self.drone_t = 0.05
            for t in self.things:
                if t.kind == CRAWLER and t.state == 0 and abs(self.gap(t.u, self.drone_pos)) < 0.5:
                    self.kill(t)

    def kill(self, t, flash=False):
        if not t.alive:
            return
        t.alive = False
        if t.kind == ORB:
            power = random.choice((SPREAD, SHIELD, DRONE))
            if power == SHIELD:
                self.powers[SHIELD] = min(2, self.powers[SHIELD] + 1)
            else:
                self.powers[power] = 1
                if power == DRONE:
                    self.drone_pos = self.pos
            self.events.append(("power", power, t.u, t.z))
            return
        self.kills += 1
        self.events.append(("kill", t.kind, t.u, t.z))
        if t.kind == SPLITTER and not flash:
            for d in (-1, 1):
                c = Thing(CLIMBER, self.lane_of(t.lane + d), t.z)
                c.vz = 0.22 * self.speed
                c.fire_t = 9.0
                self.things.append(c)

    def die(self, why, by=None):
        if self.powers[SHIELD] and why != "warp":
            self.powers[SHIELD] -= 1
            self.events.append(("shield",))
            if by is not None:
                self.kill(by)
            self.pellets = [p for p in self.pellets if p[1] > 0.3]
            return
        self.caught = why
        self.catcher = by if why == "crawler" else None
        self.pellets = []
        self.events.append(("dead", why, self.pos))
        self.set_state(DYING)

    def drag_depth(self):
        return min(1.0, (self.state_t / 1.4) ** 1.6)

    def regroup(self):
        # after a death: everything in the tube goes back down to come again
        back = []
        for t in self.things:
            if t.kind == ORB:
                continue
            back.append(CLIMBER if t.kind == CRAWLER else t.kind)
        self.queue = back + self.queue
        self.things = []
        self.pellets = []
        self.shots = []
        self.spawn_t = 1.0
        self.powers[DRONE] = 0
        self.powers[SPREAD] = 0
