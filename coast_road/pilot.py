# The driver: picks a lane, steers into it, brakes for bends and for slow traffic, and
# overtakes. Better drivers look further ahead, think more often, judge bends and gaps
# better and hold their line; beginners brake late, run wide and sometimes don't see a
# car until they're on it
import random

G = None  # game.py
T = None  # track.py


def setup(game, track):
    global G, T
    G, T = game, track


# think every (s), look ahead (segments), bend judgement (1 exact, more brakes late),
# steering firmness, how well it allows for a bend's push, wobble, gap misjudgement,
# chance of not noticing traffic, margin kept round cars, how well it sees a car's
# lane change coming, how much of the top speed it is happy at
SKILLS = {
    "beginner": (0.40, 22, 1.16, 2.2, 0.55, 0.20, 0.30, 0.09, 0.0, 0.0, 0.84),
    "average": (0.26, 30, 1.08, 3.0, 0.75, 0.10, 0.20, 0.06, 0.03, 0.3, 0.90),
    "skilled": (0.15, 42, 1.04, 3.6, 0.88, 0.06, 0.09, 0.02, 0.04, 0.7, 0.93),
    "expert": (0.08, 56, 1.02, 4.6, 1.0, 0.02, 0.03, 0.002, 0.07, 1.0, 1.0),
}


