# Stack Clock's game: a falling-block well under the time that plays itself. pieces come
# in at the top, the player turns and slides each one to the best place it can find and
# drops it, and full rows clear. before each minute it keeps one column open; as the
# minute turns a long bar drops down it and clears the rows at once, which is what
# changes the time. before the hour it builds up for a bigger clear
import random

LEFT = 9  # the well's first column on screen (it is 14 wide)
TOP = 16  # its top row on screen (it is 16 deep, to the screen's bottom)
WCOLS = 14
WROWS = 16
CELL = 4
SETUP_PIECES = 11  # pieces before the minute it starts keeping a column open: about 3 rows
BAR_LEAD = 2.6  # no new pieces this long before the minute: the bar is next

# pieces: 3 and 4 blocks, as (col, row) offsets
SHAPES = (
    ((0, 0), (1, 0), (2, 0), (3, 0)),
    ((0, 0), (1, 0), (0, 1), (1, 1)),
    ((0, 0), (1, 0), (2, 0), (1, 1)),
    ((1, 0), (2, 0), (0, 1), (1, 1)),
    ((0, 0), (1, 0), (1, 1), (2, 1)),
    ((0, 0), (0, 1), (0, 2), (1, 2)),
    ((1, 0), (1, 1), (1, 2), (0, 2)),
    ((0, 0), (1, 0), (2, 0)),
    ((0, 0), (1, 0), (0, 1)),
)
WEIGHTS = (3, 3, 3, 3, 3, 3, 3, 1, 1)
BAR = ((0, 0), (0, 1), (0, 2), (0, 3))
PACES = {"calm": (1.5, 4.0), "normal": (1.0, 5.0), "busy": (0.7, 6.5)}  # seconds a piece, rows a second


def rotations(shape):
    # its four turns, each moved to start at 0, 0 (duplicates dropped)
    out = []
    pts = list(shape)
    for _ in range(4):
        mx = min(x for x, y in pts)
        my = min(y for x, y in pts)
        norm = tuple(sorted((x - mx, y - my) for x, y in pts))
        if norm not in out:
            out.append(norm)
        pts = [(-y, x) for x, y in pts]
    return out


ROTS = [rotations(s) for s in SHAPES]


def facts(shape):
    # worked out once: its width, height, each column's top and bottom block, and how
    # many blocks in each of its rows
    w = max(x for x, y in shape) + 1
    h = max(y for x, y in shape) + 1
    cols = tuple((x, min(y for xx, y in shape if xx == x), max(y for xx, y in shape if xx == x)) for x in range(w))
    rows = tuple((y, sum(1 for xx, yy in shape if yy == y)) for y in range(h))
    return w, h, cols, rows


FACTS = [[facts(r) for r in rots] for rots in ROTS]


def pick():
    total = sum(WEIGHTS)
    k = random.randrange(total)
    for i, w in enumerate(WEIGHTS):
        if k < w:
            return i
        k -= w
    return 0


class Falling:
    def __init__(self, shape, rot, col, colour, bar=False):
        self.shape = shape  # the final turn's blocks
        self.col = col  # where it ends up
        self.colour = colour
        self.bar = bar
        self.turns = rot  # quarter turns still to make as it falls
        self.x = WCOLS // 2 - 1  # the column it is over now
        self.y = -2.0  # rows from the well's top (fractions as it falls)
        self.land = 0  # the row it lands on
        self.tt = 0.0
        self.ts = 0.0
        self.fast = False

    def blocks(self):
        pts = self.shape
        for _ in range(self.turns):
            # turning back the other way to its final turn: show the in-between turns
            pts = [(-y, x) for x, y in pts]
            mx = min(x for x, y in pts)
            my = min(y for x, y in pts)
            pts = [(x - mx, y - my) for x, y in pts]
        return pts


