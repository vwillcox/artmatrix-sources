# one star system's worth of space: the station, the planet, every ship and rock and
# can, and the pilots flying them. nothing here draws: view.py draws what this holds,
# and the director decides what to look at. distances are in units (a small ship is
# about 25 long); the station sits at the origin with its docking bay facing away from
# the planet
import math
import random

S = None  # ships.py
H = None  # hulls.py
G = None  # galaxy.py
CAREER = None  # career.py

PLAYER, PIRATE, POLICE, TRADER, HUNTER, ALIEN, ROCK, CAN, MISSILE, POD, SHARD = range(11)
ROLE_NAMES = ("you", "pirate", "police", "trader", "bounty hunter", "alien", "rock",
              "cargo", "missile", "escape pod", "debris")
FLYERS = (PLAYER, PIRATE, POLICE, TRADER, HUNTER, ALIEN, POD)

# the player's flight
LAUNCH, DEPART, JUMPING, ARRIVE, TRAVEL, APPROACH, ALIGN, ENTER, DOCKED, LOST = range(10)
PHASE_NAMES = ("launch", "depart", "jumping", "arrive", "travel", "approach", "align",
               "enter", "docked", "lost")

CRUISE = 3200.0  # u/s when nothing is near
LOCK = 2600.0  # nothing hostile this close for cruising
STATION_LOCK = 4200.0
ARRIVE_AT = 23000.0
APPROACH_AT = 520.0  # the point in front of the bay, this far out
BAY_FACE = 34.0  # the bay's plane, in front of the station's middle
SPIN = 0.32  # station spin, rad/s

# pilots: aim wobble (radians), seconds to react, how often they evade a tail, the
# hull share at which they run, missile keenness, decoy reflex, docking roll slop
SKILLS = {
    "rookie": (0.03, 0.55, 0.3, 0.55, 0.2, 0.35, 0.24, 0.95, 0.45),
    "capable": (0.017, 0.32, 0.55, 0.4, 0.35, 0.6, 0.14, 1.05, 0.32),
    "veteran": (0.009, 0.18, 0.75, 0.3, 0.5, 0.8, 0.05, 1.15, 0.22),
    "ace": (0.004, 0.09, 0.9, 0.22, 0.65, 0.95, 0.0, 1.25, 0.14),
}
# ... and how much better than the ship's makers they turn it, and how often a lined-up
# shot still goes wide
AIM, REACT, EVADE, RUN, KEEN, DECOY, SLOP, TURN, MISS = range(9)
NPC_COOL = 2.4  # how much slower than the commander the others shoot
SHIELD_REGEN = 0.02  # share of full shields back each second
HERO = 1.8  # the commander's shots hit harder than anyone else's: fights end while you watch
NPC_SKILL = {PIRATE: "capable", POLICE: "veteran", TRADER: "rookie", HUNTER: "veteran",
             ALIEN: "ace"}


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def unit(x, y, z):
    n = math.sqrt(x * x + y * y + z * z)
    if n < 1e-9:
        return 0.0, 0.0, 1.0
    return x / n, y / n, z / n


def cross(ax, ay, az, bx, by, bz):
    return ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx


def perpendicular(x, y, z):
    # any unit vector at right angles to (x, y, z)
    if abs(y) < 0.9:
        return unit(*cross(x, y, z, 0.0, 1.0, 0.0))
    return unit(*cross(x, y, z, 1.0, 0.0, 0.0))