class Pilot:
    def __init__(self, skill, rng=None):
        self.rng = rng or random
        (self.react, self.look, self.judge, self.firm, self.allow, self.wobble, self.misjudge, self.lapse,
         self.margin, self.foresee, self.nerve) = SKILLS.get(skill, SKILLS["average"])
        self.seen = [None] * G.MAX_CARS
        self.think_t = 0.0
        self.goal = T.LANES[1]
        self.speed = G.VMAX
        self.blind = False
        self.drift = 0.0
        self.wob_t = 0.0

    def update(self, g, dt):
        if g.state == G.START:
            g.throttle = 0.0
            g.brake = 1.0
            g.steer = 0.0
            return
        if g.state != G.RACE:
            return
        rng = self.rng
        self.think_t -= dt
        if self.think_t <= 0:
            self.think_t = self.react * rng.uniform(0.7, 1.3)
            self.blind = rng.random() < self.lapse
            self.decide(g)
        # a slow wander off the line, more for the weaker drivers
        self.wob_t -= dt
        if self.wob_t <= 0:
            self.wob_t = rng.uniform(0.4, 1.2)
            self.drift = rng.uniform(-1, 1) * self.wobble
        # steer for the lane, allowing for the bend's push
        c = g.track.curve(int(g.z + 1))
        k = g.v / G.VMAX
        push = G.CF * c * k * k
        reach = G.STEER * min(1.0, g.v / 8.0)
        ff = push * self.allow / reach if reach > 0.1 else 0.0
        err = (self.goal + self.drift) - g.x
        g.steer = max(-1.0, min(1.0, err * self.firm + ff))
        # speed
        v = g.v
        if v > self.speed + 0.6:
            g.throttle = 0.0
            g.brake = min(1.0, (v - self.speed) / 4.0)
        elif v < self.speed - 0.3:
            g.throttle = 1.0
            g.brake = 0.0
        else:
            g.throttle = 0.5
            g.brake = 0.0
        if g.rough:
            g.throttle = min(g.throttle, 0.6)

    def bend_speed(self, g):
        # the fastest it thinks it can go now and still take the bends it can see
        tr = g.track
        z = int(g.z)
        best = G.VMAX
        grip = G.STEER * 0.82
        for d in range(1, int(self.look), 2):
            c = abs(tr.curve(z + d))
            if c < 6:
                continue
            safe = G.VMAX * min(1.0, (grip / (G.CF * c)) ** 0.5) * self.judge
            allowed = (safe * safe + 2 * G.BRAKE * 0.8 * d) ** 0.5
            if allowed < best:
                best = allowed
        return best

    def decide(self, g):
        rng = self.rng
        speed = self.bend_speed(g)
        # the fork: keep to the side of the way the road goes on
        f = g.track.fork_near(int(g.z), 60)
        avoid = f[2] if f is not None else 0
        v = g.v
        x = g.x
        # how fast it reckons it can move across, against the bend's push
        k = v / G.VMAX
        reach = G.STEER * min(1.0, v / 8.0) * 0.8
        push = -G.CF * g.track.curve(int(g.z + 2)) * k * k
        changing = abs(self.goal - x) > 0.15
        seen = self.seen
        n = 0
        for c in g.cars:
            if not c.on:
                continue
            dz = c.z - g.z
            if dz < -2.0 or dz > self.look:
                continue
            if self.blind and dz > 2.5:
                continue  # a lapse: doesn't notice what is ahead
            cx = g.across(c)
            if cx is None:
                continue
            if not c.branch:
                # where it will be across the road by the time the roadster is there
                tp = max(0.0, dz - 1.0) / max(2.0, v - c.v)
                d = c.goal - c.x
                reach = 0.45 * tp
                cx += (d if abs(d) < reach else (reach if d > 0 else -reach)) * self.foresee
            cx += rng.uniform(-1, 1) * self.misjudge * min(1.0, dz / 12 + 0.15)
            seen[n] = (dz, cx, c.v, c.half + G.HALF + self.margin)
            n += 1
        best = self.goal
        best_score = -1e9
        for lx in T.LANES:
            free = self.look
            slow = G.VMAX
            risk = 0
            move = abs(lx - x) > 0.2
            lat = max(0.5, reach + (push if lx > x else -push))
            for i in range(n):
                dz, cx, cv, wide = seen[i]
                if abs(cx - lx) < wide:
                    if dz > 1.0:
                        if dz < free:
                            free = dz
                            slow = cv
                    elif move:
                        risk += 1  # alongside, in that lane
                if move:
                    # would it be beside the car while crossing its path?
                    if lx > x:
                        a = cx - wide - x
                        b = cx + wide - x
                        span = lx - x
                    else:
                        a = x - (cx + wide)
                        b = x - (cx - wide)
                        span = x - lx
                    if b > 0 and a < span and b < span + wide:
                        if a > 0 and -1.0 < dz < 2.2:
                            risk += 1  # right beside it: never cut across
                        vr = v - cv
                        d0 = dz - vr * max(0.0, a) / lat
                        d1 = dz - vr * min(b, span) / lat
                        if min(d0, d1) < 1.4 and max(d0, d1) > -1.4:
                            risk += 1
            score = free - abs(lx - x) * 4.0 - risk * 100
            if free < self.look and slow < v:
                score -= (self.look - free) * 0.5
            if avoid and lx * avoid > 0.2:
                score -= 30
            if lx == self.goal:
                score += 8.0 if changing else 3.0
            if score > best_score:
                best_score = score
                best = lx
        self.goal = best
        # speed: don't run into anything on the way, unless it can get out of the way first
        follow = G.VMAX
        lo = min(x, best)
        hi = max(x, best)
        for i in range(n):
            dz, cx, cv, wide = seen[i]
            if dz <= 0.6 or not (lo - wide < cx < hi + wide):
                continue
            vr = v - cv
            if vr <= 0:
                continue
            if abs(cx - best) >= wide:
                # in the lane it is leaving: is there time to get across first?
                lat = max(0.5, reach + (push if best > x else -push))
                clear = (wide - abs(cx - x)) / lat if abs(cx - x) < wide else 0.0
                if clear < (dz - 1.0) / vr * 0.8:
                    continue
            gap = dz - 2.3
            fv = cv + gap * (1.2 if gap >= 0 else 2.2)
            if fv < follow:
                follow = fv
        # a nervous driver lifts off now and then on the straights
        top = G.VMAX * (self.nerve if rng.random() < 0.85 else self.nerve * 0.93)
        self.speed = max(0.0, min(speed, follow, top))
