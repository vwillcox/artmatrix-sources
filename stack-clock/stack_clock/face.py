# Stack Clock's time: four digits built from falling pieces, each steered and turned into
# place as if someone were playing. a digit that changes is cleared away row by row, the
# way a falling-block game clears lines, and the new one is built in its place.
# positions are in cells of 4 pixels; the screen is 32 cells across
import random

FONT = None  # font.py

CELL = 4
COLS = (1, 8, 18, 25)  # each digit's left column
ROW = 5  # the digits' top row: they fill rows 5 to 14
COLON = ((15, 7), (15, 11))  # the colon's two 2x2 blocks, top left


def shift_for(chars):
    # a 12-hour time with no first digit (" 1:00") moves left 3 columns to sit in the middle
    return -3 if chars[0] == " " else 0
GAP = 0.17  # seconds between pieces setting off for the same digit
TURN = 0.08  # seconds a quarter turn takes as it falls
SLIDE = 0.05  # seconds to move a column
FALL = 95.0  # pixels a second, at first
CLEAR_ROW = 0.045  # the clear runs up the digit a row at a time


def shuffle(xs):
    for k in range(len(xs) - 1, 0, -1):
        j = random.randrange(k + 1)
        xs[k], xs[j] = xs[j], xs[k]


class Piece:
    # a piece on its way: its blocks around a pivot block, where it ends up, and how far it
    # still has to turn and slide
    def __init__(self, cells, colour, wait, place):
        self.cells = cells  # final (col, row) on screen
        self.colour = colour
        self.wait = wait
        self.place = place
        xs = [c for c, r in cells]
        ys = [r for c, r in cells]
        self.px = (min(xs) + max(xs)) // 2
        self.py = (min(ys) + max(ys)) // 2
        self.offs = [(c - self.px, r - self.py) for c, r in cells]
        self.turns = random.randrange(4)
        self.shift = random.randrange(-4, 5)
        self.y = -CELL * (3 + random.randrange(4))  # the pivot's pixel row: above the screen
        self.vy = FALL * random.uniform(0.85, 1.2)
        self.tt = 0.0  # time towards the next quarter turn
        self.ts = 0.0  # and the next column

    def blocks(self):
        # where its blocks are now, in pixels
        offs = self.offs
        for _ in range(self.turns):
            offs = [(-dy, dx) for dx, dy in offs]
        x = (self.px + self.shift) * CELL
        return [(x + dx * CELL, int(self.y) + dy * CELL) for dx, dy in offs]

    def step(self, dt):
        # True once it has landed
        if self.turns:
            self.tt += dt
            if self.tt >= TURN:
                self.tt -= TURN
                self.turns -= 1
        if self.shift:
            self.ts += dt
            if self.ts >= SLIDE:
                self.ts -= SLIDE
                self.shift += 1 if self.shift < 0 else -1
        self.vy += 160.0 * dt
        self.y += self.vy * dt
        goal = self.py * CELL
        if self.y >= goal - CELL * 2:
            self.turns = 0  # in its slot: lined up
            self.shift = 0
        if self.y >= goal:
            self.y = goal
            return True
        return False