class Body:
    def __init__(self, kind, role, x=0.0, y=0.0, z=0.0):
        self.kind = kind
        self.role = role
        hull = H.HULLS.get(kind)
        self.radius = hull["r"] if hull else 4.0
        self.x, self.y, self.z = x, y, z
        self.rx, self.ry, self.rz = 1.0, 0.0, 0.0
        self.ux, self.uy, self.uz = 0.0, 1.0, 0.0
        self.fx, self.fy, self.fz = 0.0, 0.0, -1.0
        self.vx = self.vy = self.vz = 0.0
        self.speed = 0.0
        self.throttle = 0.0
        self.pv = self.rv = self.yv = 0.0
        t = S.TYPES.get(kind)
        if t:
            self.label = t[S.LABEL]
            self.max_speed, self.accel = t[S.SPEED], t[S.ACCEL]
            self.pitch_max, self.roll_max = t[S.PITCH], t[S.ROLL]
            self.shield_max, self.hull_max = t[S.SHIELD], t[S.HULL]
            self.missiles = t[S.RACKS] // 2
        else:
            self.label = kind
            self.max_speed, self.accel, self.pitch_max, self.roll_max = 0.0, 0.0, 0.0, 0.0
            self.shield_max, self.hull_max = 0, 10
            self.missiles = 0
        self.shield = float(self.shield_max)
        self.hull = float(self.hull_max)
        self.laser = 0
        self.cool = random.random() * 0.5
        self.decoys = 0
        self.alive = True
        self.target = None
        self.state = 0
        self.timer = 0.0
        self.think = random.random() * 0.3
        self.angry = []  # who has shot at it
        self.bounty = 0
        self.goods = None  # (good, tonnes) it drops when destroyed
        self.skill = SKILLS["capable"]
        self.life = -1.0
        self.spin_axis = (0.0, 1.0, 0.0)
        self.spin_rate = 0.0
        self.scale = 1.0
        self.wobble = (0.0, 0.0, 0.0)
        self.wobble_t = 0.0
        self.tick = 0
        self.dropped = False
        self.side = 1
        self.fought = 0.0
        self.patience = 22.0 + random.random() * 20.0

    def pos(self):
        return self.x, self.y, self.z

    def dist2(self, o):
        dx, dy, dz = o.x - self.x, o.y - self.y, o.z - self.z
        return dx * dx + dy * dy + dz * dz

    def face(self, fx, fy, fz, ux=0.0, uy=1.0, uz=0.0):
        self.fx, self.fy, self.fz = unit(fx, fy, fz)
        rx, ry, rz = cross(self.fx, self.fy, self.fz, ux, uy, uz)
        if rx * rx + ry * ry + rz * rz < 1e-6:
            rx, ry, rz = cross(self.fx, self.fy, self.fz, *perpendicular(self.fx, self.fy, self.fz))
        self.rx, self.ry, self.rz = unit(rx, ry, rz)
        self.ux, self.uy, self.uz = cross(self.rx, self.ry, self.rz, self.fx, self.fy, self.fz)

    def turn(self, dt):
        # apply pitch, roll and yaw rates to the ship's axes (small-angle steps)
        a = self.pv * dt
        if a:
            fx, fy, fz = self.fx, self.fy, self.fz
            self.fx, self.fy, self.fz = fx + self.ux * a, fy + self.uy * a, fz + self.uz * a
            self.ux, self.uy, self.uz = self.ux - fx * a, self.uy - fy * a, self.uz - fz * a
        a = self.rv * dt
        if a:
            ux, uy, uz = self.ux, self.uy, self.uz
            self.ux, self.uy, self.uz = ux + self.rx * a, uy + self.ry * a, uz + self.rz * a
            self.rx, self.ry, self.rz = self.rx - ux * a, self.ry - uy * a, self.rz - uz * a
        a = self.yv * dt
        if a:
            fx, fy, fz = self.fx, self.fy, self.fz
            self.fx, self.fy, self.fz = fx + self.rx * a, fy + self.ry * a, fz + self.rz * a
            self.rx, self.ry, self.rz = self.rx - fx * a, self.ry - fy * a, self.rz - fz * a
        self.tick += 1
        if self.tick & 3 == 0 or abs(self.pv) + abs(self.rv) + abs(self.yv) > 2.5:
            self.fx, self.fy, self.fz = unit(self.fx, self.fy, self.fz)
            self.rx, self.ry, self.rz = unit(*cross(self.fx, self.fy, self.fz, self.ux, self.uy, self.uz))
            self.ux, self.uy, self.uz = cross(self.rx, self.ry, self.rz, self.fx, self.fy, self.fz)

    def steer(self, tx, ty, tz, dt, upx=0.0, upy=0.0, upz=0.0, spin=0.0):
        # point the nose at (tx, ty, tz): bank and pull for big turns, nudge for small.
        # returns how far off the nose the point is (radians)
        dx, dy, dz = tx - self.x, ty - self.y, tz - self.z
        lx = dx * self.rx + dy * self.ry + dz * self.rz
        ly = dx * self.ux + dy * self.uy + dz * self.uz
        lz = dx * self.fx + dy * self.fy + dz * self.fz
        side = math.sqrt(lx * lx + ly * ly)
        off = math.atan2(side, lz)
        pm, rm = self.pitch_max, self.roll_max
        if off > 0.3:
            bank = math.atan2(lx, ly)
            want_roll = clamp(bank * 4.0, -rm, rm)
            want_pitch = pm if abs(bank) < 0.9 else pm * 0.35
            want_yaw = 0.0
        else:
            want_pitch = clamp(math.atan2(ly, lz) * 6.0, -pm, pm)
            want_yaw = clamp(math.atan2(lx, lz) * 6.0, -pm * 0.5, pm * 0.5)
            if upx or upy or upz:
                err = math.atan2(upx * self.rx + upy * self.ry + upz * self.rz,
                                 upx * self.ux + upy * self.uy + upz * self.uz)
                want_roll = clamp(err * 3.0 + spin, -rm, rm)
            else:
                want_roll = 0.0
        step = 9.0 * dt
        self.pv += clamp(want_pitch - self.pv, -step, step)
        self.rv += clamp(want_roll - self.rv, -step * 1.5, step * 1.5)
        self.yv += clamp(want_yaw - self.yv, -step, step)
        return off

    def level_out(self, dt):
        step = 6.0 * dt
        self.pv -= clamp(self.pv, -step, step)
        self.rv -= clamp(self.rv, -step, step)
        self.yv -= clamp(self.yv, -step, step)

    def dist2_axis(self, fx, fy, fz):
        # squared distance from the line through the origin along (fx, fy, fz)
        along = self.x * fx + self.y * fy + self.z * fz
        return self.x * self.x + self.y * self.y + self.z * self.z - along * along

    def joust(self, w, t, dt, wobble, mode, timer, extend=(1.1, 2.4), turn_away=True):
        # one step of an attack run on t: returns (mode, timer). mode 0 runs in firing,
        # mode 1 flies on past (extending) before coming round for another pass
        if mode == 1:
            timer -= dt
            side = self.side
            self.steer(self.x + self.fx * 1000 + self.rx * side * 260 + self.ux * 140,
                       self.y + self.fy * 1000 + self.ry * side * 260 + self.uy * 140,
                       self.z + self.fz * 1000 + self.rz * side * 260 + self.uz * 140, dt)
            self.throttle = 1.0
            return (0 if timer <= 0 else 1), timer
        dx, dy, dz = t.x - self.x, t.y - self.y, t.z - self.z
        d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
        depth = (dx * self.fx + dy * self.fy + dz * self.fz) / d
        wx, wy, wz = wobble
        k = t.speed * 0.12
        ax, ay, az = t.x + wx * d + t.fx * k, t.y + wy * d + t.fy * k, t.z + wz * d + t.fz * k
        if d < 420:
            # pass to one side rather than ram
            m = (420 - d) / 420 * (t.radius + self.radius) * 1.6
            ax += self.rx * m
            ay += self.ry * m
            az += self.rz * m
        off = self.steer(ax, ay, az, dt)
        if (d < 200 + t.radius and depth > 0) or (turn_away and d < 380 and depth < -0.2):
            self.side = 1 if random.random() < 0.5 else -1
            return 1, random.uniform(*extend)
        self.throttle = 0.55 if off > 0.7 else 1.0 if d > 500 else 0.75
        w.fire(self, t, off)
        return 0, timer

    def ahead(self, o):
        # (distance, sine of the angle between my nose and o, o's depth in front)
        dx, dy, dz = o.x - self.x, o.y - self.y, o.z - self.z
        d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
        lz = (dx * self.fx + dy * self.fy + dz * self.fz) / d
        return d, math.sqrt(max(0.0, 1 - lz * lz)) if lz > 0 else 1.0, lz


