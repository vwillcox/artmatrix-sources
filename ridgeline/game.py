# Ridgeline's rules, with no drawing: a tank on an open plain among crystals, broken
# pylons and wrecks, fighting battle after battle of enemy machines. the ground is the
# x, z plane (y up), headings are radians with 0 along +z and turning right positive.
# the pilot (pilot.py) drives through drive, turn and fire(); art.py reads everything
import math
import random

HEAVY, SKIMMER, WALKER, DRONE = range(4)
KIND_NAMES = ("heavy", "skimmer", "walker", "drone")
CRYSTAL, PYLON, WRECK, BLOCK, HULK = range(5)  # obstacles; a hulk is a heavy just killed
SHELL, BOLT, MORTAR, ROUND = range(4)  # shots: heavy shell, skimmer bolt, mortar, ours
PLAYER, ENEMY, WILD = range(3)  # who a shot can hit: a ricochet can hit anyone
ARRIVE, FIGHT, CLEAR, DYING, OVER = range(5)
STATE_NAMES = ("arrive", "fight", "clear", "dying", "over")

TAU = 6.2831853
EYE = 1.45  # the eye's height
ARENA = 62.0  # obstacles lie within this of the middle
LEASH = 50.0  # the pilot is pulled back inside this
START_PIPS = 5
MAX_PIPS = 6
RELOAD = 1.35
ROUND_SPEED = 40.0
ROUND_LIFE = 2.1
MUZZLE = 2.1
GUN_Y = 1.15
RADIUS = 1.7  # the player's tank
FORWARD = 5.5
REVERSE = 3.2
TURN_RATE = 1.55
GRAVITY = 9.8
BLAST = 2.9  # a mortar's reach
ARRIVE_TIME = 1.8
CLEAR_TIME = 3.0
DYING_TIME = 3.2
OVER_TIME = 2.6
HURT_GUARD = 0.9  # seconds after a hit when nothing else hurts

# per obstacle kind: radius, height (before its scale)
OBSTACLE = ((1.9, 5.2), (1.6, 7.0), (2.3, 1.4), (2.3, 2.6), (1.9, 1.1))
# per enemy kind: hit radius, bottom and top of the body above its y
BODY = ((2.0, 0.0, 2.0), (1.8, -0.3, 1.2), (1.4, 0.4, 2.9), (1.25, -1.25, 1.25))
HP = (2, 1, 1, 1)


def wrap(a):
    # an angle into -pi..pi
    while a > 3.14159265:
        a -= TAU
    while a < -3.14159265:
        a += TAU
    return a


def heading_to(dx, dz):
    return math.atan2(dx, dz)


class Obstacle:
    def __init__(self, kind, x, z, scale, yaw, pitch=0.0, roll=0.0):
        self.kind = kind
        self.x = x
        self.z = z
        self.scale = scale
        self.yaw = yaw
        self.pitch = pitch
        self.roll = roll
        r, h = OBSTACLE[kind]
        self.r = r * scale
        self.h = h * scale


class Foe:
    def __init__(self, kind, x, z):
        self.kind = kind
        self.x = x
        self.y = 0.0
        self.z = z
        self.h = 0.0
        self.v = 0.0
        self.vx = 0.0  # its velocity, for leading it
        self.vz = 0.0
        self.hp = HP[kind]
        self.alive = True
        self.state = 0
        self.timer = 0.0
        self.fire_t = random.uniform(1.5, 3.0)
        self.burst = 0
        self.gx = x  # where it is heading
        self.gz = z
        self.flank = random.uniform(-0.9, 0.9)
        self.dir = 1 if random.random() < 0.5 else -1
        self.range = 28.0
        self.age = 0.0
        self.hit_t = 0.0  # flashes when hit
        self.aiming = False  # lined up on the player and about to fire
        self.hx = x  # a hop's start and end
        self.hz = z
        self.blocked_t = 0.0


