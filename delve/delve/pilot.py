# Delve's pilot: plays each cave by itself. it works out how far every tile is from the
# nearest gem it wants (or the open exit), with tiles under loose boulders and near
# creatures counted as further, and heads downhill. before each move it plays the cave
# ahead a few ticks on a copy, with the real rules, and won't take a move that gets it
# crushed or caught. it gives up on gems it can't get to, pushes boulders and digs about
# when it's shut in, now and then drops a boulder on a glowmite for its gems, and when
# it's truly stuck it blows itself up
import random
import time
from array import array

C = None  # cave.py
INF = 30000
STALL = 700  # ticks with no gem before it gives up and blows up
ROOM = 9  # tiles it wants to be able to reach, a few ticks ahead
THINK_US = 12000  # the most time it spends looking ahead for one move, on the board
# how far ahead it plays (ticks), how many ticks it may play ahead per move, the chance a
# move goes unchecked, how wide a berth it gives creatures, ticks between new plans, ticks
# between looks for a boulder to drop on a glowmite (0: never), the chance it dithers
SKILLS = {
    "beginner": (1, 2, 0.32, 0, 4, 0, 0.08),
    "average": (2, 6, 0.065, 1, 3, 64, 0.03),
    "skilled": (3, 10, 0.02, 2, 2, 40, 0.0),
    "expert": (4, 22, 0.0, 2, 1, 24, 0.0),
}


def setup(cave):
    global C
    C = cave


@micropython.viper
def hazard(g: ptr8, f: ptr8, n: int, W: int, hz: ptr8):
    # the extra cost of each tile: under a boulder or gem (more if it's already falling)
    i = 0
    while i < n:
        hz[i] = 0
        i += 1
    i = W
    while i < n:
        t = g[i - W]
        if t == 4 or t == 5:
            if f[i - W] & 1:
                hz[i] = 60
            else:
                hz[i] = 4
        i += 1


@micropython.viper
def flood(g: ptr8, n: int, W: int, cost: ptr8, hz: ptr8, dist: ptr32, q: ptr32, inq: ptr8, src: ptr32):
    # how far every tile is from the nearest source tile, for the digger: the cost of a
    # step is the cost of the tile stepped into (0: can't). 30000: can't get there
    i = 0
    while i < n:
        dist[i] = 30000
        inq[i] = 0
        i += 1
    head = 0
    tail = 0
    k = 0
    ns = src[0]
    while k < ns:
        s = src[1 + k]
        if inq[s] == 0:
            dist[s] = 0
            inq[s] = 1
            q[tail] = s
            tail += 1
            if tail == n:
                tail = 0
        k += 1
    while head != tail:
        c = q[head]
        head += 1
        if head == n:
            head = 0
        inq[c] = 0
        nd = dist[c] + cost[g[c]] + hz[c]
        j = 0
        while j < 4:
            nb = c - W
            if j == 1:
                nb = c + 1
            elif j == 2:
                nb = c + W
            elif j == 3:
                nb = c - 1
            if cost[g[nb]] > 0 and nd < dist[nb]:
                dist[nb] = nd
                if inq[nb] == 0:
                    inq[nb] = 1
                    q[tail] = nb
                    tail += 1
                    if tail == n:
                        tail = 0
            j += 1


@micropython.viper
def find(g: ptr8, n: int, kind: int, ban: ptr8, src: ptr32):
    # every tile of a kind, unless banned
    k = 0
    i = 0
    while i < n:
        if g[i] == kind and ban[i] == 0:
            src[1 + k] = i
            k += 1
        i += 1
    src[0] = k


