# the game, with no drawing: a ship over a long planet that wraps round, settlers in
# domed pods walking its ground, and the things that come for them. x runs round the
# planet (0..1023, wrapping), y down the screen as drawn. raiders snatch pods and climb
# away with them; a pod carried off the top turns its raider into a hunter. lose every pod
# and the planet cracks apart, and the waves after are fought in open space until a new
# planet comes
import math
import random
from array import array

P = None  # planet.py, set by setup()


def setup(planet):
    global P
    P = planet


W = 1024
TOP = 15  # the highest anything flies, under the minimap
FLOOR = 118  # the lowest, with no ground
PODS = 8

# kinds of foe, and their half sizes and toughness
RAIDER, HUNTER, SOWER, HIVE, MOTE, BRUTE = range(6)
KIND_NAMES = ("raider", "hunter", "sower", "hive", "mote", "brute")
HW = (4, 4, 5, 4, 2, 6)
HH = (3, 3, 3, 3, 2, 4)
HP = (1, 1, 2, 1, 1, 4)
COME, ROAM, DROP, LIFT = range(4)  # what a foe is doing
WALK, HELD, FALL, RIDE, GONE = range(5)  # what a pod is doing
ARRIVE, PLAY, CLEAR, DYING, OVER = range(5)
STATE_NAMES = ("arrive", "play", "clear", "dying", "over")

ACCEL = 340.0  # px/s/s of thrust
DRAG = 2.2  # so the top speed is ACCEL / DRAG, about 155 px/s
VSPEED = 85.0  # px/s up and down
LEAD_SPEED = 95.0  # px/s the view slides when the ship turns
LANCE_SPEED = 700.0
LANCE_REACH = 112
LANCE_HOLD = 0.09  # s before the lance's tail follows its head
FIRE_GAP = 0.15
LANCES = 3
BOLT_LIFE = 2.6
MAX_BOLTS = 22
MAX_MINES = 18
MAX_FOES = 34
MINE_LIFE = 14.0
SHOCK_TIME = 0.5
SHOCK_REACH = 150
SHOCKS = 3
MAX_SHOCKS = 5
WARP_TIME = 0.7
WARP_RISK = 6  # one emergency warp in this many goes wrong
ARRIVE_TIME = 1.6
DYING_TIME = 2.6
SAFE_TIME = 2.2
CLEAR_TIME = 2.8
CRACK_TIME = 2.6  # the ground splits for this long, then falls away
FALL_TIME = 1.8
RISE_TIME = 3.2
SPACE_WAVES = 3  # waves cleared in open space before a new planet
OVER_TIME = 3.0
SAFE_FALL = 34  # a pod dropped from higher than this (px) doesn't survive landing
GRAVITY = 40.0
POD_FALL = 42.0


def wrapd(a, b):
    # the signed shortest way from a to b round the planet
    d = (b - a) % W
    if d >= 512:
        d -= W
    return d


class Foe:
    def __init__(self, kind, x, y):
        self.kind = kind
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.hp = HP[kind]
        self.state = COME
        self.t = 0.0
        self.fire_t = random.uniform(1.0, 3.0)
        self.pod = None
        self.alive = True
        self.flash = 0.0
        self.dir = 1 if random.random() < 0.5 else -1
        self.base = y
        self.jx = 0.0
        self.jy = 0.0
        self.jt = 0.0
        self.ph = random.random() * 6.28


class Pod:
    def __init__(self, x, arrive=0.9):
        self.x = x
        self.y = 0.0
        self.state = WALK
        self.vx = 3.0 if random.random() < 0.5 else -3.0
        self.vy = 0.0
        self.top = 0.0  # where a fall began
        self.by = None  # the raider holding it or coming for it
        self.t = -arrive  # below 0: still arriving
        self.turn = random.uniform(2.0, 7.0)


