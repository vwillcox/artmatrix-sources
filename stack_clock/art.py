# Stack Clock's look: bevelled blocks, sparks and a few dim lines. no words: the next
# piece shows in a box on the left, and the minute's fuse fills on the right
import math
import random
from array import array

V = None  # vec.py
F = None  # face.py
W = None  # well.py

MAX_SPARKS = 400
FRAME = (60, 70, 96)


def setup(vec, face, well):
    global V, F, W
    V, F, W = vec, face, well


class Art:
    def __init__(self):
        self.inks = {}
        self.sparks = array("i", [0] * (1 + 6 * MAX_SPARKS))
        self.faces = array("i", [0] * (1 + 4 * 260))  # the landed digit blocks
        self.wells = array("i", [0] * (1 + 4 * 240))  # the well's blocks
        self.live = array("i", [0] * (1 + 4 * 220))  # everything moving
        self.n_live = 0

    def ink(self, c, k=1.0):
        key = (c, int(k * 10 + 0.5))
        v = self.inks.get(key)
        if v is None:
            v = V.ink(c[0] * k, c[1] * k, c[2] * k)
            self.inks[key] = v
        return v

    def add(self, x, y, colour, k):
        n = self.n_live
        if n >= 219:
            return
        b = 1 + n * 4
        a = self.live
        a[b] = x
        a[b + 1] = y
        a[b + 2] = colour
        a[b + 3] = k
        self.n_live = n + 1

    def burst(self, x, y, colour, n, speed, up=False):
        sp = self.sparks
        x, y = int(x * 16), int(y * 16)
        for _ in range(n):
            k = sp[0]
            if k >= MAX_SPARKS:
                return
            if up:
                a = -1.5708 + random.uniform(-0.35, 0.35)
            else:
                a = random.random() * 6.283
            v = random.uniform(0.3, 1.0) * speed * 16
            b = 1 + k * 6
            sp[b] = x
            sp[b + 1] = y
            sp[b + 2] = int(math.cos(a) * v)
            sp[b + 3] = int(math.sin(a) * v)
            sp[b + 4] = random.randrange(250, 750)
            sp[b + 5] = colour
            sp[0] = k + 1

    def effects(self, *sources):
        for src in sources:
            for e in src.fx:
                self.burst(e[1], e[2], e[3], e[4], e[5], e[0] == "rise")
            src.fx = []

    # ------------------------------------------------------------- each frame
    def draw(self, fb, face, well, dt, frac, left):
        V.clear(fb, 128 * 128)
        p = V.params
        self.effects(face, well)
        self.frames(fb, left)
        CELL = F.CELL
        # the landed digits (cached until something lands or clears)
        if face.changed:
            a = self.faces
            n = 0
            for i in range(4):
                for (c, r, colour) in face.solid[i]:
                    if n >= 259:
                        break
                    b = 1 + n * 4
                    a[b] = c * CELL
                    a[b + 1] = r * CELL
                    a[b + 2] = colour
                    a[b + 3] = 256
                    n += 1
            a[0] = n
            face.changed = False
        V.blocks(fb, p, self.faces)
        # the well's stack
        if well.changed:
            a = self.wells
            n = 0
            over = well.over is not None
            for r in range(W.WROWS):
                row = well.board[r]
                for c in range(W.WCOLS):
                    if row[c]:
                        b = 1 + n * 4
                        a[b] = (W.LEFT + c) * CELL
                        a[b + 1] = (W.TOP + r) * CELL
                        a[b + 2] = row[c]
                        a[b + 3] = 150 if over else 200
                        n += 1
            a[0] = n
            well.changed = False
        V.blocks(fb, p, self.wells)
        # everything moving, flashing or clearing
        self.n_live = 0
        add = self.add
        for (c, r), t in face.flash.items():
            add(c * CELL, r * CELL, 0xFFFFFF, 256 + int(t * 1500))
        for i in range(4):
            cl = face.clearing[i]
            if cl is not None:
                k = 256 + (200 if cl[0] > 0 else 0)
                for (c, r, colour) in cl[1]:
                    add(c * CELL, r * CELL, colour, k)
        for pc in face.flying + face.colon_flying:
            if pc.wait > 0:
                continue
            for (x, y) in pc.blocks():
                if y > -CELL:
                    add(x, y, pc.colour, 256)
        # the colon: glows on each second
        k = 256 - int(110 * min(1.0, frac / 0.7))
        for n, colour in enumerate(face.colon):
            c, r = F.COLON[n]
            c += face.shift
            for dc, dr in ((0, 0), (1, 0), (0, 1), (1, 1)):
                add((c + dc) * CELL, (r + dr) * CELL, colour, k)
        cl = well.clearing
        if cl is not None:
            flash = 256 + (256 if int(cl[0] * 20) & 1 else 120)
            for r in cl[1]:
                for c in range(W.WCOLS):
                    add((W.LEFT + c) * CELL, (W.TOP + r) * CELL, well.board[r][c] or 0xFFFFFF, flash)
        pc = well.piece
        if pc is not None:
            k = 256
            if pc.bar:
                k = 256 + int(120 + 100 * math.sin(left * 18))  # it glows, waiting
            for (x, y) in pc.blocks():
                px = (W.LEFT + pc.x + x) * CELL
                py = int((W.TOP + pc.y + y) * CELL)
                if py >= W.TOP * CELL:
                    add(px, py, pc.colour, k)
        self.preview(well)
        self.fuse(well, left)
        self.live[0] = self.n_live
        V.blocks(fb, p, self.live)
        V.sparks(fb, p, self.sparks, int(dt * 1000))

    def frames(self, fb, left):
        # the well's walls, and the two side boxes
        p = V.params
        ink = self.ink(FRAME)
        x0 = W.LEFT * 4 - 2
        x1 = (W.LEFT + W.WCOLS) * 4 + 1
        y0 = W.TOP * 4 - 1
        V.line(fb, p, x0, y0, x0, 127, ink)
        V.line(fb, p, x1, y0, x1, 127, ink)
        dim = self.ink(FRAME, 0.6)
        for (bx, by, bw, bh) in ((2, 70, 30, 22), (101, 66, 10, 62)):
            V.line(fb, p, bx, by, bx + bw, by, dim)
            V.line(fb, p, bx, by + bh, bx + bw, by + bh, dim)
            V.line(fb, p, bx, by, bx, by + bh, dim)
            V.line(fb, p, bx + bw, by, bx + bw, by + bh, dim)

    def preview(self, well):
        # the next piece, in the box on the left
        shape = W.ROTS[well.next][0]
        w = max(x for x, y in shape) + 1
        h = max(y for x, y in shape) + 1
        x0 = 17 - w * 2
        y0 = 81 - h * 2
        colour = well.next_colour
        for (x, y) in shape:
            self.add(x0 + x * 4, y0 + y * 4, colour, 200)

    def fuse(self, well, left):
        # the minute's fuse: a block a row every four seconds, up to the bar
        n = int((60.0 - left) / 4.0) + 1
        n = max(0, min(15, n))
        colour = well.palette[0]
        for i in range(n):
            y = 124 - i * 4
            k = 200
            if i == n - 1 and left < 6 and int(left * 6) & 1:
                k = 400
            self.add(104, y, colour, k)