class World:
    def __init__(self):
        self.bodies = []
        self.beams = []  # [x0, y0, z0, x1, y1, z1, seconds left, colour]
        self.sparks = []  # [x, y, z, vx, vy, vz, seconds left, kind]
        self.events = []
        self.player = None
        self.phase = DOCKED
        self.system = None
        self.time = 0.0
        self.phase_time = 0.0
        self.schedule = []
        self.cruising = False
        self.locked = False
        self.jump_ready = False
        self.flash = 0.0
        self.message = ""
        self.station_angle = 0.0
        self.pilot = None
        self.dock_try = 0
        self.shots = [0, 0]
        self.hits = [0, 0]
        self.combat_time = 0.0
        self.rings = []  # [x, y, z, 1 fading to 0, size]: blasts
        self.hurt = 0.0
        self.depart_dir = (0.0, 0.0, 1.0)
        self.dock_slop = 0.0
        self.planet_r = 2600.0
        self.planet = (0.0, 0.0, -5000.0)
        self.front = (0.0, 0.0, 1.0)
        self.sun = (0.0, 0.6, 0.8)
        self.station_up0 = (0.0, 1.0, 0.0)
        self.planet_tilt = 0.0
        self.planet_spin = 0.03
        self.planet_angle = 0.0
        self.player_pod = None
        self.pod_hunter = None  # the one ship that goes after the commander's pod, if any
        self.locked = False

    # --------------------------------------------------------------- the system
    def enter(self, system, pilot, arriving=True):
        # set up a system: planet, sun, station, and the player either arriving from
        # hyperspace or sitting docked
        self.system = system
        self.player_pod = None
        self.pod_hunter = None
        self.pilot = pilot
        r = G.Rand(system.key)
        world = system.world
        self.planet_r = 5200.0 if world == 8 else 2600.0 + r.random() * 900.0
        fx, fy, fz = unit(r.random() - 0.5, r.random() * 0.6 - 0.3, r.random() - 0.5)
        self.front = (fx, fy, fz)  # the station's bay faces this way, away from the planet
        d = self.planet_r * 1.9
        self.planet = (-fx * d, -fy * d, -fz * d)
        self.planet_tilt = r.random() * 0.6 - 0.3
        self.planet_spin = 0.02 + r.random() * 0.03
        self.planet_angle = r.random() * 6.28
        sx, sy, sz = unit(r.random() - 0.5, r.random() * 0.8 - 0.2, r.random() - 0.5)
        if sx * fx + sy * fy + sz * fz < -0.3:
            sx, sy, sz = -sx, sy, -sz
        self.sun = (sx, sy, sz)
        self.station_up0 = perpendicular(fx, fy, fz)
        self.station_angle = r.random() * 6.28
        self.bodies = [b for b in self.bodies if b.role == PLAYER]
        self.beams = []
        self.sparks = []
        self.rings = []
        self.schedule = []
        self.cruising = False
        self.jump_ready = False
        self.flash = 0.0
        p = self.player
        if arriving and p is not None:
            # come out of hyperspace a long way off, roughly in front of the bay
            ax, ay, az = perpendicular(fx, fy, fz)
            k = 0.4 + r.random() * 0.5
            dx, dy, dz = unit(fx + ax * k, fy + ay * k * 0.6, fz + az * k)
            p.x, p.y, p.z = dx * ARRIVE_AT, dy * ARRIVE_AT, dz * ARRIVE_AT
            p.face(-dx, -dy, -dz)
            p.speed = p.max_speed * 0.6
            p.pv = p.rv = p.yv = 0.0
            self.set_phase(ARRIVE)
            self.plan_encounters()
            self.event("arrive", system)
        else:
            self.set_phase(DOCKED)

    def set_phase(self, phase):
        self.phase = phase
        self.phase_time = 0.0

    def event(self, *e):
        self.events.append(e)

    def station_axes(self):
        # the station's forward (out of the bay), up and right as it spins
        fx, fy, fz = self.front
        ax, ay, az = self.station_up0
        bx, by, bz = cross(fx, fy, fz, ax, ay, az)
        c, s = math.cos(self.station_angle), math.sin(self.station_angle)
        ux, uy, uz = ax * c + bx * s, ay * c + by * s, az * c + bz * s
        rx, ry, rz = cross(fx, fy, fz, ux, uy, uz)
        return (rx, ry, rz), (ux, uy, uz), (fx, fy, fz)

    # --------------------------------------------------------------- populating
    def spawn(self, kind, role, x, y, z, skill=None):
        b = Body(kind, role, x, y, z)
        if role in NPC_SKILL:
            b.skill = SKILLS[skill or NPC_SKILL[role]]
            b.pitch_max *= b.skill[TURN]
            b.roll_max *= b.skill[TURN]
        if role == POLICE:
            b.laser = 1
        elif role == ALIEN:
            b.laser = 3
            b.missiles = 1
        elif role == PIRATE and kind == "shrike":
            b.laser = 1
        self.bodies.append(b)
        return b

    def plan_encounters(self):
        # what the player will meet on the way in, by how lawless the system is
        sysm = self.system
        danger, police = sysm.danger, sysm.police
        c = CAREER
        found = []
        if random.random() < 0.25 + danger * 0.75:
            found.append("pirates")
        if random.random() < danger * 0.35:
            found.append("pirates")
        if random.random() < 0.15 + police * 0.5:
            found.append("police")
        if random.random() < 0.45:
            found.append("traders")
        if c and c.legal >= 1 and random.random() < 0.3 + 0.3 * c.legal:
            found.append("hunters")
        if sysm.asteroids and random.random() < (0.85 if c and c.personality == "miner" else 0.4):
            found.append("rocks")
        if random.random() < 0.12:
            found.append("cargo")
        if random.random() < 0.03 + (0.04 if c and c.kills > 40 else 0):
            found.append("aliens")
        for i in range(len(found) - 1, 0, -1):
            j = random.randrange(i + 1)
            found[i], found[j] = found[j], found[i]
        found = found[:3]
        spots = sorted((random.uniform(5000, ARRIVE_AT - 4000) for _ in found), reverse=True)
        self.schedule = list(zip(spots, found))

    def encounter(self, what):
        p = self.player
        fx, fy, fz = p.fx, p.fy, p.fz
        ax, ay, az = perpendicular(fx, fy, fz)
        bx, by, bz = cross(fx, fy, fz, ax, ay, az)

        def around(dist, spread):
            k1, k2 = random.uniform(-spread, spread), random.uniform(-spread, spread)
            return (p.x + fx * dist + ax * k1 + bx * k2, p.y + fy * dist + ay * k1 + by * k2,
                    p.z + fz * dist + az * k1 + bz * k2)
        c = CAREER
        n = 0
        if what == "pirates":
            strength = 1 + int(self.system.danger * 3 * random.random()) + (1 if c and c.kills > 25 else 0)
            for _ in range(min(4, strength)):
                kind = "shrike" if random.random() < 0.25 + (0.2 if c and c.kills > 15 else 0) else "gadfly"
                b = self.spawn(kind, PIRATE, *around(random.uniform(1300, 1900), 500),
                               skill="capable" if random.random() < self.system.danger else "rookie")
                b.face(p.x - b.x, p.y - b.y, p.z - b.z)
                b.speed = b.max_speed * 0.7
                b.target = p
                b.bounty = 60 if kind == "gadfly" else 160
                b.goods = (random.choice((5, 9, 11, 2)), random.randint(1, 3))
                n += 1
            self.message = "Pirates" if n > 1 else "A pirate"
        elif what == "police":
            for _ in range(random.randint(1, 2)):
                b = self.spawn("lancer", POLICE, *around(random.uniform(1500, 2200), 900))
                b.face(*unit(random.uniform(-1, 1), random.uniform(-0.3, 0.3), random.uniform(-1, 1)))
                b.speed = b.max_speed * 0.5
                if c and c.legal >= 2:
                    b.target = p
                n += 1
            self.message = "Police patrol"
        elif what == "traders":
            kind = random.choice(("bulwark", "heron", "dray", "bulwark"))
            for _ in range(1 if kind == "bulwark" else random.randint(1, 2)):
                b = self.spawn(kind, TRADER, *around(random.uniform(1200, 2000), 700))
                b.face(-b.x, -b.y, -b.z)
                b.speed = b.max_speed * 0.6
                b.goods = (random.randrange(10), random.randint(2, 6))
                n += 1
            self.message = "Traders"
        elif what == "hunters":
            for _ in range(random.randint(1, 2)):
                b = self.spawn(random.choice(("kestrel", "shrike")), HUNTER, *around(1600, 600))
                b.face(p.x - b.x, p.y - b.y, p.z - b.z)
                b.speed = b.max_speed * 0.7
                b.target = p
                b.laser = 1
                n += 1
            self.message = "Bounty hunters"
        elif what == "aliens":
            for _ in range(random.randint(1, 3)):
                b = self.spawn("hollower", ALIEN, *around(random.uniform(1400, 2000), 700))
                b.face(p.x - b.x, p.y - b.y, p.z - b.z)
                b.speed = b.max_speed * 0.6
                b.target = p
                b.bounty = 600
                n += 1
            self.message = "Hollowers!"
        elif what == "rocks":
            cx, cy, cz = around(1500, 300)
            for _ in range(random.randint(6, 10)):
                k = random.uniform(-260, 260), random.uniform(-160, 160), random.uniform(-260, 260)
                b = self.spawn("rock%d" % random.randrange(3), ROCK, cx + k[0], cy + k[1], cz + k[2])
                b.scale = random.uniform(14, 34)
                b.radius *= b.scale
                b.hull = b.hull_max = b.scale * 3
                b.spin_axis = unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))
                b.spin_rate = random.uniform(0.1, 0.5)
                b.face(*unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
                n += 1
            self.message = "Asteroid field"
        elif what == "cargo":
            for _ in range(random.randint(2, 4)):
                self.drop_can(*around(1100, 260), good=random.randrange(13), tonnes=random.randint(1, 3))
                n += 1
            self.message = "Drifting cargo"
        self.event("encounter", what, n)

    def drop_can(self, x, y, z, good, tonnes, vx=0.0, vy=0.0, vz=0.0):
        b = self.spawn("canister", CAN, x, y, z)
        b.goods = (good, tonnes)
        b.vx, b.vy, b.vz = vx + random.uniform(-12, 12), vy + random.uniform(-12, 12), vz + random.uniform(-12, 12)
        b.spin_axis = unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))
        b.spin_rate = random.uniform(0.6, 1.6)
        b.hull = b.hull_max = 12
        b.life = 120.0
        return b

    # --------------------------------------------------------------- hostility
    def hostile(self, a, b):
        if not (a.alive and b.alive) or a is b:
            return False
        if b.role in (ROCK, CAN, MISSILE, SHARD, POD):
            return False
        if b in a.angry:
            return True
        ra, rb = a.role, b.role
        if ra == ALIEN:
            return rb != ALIEN
        if rb == ALIEN:
            return True
        c = CAREER
        if ra == PIRATE:
            return rb in (PLAYER, TRADER, POLICE) and (rb != POLICE or b in a.angry)
        if ra == POLICE:
            if rb == PIRATE:
                return True
            return rb == PLAYER and c is not None and c.legal >= 2
        if ra == HUNTER:
            return rb == PLAYER and c is not None and c.legal >= 1
        if ra == PLAYER:
            if rb == PIRATE:
                return True
            if rb == TRADER:
                return c is not None and c.personality == "pirate" and c.ready >= (2 if b.kind == "bulwark" else 1)
            return False
        return False

    # --------------------------------------------------------------- combat
    def fire(self, b, t, off):
        # b shoots its laser at t if roughly lined up; returns True if it fired
        if b.cool > 0:
            return False
        name, damage, period, reach, colour = S.LASERS[b.laser]
        dist, sin_off, depth = b.ahead(t)
        if depth <= 0 or dist > reach:
            return False
        allowed = (t.radius * 1.15) / dist
        if sin_off > allowed * 2.6 + 0.02:
            return False
        b.cool = period * (0.9 + random.random() * 0.25) * (1.0 if b.role == PLAYER else NPC_COOL)
        hit = sin_off < allowed + 0.004 and random.random() > b.skill[MISS]
        gx, gy, gz = b.x + b.fx * b.radius * 0.6, b.y + b.fy * b.radius * 0.6, b.z + b.fz * b.radius * 0.6
        if hit:
            ex, ey, ez = (t.x + random.uniform(-0.4, 0.4) * t.radius, t.y + random.uniform(-0.4, 0.4) * t.radius,
                          t.z + random.uniform(-0.4, 0.4) * t.radius)
        else:
            ex, ey, ez = b.x + b.fx * dist * 1.15, b.y + b.fy * dist * 1.15, b.z + b.fz * dist * 1.15
        self.beams.append([gx, gy, gz, ex, ey, ez, 0.12, colour])
        self.shots[b.role == PLAYER] += 1
        self.hits[b.role == PLAYER] += hit
        if hit:
            self.damage(t, damage * (HERO if b.role == PLAYER else 1.0), b, ex, ey, ez)
        if b.role == PLAYER:
            self.event("fire", hit)
        return True

    def damage(self, t, amount, by, x=None, y=None, z=None):
        if not t.alive:
            return
        if by is not None and by.role == MISSILE:
            by = getattr(by, "owner", None)
        if by is not None and by is not t and by not in t.angry:
            t.angry.append(by)
            if t.role == PLAYER and by.role in (POLICE, TRADER) and by.target is not t:
                by.target = t
            if by.role == PLAYER and t.role in (POLICE, TRADER) and CAREER:
                CAREER.offence(2 if t.role == POLICE else 1, self)
                for o in self.bodies:
                    if o.role == POLICE:
                        o.target = by
                        if by not in o.angry:
                            o.angry.append(by)
        if t.shield > 0:
            t.shield -= amount
            if t.shield < 0:
                t.hull += t.shield
                t.shield = 0.0
        else:
            t.hull -= amount
        if x is not None:
            for _ in range(3):
                self.sparks.append([x, y, z, random.uniform(-40, 40), random.uniform(-40, 40),
                                    random.uniform(-40, 40), 0.35, 1])
        if t.role == PLAYER:
            self.event("hit", amount)
            self.hurt = 0.3
        if t.hull <= 0:
            self.destroy(t, by)

    def destroy(self, t, by):
        t.alive = False
        big = t.radius
        self.rings.append([t.x, t.y, t.z, 1.0, big])
        n = 18 if big < 25 else 34
        for _ in range(n):
            s = random.uniform(30, 150) * (1.0 if big < 25 else 1.6)
            vx, vy, vz = unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))
            self.sparks.append([t.x, t.y, t.z, vx * s + t.fx * t.speed * 0.5, vy * s + t.fy * t.speed * 0.5,
                                vz * s + t.fz * t.speed * 0.5, random.uniform(0.6, 1.6), 0])
        if t.role in FLYERS or t.role == ROCK:
            for _ in range(3 if big < 25 else 6):
                d = self.spawn("shard", SHARD, t.x, t.y, t.z)
                d.scale = random.uniform(2.0, 5.0) * (1.0 if big < 25 else 2.0)
                d.vx, d.vy, d.vz = (random.uniform(-60, 60) + t.fx * t.speed * 0.4,
                                    random.uniform(-60, 60) + t.fy * t.speed * 0.4,
                                    random.uniform(-60, 60) + t.fz * t.speed * 0.4)
                d.spin_axis = unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))
                d.spin_rate = random.uniform(1.5, 4.0)
                d.life = random.uniform(2.0, 3.5)
        if t.role == ROCK:
            if t.scale > 20:
                for _ in range(2):
                    k = self.spawn(t.kind, ROCK, t.x + random.uniform(-15, 15), t.y + random.uniform(-15, 15),
                                   t.z + random.uniform(-15, 15))
                    k.scale = t.scale * 0.55
                    k.radius = H.HULLS[t.kind]["r"] * k.scale
                    k.hull = k.hull_max = k.scale * 3
                    k.vx, k.vy, k.vz = random.uniform(-25, 25), random.uniform(-25, 25), random.uniform(-25, 25)
                    k.spin_axis = unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))
                    k.spin_rate = random.uniform(0.3, 0.9)
            else:
                good = 12 if random.random() < 0.08 else 7
                self.drop_can(t.x, t.y, t.z, good, random.randint(1, 3))
        elif t.goods and t.role != CAN:
            for _ in range(random.randint(0, 2)):
                self.drop_can(t.x, t.y, t.z, t.goods[0], max(1, t.goods[1] // 2),
                              t.fx * t.speed * 0.3, t.fy * t.speed * 0.3, t.fz * t.speed * 0.3)
        if t is self.player_pod:
            self.event("pod lost", by)
        if t.role == PLAYER:
            self.flash = 1.0
            self.event("destroyed", by)
            if CAREER and "pod" in CAREER.equipment:
                pod = self.spawn("pod", POD, t.x, t.y, t.z)
                # away from whoever did it, give or take
                ax, ay, az = unit(t.x - by.x, t.y - by.y, t.z - by.z) if by is not None else (0.0, 0.0, 0.0)
                pod.face(*unit(ax + random.uniform(-0.6, 0.6), ay + random.uniform(-0.6, 0.6),
                               az + random.uniform(-0.6, 0.6)))
                pod.speed = 140
                pod.throttle = 1.0
                self.player_pod = pod
                self.pod_hunter = None
                danger = self.system.danger if self.system is not None else 0.5
                # now and then one of the killers goes after the pod too: rarely, as it
                # ends the commander's story
                roll = random.random()
                for b in self.bodies:
                    chance = 0.05 + 0.07 * danger if b.role == PIRATE else 0.16 if b.role == ALIEN else 0.0
                    if chance and b.alive and b.state != 3 and b.dist2(t) < 2500 * 2500 and roll < chance:
                        b.target = pod
                        b.fought = 0.0
                        b.patience = random.uniform(3.0, 11.0)  # it may tire of it first
                        self.pod_hunter = b
                        self.event("pod chased", b)
                        break
            self.set_phase(LOST)
        else:
            self.event("killed", t, by)
            if by is not None and by.role == PLAYER and CAREER:
                CAREER.killed(t, self)

    def launch_missile(self, b, t):
        if b.missiles <= 0:
            return
        b.missiles -= 1
        m = self.spawn("missile", MISSILE, b.x + b.ux * -4, b.y + b.uy * -4, b.z + b.uz * -4)
        m.rx, m.ry, m.rz, m.ux, m.uy, m.uz, m.fx, m.fy, m.fz = b.rx, b.ry, b.rz, b.ux, b.uy, b.uz, b.fx, b.fy, b.fz
        m.target = t
        m.owner = b
        m.speed = b.speed + 40
        m.max_speed = 430.0
        m.accel = 300.0
        m.pitch_max = 2.6
        m.roll_max = 4.0
        m.throttle = 1.0
        m.life = 9.0
        m.tried = False
        self.event("missile", b, t)

    def boom(self, x, y, z, size):
        for _ in range(size):
            vx, vy, vz = unit(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))
            s = random.uniform(20, 90)
            self.sparks.append([x, y, z, vx * s, vy * s, vz * s, random.uniform(0.4, 1.0), 0])

    # --------------------------------------------------------------- the step
    def step(self, dt):
        self.time += dt
        self.phase_time += dt
        self.station_angle = (self.station_angle + SPIN * dt) % 6.283185
        self.planet_angle += self.planet_spin * dt
        if self.flash > 0:
            self.flash = max(0.0, self.flash - dt * 2.5)
        if self.hurt > 0:
            self.hurt = max(0.0, self.hurt - dt)
        if self.rings:
            for ring in self.rings:
                ring[3] -= dt * 1.8
            self.rings = [ring for ring in self.rings if ring[3] > 0]
        p = self.player
        if self.phase == DOCKED:
            return
        # who is near: mass lock for cruising
        locked = False
        if p.alive:
            for b in self.bodies:
                if b is not p and b.alive and b.role in FLYERS:
                    if b.dist2(p) < LOCK * LOCK:
                        locked = True
                        break
                elif b.role == ROCK and b.dist2(p) < 1800 * 1800:
                    locked = True
                    break
            if p.x * p.x + p.y * p.y + p.z * p.z < STATION_LOCK * STATION_LOCK:
                locked = True
        if locked and self.cruising:
            p.speed = min(p.speed, p.max_speed)
            self.event("drop")
        self.locked = locked
        self.cruising = False
        if p.alive:
            self.fly_player(dt)
        for b in self.bodies:
            if b is p or not b.alive:
                continue
            if b.role in (PIRATE, POLICE, TRADER, HUNTER, ALIEN):
                self.fly_npc(b, dt)
            elif b.role == MISSILE:
                self.fly_missile(b, dt)
            elif b.role == POD:
                b.speed += clamp(b.max_speed - b.speed, -b.accel * dt, b.accel * dt)
                h = self.pod_hunter
                if b is self.player_pod and h is not None and h.alive and h.target is b:
                    b.timer -= dt
                    if b.timer <= 0:
                        b.timer = random.uniform(0.35, 0.9)
                        b.jink = (random.uniform(-1, 1), random.uniform(-1, 1))
                    a, c = b.jink
                    b.pv += clamp(b.pitch_max * 0.45 * a - b.pv, -3 * dt, 3 * dt)
                    b.rv += clamp(b.roll_max * 0.15 * c - b.rv, -3 * dt, 3 * dt)
        # move everything
        for b in self.bodies:
            if not b.alive:
                continue
            if b.cool > 0:
                b.cool -= dt
            if b.role in FLYERS or b.role == MISSILE:
                if b.role != PLAYER or not self.cruising:
                    if b.speed > b.max_speed * 1.05:
                        b.speed = max(b.max_speed, b.speed - 4000 * dt)
                    else:
                        b.speed += clamp(b.throttle * b.max_speed - b.speed, -b.accel * dt * 1.5, b.accel * dt)
                b.turn(dt)
                k = b.speed * dt
                b.x += b.fx * k
                b.y += b.fy * k
                b.z += b.fz * k
                if b.shield < b.shield_max:
                    b.shield = min(float(b.shield_max), b.shield + b.shield_max * SHIELD_REGEN * dt)
            else:
                b.x += b.vx * dt
                b.y += b.vy * dt
                b.z += b.vz * dt
                if b.spin_rate:
                    ax, ay, az = b.spin_axis
                    a = b.spin_rate * dt
                    # turn about the spin axis: f and u rotate (Rodrigues, small angle)
                    fx, fy, fz = b.fx, b.fy, b.fz
                    cx, cy, cz = cross(ax, ay, az, fx, fy, fz)
                    b.fx, b.fy, b.fz = unit(fx + cx * a, fy + cy * a, fz + cz * a)
                    ux, uy, uz = b.ux, b.uy, b.uz
                    cx, cy, cz = cross(ax, ay, az, ux, uy, uz)
                    b.ux, b.uy, b.uz = ux + cx * a, uy + cy * a, uz + cz * a
                    b.rx, b.ry, b.rz = unit(*cross(b.fx, b.fy, b.fz, b.ux, b.uy, b.uz))
                    b.ux, b.uy, b.uz = cross(b.rx, b.ry, b.rz, b.fx, b.fy, b.fz)
            if b.life > 0:
                b.life -= dt
                if b.life <= 0:
                    b.alive = False
        self.collisions()
        # beams and sparks fade
        for beam in self.beams:
            beam[6] -= dt
        if self.beams and self.beams[0][6] <= 0:
            self.beams = [beam for beam in self.beams if beam[6] > 0]
        for s in self.sparks:
            s[0] += s[3] * dt
            s[1] += s[4] * dt
            s[2] += s[5] * dt
            s[6] -= dt
        if self.sparks:
            self.sparks = [s for s in self.sparks if s[6] > 0]
        # forget the dead and the far away
        keep = []
        for b in self.bodies:
            if not b.alive:
                continue
            if b is not p and b.role not in (SHARD,) and b.dist2(p) > 9000 * 9000:
                if b.role in (PIRATE, HUNTER, ALIEN):
                    self.event("escaped", b)
                continue
            keep.append(b)
        if p not in keep and self.phase != LOST:
            keep.append(p)
        self.bodies = keep
        # encounters along the way in
        if self.schedule and self.phase in (ARRIVE, TRAVEL):
            d = math.sqrt(p.x * p.x + p.y * p.y + p.z * p.z)
            if d < self.schedule[0][0]:
                self.encounter(self.schedule.pop(0)[1])

    def collisions(self):
        p = self.player
        if not p.alive or self.phase in (DOCKED, LOST, LAUNCH):
            return
        bodies = self.bodies
        for b in bodies:
            if b is p or not b.alive or b.role in (SHARD, MISSILE, POD):
                continue
            if b.role in FLYERS and not (self.hostile(b, p) or self.hostile(p, b)):
                continue
            reach = b.radius * (0.7 if b.role == ROCK else 0.55) + p.radius * 0.5
            if b.dist2(p) < reach * reach:
                if b.role == CAN:
                    if CAREER and "scoop" in CAREER.equipment and CAREER.space() > 0:
                        b.alive = False
                        got = min(b.goods[1], CAREER.space())
                        CAREER.cargo[b.goods[0]] += got
                        self.event("scooped", b.goods[0], got)
                    else:
                        b.alive = False
                        self.boom(b.x, b.y, b.z, 8)
                    continue
                hurt = (8 + p.speed * 0.12) if b.role == ROCK else (4 + p.speed * 0.04)
                self.damage(p, hurt, None)
                if b.role != ROCK:
                    self.damage(b, hurt, None)
                dx, dy, dz = unit(p.x - b.x, p.y - b.y, p.z - b.z)
                p.x += dx * 6
                p.y += dy * 6
                p.z += dz * 6
                p.speed *= 0.4
                self.event("bump", b)
        # the station's ring and hub, for anyone not lined up with the bay
        d2 = p.x * p.x + p.y * p.y + p.z * p.z
        if d2 < 140 * 140 and self.phase != ENTER and self.phase != LAUNCH:
            dx, dy, dz = unit(p.x, p.y, p.z)
            p.x, p.y, p.z = dx * 150, dy * 150, dz * 150
            self.damage(p, 10 + p.speed * 0.1, None)
            p.face(dx, dy, dz)
            p.speed = 30.0
            p.pv = p.rv = p.yv = 0.0
            self.event("bump", None)
            if self.phase in (ALIGN, APPROACH):
                self.set_phase(APPROACH)
        # the planet
        px, py, pz = self.planet
        if (p.x - px) ** 2 + (p.y - py) ** 2 + (p.z - pz) ** 2 < (self.planet_r * 1.03) ** 2:
            self.damage(p, 999, None)

    # --------------------------------------------------------------- NPC pilots
    def pick_target(self, b, reach=4500.0):
        best, score = None, 1e18
        for o in self.bodies:
            if o is b or not o.alive or o.role in (ROCK, CAN, MISSILE, SHARD, POD):
                continue
            if self.hostile(b, o):
                d = b.dist2(o)
                if d < reach * reach:
                    if o in b.angry:
                        d *= 0.5
                    if d < score:
                        best, score = o, d
        return best

    def fly_npc(self, b, dt):
        b.think -= dt
        if b.think <= 0:
            b.think = 0.35 + random.random() * 0.25
            if b is self.pod_hunter and self.player_pod is not None and self.player_pod.alive:
                if b.state != 3:
                    b.target = self.player_pod
            elif b.target is None or not b.target.alive or not self.hostile(b, b.target):
                b.target = self.pick_target(b)
            # run for it when badly hurt
            if b.state != 3 and b.hull < b.hull_max * (0.18 if b.role != ALIEN else 0.08) and random.random() < 0.3:
                b.state = 3
                b.max_speed *= 0.8
            # missiles
            t = b.target
            if t is not None and b.missiles > 0 and b.state == 0 and random.random() < 0.06 and b.dist2(t) < 2200 * 2200:
                self.launch_missile(b, t)
        t = b.target
        if t is not None and b.state != 3:
            b.fought += dt
            if b.fought > b.patience and t.hull > t.hull_max * 0.45 and b.role in (PIRATE, HUNTER, ALIEN):
                b.state = 3
                self.event("gave up", b)
        if b.role == TRADER and (t is None or b.state == 3):
            # carry on to the station, or away if attacked
            if b.state == 3 or b.angry:
                fx, fy, fz = unit(b.x - (b.angry[0].x if b.angry else 0), b.y - (b.angry[0].y if b.angry else 0),
                                  b.z - (b.angry[0].z if b.angry else 0))
                b.steer(b.x + fx * 1000, b.y + fy * 1000, b.z + fz * 1000, dt)
                b.throttle = 1.0
            else:
                fx, fy, fz = self.front
                along = b.x * fx + b.y * fy + b.z * fz
                if along > 200 and b.dist2_axis(fx, fy, fz) < 60 * 60:
                    b.steer(0.0, 0.0, 0.0, dt)
                else:
                    b.steer(fx * APPROACH_AT, fy * APPROACH_AT, fz * APPROACH_AT, dt)
                b.throttle = 0.6 if b.x * b.x + b.y * b.y + b.z * b.z > 900 * 900 else 0.3
                if b.x * b.x + b.y * b.y + b.z * b.z < 60 * 60:
                    b.alive = False  # docked
            if t is not None:
                self.fire(b, t, 0)
            return
        if t is None:
            # nothing to fight: police patrol, others head off
            if b.role == POLICE:
                b.steer(self.player.x + 400, self.player.y + 150, self.player.z, dt)
                b.throttle = 0.5
            else:
                b.level_out(dt)
                b.throttle = 1.0
                b.state = 3
            return
        if b.state == 3:
            # flee: away from the target, flat out
            fx, fy, fz = unit(b.x - t.x, b.y - t.y, b.z - t.z)
            b.steer(b.x + fx * 1000, b.y + fy * 1000, b.z + fz * 1000, dt)
            b.throttle = 1.0
            return
        if t is self.player_pod:
            # after the pod: straight in behind it, shooting
            b.steer(t.x + t.fx * t.speed * 0.3, t.y + t.fy * t.speed * 0.3, t.z + t.fz * t.speed * 0.3, dt)
            b.throttle = 1.0 if b.dist2(t) > 160 * 160 else 0.55
            self.fire(b, t, 0)
            return
        # wobble: their aim drifts around the target, more for weaker pilots
        b.wobble_t -= dt
        if b.wobble_t <= 0:
            a = b.skill[AIM]
            b.wobble = (random.uniform(-a, a), random.uniform(-a, a), random.uniform(-a, a))
            b.wobble_t = 0.4 + random.random() * 0.5
        if b.state == 2:
            b.timer -= dt
            a, c = b.jink
            b.pv += clamp(b.pitch_max * a - b.pv, -9 * dt, 9 * dt)
            b.rv += clamp(b.roll_max * c - b.rv, -9 * dt, 9 * dt)
            b.throttle = 1.0
            if b.timer <= 0:
                b.state = 0
            return
        p = self.player
        if p.alive and random.random() < b.skill[EVADE] * dt * 1.2 and b.dist2(p) < 650 * 650:
            pd, psin, pdepth = p.ahead(b)
            if psin < 0.12 and (b.x - p.x) * b.fx + (b.y - p.y) * b.fy + (b.z - p.z) * b.fz > 0:
                b.state = 2
                b.timer = 0.7 + random.random() * 0.9
                b.jink = (random.choice((-1, 1)), random.choice((-1, 1)))
                return
        b.state, b.timer = b.joust(self, t, dt, b.wobble, b.state, b.timer, (1.6, 3.0), True)

    def fly_missile(self, m, dt):
        t = m.target
        if t is None or not t.alive:
            m.alive = False
            self.boom(m.x, m.y, m.z, 10)
            return
        d = math.sqrt(m.dist2(t))
        # lead the target a little
        k = min(1.5, d / 430.0)
        m.steer(t.x + t.fx * t.speed * k, t.y + t.fy * t.speed * k, t.z + t.fz * t.speed * k, dt)
        if d < 700 and not m.tried and t.decoys > 0:
            m.tried = True
            reflex = t.skill[DECOY] if t.role != PLAYER else self.pilot.skill[DECOY]
            if random.random() < reflex:
                t.decoys -= 1
                self.event("decoy", t)
                for _ in range(10):
                    self.sparks.append([t.x, t.y, t.z, random.uniform(-90, 90), random.uniform(-90, 90),
                                        random.uniform(-90, 90), 0.9, 2])
                if random.random() < 0.8:
                    m.alive = False
                    self.boom(m.x, m.y, m.z, 12)
                    return
        if d < t.radius + 6:
            m.alive = False
            self.boom(m.x, m.y, m.z, 14)
            self.damage(t, S.MISSILE_DAMAGE, m)

    # --------------------------------------------------------------- the player
    def threats(self):
        p = self.player
        out = []
        for b in self.bodies:
            if b.alive and b is not p and b.role in FLYERS and (self.hostile(b, p) or self.hostile(p, b)):
                if b in self.pilot.ignore:
                    continue
                d2 = b.dist2(p)
                if d2 < (1600 if b.state == 3 else 5000) ** 2:
                    out.append(b)
        return out

    def fly_player(self, dt):
        p = self.player
        pilot = self.pilot
        ph = self.phase
        if ph == LAUNCH:
            # out of the bay, turning with the station, then away
            (rx, ry, rz), (ux, uy, uz), (fx, fy, fz) = self.station_axes()
            if self.phase_time < 3.2:
                p.fx, p.fy, p.fz = fx, fy, fz
                p.ux, p.uy, p.uz = ux, uy, uz
                p.rx, p.ry, p.rz = rx, ry, rz
                along = 30.0 + self.phase_time * 70.0
                p.x, p.y, p.z = fx * along, fy * along, fz * along
                p.speed = 70.0
                p.pv = p.yv = 0.0
                p.rv = SPIN
            else:
                p.throttle = 1.0
                p.rv *= 0.9
                self.set_phase(DEPART)
                self.depart_dir = unit(fx + random.uniform(-0.7, 0.7), fy + random.uniform(-0.4, 0.4),
                                       fz + random.uniform(-0.7, 0.7))
                self.event("launched")
            return
        if ph == LOST:
            return
        threats = self.threats()
        if threats:
            # a fight that drags on: whoever is left breaks off
            self.combat_time += dt
            if self.combat_time > 60:
                for b in threats:
                    b.state = 3
                    b.max_speed = max(b.max_speed, p.max_speed * 1.3)
                self.combat_time = 0.0
        else:
            self.combat_time = 0.0
        if threats and ph not in (ALIGN, ENTER, JUMPING):
            pilot.fight(self, threats, dt)
            return
        pilot.fighting = None
        if ph == DEPART:
            dx, dy, dz = self.depart_dir
            p.steer(p.x + dx * 2000, p.y + dy * 2000, p.z + dz * 2000, dt)
            p.throttle = 1.0
            if not self.locked:
                self.set_phase(JUMPING)
                self.event("charging")
            return
        if ph == JUMPING:
            p.level_out(dt)
            p.throttle = 1.0
            p.speed += 260 * dt
            if self.phase_time > 2.6:
                self.jump_ready = True
            return
        if ph in (ARRIVE, TRAVEL):
            if ph == ARRIVE and self.phase_time > 1.2:
                self.set_phase(TRAVEL)
            # loose cargo and rocks: worth a detour?
            if pilot.forage(self, dt):
                return
            ax, ay, az = self.approach_point()
            d = math.sqrt((p.x - ax) ** 2 + (p.y - ay) ** 2 + (p.z - az) ** 2)
            p.steer(ax, ay, az, dt)
            p.throttle = 1.0
            if not self.locked and d > 4600:
                self.cruising = True
                target = CRUISE if d > 6000 else max(p.max_speed, CRUISE * (d - 4600) / 1400)
                p.speed += clamp(target - p.speed, -2400 * dt, 1500 * dt)
            if d < 1800:
                self.set_phase(APPROACH)
            return
        if ph == APPROACH:
            ax, ay, az = self.approach_point()
            d = math.sqrt((p.x - ax) ** 2 + (p.y - ay) ** 2 + (p.z - az) ** 2)
            p.steer(ax, ay, az, dt)
            p.throttle = clamp(d / 900.0, 0.18, 1.0)
            if d < 70:
                self.set_phase(ALIGN)
                self.dock_try += 1
            return
        if ph == ALIGN:
            # nose on the bay, roll with the station
            (rx, ry, rz), (ux, uy, uz), (fx, fy, fz) = self.station_axes()
            slop = 0.0 if CAREER and "autodock" in CAREER.equipment else pilot.skill[SLOP]
            self.dock_slop = random.uniform(-slop, slop) if self.phase_time < dt * 1.5 else getattr(self, "dock_slop", 0.0)
            off = p.steer(0.0, 0.0, 0.0, dt, ux, uy, uz, -SPIN)
            p.throttle = 0.08
            roll_err = math.atan2(ux * p.rx + uy * p.ry + uz * p.rz, ux * p.ux + uy * p.uy + uz * p.uz)
            if (off < 0.04 and abs(roll_err) < 0.06) or self.phase_time > 9:
                self.set_phase(ENTER)
            return
        if ph == ENTER:
            (rx, ry, rz), (ux, uy, uz), (fx, fy, fz) = self.station_axes()
            # keep to the axis while rolling with the station (plus this pilot's slop)
            s = getattr(self, "dock_slop", 0.0)
            c, si = math.cos(s), math.sin(s)
            wx, wy, wz = ux * c + rx * si, uy * c + ry * si, uz * c + rz * si
            along = p.x * fx + p.y * fy + p.z * fz
            p.steer(fx * (along - 200), fy * (along - 200), fz * (along - 200), dt, wx, wy, wz, -SPIN)
            p.rv = clamp(p.rv, -3, 3)
            p.throttle = 0.25
            p.speed = min(p.speed, 70.0)
            if along < BAY_FACE + 6:
                roll_err = math.atan2(ux * p.rx + uy * p.ry + uz * p.rz, ux * p.ux + uy * p.uy + uz * p.uz)
                side = math.sqrt(max(0.0, p.x * p.x + p.y * p.y + p.z * p.z - along * along))
                if (abs(roll_err) < 0.12 or abs(abs(roll_err) - math.pi) < 0.12) and side < 9:
                    self.set_phase(DOCKED)
                    p.speed = 0.0
                    self.event("docked")
                else:
                    # clipped the edge of the bay: bounce out and try again
                    self.damage(p, 12, None)
                    p.x, p.y, p.z = fx * 260, fy * 260, fz * 260
                    p.speed = 0.0
                    self.event("bump", None)
                    self.set_phase(APPROACH)
            return

    def approach_point(self):
        fx, fy, fz = self.front
        return fx * APPROACH_AT, fy * APPROACH_AT, fz * APPROACH_AT

    def launch(self, career):
        p = Body(career.ship, PLAYER)
        p.laser = career.laser()
        p.missiles = career.missiles
        p.decoys = career.decoys
        if "booster" in career.equipment:
            p.shield_max = int(p.shield_max * 1.5)
            p.shield = float(p.shield_max)
        p.hull = float(p.hull_max) * career.hull_share
        p.skill = self.pilot.skill
        p.pitch_max *= p.skill[TURN]
        p.roll_max *= p.skill[TURN]
        self.bodies = [b for b in self.bodies if b.role != PLAYER]
        self.bodies.append(p)
        self.player = p
        self.pilot.reset()
        self.set_phase(LAUNCH)
        self.dock_try = 0
        # a little traffic about the station: police, and sometimes a freighter
        if random.random() < 0.3 + self.system.police * 0.5:
            b = self.spawn("lancer", POLICE, self.front[0] * 900 + 300, self.front[1] * 900 + 200, self.front[2] * 900)
            b.face(1.0, 0.1, 0.3)
            b.speed = 150
            b.throttle = 0.5
        if random.random() < 0.3:
            b = self.spawn("bulwark", TRADER, self.front[0] * 1800 - 500, self.front[1] * 1800, self.front[2] * 1800 + 400)
            b.face(-b.x, -b.y, -b.z)
            b.speed = 80
            b.throttle = 0.6
        if random.random() < self.system.danger * 0.35:
            self.schedule = [(2500.0, "pirates")]
            self.depart_ambush = True
        else:
            self.schedule = []

    def skip_ahead(self):
        # move on through a dull stretch of the trip in: up to the next encounter, or to
        # within sight of the station, unless something is near worth the commander's time
        p = self.player
        if self.phase not in (ARRIVE, TRAVEL) or not p.alive or self.threats():
            return False
        for b in self.bodies:
            if b.alive and b.role in (CAN, ROCK, PIRATE, HUNTER, ALIEN) and b.dist2(p) < 3000 * 3000:
                return False
        ax, ay, az = self.approach_point()
        stop = self.schedule[0][0] + 300 if self.schedule else 2800.0
        here = math.sqrt(p.x * p.x + p.y * p.y + p.z * p.z)
        if here > stop + 600:
            k = (here - stop) / here
            p.x -= p.x * k
            p.y -= p.y * k
            p.z -= p.z * k
            p.face(ax - p.x, ay - p.y, az - p.z)
            p.speed = min(p.speed, p.max_speed)
            return True
        return False


