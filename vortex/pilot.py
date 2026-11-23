# the pilot: picks a lane, moves there and keeps firing. better pilots think more often,
# move faster, judge danger better, keep their finger on the trigger and know when to
# use the flash
import random

G = None  # game.py


def setup(game_module):
    global G
    G = game_module


# react (s between decisions), lanes a second, danger sense, trigger, flash sense, slop
SKILLS = {
    "beginner": (0.34, 5.0, 0.5, 0.65, 0.2, 0.4),
    "average": (0.17, 7.5, 0.75, 0.86, 0.55, 0.18),
    "skilled": (0.10, 9.5, 0.9, 0.95, 0.85, 0.08),
    "expert": (0.075, 11.0, 1.0, 1.0, 1.0, 0.03),
}
WORTH = (1.0, 0.0, 1.3, 1.1, 1.2, 1.6, 1.5)  # by kind: how much each is worth shooting


class Pilot:
    def __init__(self, skill):
        self.react, self.speed, self.sense, self.trigger, self.wise, self.slop = SKILLS.get(skill, SKILLS["average"])
        self.think_t = 0.0
        self.shooting = False

    def update(self, g, dt):
        g.ship_speed = self.speed
        if g.state not in (G.PLAY, G.WARP):
            return
        self.think_t -= dt
        if self.think_t <= 0:
            self.think_t = self.react * random.uniform(0.7, 1.3)
            if g.state == G.WARP:
                self.dive(g)
            else:
                self.decide(g)
        if self.shooting and random.random() < self.trigger:
            g.fire()

    def dive(self, g):
        # on the way down: into a clear lane if there's one close, shooting all the way
        s = g.ship_lane()
        best, score = s, -1e9
        for l in range(g.lanes):
            top = g.threads[l]
            sc = (top if top < 1.0 else 2.0) - abs(g.gap(s, l)) * 0.15
            if sc > score:
                best, score = l, sc
        self.go(g, s, best, [0.0] * g.lanes)
        self.shooting = True

    def decide(self, g):
        L = g.lanes
        s = g.ship_lane()
        danger = [0.0] * L
        deadly = [False] * L
        value = [0.0] * L
        near = 0
        beside = 0
        for t in g.things:
            lane = g.lane_of(t.u)
            if t.kind == G.CRAWLER:
                # never move into a crawler's lane; but one coming into this lane is shot
                # as it arrives, so stay put and keep firing
                if t.lane != s:
                    deadly[t.lane] = True
                    danger[t.lane] += 10
                if t.state == 1:
                    k = g.lane_of(t.lane + t.dir)
                    if k != s:
                        deadly[k] = True
                        danger[k] += 10
                if abs(g.gap(t.u, g.pos)) < 1.5:
                    beside += 1
                continue
            if t.kind == G.CHARGER:
                danger[lane] += 9 if (t.state == 1 or t.timer < 0.6) else 4
            if t.z < 0.3:
                near += 1
            value[lane] += WORTH[t.kind] * (1.4 - t.z)
        for lane, z in g.pellets:
            if z < 0.5:
                danger[lane] += 7 * (1.0 - z / 0.5)
        if not g.queue and len(g.things) < 3:
            # the dive is coming: clear threads, or sit in a clear lane
            for l in range(L):
                value[l] += 0.8 * (1.0 - g.threads[l]) if g.threads[l] < 1.0 else 0.3
        self.scan(g, s, deadly)
        # boxed in, or swamped: the flash
        here = danger[s] * self.sense
        if g.flash_ready and random.random() < self.wise:
            exits = [l for l in range(L) if not deadly[l] and danger[l] < 3 and self.path_clear(g, s, l, deadly)]
            if (here > 4 and not exits) or near >= 5 or beside >= 2:
                if g.flash():
                    return
        # the best lane: worth minus danger minus the trip, if it can be reached
        best, score = s, -1e9
        for l in range(L):
            if deadly[l] and l != s:
                continue
            d = abs(g.gap(s, l))
            if d > 0 and not self.path_clear(g, s, l, deadly):
                continue
            sc = value[l] - danger[l] * self.sense * 1.5 - d * 0.12 + random.uniform(-3, 3) * self.slop
            if sc > score:
                best, score = l, sc
        self.go(g, s, best, deadly)
        # fire if anything is in the lane, or a crawler is close
        self.shooting = beside > 0 or value[s] > 0 or g.threads[s] < 1.0 or any(p[0] == s for p in g.pellets)

    def scan(self, g, s, deadly):
        # how many lanes the ship can go each way before a crawler is in the way
        L = g.lanes
        self.clear = [0, 0]
        for side, step in ((0, 1), (1, -1)):
            k = s
            n = 0
            while n < L - 1:
                nk = k + step
                if g.closed:
                    nk %= L
                elif nk < 0 or nk >= L:
                    break
                if deadly[nk]:
                    break
                k = nk
                n += 1
            self.clear[side] = n

    def path_clear(self, g, s, l, deadly):
        # can the ship get from lane s to lane l, the short way, without passing a crawler
        d = g.gap(s, l)
        return abs(d) <= (self.clear[0] if d > 0 else self.clear[1]) + 0.01

    def go(self, g, s, l, deadly):
        # a step or two at a time, so the ship goes the way that was checked
        d = g.gap(s, l)
        if abs(d) < 0.5:
            g.target = float(l)
            return
        step = 1 if d > 0 else -1
        g.target = float(g.lane_of(s + step * min(2, int(abs(d) + 0.5))))
