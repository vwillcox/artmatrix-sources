# the pilot: watches the sky, works out where each falling thing will be, and sends a
# flare from the best lighthouse to bloom where it catches the most. better pilots notice
# sooner, think more often, aim truer, judge speed better, tell harmless strays from real
# danger, look for places that catch several at once, wait for them when there's time,
# and don't waste flares on things already dealt with
import math
import random
from array import array

G = None  # game.py
T = None  # town.py
V = None  # vec.py (near(), the sum of what a bloom would catch)

MAXN = 30  # the most threats the pilot keeps in mind at once

# notice (s), think (s), aim (px), lead (speed misjudged by up to), harm sense (0..1),
# primaries, pairs (0/1), honour (chance a claim is remembered), patience (s), double-up
SKILLS = {
    "beginner": (1.4, 0.5, 7.5, 0.6, 0.0, 1, 0, 0.4, 0.0, 0.35),
    "average": (0.75, 0.28, 3.8, 0.28, 0.45, 2, 0, 0.75, 0.0, 0.1),
    "skilled": (0.4, 0.16, 1.6, 0.1, 0.85, 3, 0, 0.94, 1.2, 0.0),
    "expert": (0.2, 0.1, 0.5, 0.03, 1.0, 8, 1, 1.0, 2.0, 0.0),
}
LEAD = 0.2  # s after a bloom starts that it's nearly full size: aim for then


def setup(game, town, vec):
    global G, T, V
    G, T, V = game, town, vec


def spread():
    # a rough bell curve from -1 to 1 (no random.gauss on the board)
    return random.random() + random.random() + random.random() - 1.5