class Face:
    def __init__(self, palette):
        self.palette = palette
        self.chars = ["-"] * 4  # what each place shows, or is being built into
        self.solid = [[], [], [], []]  # each place's landed blocks: (col, row, colour)
        self.queue = [[], [], [], []]  # pieces waiting to set off
        self.flying = []
        self.clearing = [None] * 4  # [seconds, blocks] while a digit is cleared
        self.colon = []  # its two blocks' colours, once landed
        self.colon_flying = []
        self.flash = {}  # (col, row) -> seconds: just landed
        self.fx = []  # for the drawing: ("burst", x, y, colour, count, speed) in pixels
        self.changed = True  # the landed blocks changed (the drawing caches them)
        self.shift = 0  # columns the whole time is moved by (see shift_for)

    def text(self):
        return "".join(self.chars)

    def busy(self):
        return bool(self.flying) or any(self.queue) or any(c is not None for c in self.clearing)

    def colours(self, n):
        # n colours from the palette, no two in a row the same
        out = []
        last = None
        for _ in range(n):
            c = random.choice(self.palette)
            if c == last:
                c = random.choice(self.palette)
            out.append(c)
            last = c
        return out

    def build(self, i, ch, wait=0.0):
        self.chars[i] = ch
        tilings = FONT.TILINGS.get(ch)
        if not tilings:
            return
        t = random.choice(tilings)
        x0 = COLS[i] + self.shift
        cols = self.colours(len(t))
        q = []
        for k, piece in enumerate(t):
            cells = [(x0 + b % FONT.W, ROW + b // FONT.W) for b in piece]
            q.append(Piece(cells, cols[k], wait + k * GAP * random.uniform(0.8, 1.2), i))
        self.queue[i] = q

    def change(self, i, ch, wait=0.0, palette=None):
        # clear place i (if anything is there), then build ch in it
        if palette is not None:
            self.palette = palette
        self.queue[i] = []
        self.flying = [p for p in self.flying if p.place != i]
        if self.solid[i]:
            self.clearing[i] = [-wait, self.solid[i]]
            self.solid[i] = []
            self.changed = True
            wait += CLEAR_ROW * FONT.H + 0.1
        self.build(i, ch, wait)

    def new_colon(self, wait):
        # the colon drops in again (on the hour, in the new colours)
        cols = self.colours(2)
        self.colon = []
        self.colon_flying = []
        for k, (c, r) in enumerate(COLON):
            c += self.shift
            p = Piece([(c, r), (c + 1, r), (c, r + 1), (c + 1, r + 1)], cols[k], wait + 0.25 * k, -1)
            p.turns = 0
            self.colon_flying.append(p)
        self.changed = True

    def assemble(self, chars):
        # everything rains in at once (on first showing, and back on screen)
        self.flying = []
        self.clearing = [None] * 4
        self.shift = shift_for(chars)
        for i in range(4):
            self.solid[i] = []
            self.build(i, chars[i], random.uniform(0.0, 0.25))
        self.new_colon(0.4)

    def step(self, dt):
        for i in range(4):
            q = self.queue[i]
            while q and q[0].wait <= 0:
                self.flying.append(q.pop(0))
            for p in q:
                p.wait -= dt
            c = self.clearing[i]
            if c is not None:
                c[0] += dt
                self.clear_rows(i, c)
        for k in list(self.flash):
            self.flash[k] -= dt
            if self.flash[k] <= 0:
                del self.flash[k]
        landed = []
        for p in self.flying + self.colon_flying:
            if p.wait > 0:
                p.wait -= dt
                continue
            if p.step(dt):
                landed.append(p)
        for p in landed:
            if p.place < 0:
                self.colon_flying.remove(p)
                self.colon.append(p.colour)
            else:
                self.flying.remove(p)
                for (c, r) in p.cells:
                    self.solid[p.place].append((c, r, p.colour))
            for (c, r) in p.cells:
                self.flash[(c, r)] = 0.12
            # a puff of dust where it lands
            low = max(r for c, r in p.cells)
            for (c, r) in p.cells:
                if r == low:
                    self.fx.append(("burst", c * CELL + 2, (r + 1) * CELL, 0x707890, 2, 18))
            self.changed = True

    def clear_rows(self, i, c):
        # the digit flashes, then goes a row at a time from the bottom, in sparks
        t, blocks = c
        if t < 0:
            return
        bottom = ROW + FONT.H - 1
        gone = int((t - 0.12) / CLEAR_ROW) if t > 0.12 else -1
        keep = []
        for b in blocks:
            if bottom - b[1] <= gone:
                self.fx.append(("burst", b[0] * CELL + 2, b[1] * CELL + 2, b[2], 2, 40))
                self.fx.append(("burst", b[0] * CELL + 2, b[1] * CELL + 2, 0xFFFFFF, 1, 25))
            else:
                keep.append(b)
        c[1] = keep
        if not keep:
            self.clearing[i] = None
