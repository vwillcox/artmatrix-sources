# Rock Clock's game: a little ship clears drifting rocks above and below the time, and
# shoots the time's digits apart as each minute turns; before each hour a saucer comes to
# fight it, and its blast on the hour breaks the whole time.
#
# the play area is the screen less the band the digits sit in. x wraps round; s runs
# from the digits' underside (s 0, screen row 85) down past the screen's bottom edge, in
# again at the top, and on down to the digits' top (s 86, row 43). the digits are its two
# walls: rocks bounce off them and shots stop at them
import math
import random

F = None  # face.py

LONG = 86.0
TURN = 5.5  # radians a second
ACCEL = 90.0
DRAG = 0.8
VMAX = 55.0
SHIP_R = 3.0
SHOT_SPEED = 110.0
SHOT_LIFE = 0.7
FIRE_GAP = 0.16
MAX_SHOTS = 5
ROCK_R = (8.5, 5.5, 3.2)
ROCK_SPEED = ((8.0, 16.0), (12.0, 22.0), (14.0, 25.0))
MASS = (4, 2, 1)
MINUTE_LEAD = 6.0  # the ship sets off for the digit this long before the minute
HOUR_LEAD = 18.0  # the saucer comes this long before the hour
QUIET = 7.0  # no new rocks this long before a minute changes
STRIPS = (21.0, 64.0)  # the middle of the play area below and above the digits
SAUCER_R = 6.0
SHIELD_R = 8.0
HYPER_GAP = 7.0
CHARGE = 4.0  # the saucer stops to charge this long before the hour
RING_SPEED = 150.0
BUSY = {"calm": 1, "some": 2, "lots": 3}


def to_y(s):
    return (s + 85.0) % 128.0


def wrapx(dx):
    return (dx + 64.0) % 128.0 - 64.0


def turn_to(a, b):
    # the signed turn from angle a to angle b
    return (b - a + math.pi) % (2 * math.pi) - math.pi


class Rock:
    def __init__(self, x, s, vx, vs, size):
        self.x, self.s, self.vx, self.vs, self.size = x, s, vx, vs, size
        self.r = ROCK_R[size]
        n = (10, 8, 6)[size]
        self.shape = []  # its corners, unrotated
        for k in range(n):
            a = k * 6.283 / n + random.uniform(-0.22, 0.22)
            d = self.r * random.uniform(0.68, 1.05)
            self.shape.append((math.cos(a) * d, math.sin(a) * d))
        self.a = random.uniform(0, 6.283)
        self.va = random.uniform(-1.4, 1.4)
        self.claimed = 0.0  # a shot is already on its way


class Shot:
    def __init__(self, x, s, vx, vs, life, own):
        self.x, self.s, self.vx, self.vs, self.life = x, s, vx, vs, life
        self.own = own  # the ship's, or the saucer's
        self.goal = None  # a timed shot: [x, s, place or -1 for the saucer, last, distance left]


class Ship:
    def __init__(self, x, s):
        self.x, self.s = x, s
        self.vx = self.vs = 0.0
        self.a = -math.pi / 2
        self.thrust = False
        self.cool = 0.0
        self.dead = 0.0  # seconds until it comes back
        self.safe = 1.5  # seconds it can't be hit (it blinks)
        self.shield = False  # up while it takes aim at the time: rocks bounce off
        self.jumped = False  # gone into hyperspace, not hit
        self.hyper = 0.0  # seconds before it can jump again

    def alive(self):
        return self.dead <= 0


class Saucer:
    def __init__(self, x, s, vx):
        self.x, self.s, self.base, self.vx = x, s, s, vx
        self.t = 0.0
        self.fire = 1.5
        self.flash = 0.0
        self.charge = 0.0


class Event:
    def __init__(self, due, hour, old, new):
        self.due = due  # ticks_ms of the minute
        self.hour = hour
        self.old, self.new = old, new
        self.changes = [i for i in range(4) if old[i] != new[i]]
        self.left = 0.0
        self.done = False  # the time has changed
        self.after = 0.0
        self.spot = None  # where the ship shoots from: x, s, facing
        self.place = max(self.changes)
        self.hit = None  # the point on the digit, x, y on screen and s
        self.shots = 0
        self.settle = 0.0  # from this many seconds before, the ship holds its spot