class Shot:
    def __init__(self, kind, team, x, y, z, vx, vy, vz, life, mine):
        self.kind = kind
        self.team = team
        self.mine = mine  # fired by the player (kills count)
        self.x = x
        self.y = y
        self.z = z
        self.px = x  # where it was a moment ago, for its streak
        self.py = y
        self.pz = z
        self.vx = vx
        self.vy = vy
        self.vz = vz
        self.life = life
        self.alive = True
        self.bounced = False
        self.tx = x  # a mortar's landing place
        self.tz = z
        self.flight = 1.0
        self.t = 0.0
        self.noticed = 0  # the pilot's: 0 not yet decided, 1 seen, 2 missed


class Game:
    def __init__(self, battle=1):
        self.events = []
        self.pips = START_PIPS
        self.kills = 0
        self.kills_by = [0, 0, 0, 0]
        self.time = 0.0
        self.fired = 0
        self.hits = 0
        self.ph = 0.0
        self.start_battle(battle)

    # ---------------------------------------------------------------- battles
    def start_battle(self, n):
        self.battle = n
        self.state = ARRIVE
        self.state_t = 0.0
        self.battle_t = 0.0
        self.battle_hits = 0
        self.px = 0.0
        self.pz = 0.0
        self.pv = 0.0
        self.vx = 0.0
        self.vz = 0.0
        self.drive = 0.0  # the pilot's controls: -1..1
        self.turn = 0.0
        self.reload_t = 0.6
        self.hurt_t = 0.0
        self.recoil = 0.0
        self.foes = []
        self.shots = []
        self.obstacles = self.lay_field(n)
        self.roster = self.plan(n)
        self.max_alive = 1 if n == 1 else 2 if n < 9 else 3 if n < 16 else 4
        self.spawn_t = 0.8
        self.cause = None
        k = min(n, 24) * 0.6  # how hard this battle is
        self.hard = k
        self.aim_err = max(0.035, 0.15 - 0.005 * k)  # how badly enemies aim
        self.lead = min(0.9, 0.3 + 0.04 * k)  # how well they lead
        self.tempo = 1.0 + 0.03 * k  # how quickly they reload and move
        self.events.append(("battle", n))

    def lay_field(self, n):
        out = []
        count = random.randrange(16, 22)
        weights = ((CRYSTAL, 4), (PYLON, 3), (WRECK, 3), (BLOCK, 2))
        tries = 0
        while len(out) < count and tries < 400:
            tries += 1
            a = random.random() * TAU
            d = math.sqrt(random.random()) * ARENA
            x, z = math.sin(a) * d, math.cos(a) * d
            if x * x + z * z < 81.0:
                continue
            r = random.random() * 12
            for kind, w in weights:
                r -= w
                if r <= 0:
                    break
            scale = random.uniform(0.8, 1.35)
            o = Obstacle(kind, x, z, scale, random.random() * TAU)
            if kind == WRECK:
                o.pitch = random.uniform(-0.15, 0.15)
                o.roll = random.uniform(-0.25, 0.25)
            ok = True
            for q in out:
                gap = o.r + q.r + 6.0
                if (q.x - x) ** 2 + (q.z - z) ** 2 < gap * gap:
                    ok = False
                    break
            if ok:
                out.append(o)
        return out

    def plan(self, n):
        # the enemies this battle, in the order they come
        count = min(2 + n, 12)
        kinds = [(HEAVY, 4.0)]
        if n >= 2:
            kinds.append((SKIMMER, 2.0 + n * 0.2))
        if n >= 3:
            kinds.append((WALKER, 1.6 + n * 0.15))
        total = sum(w for k, w in kinds)
        out = []
        for i in range(count):
            r = random.random() * total
            for k, w in kinds:
                r -= w
                if r <= 0:
                    break
            out.append(k)
        out[0] = HEAVY if n < 4 else out[0]
        drones = 0
        if n >= 3 and random.random() < 0.6:
            drones += 1
        if n >= 8 and random.random() < 0.5:
            drones += 1
        if n >= 14:
            drones += 1
        for _ in range(drones):
            out.insert(random.randrange(1, len(out)), DRONE)
        return out

    # --------------------------------------------------------------- controls
    def fire(self):
        if self.state != FIGHT or self.reload_t > 0:
            return False
        s, c = math.sin(self.ph), math.cos(self.ph)
        x, z = self.px + s * MUZZLE, self.pz + c * MUZZLE
        self.shots.append(Shot(ROUND, PLAYER, x, GUN_Y, z, s * ROUND_SPEED, 0.0, c * ROUND_SPEED, ROUND_LIFE, True))
        self.reload_t = RELOAD
        self.recoil = 1.0
        self.fired += 1
        self.events.append(("fire", x, z))
        return True

    # ------------------------------------------------------------------- step
    def step(self, dt):
        self.time += dt
        self.state_t += dt
        if self.recoil > 0:
            self.recoil = max(0.0, self.recoil - dt * 4)
        if self.hurt_t > 0:
            self.hurt_t -= dt
        s = self.state
        if s == OVER:
            return
        if s == DYING:
            self.move_shots(dt)
            self.move_foes(dt, idle=True)
            if self.state_t >= DYING_TIME:
                self.set_state(OVER)
                self.events.append(("over", self.battle, self.kills))
            return
        if s == CLEAR:
            self.move_player(dt)
            self.move_shots(dt)
            if self.state_t >= CLEAR_TIME:
                self.start_battle(self.battle + 1)
            return
        self.move_player(dt)
        self.reload_t -= dt
        if s == ARRIVE:
            if self.state_t >= ARRIVE_TIME:
                self.set_state(FIGHT)
            return
        self.battle_t += dt
        self.spawn(dt)
        self.move_foes(dt)
        self.move_shots(dt)
        if self.state == FIGHT and not self.roster and not self.foes and \
                not any(sh.team != PLAYER for sh in self.shots):
            self.set_state(CLEAR)
            # a pip back for winning, and another for winning untouched
            for _ in range(2 if self.battle_hits == 0 else 1):
                if self.pips < MAX_PIPS:
                    self.pips += 1
                    self.events.append(("pip",))
            self.events.append(("clear", self.battle))

    def set_state(self, s):
        self.state = s
        self.state_t = 0.0

    # ------------------------------------------------------------- the player
    def move_player(self, dt):
        want = self.drive * (FORWARD if self.drive > 0 else REVERSE)
        if self.state not in (ARRIVE, FIGHT):
            want = 0.0
        acc = 7.0 * dt
        if self.pv < want:
            self.pv = min(want, self.pv + acc)
        else:
            self.pv = max(want, self.pv - acc)
        t = max(-1.0, min(1.0, self.turn))
        self.ph = wrap(self.ph + t * TURN_RATE * dt)
        s, c = math.sin(self.ph), math.cos(self.ph)
        self.vx = s * self.pv
        self.vz = c * self.pv
        x = self.px + self.vx * dt
        z = self.pz + self.vz * dt
        x, z, bump = self.push_out(x, z, RADIUS)
        if bump:
            self.pv *= 0.5
        for f in self.foes:
            if f.kind == DRONE:
                continue
            r = RADIUS + BODY[f.kind][0]
            dx, dz = x - f.x, z - f.z
            d2 = dx * dx + dz * dz
            if d2 < r * r and d2 > 1e-6:
                d = math.sqrt(d2)
                x, z = f.x + dx / d * r, f.z + dz / d * r
                self.pv *= 0.5
        self.px, self.pz = x, z

    def push_out(self, x, z, rad):
        # out of any obstacle it is inside
        bump = False
        for o in self.obstacles:
            r = o.r + rad
            dx = x - o.x
            if dx > r or dx < -r:
                continue
            dz = z - o.z
            if dz > r or dz < -r:
                continue
            d2 = dx * dx + dz * dz
            if d2 < r * r:
                d = math.sqrt(d2) + 1e-6
                x, z = o.x + dx / d * r, o.z + dz / d * r
                bump = True
        return x, z, bump

    def blocked(self, x0, z0, x1, z1, low=0.0):
        # the first obstacle on the straight line between two places, or None
        dx, dz = x1 - x0, z1 - z0
        L2 = dx * dx + dz * dz
        if L2 < 1e-6:
            return None
        best = None
        bt = 2.0
        for o in self.obstacles:
            if o.h < low:
                continue
            t = ((o.x - x0) * dx + (o.z - z0) * dz) / L2
            if t <= 0.0 or t >= 1.0:
                continue
            ex, ez = x0 + dx * t - o.x, z0 + dz * t - o.z
            if ex * ex + ez * ez < o.r * o.r and t < bt:
                best, bt = o, t
        return best

    def steer(self, x, z, h, rad, look=7.0):
        # a heading that goes round whatever obstacle lies close ahead
        s, c = math.sin(h), math.cos(h)
        for o in self.obstacles:
            dx, dz = o.x - x, o.z - z
            ahead = dx * s + dz * c
            if ahead < 0 or ahead > look + o.r:
                continue
            side = dx * c - dz * s  # positive: the obstacle is to the right
            clear = o.r + rad + 0.6
            if -clear < side < clear:
                push = (clear - abs(side)) / clear
                return wrap(h + (-0.9 if side > 0 else 0.9) * (0.4 + push))
        return h

    # ------------------------------------------------------------- the enemies
    def spawn(self, dt):
        self.spawn_t -= dt
        if self.spawn_t > 0 or not self.roster:
            return
        alive = 0
        for f in self.foes:
            if f.kind != DRONE:
                alive += 1
        kind = self.roster[0]
        if kind != DRONE and alive >= self.max_alive:
            self.spawn_t = 0.5
            return
        self.roster.pop(0)
        for _ in range(12):
            a = random.random() * TAU
            if self.battle_t < 3.0:
                a = self.ph + random.uniform(-0.9, 0.9)  # the first ones come from ahead
            d = random.uniform(38.0, 50.0)
            x, z = self.px + math.sin(a) * d, self.pz + math.cos(a) * d
            m = math.sqrt(x * x + z * z)
            if m > ARENA + 12:
                x, z = x / m * (ARENA + 12), z / m * (ARENA + 12)
            x2, z2, bump = self.push_out(x, z, 3.0)
            if not bump:
                break
        f = Foe(kind, x, z)
        f.h = heading_to(self.px - x, self.pz - z)
        f.range = random.uniform(16.0, 26.0)
        f.timer = random.uniform(5.0, 8.0)
        if kind == SKIMMER:
            f.range = random.uniform(14.0, 24.0)
        elif kind == WALKER:
            f.range = random.uniform(24.0, 34.0)
            f.timer = 1.0
        elif kind == DRONE:
            f.y = 6.0
            f.timer = 30.0
        self.foes.append(f)
        self.events.append(("spawn", kind, x, z))
        self.spawn_t = random.uniform(1.6, 3.6) / self.tempo
        if self.battle_t > 100:
            self.spawn_t *= 0.5

    def move_foes(self, dt, idle=False):
        dead = False
        impatient = self.battle_t > 90
        for f in self.foes:
            if not f.alive:
                dead = True
                continue
            f.age += dt
            if f.hit_t > 0:
                f.hit_t -= dt
            x0, z0 = f.x, f.z
            k = f.kind
            if idle:
                f.v *= 0.9
                if k == WALKER:
                    f.y = max(0.0, f.y - 4 * dt)
            elif k == HEAVY:
                self.heavy(f, dt, impatient)
            elif k == SKIMMER:
                self.skimmer(f, dt)
            elif k == WALKER:
                self.walker(f, dt, impatient)
            else:
                self.drone(f, dt)
            if not f.alive:
                dead = True
                continue
            if k != DRONE:
                rad = BODY[k][0]
                if k != WALKER or f.y < 0.5:
                    f.x, f.z, bump = self.push_out(f.x, f.z, rad)
                    if bump:
                        f.blocked_t += dt
                for o in self.foes:
                    if o is f or o.kind == DRONE or not o.alive:
                        continue
                    r = rad + BODY[o.kind][0]
                    dx, dz = f.x - o.x, f.z - o.z
                    d2 = dx * dx + dz * dz
                    if 1e-6 < d2 < r * r:
                        d = math.sqrt(d2)
                        push = (r - d) * 0.5
                        f.x += dx / d * push
                        f.z += dz / d * push
            if dt > 0:
                f.vx = f.vx * 0.7 + (f.x - x0) / dt * 0.3
                f.vz = f.vz * 0.7 + (f.z - z0) / dt * 0.3
        if dead:
            self.foes = [f for f in self.foes if f.alive]

    def turn_to(self, f, want, rate, dt):
        d = wrap(want - f.h)
        step = rate * dt
        if d > step:
            d = step
        elif d < -step:
            d = -step
        f.h = wrap(f.h + d)
        return abs(wrap(want - f.h))

    def drive_foe(self, f, speed, dt):
        f.v += (speed - f.v) * min(1.0, dt * 2.5)
        f.x += math.sin(f.h) * f.v * dt
        f.z += math.cos(f.h) * f.v * dt

    def aim_at_player(self, f, speed, from_y=1.2):
        # where to shoot to meet the player, leading as well as this battle's enemies can
        dx, dz = self.px - f.x, self.pz - f.z
        d = math.sqrt(dx * dx + dz * dz)
        t = d / speed
        lx, lz = dx + self.vx * t * self.lead, dz + self.vz * t * self.lead
        return heading_to(lx, lz) + random.uniform(-1, 1) * self.aim_err, d

    def heavy(self, f, dt, impatient):
        # drives to a spot at its favourite range, off to one side, then stops, turns and
        # fires; it moves on after each shot or if it can't see the player
        dx, dz = self.px - f.x, self.pz - f.z
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        rng = f.range * (0.6 if impatient else 1.0)
        f.fire_t -= dt * self.tempo
        f.timer -= dt
        if f.state == 0:
            # to the spot: at its range from the player, along its flank angle
            bx, bz = -dx / d, -dz / d
            c, s = math.cos(f.flank), math.sin(f.flank)
            gx = self.px + (bx * c + bz * s) * rng
            gz = self.pz + (-bx * s + bz * c) * rng
            gd = math.sqrt((gx - f.x) ** 2 + (gz - f.z) ** 2)
            want = self.steer(f.x, f.z, heading_to(gx - f.x, gz - f.z), 2.2)
            self.turn_to(f, want, 0.8 * self.tempo, dt)
            self.drive_foe(f, 2.6 * self.tempo if gd > 3 else 0.0, dt)
            f.aiming = False
            if gd < 3.5 or f.timer <= 0 or (d < rng + 6 and f.fire_t <= 0):
                f.state = 1
                f.timer = 4.5
        else:
            want, d = self.aim_at_player(f, 14.0)
            off = self.turn_to(f, want, 0.75 * self.tempo, dt)
            self.drive_foe(f, -1.5 if d < 12 else 0.0, dt)
            f.aiming = off < 0.25
            if f.fire_t <= 0 and off < 0.06 and d < 70:
                if self.blocked(f.x, f.z, self.px, self.pz, 1.0) is None or random.random() < 0.02:
                    self.enemy_fire(f, SHELL, f.h, 14.0, 1.25)
                    f.fire_t = random.uniform(4.0, 5.6)
                    f.state = 0
                    f.timer = random.uniform(3.0, 6.0)
                    if random.random() < 0.5:
                        f.flank = random.uniform(-1.0, 1.0)
            if f.timer <= 0 or f.blocked_t > 2.0:
                f.state = 0
                f.timer = random.uniform(3.0, 5.0)
                f.flank = random.uniform(-1.1, 1.1)
                f.blocked_t = 0.0

    def skimmer(self, f, dt):
        # circles the player at its range, darting in and out; now and then it turns in
        # for an attack run, fires a pair of bolts down its nose and peels away
        dx, dz = f.x - self.px, f.z - self.pz
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        f.timer -= dt
        speed = 8.0 + 0.2 * min(self.battle, 10)
        if f.state == 0:
            if f.timer <= 0:
                f.timer = random.uniform(3.0, 6.0)
                if random.random() < 0.4:
                    f.dir = -f.dir
                f.range = random.uniform(14.0, 24.0)
            a = math.atan2(dx, dz) + f.dir * 0.45
            gx, gz = self.px + math.sin(a) * f.range, self.pz + math.cos(a) * f.range
            want = self.steer(f.x, f.z, heading_to(gx - f.x, gz - f.z), 1.8, 6.0)
            self.turn_to(f, want, 2.4, dt)
            self.drive_foe(f, speed, dt)
            f.fire_t -= dt * self.tempo
            f.aiming = False
            if f.fire_t <= 0 and d < 30:
                f.state = 1
                f.timer = 2.4
                f.burst = 0
        else:
            want, d = self.aim_at_player(f, 16.0)
            off = self.turn_to(f, want, 2.0, dt)
            self.drive_foe(f, speed * 0.75, dt)
            f.aiming = True
            f.fire_t -= dt
            if off < 0.12 and f.fire_t <= 0 and f.timer < 1.5 and d > 10:
                self.enemy_fire(f, BOLT, f.h + random.uniform(-1, 1) * self.aim_err, 16.0, 0.7)
                f.burst += 1
                f.fire_t = 0.3
            if f.burst >= (1 if self.battle < 9 else 2) or f.timer <= 0 or d < 9:
                f.state = 0
                f.timer = random.uniform(1.0, 2.5)
                f.fire_t = random.uniform(4.5, 7.0)
                f.dir = -f.dir
        if f.blocked_t > 0.6:
            f.dir = -f.dir
            f.blocked_t = 0.0

    def walker(self, f, dt, impatient):
        # hops from place to place; between hops it plants its feet and lobs a mortar
        f.timer -= dt * self.tempo
        dx, dz = self.px - f.x, self.pz - f.z
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        if f.state == 0:  # planted
            f.y = 0.0
            self.turn_to(f, heading_to(dx, dz), 1.2, dt)
            f.aiming = 0.6 < f.timer < 1.4
            if f.burst == 0 and f.timer < 1.2 and d < 62:
                if random.random() < 0.7:
                    self.mortar(f, d)
                f.burst = 1
            if f.timer <= 0:
                # pick the next spot: towards its range, a little to one side
                rng = f.range * (0.7 if impatient else 1.0)
                step = random.uniform(5.0, 8.0)
                toward = 1.0 if d > rng + 4 else -1.0 if d < rng - 6 else 0.0
                side = random.uniform(-1, 1)
                hx = (dx / d) * toward + (dz / d) * side
                hz = (dz / d) * toward - (dx / d) * side
                m = math.sqrt(hx * hx + hz * hz) + 1e-6
                tx, tz = f.x + hx / m * step, f.z + hz / m * step
                tx, tz, bump = self.push_out(tx, tz, 2.0)
                f.hx, f.hz, f.gx, f.gz = f.x, f.z, tx, tz
                f.state = 1
                f.timer = 0.85
                f.aiming = False
        else:  # in the air
            k = 1.0 - max(0.0, f.timer) / 0.85
            f.x = f.hx + (f.gx - f.hx) * k
            f.z = f.hz + (f.gz - f.hz) * k
            f.y = 11.0 * k * (1.0 - k)
            if f.timer <= 0:
                f.y = 0.0
                f.state = 0
                f.burst = 0
                f.timer = random.uniform(2.6, 3.6)
                self.events.append(("land", f.x, f.z))

    def mortar(self, f, d):
        T = max(1.7, min(2.9, d / 15.0))
        lx = self.px + self.vx * T * self.lead
        lz = self.pz + self.vz * T * self.lead
        miss = max(1.2, 4.0 - 0.2 * self.hard)
        a = random.random() * TAU
        r = random.random() * miss
        tx, tz = lx + math.sin(a) * r, lz + math.cos(a) * r
        y0 = 3.4
        sh = Shot(MORTAR, ENEMY, f.x, y0, f.z, (tx - f.x) / T, (0.5 * GRAVITY * T * T - y0) / T, (tz - f.z) / T,
                  T + 1.0, False)
        sh.tx, sh.tz, sh.flight = tx, tz, T
        self.shots.append(sh)
        self.events.append(("efire", WALKER, f.x, y0, f.z))

    def drone(self, f, dt):
        # homes in, dropping lower as it closes; bursts on the player, or on anything it
        # flies into
        dx, dz = self.px - f.x, self.pz - f.z
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        f.timer -= dt
        self.turn_to(f, heading_to(dx, dz), 1.5, dt)
        speed = 7.0 if d > 22 else 10.5
        self.drive_foe(f, speed, dt)
        want = max(1.0, min(6.0, d * 0.17))
        f.y += (want - f.y) * min(1.0, dt * 1.8)
        f.aiming = d < 22
        if d < RADIUS + 0.6 and f.y < 2.6:
            f.alive = False
            self.events.append(("burst", f.x, f.y, f.z))
            self.hurt("drone", f.x, f.z)
            return
        for o in self.obstacles:
            if f.y < o.h and (f.x - o.x) ** 2 + (f.z - o.z) ** 2 < o.r * o.r:
                f.alive = False
                self.events.append(("burst", f.x, f.y, f.z))
                return
        if f.timer <= 0:
            f.alive = False
            self.events.append(("burst", f.x, f.y, f.z))

    def enemy_fire(self, f, kind, h, speed, y):
        s, c = math.sin(h), math.cos(h)
        x, z = f.x + s * 2.0, f.z + c * 2.0
        self.shots.append(Shot(kind, ENEMY, x, y, z, s * speed, 0.0, c * speed, 4.0, False))
        self.events.append(("efire", f.kind, x, y, z))

    # ------------------------------------------------------------------ shots
    def move_shots(self, dt):
        dead = False
        for sh in self.shots:
            if not sh.alive:
                dead = True
                continue
            sh.t += dt
            sh.life -= dt
            sh.px, sh.py, sh.pz = sh.x, sh.y, sh.z
            if sh.kind == MORTAR:
                sh.vy -= GRAVITY * dt
            sh.x += sh.vx * dt
            sh.y += sh.vy * dt
            sh.z += sh.vz * dt
            if sh.kind == MORTAR:
                if sh.y <= 0.0:
                    sh.alive = False
                    sh.y = 0.0
                    self.events.append(("boom", sh.x, sh.z))
                    dx, dz = self.px - sh.x, self.pz - sh.z
                    if dx * dx + dz * dz < (BLAST + RADIUS * 0.5) ** 2:
                        self.hurt("mortar", sh.x, sh.z)
            elif sh.life <= 0:
                sh.alive = False
            else:
                self.shot_hits(sh)
            if not sh.alive:
                dead = True
        if dead:
            self.shots = [sh for sh in self.shots if sh.alive]

    def shot_hits(self, sh):
        x, z = sh.x, sh.z
        # obstacles: a glancing blow skips off, anything else bursts on it
        for o in self.obstacles:
            r = o.r
            dx = x - o.x
            if dx > r or dx < -r:
                continue
            dz = z - o.z
            if dz > r or dz < -r or sh.y > o.h:
                continue
            d2 = dx * dx + dz * dz
            if d2 >= r * r:
                continue
            d = math.sqrt(d2) + 1e-6
            nx, nz = dx / d, dz / d
            vn = sh.vx * nx + sh.vz * nz
            sp = math.sqrt(sh.vx * sh.vx + sh.vz * sh.vz) + 1e-6
            if not sh.bounced and -vn / sp < 0.5:
                sh.vx -= 2 * vn * nx
                sh.vz -= 2 * vn * nz
                sh.vx *= 0.8
                sh.vz *= 0.8
                sh.x, sh.z = o.x + nx * (r + 0.15), o.z + nz * (r + 0.15)
                sh.bounced = True
                sh.team = WILD
                sh.life = min(sh.life, 1.4)
                self.events.append(("rico", sh.x, sh.y, sh.z))
            else:
                sh.alive = False
                self.events.append(("puff", o.x + nx * r, sh.y, o.z + nz * r, sh.kind))
            return
        # the player
        if sh.team != PLAYER and sh.y < 2.4:
            dx, dz = x - self.px, z - self.pz
            if dx * dx + dz * dz < RADIUS * RADIUS or self.crossed(sh, self.px, self.pz, RADIUS):
                sh.alive = False
                self.hurt("ricochet" if sh.team == WILD else KIND_NAMES[HEAVY if sh.kind == SHELL else SKIMMER],
                          sh.px, sh.pz)
                return
        # enemies
        if sh.team != ENEMY:
            for f in self.foes:
                if not f.alive:
                    continue
                r, lo, hi = BODY[f.kind]
                if sh.y < f.y + lo or sh.y > f.y + hi:
                    continue
                if self.crossed(sh, f.x, f.z, r):
                    sh.alive = False
                    if sh.mine:
                        self.hits += 1
                    self.damage(f, sh)
                    return

    def crossed(self, sh, cx, cz, r):
        # did the shot's last step pass within r of (cx, cz)
        dx, dz = sh.x - sh.px, sh.z - sh.pz
        L2 = dx * dx + dz * dz
        if L2 < 1e-9:
            t = 0.0
        else:
            t = ((cx - sh.px) * dx + (cz - sh.pz) * dz) / L2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
        ex, ez = sh.px + dx * t - cx, sh.pz + dz * t - cz
        return ex * ex + ez * ez < r * r

    def damage(self, f, sh):
        f.hp -= 1
        if f.hp > 0:
            f.hit_t = 0.25
            self.events.append(("hit", f.x, f.y + 1.0, f.z))
            if f.kind == HEAVY:
                f.state = 0
                f.timer = random.uniform(1.0, 2.0)
                f.flank = random.uniform(-1.2, 1.2)
            return
        f.alive = False
        if sh.mine:
            self.kills += 1
            self.kills_by[f.kind] += 1
        self.events.append(("kill", f.kind, f.x, f.y, f.z, f.h, sh.vx, sh.vz))
        if f.kind == HEAVY:
            # its hull stays as cover; the oldest hulk goes if there are too many
            hulks = [o for o in self.obstacles if o.kind == HULK]
            if len(hulks) >= 4:
                self.obstacles.remove(hulks[0])
            o = Obstacle(HULK, f.x, f.z, 1.0, f.h, random.uniform(-0.08, 0.08), random.uniform(-0.12, 0.12))
            self.obstacles.append(o)

    def hurt(self, cause, fx, fz):
        if self.state != FIGHT or self.hurt_t > 0:
            return
        self.hurt_t = HURT_GUARD
        self.pips -= 1
        self.battle_hits += 1
        # where the blow came from, relative to where the tank faces
        bearing = wrap(heading_to(fx - self.px, fz - self.pz) - self.ph)
        self.events.append(("hurt", cause, bearing))
        if self.pips <= 0:
            self.pips = 0
            self.cause = cause
            self.set_state(DYING)
            self.events.append(("dead", cause))