class Pilot:
    # the commander's hands on the controls: how they fight, forage and run
    def __init__(self, skill, personality):
        self.skill = SKILLS.get(skill, SKILLS["capable"])
        self.personality = personality
        self.reset()

    def reset(self):
        self.ignore = []
        self.fight_time = 0.0
        self.fighting = None
        self.mode = 0  # 0 attack, 1 break, 2 evade, 3 run
        self.timer = 0.0
        self.wobble = (0.0, 0.0, 0.0)
        self.wobble_t = 0.0
        self.react = 0.0

    def fight(self, w, threats, dt):
        p = w.player
        sk = self.skill
        # choose a target now and then (reaction time), the nearest that's on me first
        self.react -= dt
        t = self.fighting
        if t is None or not t.alive or self.react <= 0:
            self.react = sk[REACT] + 0.3
            best, score = None, 1e18
            for b in threats:
                d = b.dist2(p)
                if b.target is p:
                    d *= 0.6
                if b.role == ALIEN:
                    d *= 0.8
                if d < score:
                    best, score = b, d
            if t is None or not t.alive or best is not t:
                t = best
                self.fighting = t
                self.fight_time = 0.0
        if t is None:
            return
        self.fight_time += dt
        if self.fight_time > 40 and t.role == TRADER and t.target is not p:
            self.ignore.append(t)
            self.fighting = None
            w.event("gave up", p)
            return
        cautious = self.personality in ("trader", "explorer", "miner")
        hull = p.hull / p.hull_max
        many = len([b for b in threats if b.target is p])
        # run when it's going badly, sooner with no pod to fall back on
        bare = CAREER is not None and "pod" not in CAREER.equipment
        run_at = sk[RUN] + (0.2 if bare else 0.0)
        if self.mode != 3 and (hull < run_at or ((cautious or bare) and many >= 3 and hull < 0.85)):
            self.mode = 3
            w.event("running")
        if self.mode == 3:
            if hull > 0.75 and many == 0:
                self.mode = 0
            fx, fy, fz = unit(p.x - t.x, p.y - t.y, p.z - t.z)
            ax, ay, az = w.approach_point()
            gx, gy, gz = unit(ax - p.x, ay - p.y, az - p.z)
            p.steer(p.x + (fx + gx * 0.6) * 1000, p.y + (fy + gy * 0.6) * 1000, p.z + (fz + gz * 0.6) * 1000, dt)
            p.throttle = 1.0
            if p.missiles > 0 and random.random() < sk[KEEN] * dt * 0.5:
                w.launch_missile(p, t)
            for b in threats:
                if w.fire(p, b, 0):
                    break
            return
        # something on my tail? jink
        if self.mode == 0:
            for b in threats:
                if b.target is p and b.dist2(p) < 700 * 700:
                    bd, bsin, bdepth = b.ahead(p)
                    pd, psin, pdepth = p.ahead(b)
                    if bsin < 0.15 and pdepth < 0 and random.random() < sk[EVADE] * dt * 2.5:
                        self.mode = 2
                        self.timer = 0.8 + random.random() * 0.9
                        self.jink = (random.choice((-1, 1)), random.choice((-1, 1)))
                        w.event("evading")
                        break
        if self.mode == 2:
            self.timer -= dt
            a, b = self.jink
            p.pv += clamp(p.pitch_max * a - p.pv, -9 * dt, 9 * dt)
            p.rv += clamp(p.roll_max * b - p.rv, -9 * dt, 9 * dt)
            p.throttle = 1.0
            if self.timer <= 0:
                self.mode = 0
            return
        # attack runs
        self.wobble_t -= dt
        if self.wobble_t <= 0:
            a = sk[AIM]
            self.wobble = (random.uniform(-a, a), random.uniform(-a, a), random.uniform(-a, a))
            self.wobble_t = 0.3 + random.random() * 0.4
        self.mode, self.timer = p.joust(w, t, dt, self.wobble, self.mode, self.timer, (0.6, 1.2), False)
        d = math.sqrt(p.dist2(t))
        if self.mode == 0 and p.missiles > 0 and t.hull > 60 and d < 2000 and random.random() < sk[KEEN] * dt * 0.25:
            w.launch_missile(p, t)

    def forage(self, w, dt):
        # after (or instead of) a fight: scoop loose cargo, mine rocks if that's the job
        p = w.player
        c = CAREER
        if c is None:
            return False
        best, score = None, 1e18
        scoop = "scoop" in c.equipment and c.space() > 0
        miner = self.personality == "miner" or (self.personality == "pirate" and scoop)
        for b in w.bodies:
            if not b.alive:
                continue
            if b.role == CAN and scoop:
                d = b.dist2(p)
                if d < 2000 * 2000 and d < score:
                    best, score = b, d
            elif b.role == ROCK and miner and c.space() > 0 and scoop:
                d = b.dist2(p) * 1.5
                if d < 2200 * 2200 and d < score:
                    best, score = b, d
        if best is None:
            return False
        d = math.sqrt(score) if best.role == CAN else math.sqrt(score / 1.5)
        if best.role == CAN:
            p.steer(best.x, best.y, best.z, dt)
            p.throttle = clamp(d / 600.0, 0.25, 1.0)
            w.message = "Scooping"
        else:
            # stand off from the rock and cut pieces from it
            gap = d - best.radius
            if gap < 110:
                fx, fy, fz = unit(p.x - best.x, p.y - best.y, p.z - best.z)
                p.steer(p.x + fx * 500 + p.ux * 200, p.y + fy * 500 + p.uy * 200, p.z + fz * 500 + p.uz * 200, dt)
                p.throttle = 0.6
            else:
                off = p.steer(best.x, best.y, best.z, dt)
                p.throttle = 0.0 if gap < 260 else 0.25 if gap < 600 else 0.7
                if d < 900:
                    w.fire(p, best, off)
            w.message = "Mining"
        return True