class Pilot:
    def __init__(self, skill, W, H):
        (self.depth, self.budget, self.err, self.wary, self.every, self.trick,
         self.dawdle) = SKILLS.get(skill, SKILLS["average"])
        n = W * H
        self.n, self.W = n, W
        self.dist = array("i", [INF] * n)  # to the nearest target
        self.home = array("i", [INF] * n)  # from the digger, for plans
        self.q = array("i", [0] * n)
        self.inq = bytearray(n)
        self.hz = bytearray(n)
        self.ban = bytearray(n)
        self.src = array("i", [0] * (n + 1))
        self.cost = bytearray(C.KINDS)
        for kind, c in ((C.EMPTY, 2), (C.DIRT, 3), (C.GEM, 2), (C.EXIT, 2), (C.DIGGER, 2)):
            self.cost[kind] = c
        self.tricks = 0
        self.reset()

    def reset(self):
        self.ban = bytearray(self.n)
        self.bans = {}
        self.t = 0
        self.plan_t = 0
        self.queue = []
        self.last_got = -1
        self.idle = 0
        self.mode = 0  # 0: after gems or the exit, 1: digging about
        self.explore = -1
        self.explore_until = 0
        self.wander_until = 0
        self.give_up = False
        self.shut = 0
        self.enclosed = False
        self.target = -1
        self.target_until = 0
        self.until = 0

    # ------------------------------------------------------------- planning
    def plan(self, s):
        W, n, g = self.W, self.n, s.g
        hazard(g, s.f, n, W, self.hz)
        hz = self.hz
        for m in s.mons:
            R = self.wary + (1 if m[0] == C.HUNTER else 0)
            for dy in range(-R, R + 1):
                yy = m[2] + dy
                if yy <= 0 or yy >= s.H - 1:
                    continue
                rem = R - abs(dy)
                for dx in range(-rem, rem + 1):
                    xx = m[1] + dx
                    if 0 < xx < W - 1:
                        c = yy * W + xx
                        v = hz[c] + 14 * (R + 1 - abs(dx) - abs(dy))
                        hz[c] = 250 if v > 250 else v
        src = self.src
        me = s.py * W + s.px
        if self.t >= self.wander_until:
            # one target at a time (the nearest gem, or the open exit), kept until it's
            # reached, can't be reached, or is taking too long
            out = s.got >= s.quota and g[s.exit] == C.EXIT
            tg = self.target
            if tg >= 0:
                if self.t > self.target_until:
                    self.drop(s, tg)
                    tg = -1
                elif g[tg] != (C.EXIT if out else C.GEM):
                    tg = -1
            if tg < 0:
                tg = self.choose(s, me, out)
            if tg >= 0:
                src[0] = 1
                src[1] = tg
                flood(g, n, W, self.cost, hz, self.dist, self.q, self.inq, src)
                if self.dist[me] < INF:
                    if tg != self.target:
                        self.target = tg
                        self.target_until = self.t + 30 + self.dist[me] * 2 // 3
                    self.mode = 0
                    self.enclosed = False
                    return
                self.drop(s, tg)
            self.target = -1
        # nothing it can get to: dig about somewhere else, which shakes things loose
        self.mode = 1
        if self.explore < 0 or self.t > self.explore_until or self.explore == me:
            self.pick_explore(s, me)
        src[0] = 1
        src[1] = self.explore if self.explore >= 0 else me
        flood(g, n, W, self.cost, hz, self.dist, self.q, self.inq, src)

    def pick_explore(self, s, me):
        src = self.src
        src[0] = 1
        src[1] = me
        flood(s.g, self.n, self.W, self.cost, self.hz, self.home, self.q, self.inq, src)
        home = self.home
        choice = -1
        for _ in range(120):
            c = random.randrange(self.n)
            if 20 <= home[c] < INF:
                choice = c
                break
        if choice < 0:
            room = 0
            for c in range(self.n):
                if home[c] < INF:
                    room += 1
                    if home[c] >= 20:
                        choice = c
        self.enclosed = choice < 0
        self.explore = choice
        self.explore_until = self.t + 70

    def choose(self, s, me, out):
        # the open exit, or the nearest gem it hasn't given up on (-1: none it can reach)
        src = self.src
        if out:
            return s.exit
        find(s.g, self.n, C.GEM, self.ban, src)
        if src[0] == 0:
            return -1
        dist = self.dist
        flood(s.g, self.n, self.W, self.cost, self.hz, dist, self.q, self.inq, src)
        if dist[me] >= INF:
            return -1
        c = me
        for _ in range(400):
            if dist[c] == 0:
                return c
            best = c
            for o in s.off:
                if dist[c + o] < dist[best]:
                    best = c + o
            if best == c:
                return -1
            c = best
        return -1

    def drop(self, s, tg):
        # give up on a target for a while: a gem for good stretch, the exit for a moment
        if s.g[tg] == C.GEM:
            self.ban[tg] = 1
            self.bans[tg] = self.t + 500
        else:
            self.wander_until = self.t + 50
        self.target = -1

    # ------------------------------------------------------------- each tick
    def decide(self, s):
        self.t += 1
        self.until = time.ticks_add(time.ticks_us(), THINK_US)
        W = self.W
        me = s.py * W + s.px
        if s.got != self.last_got:
            self.last_got = s.got
            self.idle = 0
        else:
            self.idle += 1
        if self.bans and self.t % 16 == 0:
            for c in [c for c, until in self.bans.items() if until <= self.t]:
                self.ban[c] = 0
                del self.bans[c]
        if self.idle > STALL:
            self.give_up = True
            return None
        # shut in (nowhere to go, nothing to push) for long: give up sooner
        g = s.g
        free = False
        for d in range(4):
            j = me + s.off[d]
            t = g[j]
            if self.cost[t] > 0 or (t == C.BOULDER and d & 1 and g[j + s.off[d]] == C.EMPTY):
                free = True
                break
        if free and not self.enclosed:
            self.shut = 0
        else:
            self.shut += 1
            if self.shut > 40:
                self.give_up = True
                return None
        if self.queue:
            d = self.queue.pop(0)
            if d is None or self.safe(s, d, [self.budget], self.depth):
                return d
            self.queue = []
        if self.t >= self.plan_t:
            self.plan(s)
            self.plan_t = self.t + self.every
        if self.trick and self.t % self.trick == 0 and (s.got < s.quota or self.hunted(s)):
            plan = self.find_trick(s, me)
            if plan:
                self.tricks += 1
                self.queue = plan[1:]
                return plan[0]
        if self.mode == 1:
            d = self.push(s, me)
            if d is not None:
                return d
        cands = self.options(s, me)
        if self.dawdle and random.random() < self.dawdle and self.safe(s, None, [2], 1):
            return None
        unchecked = self.err > 0 and random.random() < self.err
        budget = [self.budget]
        for sc, d in cands:
            if unchecked or self.safe(s, d, budget, self.depth):
                return d
        return self.least_bad(s, me)

    def options(self, s, me):
        g = s.g
        dist, hz, cost = self.dist, self.hz, self.cost
        out = []
        for d in range(4):
            j = me + s.off[d]
            t = g[j]
            if cost[t] > 0 and dist[j] < INF:
                out.append((dist[j] + cost[t] + hz[j], d))
        if dist[me] < INF:
            out.append((dist[me] + 3, None))
        out.sort(key=lambda o: o[0])
        return out

    def safe(self, s, d, budget, depth):
        # does the cave, played ahead from this move, leave the digger a way to live
        if budget[0] <= 0 or time.ticks_diff(self.until, time.ticks_us()) < 0:
            return True  # out of time to think: trust it
        budget[0] -= 1
        c = s.copy()
        C.step(c, d, None)
        if not c.alive:
            return False
        if c.out:
            return True
        if depth <= 1:
            return self.roomy(c)
        for d2 in self.follow(c):
            if self.safe(c, d2, budget, depth - 1):
                return True
            if budget[0] <= 0:
                return True
        return False

    def roomy(self, c):
        # somewhere to go next: a few tiles to move about in (or something worth having
        # among them), or a boulder to push
        W = self.W
        g = c.g
        cost = self.cost
        me = c.py * W + c.px
        seen = [me]
        k = 0
        while k < len(seen) and len(seen) < ROOM:
            here = seen[k]
            k += 1
            for o in c.off:
                j = here + o
                t = g[j]
                if t == C.BOULDER and (o == 1 or o == -1) and g[j + o] == C.EMPTY and here == me:
                    return True
                if cost[t] > 0 and j not in seen:
                    if t == C.GEM or t == C.EXIT:
                        return True
                    seen.append(j)
        return len(seen) >= ROOM

    def follow(self, c):
        # the moves worth trying next, in a cave played ahead: the best way on, waiting, the next best
        me = c.py * self.W + c.px
        g = c.g
        out = []
        for d in range(4):
            j = me + c.off[d]
            t = g[j]
            if self.cost[t] > 0:
                out.append((self.dist[j] + self.cost[t], d))
        out.sort(key=lambda o: o[0])
        res = [o[1] for o in out[:2]]
        res.insert(1, None)
        return res

    def least_bad(self, s, me):
        # nothing looks safe: anything that at least lives through the next tick
        for d in (None, 0, 1, 2, 3):
            if self.safe(s, d, [1], 1):
                return d
        return None

    def push(self, s, me):
        g = s.g
        for d in (C.LEFT, C.RIGHT) if random.random() < 0.5 else (C.RIGHT, C.LEFT):
            j = me + s.off[d]
            if g[j] == C.BOULDER and g[j + s.off[d]] == C.EMPTY and (s.f[j] & 1) == 0:
                if self.safe(s, d, [self.budget], self.depth):
                    return d
        return None

    def hunted(self, s):
        for m in s.mons:
            if m[0] == C.HUNTER and abs(m[1] - s.px) + abs(m[2] - s.py) <= 8:
                return True
        return False

    # ------------------------------------------------------------- dropping boulders on creatures
    def find_trick(self, s, me):
        # glowmites for their gems, hunters to be rid of them
        near = [m for m in s.mons if abs(m[1] - s.px) + abs(m[2] - s.py) <= 12]
        if not near:
            return None
        W, g = self.W, s.g
        src = self.src
        src[0] = 1
        src[1] = me
        flood(g, self.n, W, self.cost, self.hz, self.home, self.q, self.inq, src)
        home = self.home
        best = None
        for m in near:
            for dy in range(1, 9):
                y = m[2] - dy
                if y < 2:
                    break
                for dx in range(-3, 4):
                    x = m[1] + dx
                    if not 0 < x < W - 1:
                        continue
                    c = y * W + x
                    if g[c] == C.DIRT and g[c - W] == C.BOULDER and home[c] < INF:
                        if best is None or home[c] < best[0]:
                            best = (home[c], c)
        if best is None or best[0] > 40:
            return None
        c = best[1]
        moves = self.route(s, c)
        if moves is None:
            return None
        side = None
        for d in (C.LEFT, C.RIGHT):
            k = c + s.off[d]
            if self.cost[g[k]] > 0 and g[k - W] not in (C.BOULDER, C.GEM):
                side = d
                break
        if side is None:
            return None
        moves.append(side)
        sim = s.copy()
        for mv in moves + [None] * 14:
            if time.ticks_diff(self.until, time.ticks_us()) < 0:
                return None
            C.step(sim, mv, None)
            if not sim.alive:
                return None
            if sim.crushed > s.crushed:
                return moves
        return None

    def route(self, s, goal):
        # the moves from the digger to a tile, from the flood from the digger
        home = self.home
        if home[goal] >= INF:
            return None
        path = []
        c = goal
        for _ in range(80):
            if home[c] == 0:
                path.reverse()
                return path
            best = None
            for d in range(4):
                j = c + s.off[d]
                if home[j] < home[c] and (best is None or home[j] < home[best[0]]):
                    best = (j, d)
            if best is None:
                return None
            path.append((best[1] + 2) & 3)
            c = best[0]
        return None
