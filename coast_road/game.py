# Coast Road's race, with no drawing: a small electric roadster against the clock down
# an endless coast road. A time bar runs down; driving through a gate arch at the end of
# each stage tops it up. Traffic (cars, vans, buses, campers) keeps to its lanes at its
# own pace; touching it spins the roadster round and costs speed. When the time runs
# out the car rolls to a stop and the game is over.
#
# distances are in segments, sideways positions in road half widths (the road runs
# from -1 to 1), speeds in segments a second
import random

T = None  # track.py
A = None  # atlas.py


def setup(track, atlas):
    global T, A
    T, A = track, atlas


START, RACE, OVER = range(3)
STATE_NAMES = ("start", "race", "over")

VMAX = 32.0
ACCEL = 10.5
BRAKE = 26.0
DRAG = 2.0
ROUGH_V = 10.0  # top speed off the road
STEER = 2.1  # sideways road half widths a second at full lock
CF = 0.11  # how hard a bend pushes the car outwards
EDGE = 1.12  # off the road beyond this
WALL = 1.9  # as far as the car can go
CAR_Z = 3.0  # how far the car is ahead of the camera
HALF = 0.22  # the roadster's half width
START_TIME = 36.0
TIME_CAP = 45.0
START_WAIT = 3.2
OVER_TIME = 4.0
SPIN_TIME = 1.35
DAY = 240.0  # seconds of driving for a whole day
TRAFFIC = {"light": 4, "normal": 7, "heavy": 10}
MAX_CARS = 14
# name, sprites, speed range, half width, length, how common
VEHICLES = (
    ("car", ("car0", "car1", "car2", "car3"), (15.0, 22.0), 0.17, 0.9, 6),
    ("van", ("van0", "van1"), (13.0, 19.0), 0.17, 1.0, 2),
    ("bus", ("bus",), (11.0, 15.0), 0.22, 1.6, 1),
    ("camper", ("camper",), (11.0, 16.0), 0.18, 1.1, 1),
)
PHASES = (0.0, 0.24, 0.47, 0.72)  # dawn, noon, sunset, night


def stage_len(k):
    # segments from one gate to the next
    return 500


def bonus(k):
    # seconds a gate adds: a little less each stage
    return max(10.0, 18.0 - 0.1 * (k - 1))


class Vehicle:
    def __init__(self):
        self.on = False
        self.z = 0.0
        self.x = 0.0
        self.goal = 0.0
        self.v = 0.0
        self.cruise = 0.0
        self.kind = 0
        self.sprite = 0
        self.half = 0.25
        self.length = 1.0
        self.branch = 0  # 0 on the road, else the side of a fork's other branch it took
        self.fork = None
        self.think = 0.0