class Well:
    def __init__(self, palette, pace="normal"):
        self.palette = palette
        self.gap, self.speed = PACES.get(pace, PACES["normal"])
        self.board = [[0] * WCOLS for _ in range(WROWS)]  # colour, or 0
        self.piece = None
        self.next = pick()
        self.next_colour = random.choice(palette)
        self.wait = 0.8
        self.clearing = None  # [seconds, rows, by the bar]
        self.over = None  # seconds into a topped-out well filling and emptying
        self.keep = None  # the column kept open for the bar
        self.plan = None  # [due ticks_ms, hour]: a bar to drop as the minute turns
        self.left = 99.0  # seconds to the due minute
        self.events = []  # ("bar", rows cleared) when the bar lands
        self.fx = []
        self.changed = True
        self.lines = 0
        self.tops = 0
        self.thinking = None  # the next piece being weighed up
        self.setup = SETUP_PIECES * self.gap + BAR_LEAD
        self.warm()

    def warm(self):
        # a game already under way: play some pieces instantly
        for _ in range(random.randrange(8, 15)):
            kind = pick()
            got = self.choose(kind)
            if got is None:
                break
            _, ri, col, land = got
            p = Falling(ROTS[kind][ri], 0, col, random.choice(self.palette))
            p.land = land
            self.lock(p)
            if self.clearing is not None:
                rows = [row for i, row in enumerate(self.board) if i not in self.clearing[1]]
                self.board = [[0] * WCOLS for _ in self.clearing[1]] + rows
                self.clearing = None
            if self.over is not None:
                self.over = None
                self.board = [[0] * WCOLS for _ in range(WROWS)]
        self.fx = []
        self.lines = 0
        self.changed = True

    # ------------------------------------------------------------- the minute's bar
    def plan_bar(self, due, hour):
        self.plan = [due, hour]
        self.keep = self.open_column()

    def open_column(self):
        # the lowest column, edges first where it's close
        hs = self.heights()
        best = None
        for c in range(WCOLS):
            score = hs[c] - (0.6 if c in (0, WCOLS - 1) else 0.0)
            if best is None or score < best[0]:
                best = (score, c)
        return best[1]

    def heights(self):
        hs = [0] * WCOLS
        for c in range(WCOLS):
            for r in range(WROWS):
                if self.board[r][c]:
                    hs[c] = WROWS - r
                    break
        return hs

    # ------------------------------------------------------------- choosing a place
    def survey(self):
        # the stack's column heights and row counts, and whether to keep a column open
        hs = self.heights()
        fill = [sum(1 for v in row if v) for row in self.board]
        keep = self.keep if max(hs) < 10 else None  # getting high: fill the gap, survive first
        return hs, fill, keep

    def choose(self, kind):
        # every turn and column the piece could drop into (all at once)
        hs, fill, keep = self.survey()
        best = None
        for ri in range(len(ROTS[kind])):
            best = self.evaluate(kind, ri, hs, fill, keep, best)
        return best

    def evaluate(self, kind, ri, hs, fill, keep, best):
        # every column for one turn of the piece, scored: low, flat, no holes, rows
        # cleared, and the kept column left open. returns the best so far
        w, hgt, cols, rows = FACTS[kind][ri]
        for col in range(WCOLS - w + 1):
            if keep is not None and col <= keep < col + w:
                continue
            # where it comes to rest: the first row it would hit something
            land = WROWS - hgt
            for (x, top, low) in cols:
                v = WROWS - hs[col + x] - 1 - low
                if v < land:
                    land = v
            if land < 0:
                continue
            nh = list(hs)
            holes = 0
            for (x, top, low) in cols:
                c = col + x
                h = WROWS - (land + top)
                if h > nh[c]:
                    nh[c] = h
                holes += (WROWS - hs[c]) - (land + low + 1)
            lines = 0
            for (y, n) in rows:
                if fill[land + y] + n == WCOLS:
                    lines += 1
            agg = sum(nh)
            bump = 0
            for c in range(WCOLS - 1):
                if keep is None or (c != keep and c + 1 != keep):
                    d = nh[c] - nh[c + 1]
                    bump += d if d > 0 else -d
            top = max(nh)
            score = -0.51 * agg + 0.76 * lines * (3 if keep is None else 1) - 2.2 * holes - 0.18 * bump
            score -= 0.4 * top + 2.5 * max(0, top - 9)
            score += random.uniform(0, 0.05)
            if best is None or score > best[0]:
                best = (score, ri, col, land)
        return best

    def think(self):
        # the next piece's place is weighed up over a few frames: the stack first, then one
        # turn of the piece a frame
        t = self.thinking
        if t is None:
            hs, fill, keep = self.survey()
            self.thinking = [self.next, self.next_colour, 0, None, hs, fill, keep]
            self.next = pick()
            self.next_colour = random.choice(self.palette)
            return False
        kind = t[0]
        if t[2] < len(ROTS[kind]):
            t[3] = self.evaluate(kind, t[2], t[4], t[5], t[6], t[3])
            t[2] += 1
            return False
        return True

    def spawn(self):
        t = self.thinking
        self.thinking = None
        kind, colour, got = t[0], t[1], t[3]
        if got is None and self.keep is not None:
            # nowhere left but the kept column: give it up this time
            self.keep = None
            got = self.choose(kind)
        if got is None:
            self.top_out()
            return
        _, ri, col, land = got
        rots = ROTS[kind]
        p = Falling(rots[ri], random.randrange(4) if len(rots) > 1 else 0, col, colour)
        p.land = land
        self.piece = p

    def spawn_bar(self):
        self.thinking = None
        col = self.keep if self.keep is not None else self.open_column()
        hs = self.heights()
        land = WROWS - hs[col] - 4
        if land < 0:
            land = 0
        p = Falling(BAR, 0, col, 0xFFF0C0, True)
        p.x = col
        p.land = land
        self.piece = p

    def top_out(self):
        self.tops += 1
        self.over = 0.0
        self.piece = None
        self.keep = None

    # ------------------------------------------------------------- each frame
    def step(self, dt, left):
        self.left = left
        if self.over is not None:
            self.run_over(dt)
            return
        if self.clearing is not None:
            self.run_clear(dt)
            return
        p = self.piece
        if p is None:
            self.wait -= dt
            plan = self.plan
            if plan is not None and left <= BAR_LEAD:
                self.spawn_bar()
            elif self.wait <= 0.2 and (plan is None or left > BAR_LEAD + 0.4):
                if self.think() and self.wait <= 0:
                    self.spawn()
                    self.wait = self.gap
            return
        if p.bar:
            # it slides into view and waits, glowing, then slams down as the minute turns
            if left > 0.3:
                p.y = min(p.y + dt * 3.0, -1.0)
            elif left > 0.02:
                dist = p.land - p.y
                p.y += max(0.0, min(dist, dist * dt / left))
            else:
                p.y = p.land
            if p.y >= p.land - 0.001:
                self.lock(p)
            return
        if p.turns:
            p.tt += dt
            if p.tt >= 0.1:
                p.tt -= 0.1
                p.turns -= 1
        if p.x != p.col:
            p.ts += dt
            if p.ts >= 0.07:
                p.ts -= 0.07
                p.x += 1 if p.x < p.col else -1
        lined = p.turns == 0 and p.x == p.col
        hurry = self.plan is not None and left < BAR_LEAD + 0.3
        rate = self.speed * (6.0 if (lined or hurry) else 1.0)
        p.y += rate * dt
        if hurry:
            p.turns = 0
            p.x = p.col
        if p.y >= p.land:
            if p.turns == 0 and p.x == p.col:
                self.lock(p)
            else:
                p.y = p.land - 0.01  # it waits just above until it's lined up

    def lock(self, p):
        self.piece = None
        self.thinking = None  # the stack changes: think again
        p.y = p.land
        for (x, y) in p.shape:
            r = p.land + y
            c = p.col + x
            if 0 <= r < WROWS:
                self.board[r][c] = p.colour
        low = max(y for x, y in p.shape)
        for (x, y) in p.shape:
            if y == low:
                self.fx.append(("burst", (LEFT + p.col + x) * CELL + 2, (TOP + p.land + y + 1) * CELL, 0x607080, 2, 15))
        self.changed = True
        full = [r for r in range(WROWS) if all(self.board[r])]
        if p.bar:
            self.events.append(("bar", len(full), [TOP + r for r in full]))
            self.plan = None
            self.keep = None
        if full:
            self.clearing = [0.0, full, p.bar]
        elif any(self.board[0]):
            self.top_out()

    def run_clear(self, dt):
        c = self.clearing
        c[0] += dt
        if c[0] < 0.32:
            return
        for r in c[1]:
            for col in range(WCOLS):
                colour = self.board[r][col]
                self.fx.append(("burst", (LEFT + col) * CELL + 2, (TOP + r) * CELL + 2, colour, 2, 45 if c[2] else 30))
        rows = [row for i, row in enumerate(self.board) if i not in c[1]]
        self.lines += len(c[1])
        self.board = [[0] * WCOLS for _ in c[1]] + rows
        self.clearing = None
        self.changed = True

    def run_over(self, dt):
        # topped out: the stack goes grey from the bottom up, then breaks up
        self.over += dt
        k = int(self.over / 0.05)
        for i in range(min(k, WROWS)):
            r = WROWS - 1 - i
            row = self.board[r]
            for c in range(WCOLS):
                if row[c] and row[c] != 0x606878:
                    row[c] = 0x606878
                    self.changed = True
        if self.over > WROWS * 0.05 + 0.5:
            for r in range(WROWS):
                for c in range(WCOLS):
                    if self.board[r][c]:
                        self.fx.append(("burst", (LEFT + c) * CELL + 2, (TOP + r) * CELL + 2, 0x8090A0, 1, 35))
            self.board = [[0] * WCOLS for _ in range(WROWS)]
            self.over = None
            self.wait = 1.0
            self.changed = True
