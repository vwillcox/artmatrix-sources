# the pilot: reads the minimap, picks the raider nearest to getting away with a pod, turns,
# chases it down and lances it, catches pods as they fall and carries them home, and keeps
# out of the way of shots and rammers by trying a few moves a moment ahead in its head.
# better pilots look more often and further ahead, notice more, judge their braking, aim
# tighter and keep the shockwave and the warp for real trouble
import math
import random

G = None  # game.py


def setup(game_module):
    global G
    G = game_module


# for each skill:
#   react     s between looks at what's going on
#   notice    share of things they notice on any one look
#   scan      px round the planet they read off the minimap
#   brake     how much faster than they can stop they fly at a target (1: just right)
#   aim       px off a target's line they'll still fire from
#   ahead     s ahead they think when something's coming
#   reflex    share of the looks on which they act on what they see coming
#   margin    px of room they leave
#   catch     px they misjudge a falling pod by
#   crowd     how crowded (rammers close by, chasers count twice) before the shockwave
#   panic     chance a busy look turns into a wasted shockwave or warp
#   hold      share of the time their finger is on the trigger when lined up
SKILLS = {
    "beginner": (0.34, 0.40, 240, 2.0, 7, 0.25, 0.45, 0, 10, 2, 0.12, 0.65),
    "average": (0.18, 0.72, 400, 1.45, 4, 0.50, 0.78, 1, 5, 3, 0.04, 0.85),
    "skilled": (0.09, 0.95, 512, 1.1, 3, 0.80, 0.97, 3, 2, 5, 0.01, 0.95),
    "expert": (0.07, 1.0, 512, 1.0, 2, 0.90, 1.0, 3, 0, 6, 0.0, 1.0),
}
STANDOFF = 42.0  # px the ship likes to keep from what it's shooting
TOP_SPEED = 150.0
STEP = 0.12  # s between the moments a move is checked at
TURN = 0.09  # s the ship takes to turn round (game.py)
MAX_THREATS = 6


def sign(v):
    return 1 if v > 0 else -1 if v < 0 else 0