class Game:
    def __init__(self, scenery="mixed", traffic="normal", rng=None):
        self.rng = rng or random
        self.scenery = scenery
        self.track = T.Track(scenery, stage_len, self.rng)
        self.traffic = TRAFFIC.get(traffic, 7)
        self.events = []
        self.state = START
        self.state_t = 0.0
        self.z = T.START_AT - 0.6
        self.x = T.LANES[1]
        self.v = 0.0
        self.steer = 0.0
        self.throttle = 0.0
        self.brake = 0.0
        self.time = START_TIME
        self.stage = 0
        self.gate_next = self.track.gates[0]
        self.spin = 0.0
        self.spin_dir = 1
        self.safe = 0.0
        self.rough = False
        self.hits = 0
        self.rough_t = 0.0
        self.played = 0.0
        self.phase = 0.75 if scenery == "night" else self.rng.choice(PHASES)
        self.cars = [Vehicle() for _ in range(MAX_CARS)]
        self.ids = {}
        for k, v in enumerate(VEHICLES):
            self.ids[k] = [A.IDS[n] for n in v[1]]
        self.track.ensure(int(self.z) + 100)
        self.spawn_t = 0.0
        for _ in range(self.traffic // 2):
            self.spawn(self.rng.uniform(25, 75))

    # ------------------------------------------------------------- the road
    def seg(self):
        return int(self.z)

    def curve_here(self):
        return self.track.curve(int(self.z))

    # ---------------------------------------------------------------- step
    def step(self, dt):
        self.state_t += dt
        s = self.state
        if s == START:
            self.v = 0.0
            if self.state_t >= START_WAIT:
                self.set_state(RACE)
                self.events.append(("go",))
            self.move_traffic(dt)
            return
        if s == RACE:
            self.played += dt
            if self.scenery != "night":
                self.phase = (self.phase + dt / DAY) % 1.0
            self.time -= dt
            if self.time <= 0:
                self.time = 0.0
                self.set_state(OVER)
                self.events.append(("over", self.stage))
        if self.state == OVER:
            self.throttle = 0.0
            self.brake = 0.35
            self.steer = 0.0
        self.drive(dt)
        self.move_traffic(dt)
        if self.state == RACE:
            self.hit_traffic()
            if self.z >= self.gate_next:
                self.stage += 1
                self.time = min(TIME_CAP, self.time + bonus(self.stage))
                self.events.append(("gate", self.stage))
                nxt = self.gate_next + stage_len(self.stage + 1)
                for g in self.track.gates:
                    if g > self.gate_next:
                        nxt = g
                        break
                self.gate_next = nxt

    def set_state(self, s):
        self.state = s
        self.state_t = 0.0

    def drive(self, dt):
        v = self.v
        if self.spin > 0:
            self.spin -= dt
            self.x += self.spin_dir * 0.7 * dt * min(1.0, v / 10)
            if v > 5.0:
                v -= 4.0 * dt
        else:
            th = self.throttle
            v += ACCEL * (1.0 - (v / VMAX) ** 2) * th * dt
            v -= BRAKE * self.brake * dt
            v -= DRAG * (1.0 - th) * dt
            self.x += self.steer * STEER * min(1.0, v / 8.0) * dt
        if self.safe > 0:
            self.safe -= dt
        c = self.track.curve(int(self.z))
        k = v / VMAX
        self.x -= CF * c * k * k * dt
        self.rough = abs(self.x) > EDGE
        if self.rough:
            self.rough_t += dt
            if v > ROUGH_V:
                v -= 24.0 * dt
        if self.x > WALL:
            self.x = WALL
            v -= 10 * dt
        elif self.x < -WALL:
            self.x = -WALL
            v -= 10 * dt
        if v < 0:
            v = 0.0
        self.v = v
        self.z += v * dt
        self.track.ensure(int(self.z) + 100)

    # ------------------------------------------------------------- traffic
    def spawn(self, ahead):
        rng = self.rng
        free = None
        for c in self.cars:
            if not c.on:
                free = c
                break
        if free is None:
            return
        total = sum(v[5] for v in VEHICLES)
        r = rng.random() * total
        kind = 0
        for k, v in enumerate(VEHICLES):
            r -= v[5]
            if r <= 0:
                kind = k
                break
        name, sprites, (lo, hi), half, length, w = VEHICLES[kind]
        z = self.z + ahead
        # never three abreast: a lane must stay open to pass in
        near = 0
        for c in self.cars:
            if c.on and not c.branch and abs(c.z - z) < 9:
                near += 1
        if near >= 2:
            return
        lanes = list(range(len(T.LANES)))
        for i in range(len(lanes) - 1, 0, -1):  # shuffled (MicroPython's random has no shuffle)
            j = rng.randrange(i + 1)
            lanes[i], lanes[j] = lanes[j], lanes[i]
        for lane in lanes:
            x = T.LANES[lane]
            if all(not c.on or c.branch or abs(c.z - z) > 7 or abs(c.x - x) > 0.4 for c in self.cars):
                break
        else:
            return
        c = free
        c.on = True
        c.kind = kind
        c.sprite = rng.choice(self.ids[kind])
        c.z = z
        c.x = c.goal = x
        c.cruise = rng.uniform(lo, hi)
        c.v = c.cruise
        c.half = half
        c.length = length
        c.branch = 0
        c.fork = None
        c.think = rng.uniform(4, 12)

    def move_traffic(self, dt):
        rng = self.rng
        want = min(MAX_CARS, self.traffic + min(4, self.stage // 2))
        on = 0
        for c in self.cars:
            if not c.on:
                continue
            if c.z < self.z - CAR_Z - 2 or c.z > self.z + 120:
                c.on = False
                continue
            on += 1
            # keep a distance from whoever is ahead in the lane
            v = c.cruise
            for d in self.cars:
                if d is not c and d.on and d.branch == c.branch and 0 < d.z - c.z < 6 and abs(d.x - c.x) < 0.45:
                    v = min(v, d.v + (d.z - c.z - 3.0) * 1.5)
            c.v += max(-8 * dt, min(4 * dt, v - c.v))
            if c.v < 0:
                c.v = 0.0
            c.z += c.v * dt
            # now and then a lane change, if the lane is clear
            c.think -= dt
            if c.think <= 0 and not c.branch:
                c.think = rng.uniform(6, 16)
                lane = min(range(len(T.LANES)), key=lambda i: abs(T.LANES[i] - c.x))
                to = lane + rng.choice((-1, 1))
                if 0 <= to < len(T.LANES):
                    gx = T.LANES[to]
                    if all(d is c or not d.on or abs(d.z - c.z) > 3.5 or abs(d.x - gx) > 0.4 for d in self.cars):
                        # and a look in the mirror for the roadster coming up fast
                        if not (-3 < c.z - self.z < 14 and abs(self.x - gx) < 0.5):
                            c.goal = gx
            d = c.goal - c.x
            step = 0.45 * dt
            c.x += d if abs(d) < step else (step if d > 0 else -step)
            # at a fork, some on the far side of the road take the other branch
            f = self.track.fork_near(int(c.z), 0)
            if f is not None and c.fork is not f and c.z >= f[0]:
                c.fork = f
                if c.x * f[2] > 0.3 and rng.random() < 0.7:
                    c.branch = f[2]
            if c.branch and c.fork is not None and c.z > c.fork[1] - 8:
                c.on = False
                on -= 1
        self.spawn_t -= dt
        if on < want and self.spawn_t <= 0 and self.state != OVER:
            self.spawn_t = self.rng.uniform(0.3, 1.2)
            self.spawn(self.rng.uniform(74, 79))

    def lateral(self, c):
        # where a vehicle is across the road, world units, taking a fork's branch
        x = c.x * T.RW
        if c.branch:
            x += self.track.split(int(c.z))
        return x

    def across(self, c):
        # where a vehicle is across the road in road half widths, or None once it has
        # gone off down a fork's other branch
        if not c.branch:
            return c.x
        sp = self.track.split(int(c.z))
        if abs(sp) > 1.6 * T.RW:
            return None
        return c.x + sp / T.RW

    def hit_traffic(self):
        if self.spin > 0 or self.safe > 0:
            return
        for c in self.cars:
            if not c.on:
                continue
            dz = c.z - self.z
            if not -c.length * 0.8 < dz < 0.8:
                continue
            cx = self.across(c)
            if cx is not None and abs(cx - self.x) < c.half + HALF:
                self.spin = SPIN_TIME
                self.safe = SPIN_TIME + 0.7
                side = 1 if self.x >= c.x else -1
                self.spin_dir = side
                self.v *= 0.42
                c.z = max(c.z, self.z + 1.2)
                c.v = c.cruise + 2
                self.hits += 1
                self.events.append(("hit", c.x - self.x, dz, c.kind))
                return
