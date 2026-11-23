# Delve's game: lives, caves one after another, the time limit, and the moments between
# (a cave opening, a death, a cave cleared, the game over). it runs on a fixed tick; the
# pilot decides the digger's move between ticks
import random
from array import array

C = None  # cave.py
P = None  # pilot.py

TICK = 135  # ms a tick, at normal pace
OPEN, PLAY, DEAD, CLEAR, OVER = range(5)
OPEN_T, DEAD_T, CLEAR_T, OVER_T = 9, 18, 24, 44  # ticks each moment lasts
LIVES = 3
MAX_LIVES = 6
EXTRA = 100  # gems for an extra life
MOSS_EVERY = 3  # ticks between moss growth


def setup(cave, pilot):
    global C, P
    C, P = cave, pilot
    P.setup(cave)


class Game:
    def __init__(self, skill, size, seed=None, lazy=False):
        self.skill = skill
        self.size = size
        self.seed = seed if seed is not None else random.getrandbits(24)
        self.level = 1
        self.lives = LIVES
        self.gems = 0  # all game
        self.next_extra = EXTRA
        self.cleared = 0
        self.deaths = {}
        self.cave_ticks = []  # ticks to clear each cave
        self.tries = 0  # deaths in this cave
        self.tricks = 0
        self.pilot = None
        self.fx = []  # what happened, for the drawing
        self.done = False  # the game is over and its moment has passed
        self.s = None
        self.making = None  # the next cave, being made a step at a time
        self.made = None  # and once it's made
        self.prepare(1, 0)
        if not lazy:  # else the caller calls work() each frame, then start() once made
            self.start()

    # ------------------------------------------------------------- caves
    def cave_seed(self, level=None, tries=None):
        # a new layout after each death too, so the pilot can't make the same mistake twice
        level = self.level if level is None else level
        tries = self.tries if tries is None else tries
        return (self.seed * 131 + level * 977 + tries * 7919) & 0xFFFFFF

    def prepare(self, level, tries):
        # start making a cave, to be worked on a step a frame while the iris is shut
        self.making = C.making(level, self.size, self.cave_seed(level, tries))
        self.made = None

    def work(self, steps=1):
        # a little more of the cave being made
        m = self.making
        if m is None:
            return
        for _ in range(steps):
            out = next(m)
            if out is not None:
                self.made = out
                self.making = None
                return

    def start(self):
        if self.made is None:
            self.work(1000000)  # not made yet: the rest all at once
        s, info = self.made
        self.made = None
        random.seed((self.cave_seed() + self.gems) & 0xFFFFFF)
        self.s = s
        self.quota = info["quota"]
        self.time = self.time_max = info["time"]
        self.has_moss = info["moss"]
        if self.pilot is None or self.pilot.n != s.W * s.H:
            self.pilot = P.Pilot(self.skill, s.W, s.H)
        else:
            self.pilot.reset()
        self.mossr = array("i", [random.getrandbits(16), 2600 + 220 * min(self.level, 12)])
        self.state = OPEN
        self.state_t = 0
        self.t = 0
        self.move = None
        self.decided = False
        self.fx.append(("start", s.py * s.W + s.px, 0))

    def theme(self):
        return (self.level - 1) % 8

    # ------------------------------------------------------------- each tick
    def decide(self):
        # the pilot's move for the next tick (done between ticks, to spread the work)
        if self.state == PLAY and not self.decided:
            self.move = self.pilot.decide(self.s)
            self.decided = True

    def tick(self):
        s = self.s
        self.state_t += 1
        st = self.state
        if self.making is not None:
            self.work(1)
        if st == OPEN:
            if self.state_t >= OPEN_T:
                self.state = PLAY
                self.state_t = 0
            return
        if st == PLAY:
            self.decide()
            self.decided = False
            if self.pilot.give_up:
                self.destruct("stuck")
                return
            self.t += 1
            got = s.got
            C.step(s, self.move, self.fx)
            if self.has_moss and self.t % MOSS_EVERY == 0:
                C.grow(s, self.mossr, self.fx)
            if s.got != got:
                self.gems += s.got - got
                if self.gems >= self.next_extra:
                    self.next_extra += EXTRA
                    if self.lives < MAX_LIVES:
                        self.lives += 1
                        self.fx.append(("life", s.py * s.W + s.px, 0))
            self.time -= 1
            if not s.alive:
                self.died(s.cause or "blast")
            elif s.out:
                self.state = CLEAR
                self.state_t = 0
                self.cleared += 1
                self.cave_ticks.append(self.t)
                self.prepare(self.level + 1, 0)
                self.tricks += self.pilot.tricks
                self.pilot.tricks = 0
                self.fx.append(("clear", s.exit, 0))
            elif self.time <= 0:
                self.destruct("time")
            return
        if st == DEAD or st == OVER:
            C.step(s, None, self.fx)  # the explosions finish; things keep falling
            if st == OVER:
                self.cave_in()
            limit = DEAD_T if st == DEAD else OVER_T
            if self.state_t >= limit:
                if st == OVER:
                    self.done = True
                    return
                if self.lives <= 1:
                    self.lives = 0
                    self.state = OVER
                    self.state_t = 0
                    self.fx.append(("over", 0, 0))
                elif self.made is not None:  # else wait, the iris shut, until it's made
                    self.lives -= 1
                    self.tries += 1
                    self.start()
            return
        if st == CLEAR:
            # the time left drains away (into nothing: there's no score on screen)
            self.time = max(0, self.time - self.time_max // 14)
            if self.state_t >= CLEAR_T and self.made is not None:
                self.level += 1
                self.tries = 0
                self.start()

    def died(self, why):
        self.deaths[why] = self.deaths.get(why, 0) + 1
        self.state = DEAD
        self.state_t = 0
        if self.lives > 1:
            self.prepare(self.level, self.tries + 1)  # the cave again, freshly made
        self.fx.append(("died", self.s.py * self.s.W + self.s.px, 0))

    def destruct(self, why):
        # out of time, or truly stuck: the digger blows up, and takes a fair bit with it
        s = self.s
        c = s.py * s.W + s.px
        C.blow(s, c, False, why, self.fx)
        W = s.W
        for o in (-2, 2, -2 * W, 2 * W):
            k = c + o
            if 0 < k < W * s.H and s.g[k] not in (C.STEEL, C.DOOR, C.EXIT):
                C.blow(s, k, False, why, self.fx)
        s.alive = False
        s.cause = why
        s.mons = [m for m in s.mons if s.g[m[2] * W + m[1]] == m[0]]  # caught in it
        self.died(why)

    def cave_in(self):
        # game over: rocks rain down round where the digger was
        s = self.s
        W = s.W
        if self.state_t < OVER_T - 12:
            for _ in range(2):
                x = s.px + random.randrange(-8, 9)
                if 0 < x < W - 1:
                    for y in range(1, s.H - 1):
                        k = y * W + x
                        if s.g[k] == C.EMPTY or s.g[k] == C.DIRT:
                            if s.g[k + W] == C.EMPTY:
                                s.g[k] = C.BOULDER
                                s.f[k] = 1
                            break
                        if s.g[k] in (C.STEEL, C.WALL):
                            continue
                        break