class World:
    def __init__(self, face, busy="some"):
        self.face = face
        self.want = BUSY.get(busy, 2) * 4
        self.ship = Ship(64.0, STRIPS[0])
        self.rocks = []
        self.shots = []
        self.saucer = None
        self.wreck = []  # the ship's lines after it's hit: x, s, vx, vs, a, va, half-length, life
        self.fx = []  # for the drawing: ("burst", x, y, colour name, count, speed) on screen
        self.ring = None  # the saucer's blast: [x, y, radius, places still to reach]
        self.event = None
        self.home = (64.0, STRIPS[0])
        self.home_t = 6.0
        self.spawn_t = 0.5
        self.calm = 0.0
        self.now = 0  # ticks_ms
        self.deaths = 0
        self.why = {}  # what killed it: rock or shot, and whether the time was due
        self.jumps = 0
        self.log = []  # the last few deaths: ticks_ms, what
        self.forced = 0  # minutes the ship missed, changed without it
        for _ in range(BUSY.get(busy, 2)):
            self.spawn(random.uniform(0, 128))

    # ------------------------------------------------------------- the clock's events
    def schedule(self, now_ms, left, now_chars, next_chars):
        self.now = now_ms
        ev = self.event
        face = self.face
        if ev is not None:
            ev.left = (now_ms - ev.due) / -1000.0
            return
        if face.busy():
            return
        if face.text() != now_chars:
            # the clock jumped (set for the first time, or the clocks went forward): rebuild
            # whatever is wrong straight away
            for i in range(4):
                if face.chars[i] != now_chars[i]:
                    x0, y0, x1, y1 = face.box(i)
                    face.shatter(i, now_chars[i], (x0 + x1) * 0.5, (y0 + y1) * 0.5, 30.0, 0.08 * i)
            return
        if next_chars == now_chars:
            return
        hour = next_chars[:2] != now_chars[:2]
        if left <= (HOUR_LEAD if hour else MINUTE_LEAD):
            self.event = Event(now_ms + int(left * 1000), hour, now_chars, next_chars)
            self.event.left = left
            if hour:
                self.send_saucer()

    def came_back(self):
        # back on screen after a while: whatever was going on has passed
        self.event = None
        self.saucer = None
        self.ring = None
        self.shots = []

    def change_time(self, hx, hy, power):
        # the shot (or the blast) lands: the digits that change break, nearest first
        ev = self.event
        ev.done = True
        face = self.face
        for i in ev.changes:
            face.shatter(i, ev.new[i], hx, hy, power, 0.09 * abs(i - ev.place))
        self.fx.append(("burst", hx, hy, "digit", 18, 50))

    def run_event(self, dt):
        ev = self.event
        face = self.face
        if ev.done:
            ev.after += dt
            if self.ring is None and not face.busy() and ev.after > 1.0:
                self.event = None
                self.calm = 1.5
            return
        if ev.hour:
            sc = self.saucer
            if sc is None:
                # it was destroyed early, or never came: the blast comes anyway
                self.blast(64.0, 20.0)
                return
            if ev.left < -0.45:
                self.forced += 1
                self.saucer_dies()
            return
        if ev.spot is None:
            sh = self.ship
            below = (sh.s if sh.alive() else self.home[1]) < 43.0
            hx, hy = face.hit_point(ev.place, below)
            if below:
                ev.spot = (hx, 25.0, -math.pi / 2)
                ev.hit = (hx, hy, hy - 85.0)
            else:
                ev.spot = (hx, 61.0, math.pi / 2)
                ev.hit = (hx, hy, hy + 43.0)
        if ev.left < -0.35:
            # the ship never got there: the digit breaks by itself
            self.forced += 1
            self.change_time(ev.hit[0], ev.hit[1], 40.0)

    def send_saucer(self):
        sh = self.ship
        s = STRIPS[1] if sh.s < 43.0 else STRIPS[0]
        vx = 18.0 if random.random() < 0.5 else -18.0
        self.saucer = Saucer(0.0, s, vx)

    def saucer_dies(self):
        sc = self.saucer
        self.saucer = None
        y = to_y(sc.s)
        self.fx.append(("burst", sc.x, y, "saucer", 60, 70))
        self.fx.append(("burst", sc.x, y, "white", 30, 40))
        self.blast(sc.x, y)

    def blast(self, x, y):
        # the saucer's blast spreads out over the screen: rocks go, digits break
        ev = self.event
        ev.done = True
        self.ring = [x, y, 0.0, list(range(4))]  # digits are broken as it reaches them

    def run_ring(self, dt):
        ring = self.ring
        ring[2] += RING_SPEED * dt
        x, y, r, places = ring
        face = self.face
        ev = self.event
        for i in list(places):
            x0, y0, x1, y1 = face.box(i)
            dx = max(x0 - x, 0.0, x - x1)
            dy = max(y0 - y, 0.0, y - y1)
            if dx * dx + dy * dy <= r * r:
                places.remove(i)
                if ev is not None and i in ev.changes:
                    face.shatter(i, ev.new[i], x, y, 55.0)
                else:
                    face.ping(i)
        keep = []
        for rock in self.rocks:
            dx = wrapx(rock.x - x)
            dy = to_y(rock.s) - y
            if dx * dx + dy * dy <= r * r:
                self.fx.append(("burst", rock.x, to_y(rock.s), "rock", 8 + 6 * (2 - rock.size), 40))
            else:
                keep.append(rock)
        self.rocks = keep
        if r > 190:
            self.ring = None
            self.calm = 2.5

    # ------------------------------------------------------------- the rocks
    def spawn(self, x=None):
        sh = self.ship
        for _ in range(6):
            s = random.choice(STRIPS) + random.uniform(-12, 12)
            xx = 0.0 if x is None else x
            if abs(wrapx(xx - sh.x)) + abs(s - sh.s) > 34:
                break
        sp = random.uniform(*ROCK_SPEED[0])
        a = random.uniform(-0.5, 0.5) + (0 if random.random() < 0.5 else math.pi)
        self.rocks.append(Rock(xx, s, math.cos(a) * sp, math.sin(a) * sp, 0))

    def mass(self):
        return sum(MASS[r.size] for r in self.rocks)

    def split(self, rock, vx, vs):
        self.rocks.remove(rock)
        self.fx.append(("burst", rock.x, to_y(rock.s), "rock", (14, 9, 6)[rock.size], 35))
        if rock.size < 2:
            for side in (1, -1):
                sp = random.uniform(*ROCK_SPEED[rock.size + 1])
                a = math.atan2(rock.vs, rock.vx) + side * random.uniform(0.5, 1.2)
                self.rocks.append(Rock(rock.x, rock.s, rock.vx * 0.4 + math.cos(a) * sp + vx * 0.06,
                                       rock.vs * 0.4 + math.sin(a) * sp + vs * 0.06, rock.size + 1))

    # ------------------------------------------------------------- each frame
    def step(self, dt):
        ev = self.event
        if ev is not None:
            self.run_event(dt)
        if self.ring is not None:
            self.run_ring(dt)
        self.calm = max(0.0, self.calm - dt)
        quiet = ev is not None or self.calm > 0 or self.ring is not None
        self.spawn_t -= dt
        if not quiet and self.spawn_t <= 0 and self.mass() < self.want:
            self.spawn()
            self.spawn_t = random.uniform(2.0, 5.0)
        self.fly_rocks(dt)
        sc = self.saucer
        if sc is not None:
            self.fly_saucer(sc, dt)
        sh = self.ship
        if sh.alive():
            self.pilot(dt)
            self.fly_ship(dt)
        else:
            sh.dead -= dt
            if sh.dead <= 0:
                self.respawn()
        self.fly_shots(dt)
        for w in self.wreck:
            w[0] = (w[0] + w[2] * dt) % 128.0
            w[1] += w[3] * dt
            w[4] += w[5] * dt
            w[7] -= dt
        self.wreck = [w for w in self.wreck if w[7] > 0]
        self.home_t -= dt
        if self.home_t <= 0:
            self.home_t = random.uniform(9, 16)
            self.home = (random.uniform(24, 104), STRIPS[1] if self.home[1] < 43 else STRIPS[0])

    def fly_rocks(self, dt):
        for r in self.rocks:
            r.x = (r.x + r.vx * dt) % 128.0
            r.s += r.vs * dt
            r.a += r.va * dt
            r.claimed = max(0.0, r.claimed - dt)
            if r.s < r.r:
                r.s = r.r
                r.vs = abs(r.vs)
                self.fx.append(("burst", r.x, 85.0, "digit", 3, 20))
            elif r.s > LONG - r.r:
                r.s = LONG - r.r
                r.vs = -abs(r.vs)
                self.fx.append(("burst", r.x, 43.0, "digit", 3, 20))

    def fly_saucer(self, sc, dt):
        sc.t += dt
        sc.flash = max(0.0, sc.flash - dt)
        ev = self.event
        left = ev.left if ev is not None else 9.0
        if left < CHARGE:
            # it stops to gather its power for the last attack
            sc.vx *= 1.0 - min(1.0, 3.0 * dt)
            sc.s += (sc.base - sc.s) * min(1.0, 3.0 * dt)
            sc.charge = min(1.0, sc.charge + dt / CHARGE)
        else:
            sc.s = sc.base + 10.0 * math.sin(sc.t * 1.3)
            if abs(sc.vx) < 22 and random.random() < dt * 0.3:
                sc.vx = -sc.vx  # turns about now and then
        sc.x = (sc.x + sc.vx * dt) % 128.0
        sh = self.ship
        sc.fire -= dt
        if sc.fire <= 0 and left > CHARGE + 0.6 and sh.alive():
            sc.fire = random.uniform(1.1, 1.8)
            dx = wrapx(sh.x - sc.x)
            ds = sh.s - sc.s
            a = math.atan2(ds, dx) + random.uniform(-0.18, 0.18)
            self.shots.append(Shot(sc.x, sc.s, math.cos(a) * 55.0, math.sin(a) * 55.0, 1.8, False))

    def fly_ship(self, dt):
        sh = self.ship
        sh.cool -= dt
        sh.safe = max(0.0, sh.safe - dt)
        if sh.thrust:
            sh.vx += math.cos(sh.a) * ACCEL * dt
            sh.vs += math.sin(sh.a) * ACCEL * dt
        k = 1.0 - min(0.5, DRAG * dt)
        sh.vx *= k
        sh.vs *= k
        sp = math.sqrt(sh.vx * sh.vx + sh.vs * sh.vs)
        if sp > VMAX:
            sh.vx *= VMAX / sp
            sh.vs *= VMAX / sp
        sh.x = (sh.x + sh.vx * dt) % 128.0
        sh.s += sh.vs * dt
        if sh.s < SHIP_R + 1:
            sh.s = SHIP_R + 1
            sh.vs = abs(sh.vs) * 0.3
        elif sh.s > LONG - SHIP_R - 1:
            sh.s = LONG - SHIP_R - 1
            sh.vs = -abs(sh.vs) * 0.3
        sh.hyper = max(0.0, sh.hyper - dt)
        if sh.shield:
            for r in self.rocks:
                dx = wrapx(r.x - sh.x)
                ds = r.s - sh.s
                d2 = dx * dx + ds * ds
                if d2 < (r.r + SHIELD_R) ** 2:
                    d = math.sqrt(d2) + 0.01
                    ux, us = dx / d, ds / d
                    along = r.vx * ux + r.vs * us
                    if along < 0:
                        r.vx -= 2 * along * ux
                        r.vs -= 2 * along * us
                    r.x = (sh.x + ux * (r.r + SHIELD_R)) % 128.0
                    r.s = sh.s + us * (r.r + SHIELD_R)
                    self.fx.append(("burst", sh.x + ux * SHIELD_R, to_y(sh.s + us * SHIELD_R), "ship", 5, 25))
            return
        if sh.safe > 0:
            return
        for r in self.rocks:
            dx = wrapx(r.x - sh.x)
            ds = r.s - sh.s
            if dx * dx + ds * ds < (r.r + SHIP_R) ** 2:
                self.ship_dies("rock")
                return

    def ship_dies(self, why):
        sh = self.ship
        self.deaths += 1
        key = why + (" (time due)" if self.event is not None and not self.event.done else "")
        self.why[key] = self.why.get(key, 0) + 1
        self.log.append((self.now, key))
        del self.log[:-20]
        y = to_y(sh.s)
        self.fx.append(("burst", sh.x, y, "ship", 30, 45))
        self.fx.append(("burst", sh.x, y, "white", 12, 30))
        for (a0, r0, a1, r1) in ((0.0, 6, 2.5, 4.6), (2.5, 4.6, 3.14, 2), (3.14, 2, -2.5, 4.6), (-2.5, 4.6, 0.0, 6)):
            mx = (math.cos(sh.a + a0) * r0 + math.cos(sh.a + a1) * r1) * 0.5
            ms = (math.sin(sh.a + a0) * r0 + math.sin(sh.a + a1) * r1) * 0.5
            self.wreck.append([sh.x + mx, sh.s + ms, sh.vx * 0.3 + mx * 4 + random.uniform(-6, 6),
                               sh.vs * 0.3 + ms * 4 + random.uniform(-6, 6), sh.a + (a0 + a1) * 0.5 + 1.57,
                               random.uniform(-6, 6), 2.6, 1.4])
        sh.dead = 2.0

    def jump(self):
        # hyperspace: gone in a flash, back somewhere clear a moment later
        sh = self.ship
        self.jumps += 1
        self.fx.append(("burst", sh.x, to_y(sh.s), "ship", 10, 60))
        self.fx.append(("leave", sh.x, to_y(sh.s), "ship", 0, 0))
        sh.dead = 0.6
        sh.jumped = True
        sh.hyper = HYPER_GAP

    def respawn(self):
        sh = self.ship
        ev = self.event
        if ev is not None and ev.spot is not None and not ev.done:
            x, s = ev.spot[0], ev.spot[1]
        else:
            # the clearest of a few places
            best = None
            for _ in range(8):
                x, s = random.uniform(16, 112), random.choice(STRIPS)
                d = min([abs(wrapx(r.x - x)) + abs(r.s - s) for r in self.rocks] or [99])
                if best is None or d > best[0]:
                    best = (d, x, s)
            x, s = best[1], best[2]
        sh.x, sh.s = x, s
        sh.vx = sh.vs = 0.0
        sh.a = -math.pi / 2 if s < 43 else math.pi / 2
        sh.dead = 0.0
        sh.safe = 0.6 if sh.jumped else 1.8
        sh.jumped = False
        self.fx.append(("arrive", x, to_y(s), "ship", 0, 0))

    def fly_shots(self, dt):
        keep = []
        sh = self.ship
        sc = self.saucer
        for b in self.shots:
            b.life -= dt
            b.x = (b.x + b.vx * dt) % 128.0
            b.s += b.vs * dt
            g = b.goal
            if g is not None:
                g[4] -= math.sqrt(b.vx * b.vx + b.vs * b.vs) * dt
                if g[4] <= 0:
                    self.goal_hit(b)
                    continue
                keep.append(b)
                continue
            if b.life <= 0:
                continue
            if b.s < 0 or b.s > LONG:
                self.fx.append(("burst", b.x, 85.0 if b.s < 0 else 43.0, "digit", 2, 15))
                continue
            hit = False
            if b.own:
                for r in self.rocks:
                    dx = wrapx(r.x - b.x)
                    ds = r.s - b.s
                    if dx * dx + ds * ds < (r.r + 1.2) ** 2:
                        self.split(r, b.vx, b.vs)
                        hit = True
                        break
                if not hit and sc is not None:
                    dx = wrapx(sc.x - b.x)
                    ds = sc.s - b.s
                    if dx * dx + ds * ds < (SAUCER_R + 1.5) ** 2:
                        sc.flash = 0.25  # its shield holds until the hour
                        self.fx.append(("burst", b.x, to_y(b.s), "saucer", 6, 30))
                        hit = True
            elif sh.alive() and sh.shield:
                dx = wrapx(sh.x - b.x)
                ds = sh.s - b.s
                if dx * dx + ds * ds < SHIELD_R * SHIELD_R:
                    self.fx.append(("burst", b.x, to_y(b.s), "ship", 5, 25))
                    hit = True
            elif sh.alive() and sh.safe <= 0:
                dx = wrapx(sh.x - b.x)
                ds = sh.s - b.s
                if dx * dx + ds * ds < (SHIP_R + 1.2) ** 2:
                    self.ship_dies("shot")
                    hit = True
            if not hit:
                keep.append(b)
        self.shots = keep

    def goal_hit(self, b):
        ev = self.event
        g = b.goal
        if ev is None or ev.done:
            return
        if g[2] < 0:
            if self.saucer is not None:
                self.saucer_dies()
            return
        if g[3]:
            self.change_time(ev.hit[0], ev.hit[1], 45.0)
        else:
            self.face.ping(g[2], 0.7)
            self.fx.append(("burst", ev.hit[0], ev.hit[1], "digit", 6, 30))

    # ------------------------------------------------------------- the pilot
    def intercept(self, x, s, vx, vs):
        # when and where a shot from the ship meets something moving: (time, dx, ds)
        sh = self.ship
        dx = wrapx(x - sh.x)
        ds = s - sh.s
        wx = vx - sh.vx
        ws = vs - sh.vs
        a = wx * wx + ws * ws - SHOT_SPEED * SHOT_SPEED
        b = 2.0 * (dx * wx + ds * ws)
        c = dx * dx + ds * ds
        disc = b * b - 4 * a * c
        if disc < 0:
            return None
        t = (-b - math.sqrt(disc)) / (2 * a)
        if t <= 0:
            return None
        return t, dx + wx * t, ds + ws * t

    def threat(self):
        # the soonest thing that will come too close, if any: (time, its miss x, s)
        sh = self.ship
        worst = None
        things = [(r.x, r.s, r.vx, r.vs, r.r) for r in self.rocks]
        things += [(b.x, b.s, b.vx, b.vs, 1.5) for b in self.shots if not b.own]
        sc = self.saucer
        if sc is not None:
            things.append((sc.x, sc.s, sc.vx, 0.0, SAUCER_R))
        for (x, s, vx, vs, r) in things:
            dx = wrapx(x - sh.x)
            ds = s - sh.s
            wx = vx - sh.vx
            ws = vs - sh.vs
            ww = wx * wx + ws * ws
            t = -(dx * wx + ds * ws) / ww if ww > 1e-3 else 0.0
            t = max(0.0, t)
            if t > 1.3:
                continue
            mx, ms = dx + wx * t, ds + ws * t
            if mx * mx + ms * ms < (r + SHIP_R + 5.0) ** 2:
                if worst is None or t < worst[0]:
                    worst = (t, mx, ms, wx, ws, r)
        return worst

    def aiming(self, ev):
        # the last moments before the time changes: the ship holds its spot, shield up
        if ev is None or ev.done:
            return False
        return ev.left < ev.settle

    def face_to(self, a, dt, rate=1.0):
        sh = self.ship
        d = turn_to(sh.a, a)
        m = TURN * rate * dt
        sh.a += max(-m, min(m, d))
        return abs(d)

    def steer(self, dvx, dvs, dt):
        # change the ship's velocity by about this: turn that way and fire the engine
        sh = self.ship
        if dvx * dvx + dvs * dvs < 9.0:
            return False
        off = self.face_to(math.atan2(dvs, dvx), dt)
        sh.thrust = off < 0.45
        return True

    def go_to(self, x, s, dt, slow=1.0):
        # fly to a point and stop there. True once there
        sh = self.ship
        dx = wrapx(x - sh.x)
        ds = s - sh.s
        d = math.sqrt(dx * dx + ds * ds)
        if d < 2.5 and sh.vx * sh.vx + sh.vs * sh.vs < 25:
            return True
        want = min(32.0 * slow, math.sqrt(2 * ACCEL * 0.35 * d))
        self.steer(dx / (d + 0.01) * want - sh.vx, ds / (d + 0.01) * want - sh.vs, dt)
        return False

    def fire(self, aim_t, target):
        sh = self.ship
        sh.cool = FIRE_GAP
        vx = sh.vx + math.cos(sh.a) * SHOT_SPEED
        vs = sh.vs + math.sin(sh.a) * SHOT_SPEED
        self.shots.append(Shot(sh.x + math.cos(sh.a) * 5, sh.s + math.sin(sh.a) * 5, vx, vs, SHOT_LIFE, True))
        if target is not None:
            target.claimed = aim_t + 0.08

    def fire_at_goal(self, gx, gs, place, last, when):
        # a timed shot, straight at a point, there in `when` seconds
        sh = self.ship
        x0 = sh.x + math.cos(sh.a) * 5
        s0 = sh.s + math.sin(sh.a) * 5
        dx = wrapx(gx - x0)
        ds = gs - s0
        d = math.sqrt(dx * dx + ds * ds)
        sp = SHOT_SPEED if when is None else max(60.0, min(220.0, d / max(0.05, when)))
        b = Shot(x0, s0, dx / d * sp, ds / d * sp, 3.0, True)
        b.goal = [gx, gs, place, last, d]
        self.shots.append(b)
        sh.cool = FIRE_GAP

    def pilot(self, dt):
        sh = self.ship
        sh.thrust = False
        sh.shield = False
        ev = self.event
        sc = self.saucer
        th = self.threat()
        if th is not None and sh.safe <= 0 and not self.aiming(ev):
            t, mx, ms = th[0], th[1], th[2]
            if t < 0.22 and mx * mx + ms * ms < (th[5] + SHIP_R + 1.0) ** 2 and sh.hyper <= 0:
                self.jump()
                return
        if th is not None and th[0] < 1.0 and sh.safe <= 0 and not self.aiming(ev):
            if self.shoot_threat(th, dt):
                return
            self.dodge(th, dt)
            if ev is None or ev.left > 1.4:
                self.shoot(dt, turn=False)
            return
        if ev is not None and not ev.done:
            if ev.hour:
                if self.hour_attack(ev, sc, dt):
                    return
            elif self.minute_attack(ev, dt):
                return
        self.shoot(dt)

    def shoot_threat(self, th, dt):
        # a small rock coming: shoot it if the ship is nearly facing it already
        r = th[5]
        rock = None
        for q in self.rocks:
            if q.r == r and q.size == 2:
                dx = wrapx(q.x - self.ship.x)
                ds = q.s - self.ship.s
                if abs(dx - (th[1] - th[3] * th[0])) < 0.5 and abs(ds - (th[2] - th[4] * th[0])) < 0.5:
                    rock = q
                    break
        if rock is None:
            return False
        got = self.intercept(rock.x, rock.s, rock.vx, rock.vs)
        if got is None or got[0] > 0.4:
            return False
        sh = self.ship
        ang = math.atan2(got[2], got[1])
        if abs(turn_to(sh.a, ang)) > 0.6:
            return False
        off = self.face_to(ang, dt)
        dist = math.sqrt(got[1] * got[1] + got[2] * got[2])
        if off < max(0.06, math.atan2(rock.r * 0.8, dist)) and sh.cool <= 0:
            self.fire(got[0], rock)
        return True

    def dodge(self, th, dt):
        sh = self.ship
        t, mx, ms, wx, ws, r = th
        # sideways to its path, away from where it will pass (or the way the ship already
        # faces, if it's coming dead on)
        ww = math.sqrt(wx * wx + ws * ws) + 0.01
        px, ps = -ws / ww, wx / ww
        side = -(mx * px + ms * ps)
        if abs(side) < 1.0:
            side = math.cos(sh.a) * px + math.sin(sh.a) * ps
        if side < 0:
            px, ps = -px, -ps
        ux, us = px, ps
        # not into the digits
        if (sh.s < 12 and us < 0) or (sh.s > LONG - 12 and us > 0):
            ux, us = -ux, -us
        if math.cos(sh.a) * ux + math.sin(sh.a) * us > 0.3:
            sh.thrust = True
        else:
            self.face_to(math.atan2(us, ux), dt)
            sh.thrust = math.cos(sh.a) * ux + math.sin(sh.a) * us > 0.3

    def shoot(self, dt, turn=True):
        # pick the rock (or saucer) quickest to hit, turn to it and fire
        sh = self.ship
        best = None
        for r in self.rocks:
            if r.claimed > 0:
                continue
            got = self.intercept(r.x, r.s, r.vx, r.vs)
            if got is None:
                continue
            t, ax, a_s = got
            if t > SHOT_LIFE * 0.92:
                continue
            ps = r.s + r.vs * t
            if ps < 1 or ps > LONG - 1:
                continue
            ang = math.atan2(a_s, ax)
            cost = abs(turn_to(sh.a, ang)) / TURN + t + 0.15 * r.size
            if best is None or cost < best[0]:
                best = (cost, ang, math.sqrt(ax * ax + a_s * a_s), r.r, r, t)
        sc = self.saucer
        if sc is not None and (self.event is None or self.event.left > CHARGE):
            got = self.intercept(sc.x, sc.s, sc.vx, 0.0)
            if got is not None and got[0] < SHOT_LIFE * 0.9:
                t, ax, a_s = got
                ang = math.atan2(a_s, ax)
                cost = abs(turn_to(sh.a, ang)) / TURN + t - 0.4
                if best is None or cost < best[0]:
                    best = (cost, ang, math.sqrt(ax * ax + a_s * a_s), SAUCER_R, None, t)
        if best is None:
            if turn:
                self.wander(dt)
            return
        cost, ang, dist, rad, rock, t = best
        off = self.face_to(ang, dt) if turn else abs(turn_to(sh.a, ang))
        if turn and dist > 70:
            # too far: closer first
            self.steer(math.cos(ang) * 25 - sh.vx, math.sin(ang) * 25 - sh.vs, dt)
        tol = max(0.05, math.atan2(rad * 0.75, dist))
        if off < tol and sh.cool <= 0 and sum(1 for b in self.shots if b.own) < MAX_SHOTS:
            self.fire(t, rock)

    def wander(self, dt):
        # nothing to shoot: back to its patrol spot, facing the nearest rock
        sh = self.ship
        if self.go_to(self.home[0], self.home[1], dt, 0.6):
            near = None
            for r in self.rocks:
                d = abs(wrapx(r.x - sh.x)) + abs(r.s - sh.s)
                if near is None or d < near[0]:
                    near = (d, r)
            if near is not None:
                r = near[1]
                self.face_to(math.atan2(r.s - sh.s, wrapx(r.x - sh.x)), dt, 0.5)

    def minute_attack(self, ev, dt):
        # to the spot under (or over) the changing digit, then three shots: the last one
        # lands as the minute turns
        if ev.spot is None:
            return False
        sh = self.ship
        x, s, a = ev.spot
        travel = abs(s - ev.hit[2]) / SHOT_SPEED
        first = travel + 0.5
        ev.settle = first + 1.3
        if ev.left > ev.settle:
            if not self.go_to(x, s, dt):
                return True
            self.face_to(a, dt)
            return True
        # settle exactly on the spot (fine thrusters) and face the digit, shield up
        sh.shield = True
        k = min(1.0, dt * 5.0)
        sh.x = (sh.x + wrapx(x - sh.x) * k) % 128.0
        sh.s += (s - sh.s) * k
        sh.vx *= 1.0 - k
        sh.vs *= 1.0 - k
        self.face_to(a, dt, 1.5)
        times = (first, travel + 0.25, travel)
        if ev.shots < 3 and ev.left <= times[ev.shots]:
            last = ev.shots == 2
            self.fire_at_goal(ev.hit[0], ev.hit[2], ev.place, last, ev.left if last else None)
            ev.shots += 1
        return True

    def hour_attack(self, ev, sc, dt):
        # the saucer stops to charge before the hour: line up beside it and fire so the
        # shot lands on the hour
        if sc is None or ev.left > CHARGE:
            return False
        sh = self.ship
        side = 1.0 if wrapx(sh.x - sc.x) >= 0 else -1.0
        x = (sc.x + side * 32.0) % 128.0
        s = sc.base
        a = 0.0 if side < 0 else math.pi
        travel = (32.0 - SAUCER_R) / SHOT_SPEED
        ev.settle = travel + 1.4
        if ev.left > ev.settle:
            if self.go_to(x, s, dt):
                self.face_to(a, dt)
            return True
        sh.shield = True
        k = min(1.0, dt * 5.0)
        sh.x = (sh.x + wrapx(x - sh.x) * k) % 128.0
        sh.s += (s - sh.s) * k
        sh.vx *= 1.0 - k
        sh.vs *= 1.0 - k
        self.face_to(a, dt, 1.5)
        if ev.shots == 0 and ev.left <= travel:
            self.fire_at_goal(sc.x + side * SAUCER_R, sc.s, -1, True, ev.left)
            ev.shots = 1
        return True