class Game:
    def __init__(self, wave=1, lives=3):
        self.events = []
        self.lives = lives
        self.kills = 0
        self.saved = 0
        self.lost = 0
        self.time = 0.0
        self.near = bytearray(W)  # the ground's ridge y at each x
        self.spec = P.new_spec()
        self.world = 0  # planets so far
        self.planet = False
        self.drop = 0.0  # how far the ground is below its place (rising, or falling away)
        self.crack_t = -1.0
        self.fall_t = -1.0
        self.rise_t = -1.0
        self.space_left = 0
        # the ship
        self.sx = random.uniform(0, W)
        self.sy = 55.0
        self.svx = 0.0
        self.face = 1
        self.lead = 38.0
        self.cam = (self.sx - self.lead) % W
        self.turn_t = 0.0
        self.fire_t = 0.0
        self.safe_t = 0.0
        self.warp_t = -1.0
        self.carry = None
        self.shocks = SHOCKS
        self.shock_t = -1.0
        self.shock_x = 0.0
        self.shock_y = 0.0
        # what the pilot asks for
        self.want_face = 1
        self.throttle = 0.0
        self.want_y = 55.0
        self.trigger = False
        self.foes = []
        self.bolts = []  # [x, y, vx, vy, life, big]
        self.mines = []  # [x, y, life]
        self.lances = []  # [x, y, direction, tail, head, age, spent]
        self.pods = []
        self.new_planet(rise=False)
        self.state = ARRIVE
        self.state_t = 0.0
        self.start_wave(wave)

    # ---------------------------------------------------------------- the planet
    def new_planet(self, rise=True):
        self.world += 1
        P.make(self.near, self.spec, W, 116, 84, 114, (
            ((1, 3), (6, 12), 0),
            ((4, 7), (5, 9), 1),
            ((9, 15), (3, 7), 1),
            ((18, 30), (1, 3), 1),
        ))
        self.planet = True
        self.crack_t = -1.0
        self.fall_t = -1.0
        self.pods = []
        if rise:
            self.rise_t = 0.0
            self.drop = 130.0
            self.events.append(("planet",))
        else:
            self.rise_t = -1.0
            self.drop = 0.0
            self.add_pods(PODS, 0.0)

    def add_pods(self, n, arrive=0.9):
        live = [p for p in self.pods if p.state != GONE]
        start = random.uniform(0, W)
        for i in range(n):
            x = (start + (i + random.uniform(-0.3, 0.3)) * W / n) % W
            p = Pod(x, arrive)
            p.y = self.ground(x) - 2
            live.append(p)
            self.events.append(("beam", x, p.y))
        self.pods = live

    def ground(self, x):
        # the ground's y at x, or below the screen with no planet
        if not self.planet:
            return 200
        return self.near[int(x) & 1023] + int(self.drop)

    def pods_left(self):
        n = 0
        for p in self.pods:
            if p.state != GONE:
                n += 1
        return n

    def planet_step(self, dt):
        if self.crack_t >= 0:
            self.crack_t += dt
            if self.planet and self.crack_t >= CRACK_TIME:
                # it breaks up: the raiders left all turn
                self.planet = False
                self.fall_t = 0.0
                self.space_left = SPACE_WAVES
                self.events.append(("shatter",))
                for f in self.foes:
                    if f.kind == RAIDER and f.alive:
                        self.mutate(f)
            if not self.planet:
                self.fall_t += dt
                k = self.fall_t / FALL_TIME
                self.drop = 140.0 * k * k
                if k >= 1.0:
                    self.crack_t = -1.0
                    self.fall_t = -1.0
        if self.rise_t >= 0:
            self.rise_t += dt
            k = min(1.0, self.rise_t / RISE_TIME)
            self.drop = 130.0 * (1.0 - k) ** 3
            if k >= 1.0:
                self.rise_t = -1.0
                self.drop = 0.0
                self.add_pods(PODS)
                self.events.append(("landed",))

    def cracking(self):
        return self.crack_t >= 0 and self.planet

    # ------------------------------------------------------------------ waves
    def start_wave(self, n):
        self.wave = n
        self.wave_t = 0.0
        self.k = min(2.0, 1.0 + 0.045 * (n - 1))
        self.plan = self.plan_wave(n)
        self.press_t = 48.0 + 2.0 * n

    def plan_wave(self, n):
        # what comes this wave and when, latest first (taken from the end)
        out = []
        space = not self.planet
        r = min(8, 3 + n // 2) if space else min(14, 4 + n)
        t = 0.8
        group = 3 if n < 5 else 4
        while r > 0:
            g = min(r, group)
            for i in range(g):
                out.append((t + i * 0.4, HUNTER if space else RAIDER))
            r -= g
            t += max(4.5, 8.0 - n * 0.3)
        end = max(t, 10.0)
        if n >= 2:
            for _ in range(min(3, 1 + (n - 2) // 3)):
                out.append((random.uniform(2.0, end), SOWER))
            for _ in range(min(4, n // 2)):
                out.append((random.uniform(3.0, end), HIVE))
        if n >= 3:
            for _ in range(min(3, (n - 1) // 3)):
                out.append((random.uniform(5.0, end + 4), BRUTE))
        out.sort(key=lambda e: -e[0])
        return out

    def spawn(self, dt):
        self.wave_t += dt
        plan = self.plan
        while plan and plan[-1][0] <= self.wave_t and len(self.foes) < MAX_FOES:
            self.add_foe(plan.pop()[1])
        # a wave that drags on brings hunters to hurry it along
        if self.wave_t > self.press_t and self.foes and len(self.foes) < MAX_FOES:
            self.press_t = self.wave_t + 7.0
            self.add_foe(HUNTER, 200.0)

    def add_foe(self, kind, reach=480.0):
        if kind == RAIDER and not self.planet:
            kind = HUNTER
        x = (self.sx + random.choice((-1, 1)) * random.uniform(150.0, reach)) % W
        if kind == RAIDER:
            y = random.uniform(22.0, 48.0)
        elif kind == BRUTE:
            y = random.uniform(26.0, 60.0)
        else:
            y = random.uniform(24.0, 72.0)
        f = Foe(kind, x, y)
        self.foes.append(f)
        self.events.append(("come", kind, x, y))
        return f

    def wave_done(self):
        return not self.plan and not self.foes

    def clear_wave(self):
        self.set_state(CLEAR)
        self.clear_len = CLEAR_TIME
        for m in self.mines:
            self.events.append(("pop", m[0], m[1]))
        self.mines = []
        self.bolts = []
        self.events.append(("clear", self.wave))
        if self.wave % 2 == 0 and self.shocks < MAX_SHOCKS:
            self.shocks += 1
            self.events.append(("shock_up",))
        if self.wave % 3 == 0 and self.lives < 5:
            self.lives += 1
            self.events.append(("life",))
        if not self.planet and self.crack_t < 0:
            self.space_left -= 1
            if self.space_left <= 0:
                self.new_planet()
                self.clear_len = RISE_TIME + 1.6
        elif self.planet and self.crack_t < 0 and self.wave % 5 == 0 and self.pods_left() < PODS:
            self.add_pods(PODS - self.pods_left())
            self.clear_len = CLEAR_TIME + 0.8

    # ----------------------------------------------------------------- controls
    def ship_ready(self):
        return self.state in (PLAY, CLEAR) and self.warp_t < 0

    def fire(self):
        if self.fire_t > 0 or len(self.lances) >= LANCES or not self.ship_ready():
            return False
        self.fire_t = FIRE_GAP
        self.lances.append([(self.sx + self.face * 7) % W, self.sy, self.face, 0.0, 4.0, 0.0, False])
        return True

    def shock(self):
        # the shockwave: everything on screen, gone, as the ring passes
        if self.shocks <= 0 or not self.ship_ready() or self.shock_t >= 0:
            return False
        self.shocks -= 1
        self.shock_t = 0.0
        self.shock_x = self.sx
        self.shock_y = self.sy
        keep = []
        for b in self.bolts:
            if self.on_screen(b[0]):
                self.events.append(("pop", b[0], b[1]))
            else:
                keep.append(b)
        self.bolts = keep
        self.events.append(("shock", self.sx, self.sy))
        return True

    def warp(self):
        # the emergency warp: gone at once, back somewhere at random, and sometimes not whole
        if self.state != PLAY or self.warp_t >= 0:
            return False
        self.warp_t = 0.0
        self.events.append(("warp_out", self.sx, self.sy))
        self.let_go()
        return True

    # -------------------------------------------------------------------- step
    def set_state(self, s):
        self.state = s
        self.state_t = 0.0

    def step(self, dt):
        self.time += dt
        self.state_t += dt
        self.planet_step(dt)
        s = self.state
        if s == ARRIVE:
            self.move_pods(dt)
            self.place_camera(dt)
            if self.state_t >= ARRIVE_TIME:
                self.set_state(PLAY)
                self.safe_t = 1.0
            return
        if s == OVER or s == DYING:
            self.move_foes(dt, calm=True)
            self.move_bolts(dt)
            self.move_lances(dt)
            self.move_mines(dt)
            self.move_pods(dt)
            if s == DYING and self.state_t >= DYING_TIME:
                self.lives -= 1
                if self.lives <= 0:
                    self.set_state(OVER)
                    self.events.append(("over", self.wave))
                else:
                    self.respawn()
            return
        if self.warp_t >= 0:
            self.warp_t += dt
            if self.warp_t >= WARP_TIME:
                self.arrive_warp()
                if self.state != PLAY:
                    return
        else:
            self.move_ship(dt)
        if self.safe_t > 0:
            self.safe_t -= dt
        self.move_lances(dt)
        if s == PLAY:
            self.spawn(dt)
        self.move_foes(dt)
        self.move_bolts(dt)
        self.move_mines(dt)
        self.move_pods(dt)
        self.shock_step(dt)
        self.hits()
        if self.state != s:
            return
        if s == PLAY and self.wave_done():
            self.clear_wave()
        elif s == CLEAR and self.state_t >= self.clear_len:
            self.start_wave(self.wave + 1)
            self.set_state(PLAY)
            self.events.append(("wave", self.wave))

    def place_camera(self, dt):
        want = 38.0 if self.face > 0 else 90.0
        d = want - self.lead
        m = LEAD_SPEED * dt
        self.lead += m if d > m else -m if d < -m else d
        self.cam = (self.sx - self.lead) % W

    def move_ship(self, dt):
        if self.turn_t > 0:
            self.turn_t -= dt
        elif self.want_face != self.face:
            self.face = self.want_face
            self.turn_t = 0.09
        if self.turn_t <= 0:
            self.svx += self.face * self.throttle * ACCEL * dt
        self.svx -= self.svx * DRAG * dt
        self.sx = (self.sx + self.svx * dt) % W
        d = self.want_y - self.sy
        m = VSPEED * dt
        self.sy += m if d > m else -m if d < -m else d
        lo = TOP + 3
        hi = min(FLOOR, self.ground(self.sx) - 6)
        if self.sy < lo:
            self.sy = lo
        elif self.sy > hi:
            self.sy = hi
        self.place_camera(dt)
        self.fire_t -= dt
        if self.trigger:
            self.fire()

    def on_screen(self, x, margin=4):
        return -margin <= (x - self.cam) % W < 128 + margin

    def move_lances(self, dt):
        dead = False
        for L in self.lances:
            L[5] += dt
            if not L[6]:
                L[4] = min(LANCE_REACH, L[4] + LANCE_SPEED * dt)
            if L[5] > LANCE_HOLD or L[6]:
                L[3] += LANCE_SPEED * dt
            if L[3] >= L[4]:
                dead = True
                continue
            if not L[6]:
                self.lance_hits(L)
        if dead:
            self.lances = [L for L in self.lances if L[3] < L[4]]

    def lance_hits(self, L):
        x0, y, d, tail, head = L[0], L[1], L[2], L[3], L[4]
        best = None
        bd = head + 99
        for f in self.foes:
            if not f.alive or (f.state == COME and f.t < 0.35):
                continue
            k = f.kind
            if abs(f.y - y) > HH[k] + 2:
                continue
            a = wrapd(x0, f.x) * d
            if tail - HW[k] <= a <= head + HW[k] and a < bd:
                best = f
                bd = a
        mine = None
        for m in self.mines:
            if abs(m[1] - y) > 3:
                continue
            a = wrapd(x0, m[0]) * d
            if tail - 2 <= a <= head + 2 and a < bd:
                mine = m
                bd = a
        if mine is not None:
            mine[2] = -1.0
            self.events.append(("pop", mine[0], mine[1]))
            best = None
        elif best is not None:
            self.hit(best)
        else:
            return
        L[4] = max(L[3], bd)
        L[6] = True

    def hit(self, f):
        f.hp -= 1
        f.flash = 0.12
        if f.hp <= 0:
            self.kill(f)
        else:
            self.events.append(("hit", f.kind, f.x, f.y))

    def kill(self, f, split=True):
        if not f.alive:
            return
        f.alive = False
        self.kills += 1
        self.events.append(("boom", f.kind, f.x, f.y))
        pod = f.pod
        if pod is not None and pod.by is f:
            pod.by = None
            if pod.state == HELD:
                pod.state = FALL
                pod.vy = 0.0
                pod.top = pod.y
                self.events.append(("drop", pod.x, pod.y))
        f.pod = None
        if f.kind == HIVE and split:
            for i in range(3):
                m = Foe(MOTE, (f.x + random.uniform(-4, 4)) % W, f.y + random.uniform(-3, 3))
                m.state = ROAM
                a = i * 2.094 + random.uniform(-0.3, 0.3)
                m.vx = math.cos(a) * 70
                m.vy = math.sin(a) * 70
                self.foes.append(m)

    def mutate(self, f):
        # a raider that got away with a pod, or lost its planet, turns into a hunter
        f.kind = HUNTER
        f.state = ROAM
        f.hp = 1
        f.pod = None
        self.events.append(("mutate", f.x, f.y))

    def move_foes(self, dt, calm=False):
        k = self.k
        live = self.state in (PLAY, CLEAR) and self.warp_t < 0
        sx, sy = self.sx, self.sy
        dead = False
        for f in self.foes:
            if not f.alive:
                dead = True
                continue
            f.t += dt
            if f.flash > 0:
                f.flash -= dt
            kind = f.kind
            if f.state == COME:
                if f.t >= 0.8:
                    f.state = ROAM
                continue
            ox, oy = f.x, f.y
            if kind == RAIDER:
                self.raider(f, dt, k, calm)
                if not f.alive:
                    dead = True
                    continue
            elif kind == HUNTER or kind == MOTE:
                f.jt -= dt
                if f.jt <= 0:
                    f.jt = random.uniform(0.18, 0.4)
                    j = 48.0 if kind == HUNTER else 30.0
                    f.jx = random.uniform(-j, j)
                    f.jy = random.uniform(-j, j)
                if kind == MOTE and f.t < 0.7:
                    # fresh out of a hive: scattering before they turn on the ship
                    f.vx -= f.vx * 2.0 * dt
                    f.vy -= f.vy * 2.0 * dt
                    f.x += f.vx * dt
                    f.y += f.vy * dt
                    f.x %= W
                    f.y = max(TOP + 1.0, min(FLOOR, f.y))
                    continue
                if live:
                    dx = wrapd(f.x, sx)
                    dy = sy - f.y
                else:
                    dx = f.dir * 100.0
                    dy = 50.0 - f.y
                d = math.sqrt(dx * dx + dy * dy) + 1.0
                if kind == HUNTER:
                    sp = min(92.0, 50.0 * k)
                else:
                    sp = min(70.0, 40.0 * k)
                    w = math.sin(f.t * 9.0 + f.ph) * 34.0
                    f.jx += -dy / d * w * dt * 4
                    f.jy += dx / d * w * dt * 4
                tx = dx / d * sp + f.jx
                ty = dy / d * sp + f.jy
                a = (170.0 if kind == HUNTER else 130.0) * dt
                ex = tx - f.vx
                ey = ty - f.vy
                f.vx += a if ex > a else -a if ex < -a else ex
                f.vy += a if ey > a else -a if ey < -a else ey
                f.x += f.vx * dt
                f.y += f.vy * dt
                if kind == HUNTER and not calm:
                    self.maybe_fire(f, dt, 1.2)
            elif kind == SOWER:
                f.x += f.dir * 16.0 * k * dt
                f.y = f.base + 10.0 * math.sin(f.t * 1.2 + f.ph)
                f.fire_t -= dt
                if f.fire_t <= 0:
                    f.fire_t = random.uniform(1.6, 2.8)
                    if len(self.mines) < MAX_MINES and not calm:
                        self.mines.append([f.x, f.y + 4, MINE_LIFE])
                        self.events.append(("sow", f.x, f.y + 4))
            elif kind == HIVE:
                if live:
                    dx = wrapd(f.x, sx)
                    s = 14.0 * k
                    f.x += s * dt if dx > 0 else -s * dt
                    dy = sy - f.y
                    f.y += max(-10.0 * dt, min(10.0 * dt, dy))
                f.y += math.sin(f.t * 3.0 + f.ph) * 8.0 * dt
            elif kind == BRUTE:
                side = 1 if wrapd(sx, f.x) > 0 else -1
                gx = sx + side * 50.0
                gy = sy - 18.0
                s = 22.0 * k * dt
                dx = wrapd(f.x, gx)
                dy = gy - f.y
                f.x += s if dx > s else -s if dx < -s else dx
                f.y += s if dy > s else -s if dy < -s else dy
                if not calm:
                    f.fire_t -= dt
                    if f.fire_t <= 0:
                        f.fire_t = random.uniform(2.6, 3.8) / math.sqrt(k)
                        if live and self.on_screen(f.x, -6):
                            self.spread(f)
            f.x %= W
            hi = min(FLOOR, self.ground(f.x) - (7 if kind == RAIDER else 9))
            if f.y < TOP + 1:
                f.y = TOP + 1.0
                if f.vy < 0:
                    f.vy = -f.vy * 0.5
            elif f.y > hi:
                f.y = hi
                if f.vy > 0:
                    f.vy = -f.vy * 0.5
            if kind != HUNTER and kind != MOTE and dt > 0:
                f.vx = wrapd(ox, f.x) / dt
                f.vy = (f.y - oy) / dt
        if dead:
            self.foes = [f for f in self.foes if f.alive]

    def raider(self, f, dt, k, calm):
        st = f.state
        if st == ROAM:
            pod = f.pod
            if pod is None or pod.state != WALK or pod.t < 0 or pod.by is not f:
                if pod is not None and pod.by is f:
                    pod.by = None
                f.pod = pod = self.pick_pod(f)
            if pod is None:
                f.x += f.dir * 18.0 * k * dt
            else:
                dx = wrapd(f.x, pod.x)
                s = 24.0 * k * dt
                if abs(dx) <= s:
                    f.x = pod.x
                    f.state = DROP
                else:
                    f.x += s if dx > 0 else -s
            f.y += (f.base + 4.0 * math.sin(f.t * 2.0) - f.y) * min(1.0, dt * 2.0)
            if not calm:
                self.maybe_fire(f, dt, 1.0)
        elif st == DROP:
            pod = f.pod
            if pod is None or pod.state != WALK or pod.by is not f:
                f.state = ROAM
                return
            dx = wrapd(f.x, pod.x)
            s = 14.0 * dt
            f.x += s if dx > s else -s if dx < -s else dx
            f.y += 28.0 * k * dt
            if f.y >= pod.y - 6:
                f.y = pod.y - 6
                pod.state = HELD
                f.state = LIFT
                self.events.append(("grab", pod.x, pod.y))
        elif st == LIFT:
            f.y -= min(16.0, 8.5 * k) * dt
            f.x += math.sin(f.t * 1.7) * 6.0 * dt
            if not calm:
                self.maybe_fire(f, dt, 0.6)
            if f.y <= TOP + 1:
                pod = f.pod
                if pod is not None:
                    pod.state = GONE
                    pod.by = None
                    self.lost += 1
                    self.events.append(("taken", f.x, f.y))
                    self.check_pods()
                self.mutate(f)

    def climb_rate(self):
        return min(16.0, 8.5 * self.k)

    def pick_pod(self, f):
        best = None
        bd = 9999.0
        for p in self.pods:
            if p.state != WALK or p.t < 0 or p.by is not None:
                continue
            d = abs(wrapd(f.x, p.x))
            if d < bd:
                best = p
                bd = d
        if best is not None:
            best.by = f
        return best

    def maybe_fire(self, f, dt, rate):
        f.fire_t -= dt * rate
        if f.fire_t > 0:
            return
        k = self.k
        f.fire_t = random.uniform(2.2, 4.4) / min(k, 1.8)
        if self.state != PLAY or self.warp_t >= 0 or not self.on_screen(f.x, -4):
            return
        if len(self.bolts) >= min(MAX_BOLTS, 4 + self.wave):
            return
        tx = self.sx + self.svx * random.uniform(0.0, 0.4)
        dx = wrapd(f.x, tx)
        dy = self.sy - f.y
        d = math.sqrt(dx * dx + dy * dy)
        if d < 16:
            return
        sp = min(72.0, 40.0 * k ** 0.6)
        self.bolts.append([f.x, f.y, dx / d * sp, dy / d * sp, BOLT_LIFE, 0])

    def spread(self, f):
        dx = wrapd(f.x, self.sx)
        dy = self.sy - f.y
        a = math.atan2(dy, dx)
        sp = min(68.0, 38.0 * self.k ** 0.6)
        for da in (-0.28, 0.0, 0.28):
            if len(self.bolts) < MAX_BOLTS:
                self.bolts.append([f.x, f.y, math.cos(a + da) * sp, math.sin(a + da) * sp, BOLT_LIFE, 1])
        self.events.append(("blast", f.x, f.y))

    def move_bolts(self, dt):
        dead = False
        for b in self.bolts:
            b[0] = (b[0] + b[2] * dt) % W
            b[1] += b[3] * dt
            b[4] -= dt
            if b[4] <= 0 or b[1] < TOP - 2 or b[1] >= self.ground(b[0]):
                b[4] = -1.0
                dead = True
        if dead:
            self.bolts = [b for b in self.bolts if b[4] > 0]

    def move_mines(self, dt):
        dead = False
        for m in self.mines:
            m[2] -= dt
            if m[2] <= 0:
                dead = True
        if dead:
            self.mines = [m for m in self.mines if m[2] > 0]

    def move_pods(self, dt):
        for p in self.pods:
            st = p.state
            if st == GONE:
                continue
            if st == WALK:
                p.t += dt
                if p.t >= 0:
                    p.turn -= dt
                    if p.turn <= 0:
                        p.turn = random.uniform(2.0, 7.0)
                        p.vx = -p.vx if random.random() < 0.7 else 0.0 if p.vx else 3.0
                    p.x = (p.x + p.vx * dt) % W
                p.y = self.ground(p.x) - 2
            elif st == HELD:
                f = p.by
                if f is None or not f.alive:
                    p.state = FALL
                    p.vy = 0.0
                    p.top = p.y
                else:
                    p.x = f.x
                    p.y = f.y + 6
            elif st == FALL:
                p.vy = min(POD_FALL, p.vy + GRAVITY * dt)
                p.y += p.vy * dt
                if self.carry is None and self.ship_ready() and abs(wrapd(self.sx, p.x)) < 7 and \
                        abs(p.y - self.sy - 4) < 7:
                    p.state = RIDE
                    self.carry = p
                    self.events.append(("catch", p.x, p.y))
                    continue
                gy = self.ground(p.x) - 2
                if p.y >= gy:
                    if gy - p.top > SAFE_FALL:
                        p.state = GONE
                        self.lost += 1
                        self.events.append(("splat", p.x, gy))
                        self.check_pods()
                    else:
                        p.state = WALK
                        p.y = gy
                        p.t = 0.0
                        self.events.append(("land", p.x, gy))
            elif st == RIDE:
                p.x = (self.sx - self.face) % W
                p.y = self.sy + 5
                g = self.ground(self.sx)
                if self.sy + 11 >= g:
                    p.state = WALK
                    p.y = g - 2
                    p.t = 0.0
                    p.by = None
                    self.carry = None
                    self.saved += 1
                    self.events.append(("saved", p.x, p.y))

    def let_go(self):
        # the ship drops the pod it carries
        p = self.carry
        if p is not None:
            p.state = FALL
            p.vy = 0.0
            p.top = p.y
            p.by = None
            self.carry = None

    def check_pods(self):
        if self.planet and self.crack_t < 0 and self.pods_left() == 0:
            self.crack_t = 0.0
            self.events.append(("crack",))

    def shock_step(self, dt):
        if self.shock_t < 0:
            return
        self.shock_t += dt
        r = SHOCK_REACH * min(1.0, self.shock_t / SHOCK_TIME)
        rr = r * r
        cx, cy = self.shock_x, self.shock_y
        for f in self.foes:
            if f.alive and self.on_screen(f.x):
                dx = wrapd(cx, f.x)
                dy = f.y - cy
                if dx * dx + dy * dy <= rr:
                    self.kill(f, split=False)
        for m in self.mines:
            if m[2] > 0 and self.on_screen(m[0]):
                dx = wrapd(cx, m[0])
                dy = m[1] - cy
                if dx * dx + dy * dy <= rr:
                    m[2] = -1.0
                    self.events.append(("pop", m[0], m[1]))
        if self.shock_t >= SHOCK_TIME:
            self.shock_t = -1.0

    def hits(self):
        # the ship against everything that can hurt it
        if self.state != PLAY or self.warp_t >= 0 or self.safe_t > 0:
            return
        sx, sy = self.sx, self.sy
        for b in self.bolts:
            if abs(wrapd(sx, b[0])) < 4 and abs(b[1] - sy) < 2.5:
                b[4] = -1.0
                self.die("bolt")
                return
        for f in self.foes:
            if not f.alive or (f.state == COME and f.t < 0.6):
                continue
            k = f.kind
            if abs(wrapd(sx, f.x)) < HW[k] + 4 and abs(f.y - sy) < HH[k] + 1:
                self.kill(f)
                self.die(KIND_NAMES[k])
                return
        for m in self.mines:
            if abs(wrapd(sx, m[0])) < 4 and abs(m[1] - sy) < 3:
                m[2] = -1.0
                self.die("mine")
                return

    def die(self, why):
        self.let_go()
        self.set_state(DYING)
        self.lances = []
        self.trigger = False
        self.events.append(("dead", why, self.sx, self.sy))

    def respawn(self):
        self.set_state(PLAY)
        self.safe_t = SAFE_TIME
        self.svx = 0.0
        self.sy = 55.0
        self.want_y = 55.0
        self.bolts = []
        for f in self.foes:
            if abs(wrapd(self.sx, f.x)) < 80:
                f.x = (f.x + 300.0) % W
        for m in self.mines:
            if abs(wrapd(self.sx, m[0])) < 40:
                m[2] = -1.0
        self.events.append(("respawn", self.sx, self.sy))

    def arrive_warp(self):
        self.warp_t = -1.0
        self.sx = (self.sx + random.uniform(250.0, 774.0)) % W
        self.sy = random.uniform(30.0, 80.0)
        self.sy = min(self.sy, self.ground(self.sx) - 8)
        self.want_y = self.sy
        self.svx = 0.0
        self.cam = (self.sx - self.lead) % W
        if random.randrange(WARP_RISK) == 0:
            self.die("warp")
        else:
            self.events.append(("warp_in", self.sx, self.sy))
