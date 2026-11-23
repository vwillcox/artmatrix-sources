# the director: runs the game and chooses what to show. in flight it cuts between the
# cockpit, a chase camera, fly-bys, a view from the enemy, and shots from beside the
# station, holding on anything exciting and speeding through dull stretches. docked, it
# plays the trade, the hangar and the chart, then the launch tube. no words anywhere
import math
import random

SP = None  # space.py
V = None  # view.py
CAREER_MOD = None  # career.py

COCKPIT, CHASE, FLYBY, ENEMY, STATION, REAR, WIDE, AHEAD, POD = range(9)

# docked screens: (what, seconds)
TRADE, HANGAR, CHART, TUBE, MEMORIAL = range(5)


def setup(space, view, career):
    global SP, V, CAREER_MOD
    SP, V, CAREER_MOD = space, view, career


def unit(x, y, z):
    n = math.sqrt(x * x + y * y + z * z)
    if n < 1e-9:
        return 0.0, 0.0, 1.0
    return x / n, y / n, z / n


class Director:
    def __init__(self, world, view, screens, pilot, career, settings, save):
        self.w = world
        self.v = view
        self.s = screens
        self.pilot = pilot
        self.career = career
        self.settings = settings
        self.save = save  # called with the career after each visit
        self.cam = V.Camera()
        self.mode = "docked"
        self.queue = []
        self.item = None
        self.item_t = 0.0
        self.item_len = 0.0
        self.visit = None
        self.dest = None
        self.new_kit = ()
        self.shot = COCKPIT
        self.shot_t = 0.0
        self.shot_len = 4.0
        self.fixed = None
        self.smooth = None
        self.lost_t = 0.0
        self.pod_dead = None  # when, in the lost sequence, the pod was caught
        self.memory = None  # (ship, kills, generations) of a commander whose story just ended
        self.tunnel_t = 0.0
        self.hold = 0.0
        self.kills_seen = 0

    # ------------------------------------------------------------------ docked
    def dock(self, arrived=True, resume=False, memorial=False):
        # at a station: do the business, then show it. resuming a saved career, the
        # business was done before it was saved, so carry on with the same plan
        c = self.career
        w = self.w
        here = c.here()
        share = 1.0
        if arrived and w.player is not None:
            share = max(0.05, w.player.hull / w.player.hull_max)
        if w.system is None or w.system.key != here.key:
            w.enter(here, self.pilot, arriving=False)
        else:
            w.set_phase(SP.DOCKED)
        plan = c.plan() if resume else None
        if plan is not None:
            self.visit = plan
        else:
            self.visit = c.visit(here, share)
        self.dest = self.visit["dest"]
        labels = [b[0] for b in self.visit["kit"]]
        self.new_kit = [e[0] for e in SP.S.EQUIPMENT if e[1] in labels]
        if plan is None:
            self.save(c)
        self.mode = "docked"
        self.queue = []
        if memorial and self.memory is not None:
            self.queue.append((MEMORIAL, 7.0))
        if self.visit["sold"] or self.visit["bought"]:
            self.queue.append((TRADE, 4.5))
        self.queue.append((HANGAR, 4.0 if self.visit["kit"] else 2.5))
        self.queue.append((CHART, 4.5))
        self.queue.append((TUBE, 1.8))
        self.next_item()

    def next_item(self):
        if self.queue:
            self.item, self.item_len = self.queue.pop(0)
            self.item_t = 0.0
            if self.item == TUBE:
                self.w.launch(self.career)
            return True
        return False

    def draw_docked(self, dt):
        self.item_t += dt
        it = self.item
        if it == TRADE:
            self.s.trade(self.item_t, self.visit, self.career, self.career.here(), self.item_len)
        elif it == HANGAR:
            self.s.hangar(self.item_t, self.career, self.visit, self.new_kit)
        elif it == CHART:
            self.s.chart(self.item_t, self.career.here(), self.dest, self.career, self.item_len)
        elif it == MEMORIAL:
            self.s.memorial(self.item_t, self.item_len, *self.memory)
        elif it == TUBE:
            self.w.step(dt)
            self.s.tube(self.item_t, self.w.station_angle, self.item_len)
        if self.item_t >= self.item_len:
            if not self.next_item():
                # out of the tube: into the flight
                self.mode = "flight"
                self.pick(REAR, 3.0)

    # ------------------------------------------------------------------ flight
    def time_scale(self):
        w = self.w
        p = w.player
        if self.pilot.fighting is not None or w.phase in (SP.ALIGN, SP.ENTER, SP.LAUNCH, SP.LOST):
            return 1.0
        if w.phase == SP.APPROACH:
            return 2.0
        if w.phase in (SP.TRAVEL, SP.ARRIVE) and not w.locked:
            return 1.5
        if w.phase in (SP.TRAVEL, SP.DEPART):
            return 2.5
        return 1.0

    def advance(self, dt):
        w = self.w
        left = dt * self.time_scale() * self.settings.get("pace", 1.0)
        while left > 1e-6:
            h = min(left, 1 / 30)
            left -= h
            w.step(h)
            for e in w.events:
                self.event(e)
            w.events = []
            if w.jump_ready:
                self.mode = "tunnel"
                self.tunnel_t = 0.0
                return
            if w.phase == SP.DOCKED and self.mode == "flight":
                self.dock()
                return
            if w.phase == SP.LOST and self.mode == "flight":
                self.mode = "lost"
                self.lost_t = 0.0
                self.pod_dead = None
                self.wreck = (w.player.x, w.player.y, w.player.z)
                self.pick(WIDE, 4.0)
        # dull: skip on to the next encounter or the station
        if w.phase in (SP.TRAVEL,) and self.pilot.fighting is None and w.phase_time > 4:
            if w.skip_ahead():
                w.phase_time = 0.0
                self.pick(COCKPIT, 3.0)

    def event(self, e):
        kind = e[0]
        if kind == "killed":
            # hold on a kill
            self.hold = max(self.hold, 1.5)
        elif kind == "encounter":
            self.pick(random.choice((COCKPIT, CHASE, COCKPIT)), 3.5)
        elif kind == "missile":
            if random.random() < 0.5:
                self.pick(CHASE, 2.5)

    def pick(self, shot, length):
        self.shot = shot
        self.shot_t = 0.0
        self.shot_len = length
        self.fixed = None
        self.smooth = None

    def choose(self):
        # the next shot, by what's happening
        w = self.w
        ph = w.phase
        fighting = self.pilot.fighting is not None
        r = random.random()
        if ph == SP.LAUNCH or ph == SP.DEPART and w.phase_time < 2:
            return REAR, 3.0
        if ph == SP.DEPART and not fighting:
            return (AHEAD, 4.0) if r < 0.5 else (FLYBY, 3.0) if r < 0.75 else (CHASE, 3.5)
        if ph == SP.JUMPING:
            return COCKPIT, 3.0
        if ph in (SP.ALIGN, SP.ENTER):
            return (COCKPIT, 5.0) if r < 0.55 else (STATION, 4.0)
        if ph == SP.APPROACH:
            return (COCKPIT, 4.0) if r < 0.5 else (STATION, 4.0) if r < 0.8 else (CHASE, 3.0)
        if fighting:
            if r < 0.4:
                return COCKPIT, random.uniform(3.0, 5.0)
            if r < 0.48:
                return AHEAD, 2.5
            if r < 0.72:
                return CHASE, random.uniform(2.5, 4.0)
            if r < 0.88:
                return ENEMY, random.uniform(2.0, 3.0)
            return FLYBY, 2.5
        if r < 0.4:
            return COCKPIT, 4.0
        if r < 0.6:
            return CHASE, 4.0
        if r < 0.75:
            return AHEAD, 3.5
        if r < 0.9:
            return FLYBY, 3.0
        return WIDE, 3.5

    def place_camera(self, dt):
        w = self.w
        p = w.player
        cam = self.cam
        cam.cockpit = False
        cam.dust = True
        shot = self.shot
        t = self.pilot.fighting
        if shot == COCKPIT and p.alive:
            cam.ride(p)
            cam.cockpit = True
            return True
        if shot == CHASE or (shot == COCKPIT and not p.alive):
            look = t if (t is not None and t.alive) else None
            ex = p.x - p.fx * 55 + p.ux * 16
            ey = p.y - p.fy * 55 + p.uy * 16
            ez = p.z - p.fz * 55 + p.uz * 16
            if look is not None:
                tx, ty, tz = (p.x + look.x) * 0.5, (p.y + look.y) * 0.5, (p.z + look.z) * 0.5
            else:
                tx, ty, tz = p.x + p.fx * 150, p.y + p.fy * 150, p.z + p.fz * 150
            self.follow(ex, ey, ez, tx, ty, tz, p.ux, p.uy, p.uz, dt, 6.0)
            return False
        if shot == AHEAD:
            # just ahead of the ship, looking back past it
            ex = p.x + p.fx * 70 + p.ux * 14 + p.rx * 12
            ey = p.y + p.fy * 70 + p.uy * 14 + p.ry * 12
            ez = p.z + p.fz * 70 + p.uz * 14 + p.rz * 12
            self.follow(ex, ey, ez, p.x - p.fx * 300, p.y - p.fy * 300, p.z - p.fz * 300, p.ux, p.uy, p.uz, dt, 7.0)
            return False
        if shot == POD:
            q = w.player_pod
            if q is not None and q.alive:
                h = w.pod_hunter
                if h is not None and h.alive and h.target is q:
                    # cut between the hunter's shoulder, the pod ahead of it, and just
                    # ahead of the pod looking back at the hunter closing in
                    dx, dy, dz = unit(q.x - h.x, q.y - h.y, q.z - h.z)
                    if int(self.lost_t / 2.2) % 2 == 0:
                        ex, ey, ez = h.x - dx * 45, h.y - dy * 45 + 14, h.z - dz * 45
                        tx, ty, tz = q.x, q.y, q.z
                    else:
                        ex, ey, ez = q.x + dx * 55 + dz * 12, q.y + dy * 55 + 10, q.z + dz * 55 - dx * 12
                        tx, ty, tz = q.x * 0.6 + h.x * 0.4, q.y * 0.6 + h.y * 0.4, q.z * 0.6 + h.z * 0.4
                else:
                    # behind it, as it gets away
                    ex, ey, ez = q.x - q.fx * 40, q.y - q.fy * 40 + 12, q.z - q.fz * 40
                    tx, ty, tz = q.x + q.fx * 200, q.y + q.fy * 200, q.z + q.fz * 200
                self.follow(ex, ey, ez, tx, ty, tz, 0.0, 1.0, 0.0, dt, 4.0)
                return False
            shot = WIDE
        if shot == FLYBY:
            if self.fixed is None:
                ahead = max(120.0, p.speed * 1.6)
                side = random.choice((-1, 1)) * random.uniform(30, 60)
                self.fixed = (p.x + p.fx * ahead + p.rx * side + p.ux * 18,
                              p.y + p.fy * ahead + p.ry * side + p.uy * 18,
                              p.z + p.fz * ahead + p.rz * side + p.uz * 18)
            ex, ey, ez = self.fixed
            cam.look(ex, ey, ez, p.x, p.y, p.z)
            cam.dust = False
            return False
        if shot == ENEMY and t is not None and t.alive:
            dx, dy, dz = unit(p.x - t.x, p.y - t.y, p.z - t.z)
            ex, ey, ez = t.x - dx * 45 + t.ux * 12, t.y - dy * 45 + t.uy * 12, t.z - dz * 45 + t.uz * 12
            self.follow(ex, ey, ez, p.x, p.y, p.z, t.ux, t.uy, t.uz, dt, 8.0)
            return False
        if shot == STATION:
            if self.fixed is None:
                fx, fy, fz = w.front
                (rx, ry, rz), (ux, uy, uz), _ = w.station_axes()
                k = random.choice((-1, 1))
                self.fixed = (fx * 260 + rx * 220 * k + ux * 90, fy * 260 + ry * 220 * k + uy * 90,
                              fz * 260 + rz * 220 * k + uz * 90)
            ex, ey, ez = self.fixed
            cam.look(ex, ey, ez, p.x * 0.6, p.y * 0.6, p.z * 0.6)
            cam.dust = False
            return False
        if shot == REAR:
            if self.fixed is None:
                fx, fy, fz = w.front
                self.fixed = (fx * 520 + 40, fy * 520 + 60, fz * 520 + 30)
            ex, ey, ez = self.fixed
            cam.look(ex, ey, ez, p.x * 0.5, p.y * 0.5, p.z * 0.5)
            cam.dust = False
            return False
        # wide: well back, the planet or the wreck in view
        if self.fixed is None:
            if self.mode == "lost":
                x, y, z = self.wreck
                self.fixed = (x + 75, y + 35, z + 65)
            else:
                self.fixed = (p.x - p.fx * 300 + p.ux * 90 + p.rx * 120, p.y - p.fy * 300 + p.uy * 90 + p.ry * 120,
                              p.z - p.fz * 300 + p.uz * 90 + p.rz * 120)
        ex, ey, ez = self.fixed
        if self.mode == "lost":
            tx, ty, tz = self.wreck
        else:
            tx, ty, tz = p.x, p.y, p.z
        cam.look(ex, ey, ez, tx, ty, tz)
        cam.dust = False
        return False

    def follow(self, ex, ey, ez, tx, ty, tz, ux, uy, uz, dt, rate):
        # ease the camera after its goal so cuts and jinks don't jar
        s = self.smooth
        if s is None:
            s = [ex, ey, ez, tx, ty, tz, ux, uy, uz]
        else:
            k = min(1.0, dt * rate)
            goal = (ex, ey, ez, tx, ty, tz, ux, uy, uz)
            for i in range(9):
                s[i] += (goal[i] - s[i]) * k
        self.smooth = s
        self.cam.look(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8])

    def resume(self):
        # back on screen after a while away: if nothing much is happening, move on to
        # something that is
        w = self.w
        if self.mode == "flight" and w.phase == SP.TRAVEL and self.pilot.fighting is None:
            if w.skip_ahead():
                self.pick(COCKPIT, 3.0)

    # ------------------------------------------------------------------ a frame
    def frame(self, dt):
        w = self.w
        if self.mode == "docked":
            self.draw_docked(dt)
            return
        if self.mode == "tunnel":
            self.tunnel_t += dt
            self.v.hyperspace(screen, self.tunnel_t)
            if self.tunnel_t > 2.4:
                self.career.jumped(self.dest)
                w.enter(self.dest, self.pilot, arriving=True)
                self.mode = "flight"
                self.pick(COCKPIT, 3.0)
            return
        if self.mode == "lost":
            # the ship is gone: follow the pod. it gets away unless someone hunts it down
            self.lost_t += dt
            w.step(dt)
            pod = w.player_pod
            for e in w.events:
                if e[0] == "pod lost" and pod is not None:
                    self.pod_dead = self.lost_t
                    self.wreck = (pod.x, pod.y, pod.z)
                    self.pick(WIDE, 9.0)
            w.events = []
            h = w.pod_hunter
            alive = pod is not None and pod.alive
            chased = alive and h is not None and h.alive and h.target is pod and h.state != 3
            if alive and self.shot != POD and self.lost_t > 1.6:
                self.pick(POD, 30.0)
            ending = None
            if self.pod_dead is not None:
                if self.lost_t > self.pod_dead + 2.0:
                    ending = "caught"
            elif pod is None:
                if self.lost_t > 4.0:
                    ending = "caught"
            elif chased:
                if self.lost_t > 14.0:
                    ending = "away"
            elif self.lost_t > (6.5 if h is not None else 4.5):
                ending = "away"
            if ending == "away":
                self.career.lost_ship()
                self.dock(arrived=False)
                return
            if ending == "caught":
                c = self.career
                self.memory = (c.ship, c.kills, c.generation)
                self.career = c.retire()
                SP.CAREER = self.career
                self.dock(arrived=False, memorial=True)
                return
        else:
            self.advance(dt)
            if self.mode in ("docked", "tunnel"):
                return self.frame(0.0)
            self.shot_t += dt
            if self.hold > 0:
                self.hold -= dt
            elif self.shot_t > self.shot_len:
                self.pick(*self.choose())
        hud = self.place_camera(dt)
        shake = w.hurt * 4 if hud else 0.0
        self.v.draw(screen, w, self.cam, height=V.VIEW_H if hud else 128, dt=dt, hud=hud, pilot=self.pilot,
                    glow=self.settings.get("glow", False), shake=shake)