class Pilot:
    def __init__(self, skill):
        s = SKILLS.get(skill, SKILLS["average"])
        (self.notice, self.think, self.aim, self.lead, self.harm, self.primaries, self.pairs,
         self.honour, self.patience, self.double) = s
        self.think_t = 0.0
        self.tb = array("i", [0] * (4 + 5 * MAXN))
        # the times after a bloom is nearly open to look again (ms)
        self.tb[1] = 120
        self.tb[2] = int((G.GROW + G.HOLD - LEAD) * 500)
        self.tb[3] = int((G.GROW + G.HOLD - LEAD) * 1000)
        self.pack = [None] * MAXN
        self.cover = array("i", [0] * MAXN)  # how many blooms will catch each, see vec.cover()
        self.mid = array("i", [0, 0])
        self.again = None  # a second flare to send after the last (beginners do)
        self.r16 = int(G.BLOOM_R * 0.9 * 16)
        self.got = 0.0
        self.watch = self.harm >= 0.8

    def update(self, g, dt):
        if g.state != G.PLAY:
            self.again = None
            return
        self.think_t -= dt
        if self.think_t > 0:
            return
        self.think_t = self.think * random.uniform(0.75, 1.25)
        if self.again is not None:
            x, y = self.again
            self.again = None
            for k in (1, 0, 2):
                if g.can_launch(k):
                    g.launch(k, x + spread() * self.aim, y + spread() * self.aim)
                    return
        self.decide(g)

    def worth(self, g, t):
        # how much stopping this one matters
        if t.kind == G.GLIDER:
            w = 2.0 if t.drops > 0 else 0.15
        else:
            target = t.target
            if target is None:
                w = 0.1
            elif target < 0:
                k = -1 - target
                w = 0.8 if (g.beacon_lit[k] and g.ammo[k] > 0) else 0.1
            else:
                w = 1.0 if g.lit[target] else 0.1
            if t.kind == G.SPLITTER and t.y < t.split_y:
                w = w * 0.5 + 1.0  # its pieces can go anywhere
        h = self.harm
        return w * h + (1.0 - h)

    def decide(self, g):
        now = g.time
        tb = self.tb
        pack = self.pack
        cover = self.cover
        n = 0
        for t in g.threats:
            if t.seen < 0:
                t.seen = now + self.notice * random.uniform(0.6, 1.4)
                t.lead = 1.0 + self.lead * random.uniform(-1.0, 0.35)
            if now < t.seen or n >= MAXN:
                continue
            if t.claims and now > t.claim:
                t.claims = 0  # it got through: think again
            b = 4 + n * 5
            lead = t.lead
            tb[b] = int(t.x * 16)
            tb[b + 1] = int(t.y * 16)
            tb[b + 2] = int(t.vx * lead * 16)
            tb[b + 3] = int(t.vy * lead * 16)
            tb[b + 4] = 1
            pack[n] = t
            cover[n] = t.claims
            n += 1
        if n == 0:
            return
        if self.watch:
            # what the rings open now, and the flares on their way, will catch anyway
            rc = int((G.BLOOM_R + 1.0) * 16)
            for f in g.flares:
                V.cover(tb, n, int(f.tx * 16), int(f.ty * 16), int((f.T - f.t + LEAD) * 1000), rc, cover)
            for b in g.blooms:
                if b.live:
                    V.cover(tb, n, int(b.x * 16), int(b.y * 16), 0, int((b.R + 1.0) * 16), cover)
        urgent = []
        for i in range(n):
            t = pack[i]
            w = self.worth(g, t)
            covered = cover[i] >= t.hp
            if not covered and now < t.soft and t.vy > 0.1 and (t.ty - t.y) / t.vy > 2.0:
                covered = True  # likely caught in the burst of something beside it: wait and see
            tb[4 + i * 5 + 4] = 0 if covered else int(w * 16)
            if covered or w < 0.3:
                continue
            if t.kind == G.GLIDER:
                tti = 4.0
            else:
                tti = (t.ty - t.y) / t.vy if t.vy > 0.1 else 9.0
                if t.kind == G.SPLITTER and t.y < t.split_y:
                    tti = min(tti, (t.split_y - t.y) / t.vy + 0.8)
            urgent.append((tti, i))
        if not urgent:
            return
        urgent.sort()
        urgent = urgent[:self.primaries]
        best = None
        best_score = -1e9
        aims = []
        quick = []  # the quickest aim at each
        for tti, i in urgent:
            t = pack[i]
            first = None
            for k in range(3):
                if not g.can_launch(k):
                    continue
                a = self.intercept(t, k)
                if a is None:
                    continue
                aim = (k, a[0], a[1], a[2], tti)
                aims.append(aim)
                if first is None or a[2] < first[3]:
                    first = aim
            if first is not None:
                quick.append(first)
        if self.pairs:
            # the middle of everything that will be near each quick aim, worth weighed
            wide = int(G.BLOOM_R * 1.8 * 16)
            mid = self.mid
            for k, x0, y0, f0, u0 in quick:
                ms = int((f0 + LEAD) * 1000)
                if V.middle(tb, n, int(x0 * 16), int(y0 * 16), ms, wide, mid) < 2:
                    continue
                x = mid[0] / 16
                y = mid[1] / 16
                if y > T.QUAY - 8 or y < G.CEILING:
                    continue
                dx = x - T.BEACONS[k]
                dy = y - T.LAUNCH_Y
                aims.append((k, x, y, math.sqrt(dx * dx + dy * dy) / G.FLARE_SPEED, u0))
        r16 = self.r16
        for k, x, y, flight, tti in aims:
            got = V.near(tb, n, int(x * 16), int(y * 16), int((flight + LEAD) * 1000), r16) / 16
            if got <= 0:
                continue
            # quicker is better, and spare the lighthouse that's running low
            score = got - flight * 0.35 - (1.0 - g.ammo[k] / G.FLARES) * 0.3
            if score > best_score:
                best_score = score
                best = (k, x, y, flight, got, tti)
        if best is None:
            return
        k, x, y, flight, got, tti = best
        if got < 1.6 and tti - flight > self.patience + 0.6 and self.patience > 0:
            # only one, and time in hand: wait in case others come together
            return
        if self.harm > 0.5:
            # short of flares for what's left: only what really matters
            spare = sum(g.ammo[j] for j in range(3) if g.beacon_lit[j])
            if spare < g.remaining() * 0.6 and got < 0.9:
                return
        f = g.launch(k, x + spread() * self.aim, y + spread() * self.aim)
        if f is None:
            return
        self.got = got  # (for the simulator's notes)
        V.near(tb, n, int(x * 16), int(y * 16), int((flight + LEAD) * 1000), int((G.BLOOM_R + 0.5) * 16))
        mask = tb[0]
        until = now + flight + G.GROW + G.HOLD + 0.4
        for i in range(n):
            if mask & (1 << i) and random.random() < self.honour:
                t = pack[i]
                t.claims += 1
                t.claim = until
        if self.watch:
            V.near(tb, n, int(x * 16), int(y * 16), int((flight + LEAD) * 1000), int((G.BLOOM_R + 7) * 16))
            soft = tb[0] & ~mask
            for i in range(n):
                if soft & (1 << i):
                    pack[i].soft = until
        for i in range(n):
            pack[i] = None
        if self.double and random.random() < self.double:
            self.again = (x, y)

    def intercept(self, t, k):
        # where to bloom to catch t, from lighthouse k: (x, y, flight time), or None if
        # it can't be caught in the sky in time
        bx = T.BEACONS[k]
        by = T.LAUNCH_Y
        vx = t.vx * t.lead
        vy = t.vy * t.lead
        x0 = t.x
        y0 = t.y
        fl = 0.4
        ax = x0
        ay = y0
        for _ in range(3):
            u = fl + LEAD
            ax = x0 + vx * u
            ay = y0 + vy * u
            dx = ax - bx
            dy = ay - by
            fl = math.sqrt(dx * dx + dy * dy) / G.FLARE_SPEED
        if ay > T.QUAY - 8 or ay < G.CEILING or ax < 2 or ax > 125:
            return None  # out of reach (or not yet in reach)
        if t.kind != G.GLIDER and ay > t.ty - 2:
            return None  # it lands first
        if t.kind == G.SPLITTER and t.y < t.split_y and ay > t.split_y:
            return None
        return ax, ay, fl