class Pilot:
    def __init__(self, skill):
        (self.react, self.notice, self.scan, self.brake, self.aim, self.ahead, self.reflex, self.margin,
         self.catch_err, self.crowd, self.panic, self.hold) = SKILLS.get(skill, SKILLS["average"])
        self.expert = skill == "expert"
        self.think_t = 0.0
        self.mode = 0  # 0 roam, 1 attack, 2 catch, 3 carry home
        self.target = None  # a foe or a pod
        self.gx = 0.0
        self.gy = 55.0
        self.face = 1
        self.dodge_y = 0.0
        self.dodge_t = 0.0
        self.run_t = 0.0
        self.run_dir = 1
        self.err_y = 0.0
        self.roam_dir = 1
        self.doom = 99.0  # how soon the best move still ends in a hit, on the last look
        self.threats = []
        # how far the ship drifts in each moment ahead, as a share of its speed (drag
        # slows it), and the same for thrust that starts late, after turning round
        drag = G.DRAG
        n = max(2, int(self.ahead / STEP + 0.5))
        late = TURN + 0.01
        self.keep = math.exp(-drag * late)
        f0 = (1.0 - self.keep) / drag
        self.drift = []
        for k in range(1, n + 1):
            t = k * STEP
            s = max(0.0, t - late)
            self.drift.append((t, (1.0 - math.exp(-drag * t)) / drag, s, (1.0 - math.exp(-drag * s)) / drag, f0))
        self.times = [d[0] for d in self.drift]
        self.xs = [0.0] * n
        self.ys = [0.0] * n

    # ------------------------------------------------------------------ each step
    def update(self, g, dt):
        if not g.ship_ready():
            g.trigger = False
            g.throttle = 0.0
            self.target = None
            self.dodge_t = 0.0
            self.run_t = 0.0
            return
        self.think_t -= dt
        if self.dodge_t > 0:
            self.dodge_t -= dt
        if self.run_t > 0:
            self.run_t -= dt
        if self.think_t <= 0:
            self.think_t = self.react * random.uniform(0.7, 1.3)
            self.think(g)
            if not g.ship_ready():
                return
        self.steer(g)

    def steer(self, g):
        # follow the plan from the last look, tracking the target as it moves
        t = self.target
        sx = g.sx
        if t is not None:
            if self.mode == 1:
                if not t.alive:
                    self.target = t = None
                else:
                    side = sign(G.wrapd(sx, t.x)) or self.face
                    self.face = side
                    self.gx = t.x - side * STANDOFF
                    self.gy = t.y + self.err_y
            elif self.mode == 2:
                if t.state != G.FALL:
                    self.target = t = None
                    self.mode = 0
        g.want_y = self.dodge_y if self.dodge_t > 0 else self.gy
        if self.run_t > 0:
            # getting out of the way along the planet, flat out
            g.want_face = self.run_dir
            g.throttle = 1.0
            g.trigger = self.lined_up(g)
            return
        dx = G.wrapd(sx, self.gx)
        if self.mode != 1 and abs(dx) > 6:
            self.face = 1 if dx > 0 else -1
        g.want_face = self.face
        # as fast as they think they can stop in time
        need = dx * G.DRAG / self.brake
        if need > TOP_SPEED:
            need = TOP_SPEED
        elif need < -TOP_SPEED:
            need = -TOP_SPEED
        if g.face * need > 0:
            g.throttle = max(0.0, min(1.0, (need - g.svx) * g.face / 40.0))
        else:
            g.throttle = 0.0
        g.trigger = self.lined_up(g)

    def lined_up(self, g):
        # anything ahead on the lance's line
        if g.fire_t > 0 or len(g.lances) >= G.LANCES or random.random() > self.hold:
            return False
        sx, sy, face = g.sx, g.sy, g.face
        reach = G.LANCE_REACH - 6
        for f in g.foes:
            if not f.alive or (f.state == G.COME and f.t < 0.3):
                continue
            a = G.wrapd(sx, f.x) * face
            if 0 < a < reach and abs(f.y - sy) <= self.aim + G.HH[f.kind] - 1:
                return True
        for m in g.mines:
            a = G.wrapd(sx, m[0]) * face
            if 0 < a < 60 and abs(m[1] - sy) <= self.aim + 1:
                return True
        return False

    # ------------------------------------------------------------------ each look
    def think(self, g):
        self.choose(g)
        self.avoid(g)
        if g.state == G.PLAY:
            self.trouble(g)

    def choose(self, g):
        sx, sy = g.sx, g.sy
        # carrying a pod: straight down to the ground with it
        if g.carry is not None:
            self.mode = 3
            self.target = None
            self.gx = sx + g.face * 12
            self.gy = g.ground(sx) - 8
            return
        # a pod falling from high enough to break: catch it if there's time
        best = None
        best_score = 1e9
        for p in g.pods:
            if p.state != G.FALL or random.random() > self.notice:
                continue
            gy = g.ground(p.x) - 2
            if gy - p.top <= G.SAFE_FALL and not self.expert:
                continue
            t_land = self.fall_time(p, gy)
            reach = abs(G.wrapd(sx, p.x)) / 120.0 + self.react
            if reach < t_land + 0.2 and t_land - reach < best_score:
                best, best_score = p, t_land - reach
        if best is not None:
            p = best
            t = max(0.1, abs(G.wrapd(sx, p.x)) / 120.0 + self.react * 0.5)
            y, v = p.y, p.vy
            for _ in range(int(t * 10)):
                v = min(G.POD_FALL, v + G.GRAVITY * 0.1)
                y += v * 0.1
            self.mode = 2
            self.target = p
            self.gx = p.x
            self.gy = min(y, g.ground(p.x) - 10) - 4 + random.uniform(-1, 1) * self.catch_err
            return
        # a raider climbing away with a pod: the one nearest to getting away that can
        # still be stopped, then one about to grab
        climb = g.climb_rate()
        for f in g.foes:
            if f.kind != G.RAIDER or not f.alive or (f.state != G.LIFT and f.state != G.DROP):
                continue
            dx = abs(G.wrapd(sx, f.x))
            if dx > self.scan or random.random() > self.notice:
                continue
            esc = (f.y - G.TOP) / climb
            if f.state == G.DROP:
                esc += 3.0
            reach = max(0.0, dx - STANDOFF) / 130.0 + self.react
            if reach < esc or not self.expert:
                score = esc if reach < esc else esc + 6.0
                if score < best_score:
                    best, best_score = f, score
        if best is None:
            # nothing urgent: the nearest foe, things close to the ship first
            for f in g.foes:
                if not f.alive:
                    continue
                dx = abs(G.wrapd(sx, f.x))
                if dx > self.scan and random.random() > self.notice:
                    continue
                score = dx + abs(f.y - sy) * 0.5
                if f.kind == G.RAIDER and f.state == G.ROAM and f.pod is not None:
                    score -= 30
                if f.kind == G.HUNTER or f.kind == G.MOTE:
                    score -= 25
                if f.state == G.COME:
                    score += 40
                if score < best_score:
                    best, best_score = f, score
        if best is not None:
            if best is not self.target:
                self.err_y = random.uniform(-1, 1) * (self.aim - 1)
            self.mode = 1
            self.target = best
            side = sign(G.wrapd(sx, best.x)) or self.face
            self.gx = best.x - side * STANDOFF
            self.gy = best.y + self.err_y
            return
        # nothing at all: cruise, watching the ground
        self.mode = 0
        self.target = None
        self.gx = sx + self.roam_dir * 60
        self.gy = 50.0

    def fall_time(self, p, gy):
        y, v, t = p.y, p.vy, 0.0
        while y < gy and t < 6.0:
            v = min(G.POD_FALL, v + G.GRAVITY * 0.1)
            y += v * 0.1
            t += 0.1
        return t

    # ------------------------------------------------------- keeping out of the way
    def avoid(self, g):
        # what's coming, as the pilot sees it: then the plan, and if that ends in a hit,
        # a few other moves (up or down a little or a lot, or along the planet either way),
        # each played forward a moment in the head; the first that comes through clear wins
        sx, sy = g.sx, g.sy
        th = self.gather(g, self.margin)
        if not th:
            self.doom = 99.0
            self.dodge_t = 0.0
            return
        lo = G.TOP + 4.0
        hi = min(G.FLOOR, g.ground(sx) - 7.0)
        gy = self.gy
        gy = lo if gy < lo else hi if gy > hi else gy
        self.avoid_from(g, th, sy, lo, hi, gy)

    def gather(self, g, m):
        sx, sy = g.sx, g.sy
        th = self.threats
        del th[:]
        for b in g.bolts:
            dx = G.wrapd(sx, b[0])
            dy = b[1] - sy
            if -90 < dx < 90 and -50 < dy < 50 and random.random() < self.notice:
                th.append((dx, dy, b[2], b[3], 4.0 + m, 2.5 + m, 0.0))
        for f in g.foes:
            if not f.alive or (f.state == G.COME and f.t < 0.4):
                continue
            dx = G.wrapd(sx, f.x)
            dy = f.y - sy
            if -100 < dx < 100 and -60 < dy < 60 and random.random() < self.notice:
                k = f.kind
                chase = 12.0 if (k == G.HUNTER or k == G.MOTE) else 0.0
                th.append((dx, dy, f.vx, f.vy, G.HW[k] + 4.0 + m, G.HH[k] + 1.0 + m, chase))
        for mn in g.mines:
            dx = G.wrapd(sx, mn[0])
            dy = mn[1] - sy
            if -70 < dx < 70 and -40 < dy < 40 and random.random() < self.notice:
                th.append((dx, dy, 0.0, 0.0, 4.0 + m, 3.0 + m, 0.0))
        if len(th) > MAX_THREATS:
            th.sort(key=lambda e: abs(e[0]) + abs(e[1]))
            del th[MAX_THREATS:]
        return th

    def avoid_from(self, g, th, sy, lo, hi, gy):
        run = self.run_dir if self.run_t > 0 else 0
        best = self.clear(g, gy, run)
        self.doom = best
        if best >= 99.0:
            self.dodge_t = 0.0
            return
        if random.random() > self.reflex:
            return  # frozen: carries on as it was
        if self.dodge_t > 0 or run:
            # the move already being made, if it still comes through clear
            y = self.dodge_y if self.dodge_t > 0 else gy
            t = self.clear(g, y, run)
            if t >= 99.0:
                self.doom = t
                self.dodge_y = y
                self.dodge_t = self.react + 0.15
                if run:
                    self.run_t = self.react + 0.2
                return
        d = 1 if gy >= sy else -1
        nearest = th[0]
        for e in th:
            if abs(e[0]) + abs(e[1]) < abs(nearest[0]) + abs(nearest[1]):
                nearest = e
        away = -1 if nearest[0] > 0 else 1
        pick_y, pick_run = gy, run
        for r in (run, away) if run else (0, away):
            for off in (10.0 * d, -10.0 * d, 22.0 * d, -22.0 * d):
                y = sy + off
                if y < lo or y > hi:
                    continue
                t = self.clear(g, y, r)
                if t > best + 0.01:
                    best, pick_y, pick_run = t, y, r
                    if t >= 99.0:
                        break
            if best >= 99.0:
                break
        self.doom = best
        self.dodge_y = pick_y
        self.dodge_t = self.react + 0.15
        if pick_run != 0:
            self.run_dir = pick_run
            self.run_t = self.react + 0.2

    def clear(self, g, y, run):
        # plays the ship forward heading for height y (and flat out along the planet if
        # run is 1 or -1): how soon it first meets a threat, or 99 if it doesn't. a thing
        # that passes right through the ship between two moments counts too
        sy = g.sy
        svx = g.svx
        vt = run * TOP_SPEED
        turn = run != 0 and run != g.face
        v1 = svx * self.keep
        dy_need = y - sy
        vs = G.VSPEED
        xs = self.xs
        ys = self.ys
        i = 0
        for t, f, s, fs, f0 in self.drift:
            if not run:
                xs[i] = svx * f
            elif turn:
                # coasting while it turns round, then thrust
                xs[i] = svx * f0 + vt * s + (v1 - vt) * fs if s > 0 else svx * f
            else:
                xs[i] = vt * t + (svx - vt) * f
            m = vs * t
            ys[i] = dy_need if -m <= dy_need <= m else m if dy_need > 0 else -m
            i += 1
        times = self.times
        n = len(times)
        best = 99.0
        for dx, dy, vx, vy, bx, by, ch in self.threats:
            px = dx
            py = dy
            for i in range(n):
                t = times[i]
                if t >= best:
                    break
                rx = dx + vx * t - xs[i]
                ry = dy + vy * t - ys[i]
                gr = ch * t
                ex = bx + gr
                ey = by + gr
                inx = -ex < rx < ex
                iny = -ey < ry < ey
                if (inx and iny) or (inx and -ex < px < ex and py * ry < 0) or \
                        (iny and -ey < py < ey and px * rx < 0):
                    best = t
                    break
                px = rx
                py = ry
        return best

    def trouble(self, g):
        # the shockwave and the warp: when no move gets clear, when it's crowded, or when
        # a pod is about to be carried off and can't be stopped in time any other way
        sx, sy = g.sx, g.sy
        close = 0
        for f in g.foes:
            if not f.alive or f.state == G.COME or not g.on_screen(f.x):
                continue
            dx = G.wrapd(sx, f.x)
            dy = f.y - sy
            if -46 < dx < 46 and -40 < dy < 40:
                close += 2 if (f.kind == G.HUNTER or f.kind == G.MOTE or f.kind == G.BRUTE) else 1
            if self.expert and f.kind == G.RAIDER and f.state == G.LIFT and f.y < G.TOP + 8:
                if (abs(dy) > 6 or dx * g.face < 0) and g.shocks > 1 and g.shock():
                    return True
        if self.doom < 0.3:
            # look again without the room they like to leave: is it really going to hit?
            self.gather(g, 0)
            y = self.dodge_y if self.dodge_t > 0 else self.gy
            sure = self.clear(g, y, self.run_dir if self.run_t > 0 else 0)
            if sure < 0.25 and g.shocks > 0 and g.shock():
                return True
            if sure < 0.13 and random.random() < 0.5 and g.warp():
                return True
        if close >= self.crowd and g.shocks > 0 and random.random() < self.reflex:
            if g.shock():
                return True
        if close >= 3 and random.random() < self.panic:
            if g.shocks > 0:
                return g.shock()
            return g.warp()
        return False
