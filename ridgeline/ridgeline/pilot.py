# the pilot: looks for the most dangerous enemy, turns to it, leads it and fires; it
# watches for incoming shots and mortar marks and gets out of the way, and it ducks
# behind obstacles while it reloads. better pilots look round more (the sensor), see
# more of what's coming, aim and lead better, check their line of fire, and don't
# fixate on one target; beginners charge, miss, and get flanked
import math
import random

G = None  # game.py


def setup(game_module):
    global G
    G = game_module


# react (s between thoughts), glance (chance to notice what's off screen), dodge (chance to
# see a shot coming), aim error (rad), lead (0..1), trigger slack (rad), cover (chance),
# checks its line of fire, sticky (keeps its target when something worse turns up),
# patient (waits for a walker to land and a drone to come low), charge (drives at its target)
SKILLS = {
    "beginner": (0.55, 0.12, 0.2, 0.08, 0.3, 0.10, 0.0, False, 0.9, False, 1.0),
    "average": (0.32, 0.3, 0.5, 0.04, 0.65, 0.06, 0.25, False, 0.5, False, 0.5),
    "skilled": (0.18, 0.65, 0.8, 0.018, 0.9, 0.035, 0.6, True, 0.15, True, 0.15),
    "expert": (0.1, 1.0, 0.96, 0.007, 1.0, 0.0, 0.9, True, 0.0, True, 0.0),
}
VIEW = 0.6  # half the view's width, radians
DANGER = (1.0, 0.85, 0.8, 0.0)  # by kind; a drone's depends on how close it is
RANGE = (20.0, 16.0, 24.0, 10.0)  # where the pilot likes to fight each kind from
OPTIONS = ((1.0, 0.0), (-1.0, 0.0), (1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0), (0.0, 1.0), (0.0, -1.0))


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Pilot:
    def __init__(self, skill):
        (self.react, self.glance, self.dodge_sense, self.err, self.lead, self.slack, self.cover_use,
         self.checks, self.sticky, self.patient, self.charge) = SKILLS.get(skill, SKILLS["average"])
        self.skill = skill
        self.think_t = 0.0
        self.known = {}  # foe: when it was last seen
        self.target = None
        self.goal_h = 0.0  # the heading it wants
        self.aim_h = None  # the heading that would hit the target, or None
        self.drive = 0.0
        self.dodge_t = 0.0
        self.dodge_drive = 0.0
        self.dodge_turn = 0.0
        self.dodging = ()
        self.mode = 0  # 0 engage, 1 cover, 2 search
        self.cover = None
        self.fire_ok = False
        self.tol = 0.03
        self.noise = 0.0
        self.time = 0.0
        self.sweep = 1.0

    def update(self, g, dt):
        self.time += dt
        if g.state not in (G.ARRIVE, G.FIGHT):
            g.drive = 0.0
            g.turn = 0.0
            self.target = None
            self.known = {}
            return
        self.think_t -= dt
        if self.think_t <= 0:
            self.think_t = self.react * random.uniform(0.75, 1.25)
            self.think(g)
        d = G.wrap(self.goal_h - g.ph)
        g.turn = clamp(d * 3.5, -1.0, 1.0)
        g.drive = self.drive
        if self.dodge_t > 0:
            self.dodge_t -= dt
            g.drive = self.dodge_drive
            if self.dodge_turn:
                g.turn = self.dodge_turn
        # the trigger: when the gun is on the aim point
        if self.fire_ok and self.aim_h is not None and g.reload_t <= 0:
            if abs(G.wrap(self.aim_h - g.ph)) < self.tol:
                g.fire()

    # ---------------------------------------------------------------- thinking
    def think(self, g):
        now = self.time
        px, pz, ph = g.px, g.pz, g.ph
        # what it knows about: what's in view, and what it notices on the sensor
        for f in g.foes:
            if f in self.known:
                if now - self.known[f] < 3.0 + 6.0 * self.glance:
                    self.known[f] = now if self.sees(g, f) else self.known[f]
                    continue
            if self.sees(g, f):
                self.known[f] = now
        for f in list(self.known):
            if not f.alive or now - self.known[f] > 3.0 + 6.0 * self.glance:
                del self.known[f]
        if g.state != G.FIGHT:
            self.drive = 0.4
            self.goal_h = ph
            self.fire_ok = False
            return
        # danger first: a shot or a mortar coming its way
        self.watch_shots(g)
        # the target
        t = self.target
        if t is not None and (not t.alive or t not in self.known):
            t = None
        best, score = None, 0.0
        for f in self.known:
            sc = self.danger(g, f)
            if sc > score:
                best, score = f, sc
        if t is None or (best is not None and best is not t and random.random() > self.sticky and
                         score > self.danger(g, t) * 1.25):
            t = best
            self.noise = random.uniform(-1, 1)
        self.target = t
        if t is None:
            self.search(g)
            return
        self.engage(g, t)

    def sees(self, g, f):
        # in front, or noticed on the sensor
        b = G.wrap(G.heading_to(f.x - g.px, f.z - g.pz) - g.ph)
        if -VIEW < b < VIEW:
            return True
        return random.random() < self.glance

    def danger(self, g, f):
        dx, dz = f.x - g.px, f.z - g.pz
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        if self.charge >= 1.0:
            return 40.0 / d  # a beginner just goes for whatever is nearest
        if f.kind == G.DRONE:
            base = 3.0 if d < 26 else 0.6
        else:
            base = DANGER[f.kind]
        if f.aiming:
            base *= 1.8
        if f.kind == G.HEAVY and f.hp == 1:
            base *= 1.3  # finish it off
        return base * 30.0 / max(8.0, d)

    # ------------------------------------------------------------------ dodging
    def watch_shots(self, g):
        # the shots it has seen that will come close, soonest first
        px, pz = g.px, g.pz
        threats = []
        soonest = 9.0
        for sh in g.shots:
            if sh.team == G.PLAYER:
                continue
            if sh.noticed == 0:
                sh.noticed = 1 if random.random() < self.dodge_sense else 2
            if sh.noticed != 1:
                continue
            if sh.kind == G.MORTAR:
                left = sh.flight - sh.t
                dx, dz = sh.tx - px, sh.tz - pz
                if left < 2.6 and dx * dx + dz * dz < (G.BLAST + 2.5) ** 2:
                    threats.append(sh)
                    soonest = min(soonest, left)
                continue
            rx, rz = sh.x - px, sh.z - pz
            ux, uz = sh.vx - g.vx, sh.vz - g.vz
            u2 = ux * ux + uz * uz + 1e-6
            t = -(rx * ux + rz * uz) / u2
            if t <= 0 or t > 2.2:
                continue
            mx, mz = rx + ux * t, rz + uz * t
            if mx * mx + mz * mz < 3.2 * 3.2:
                threats.append(sh)
                soonest = min(soonest, t)
        if not threats:
            return
        if self.dodge_t > 0:
            # already getting out of the way: think again only if something new is coming
            fresh = False
            for sh in threats:
                if sh not in self.dodging:
                    fresh = True
            if not fresh:
                return
        self.dodging = threats
        options = OPTIONS
        if self.dodge_sense < 0.4:
            choice = options[random.randrange(len(options))]  # panics
        else:
            # play each way out forward a little and keep the one that stays clearest
            best, gap = options[0], -99.0
            T = 0.5
            for sh in threats:
                T = max(T, (sh.flight - sh.t) if sh.kind == G.MORTAR else 1.2)
            T = min(2.8, T + 0.1)
            # what the play-through needs, as plain numbers (this runs in one frame)
            reach = T * G.FORWARD + 1.0
            near = []
            for o in g.obstacles:
                if (o.x - g.px) ** 2 + (o.z - g.pz) ** 2 < (o.r + G.RADIUS + reach) ** 2:
                    near.append((o.x, o.z, (o.r + G.RADIUS) ** 2))
            shells = []
            mortars = []
            for sh in threats:
                if sh.kind == G.MORTAR:
                    mortars.append((sh.flight - sh.t, sh.tx, sh.tz))
                else:
                    shells.append((sh.x, sh.z, sh.vx, sh.vz))
            for drive, turn in options:
                m = self.clearance(g, drive, turn, T, shells, mortars, near)
                m += random.uniform(-1, 1) * (1.0 - self.dodge_sense) * 3.0
                if m > gap:
                    best, gap = (drive, turn), m
            choice = best
        self.dodge_drive, self.dodge_turn = choice
        hold = soonest + 0.3
        for sh in threats:
            if sh.kind == G.MORTAR:
                hold = max(hold, sh.flight - sh.t + 0.15)  # until it lands
        self.dodge_t = min(2.8, hold)

    def clearance(self, g, drive, turn, T, shells, mortars, near):
        # how near the threats come if the tank drives this way for T seconds (with no
        # turn of its own it keeps turning to its goal); obstacles stop it. shells are
        # (x, z, vx, vz), mortars (time to landing, x, z), near obstacles (x, z, reach²)
        x, z, h, v = g.px, g.pz, g.ph, g.pv
        want = drive * (G.FORWARD if drive > 0 else G.REVERSE)
        n = 6
        dt = T / n
        acc = 7.0 * dt
        rate = G.TURN_RATE * dt
        goal = self.goal_h
        sin = math.sin
        cos = math.cos
        wrap = G.wrap
        worst = 99.0
        close2 = 1e9  # nearest a shell comes, squared
        for k in range(1, n + 1):
            if v < want:
                v = min(want, v + acc)
            else:
                v = max(want, v - acc)
            if turn:
                h += turn * rate
            else:
                h += clamp(wrap(goal - h) * 3.5, -1.0, 1.0) * rate
            step = v * dt
            nx = x + sin(h) * step
            nz = z + cos(h) * step
            for ox, oz, r2 in near:
                ex = nx - ox
                ez = nz - oz
                if ex * ex + ez * ez < r2:
                    nx, nz, v = x, z, 0.0
                    break
            x, z = nx, nz
            t = k * dt
            for sx, sz, vx, vz in shells:
                ex = x - sx - vx * t
                ez = z - sz - vz * t
                d2 = ex * ex + ez * ez
                if d2 < close2:
                    close2 = d2
            for left, tx, tz in mortars:
                if t >= left > t - dt or (k == n and left > t):
                    d = math.sqrt((x - tx) ** 2 + (z - tz) ** 2) - G.BLAST - G.RADIUS * 0.5
                    if d < worst:
                        worst = d
        if shells:
            worst = min(worst, math.sqrt(close2) - G.RADIUS)
        return worst

    # --------------------------------------------------------------- fighting
    def engage(self, g, t):
        px, pz = g.px, g.pz
        dx, dz = t.x - px, t.z - pz
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        # lead: where the target will be when a round gets there
        flight = d / G.ROUND_SPEED
        lead = self.lead
        ax, az = dx, dz
        for _ in range(2):
            ax, az = dx + t.vx * flight * lead, dz + t.vz * flight * lead
            flight = math.sqrt(ax * ax + az * az) / G.ROUND_SPEED
        if t.kind == G.WALKER and t.state == 1 and self.patient:
            # it will land where it's hopping to
            ax, az = t.gx - px, t.gz - pz
        aim = G.heading_to(ax, az) + self.noise * self.err * (1.0 + d / 40.0)
        self.aim_h = aim
        r = G.BODY[t.kind][0]
        self.tol = max(self.slack, math.atan2(r * 0.55, d))
        # may it fire?
        ok = True
        if self.checks and g.blocked(px, pz, px + ax, pz + az, G.GUN_Y) is not None:
            ok = False
        if self.patient:
            lo, hi = G.BODY[t.kind][1] + t.y, G.BODY[t.kind][2] + t.y
            if t.kind == G.WALKER and t.state == 1 and t.timer > flight + 0.05:
                ok = False  # it'd pass under the walker
            elif not (lo < G.GUN_Y < hi):
                ok = False
        self.fire_ok = ok and d < 78
        # where to be: duck into cover while reloading, else hold a good range
        threat = self.main_threat(g)
        if (g.reload_t > 0.45 or g.pips <= 1) and threat is not None and random.random() < self.cover_use:
            spot = self.cover_spot(g, threat)
            if spot is not None:
                self.mode = 1
                self.go_to(g, spot[0], spot[1], face=threat)
                return
        self.mode = 0
        self.goal_h = aim
        want = RANGE[t.kind]
        if self.charge > random.random():
            self.drive = 1.0  # charges in
        elif d > want + 10:
            self.drive = 1.0 if abs(G.wrap(aim - g.ph)) < 0.6 else 0.3
        elif d < want - 8:
            self.drive = -1.0
        elif self.checks:
            # in range: keep shuffling back and forth, so it's hard to lead
            self.drive = 0.7 if int(self.time / 1.7) & 1 else -0.7
        else:
            self.drive = 0.3
        if not ok and self.checks and self.mode == 0:
            # the line of fire is blocked: sidle round the obstacle
            o = g.blocked(px, pz, px + ax, pz + az, G.GUN_Y)
            if o is not None:
                side = 1.0 if ((o.x - px) * dz - (o.z - pz) * dx) < 0 else -1.0
                sx, sz = o.x + dz / d * side * (o.r + 4.0), o.z - dx / d * side * (o.r + 4.0)
                self.go_to(g, sx, sz)
                self.fire_ok = False
        # far from the middle: drift back
        if px * px + pz * pz > G.LEASH * G.LEASH and self.drive > 0:
            back = G.heading_to(-px, -pz)
            if abs(G.wrap(back - g.ph)) > 1.6:
                self.drive = -0.6

    def main_threat(self, g):
        best, score = None, 0.0
        for f in self.known:
            if f.kind == G.DRONE:
                continue
            sc = self.danger(g, f)
            if sc > score:
                best, score = f, sc
        return best

    def cover_spot(self, g, threat):
        # the near side of an obstacle from the threat
        best, bd = None, 22.0 * 22.0
        for o in g.obstacles:
            if o.h < 1.0:
                continue
            ox, oz = o.x - threat.x, o.z - threat.z
            m = math.sqrt(ox * ox + oz * oz) + 1e-6
            if m < o.r + 6:
                continue
            sx, sz = o.x + ox / m * (o.r + G.RADIUS + 1.2), o.z + oz / m * (o.r + G.RADIUS + 1.2)
            d2 = (sx - g.px) ** 2 + (sz - g.pz) ** 2
            if d2 < bd:
                best, bd = (sx, sz), d2
        return best

    def go_to(self, g, x, z, face=None):
        dx, dz = x - g.px, z - g.pz
        d = math.sqrt(dx * dx + dz * dz)
        if d < 1.5:
            self.drive = 0.0
            if face is not None:
                self.goal_h = G.heading_to(face.x - g.px, face.z - g.pz)
            return
        h = G.heading_to(dx, dz)
        back = abs(G.wrap(h - g.ph)) > 2.2 and d < 12
        if back:
            # closer to reverse into it
            self.goal_h = G.wrap(h + 3.14159265)
            self.drive = -1.0
        else:
            self.goal_h = g.steer(g.px, g.pz, h, G.RADIUS)
            self.drive = 1.0 if abs(G.wrap(self.goal_h - g.ph)) < 0.9 else 0.25

    def search(self, g):
        # nothing known: look round (a slow turn), and drift towards the middle
        self.fire_ok = False
        self.aim_h = None
        self.mode = 2
        self.goal_h = G.wrap(g.ph + 0.9 * self.sweep)
        if random.random() < 0.05:
            self.sweep = -self.sweep
        if g.px * g.px + g.pz * g.pz > 30 * 30:
            self.go_to(g, 0.0, 0.0)
        else:
            self.drive = 0.35
