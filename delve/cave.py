# Delve's caves: making them, and everything that happens in them each tick. a cave is a
# grid with a byte for each tile (the kinds below), and a byte of flags for each tile:
# 1 falling, 2 moved this tick, bits 2-3 which way it moved (1 down, 2 left, 3 right),
# which the drawing uses to slide things smoothly between ticks
import random
from array import array

EMPTY, DIRT, WALL, STEEL, BOULDER, GEM, DOOR, EXIT, DIGGER, GLOW, HUNTER, MOSS = range(12)
BOOM = 12  # 12-15: an explosion's four stages, leaving nothing
SPARK = 16  # 16-19: a glowmite's burst, leaving gems
KINDS = 20
UP, RIGHT, DOWN, LEFT = 0, 1, 2, 3
SIZES = {"small": (30, 18), "normal": (40, 22), "large": (52, 28)}
EV = array("i", [0] * 80)  # what the falling did this tick: count, then kind, tile for each
MOSS_OUT = array("i", [0, 0])


class Rng:
    # a repeatable random sequence (the built-in one, seeded), so a cave can be made again
    # after a death
    def __init__(self, seed):
        random.seed(seed)

    def random(self):
        return random.random()

    def below(self, n):
        return random.randrange(n)


class State:
    # everything that changes in a cave: the copy the pilot plays ahead with is one of these
    def __init__(self, W, H, blank=False):
        self.W, self.H = W, H
        self.off = (-W, 1, W, -1)
        if not blank:
            self.g = bytearray(W * H)
            self.f = bytearray(W * H)
        self.px = self.py = 1
        self.lx = self.ly = 1  # where the digger was before this tick
        self.face = RIGHT
        self.walked = False
        self.alive = True
        self.cause = None
        self.mons = []  # [kind, x, y, heading, wait, last x, last y]
        self.boom = []  # [tile, stage, leaves gems]
        self.got = 0
        self.quota = 0
        self.out = False  # into the exit
        self.exit = 0  # the exit's tile
        self.crushed = 0  # creatures crushed (for the pilot's plans)
        self.pace = 2  # hunters: ticks a step (3: alternately one and two)

    def copy(self):
        c = State(self.W, self.H, True)
        c.g = bytearray(self.g)
        c.f = bytearray(self.f)
        c.px, c.py, c.face = self.px, self.py, self.face
        c.alive, c.cause = self.alive, self.cause
        c.mons = [m[:] for m in self.mons]
        c.boom = [b[:] for b in self.boom]
        c.got, c.quota, c.out, c.exit, c.crushed = self.got, self.quota, self.out, self.exit, self.crushed
        c.pace = self.pace
        return c


# ------------------------------------------------------------------ the tick, in viper
@micropython.viper
def unflag(f: ptr8, n: int):
    # a new tick: only "falling" carries over
    i = 0
    while i < n:
        f[i] = f[i] & 1
        i += 1


@micropython.viper
def fall(g: ptr8, f: ptr8, W: int, H: int, ev: ptr32):
    # boulders (4) and gems (5) fall into empty space (0), and roll off boulders, gems and
    # walls (2) when the way down to one side is clear. one falling onto the digger (8),
    # a glowmite (9) or a hunter (10) is noted in ev, and so is each landing (100 + kind)
    ne = 0
    i = W
    end = W * H - W
    while i < end:
        t = g[i]
        if (t == 4 or t == 5) and (f[i] & 2) == 0:
            b = i + W
            tb = g[b]
            falling = f[i] & 1
            if tb == 0:
                g[b] = t
                g[i] = 0
                f[i] = 0
                f[b] = 7
            elif falling and (tb == 8 or tb == 9 or tb == 10):
                f[i] = 0
                if ne < 38:
                    ev[1 + ne * 2] = tb
                    ev[2 + ne * 2] = b
                    ne += 1
            elif (tb == 2 or tb == 4 or tb == 5) and (f[b] & 1) == 0 and g[i - 1] == 0 and g[b - 1] == 0:
                g[i - 1] = t
                g[i] = 0
                f[i] = 0
                f[i - 1] = 11
            elif (tb == 2 or tb == 4 or tb == 5) and (f[b] & 1) == 0 and g[i + 1] == 0 and g[b + 1] == 0:
                g[i + 1] = t
                g[i] = 0
                f[i] = 0
                f[i + 1] = 15
            elif falling:
                f[i] = 0
                if ne < 38:
                    ev[1 + ne * 2] = 100 + t
                    ev[2 + ne * 2] = i
                    ne += 1
        i += 1
    ev[0] = ne


@micropython.viper
def moss(g: ptr8, f: ptr8, W: int, H: int, r: ptr32, out: ptr32):
    # crystal moss (11) creeps into empty space (0). r: the random state and
    # the chance (out of 65536) each moss tile with room grows this tick. out: how many
    # moss tiles there are, and how many have room
    seed = r[0]
    chance = r[1]
    total = 0
    free = 0
    i = W
    end = W * H - W
    while i < end:
        if g[i] == 11 and (f[i] & 2) == 0:
            total += 1
            if g[i - 1] == 0 or g[i + 1] == 0 or g[i - W] == 0 or g[i + W] == 0:
                free += 1
                seed = (seed * 25173 + 13849) & 65535
                if seed < chance:
                    seed = (seed * 25173 + 13849) & 65535
                    d = seed >> 14
                    j = i - W
                    if d == 1:
                        j = i + 1
                    elif d == 2:
                        j = i + W
                    elif d == 3:
                        j = i - 1
                    if g[j] == 0:
                        g[j] = 11
                        f[j] = 2
        i += 1
    r[0] = seed
    out[0] = total
    out[1] = free


@micropython.viper
def swap(g: ptr8, n: int, a: int, b: int):
    # every tile of kind a becomes kind b
    i = 0
    while i < n:
        if g[i] == a:
            g[i] = b
        i += 1


# ------------------------------------------------------------------ one tick
def step(s, move, fx):
    # one tick of the cave: the digger's move (or None), things falling, creatures,
    # explosions. fx (a list, or None when the pilot is only thinking) gets what happened
    W = s.W
    g = s.g
    f = s.f
    unflag(f, W * s.H)
    s.lx, s.ly = s.px, s.py
    s.walked = False
    burn(s)
    for m in s.mons:
        m[5], m[6] = m[1], m[2]
    if s.alive and move is not None:
        dig(s, move, fx)
    ev = EV
    fall(g, f, W, s.H, ev)
    for k in range(ev[0]):
        kind = ev[1 + k * 2]
        c = ev[2 + k * 2]
        if kind == DIGGER:
            blow(s, c, False, "crushed", fx)
        elif kind == GLOW:
            s.crushed += 1
            blow(s, c, True, "blast", fx)
        elif kind == HUNTER:
            s.crushed += 1
            blow(s, c, False, "blast", fx)
        elif fx is not None:
            fx.append(("land", c, kind - 100))
    live = []
    for m in s.mons:
        i = m[2] * W + m[1]
        if g[i] != m[0]:
            continue  # caught in an explosion
        if m[0] == GLOW:
            glow(s, m)
            j = m[2] * W + m[1]
            if g[j - 1] == MOSS or g[j + 1] == MOSS or g[j - W] == MOSS or g[j + W] == MOSS:
                blow(s, j, True, "blast", fx)  # moss makes them burst
                continue
        else:
            hunt(s, m)
        live.append(m)
    s.mons = live
    if s.alive:
        for m in s.mons:
            if abs(m[1] - s.px) + abs(m[2] - s.py) == 1 and g[m[2] * W + m[1]] == m[0]:
                blow(s, s.py * W + s.px, False, "hunter" if m[0] == HUNTER else "glowmite", fx)
                break
    s.mons = [m for m in s.mons if g[m[2] * W + m[1]] == m[0]]
    if g[s.exit] == DOOR and s.got >= s.quota:
        g[s.exit] = EXIT
        if fx is not None:
            fx.append(("open", s.exit, 0))


def dig(s, d, fx):
    # the digger moves one tile: through dirt and empty space, picking up gems, pushing a
    # boulder that has room beyond it, into the open exit
    W = s.W
    g = s.g
    i = s.py * W + s.px
    j = i + s.off[d]
    t = g[j]
    if d == LEFT or d == RIGHT:
        s.face = d
    if t == EMPTY or t == DIRT or t == GEM or t == EXIT:
        if fx is not None:
            if t == DIRT:
                fx.append(("dig", j, d))
            elif t == GEM:
                fx.append(("gem", j, 0))
        if t == GEM:
            s.got += 1
        elif t == EXIT:
            s.out = True
        g[i] = EMPTY
        if t != EXIT:  # into the exit, it stays drawn behind the digger
            g[j] = DIGGER
        s.f[j] = 0
        s.px, s.py = j % W, j // W
        s.walked = True
    elif t == BOULDER and (d == LEFT or d == RIGHT):
        k = j + s.off[d]
        if g[k] == EMPTY and (s.f[j] & 1) == 0:
            g[k] = BOULDER
            s.f[k] = 2 | ((2 if d == LEFT else 3) << 2)
            g[j] = DIGGER
            g[i] = EMPTY
            s.f[j] = 0
            s.px, s.py = j % W, j // W
            s.walked = True
            if fx is not None:
                fx.append(("push", k, d))
    elif t == GLOW or t == HUNTER:
        blow(s, i, False, "hunter" if t == HUNTER else "glowmite", fx)


def glow(s, m):
    # glowmites follow the walls: left if they can, else straight on, else turn right
    W = s.W
    g = s.g
    off = s.off
    i = m[2] * W + m[1]
    d = m[3]
    left = (d + 3) & 3
    j = i + off[left]
    if g[j] == EMPTY:
        d = left
    else:
        j = i + off[d]
        if g[j] != EMPTY:
            m[3] = (d + 1) & 3
            return
    g[i] = EMPTY
    g[j] = GLOW
    m[1], m[2], m[3] = j % W, j // W, d


def hunt(s, m):
    # hunters go for the digger through empty space, a step every other tick, choosing
    # whichever way brings them closest (and not doubling back if they can help it)
    m[4] -= 1
    if m[4] > 0:
        return
    m[4] = 1 if s.pace == 1 or (s.pace == 3 and m[3] & 1) else 2
    W = s.W
    g = s.g
    i = m[2] * W + m[1]
    tx, ty = (s.px, s.py) if s.alive else (m[1], m[2])
    best = None
    for d in range(4):
        j = i + s.off[d]
        if g[j] != EMPTY:
            continue
        sc = abs(j % W - tx) + abs(j // W - ty) + (0.6 if d == (m[3] + 2) & 3 else 0.0)
        if best is None or sc < best[0]:
            best = (sc, d, j)
    if best is not None:
        g[i] = EMPTY
        g[best[2]] = HUNTER
        m[1], m[2], m[3] = best[2] % W, best[2] // W, best[1]


def blow(s, centre, gems, why, fx):
    # an explosion over the 3x3 tiles round centre (not steel or the exit). creatures in it
    # explode too; a glowmite's explosion leaves gems
    W = s.W
    g = s.g
    todo = [(centre, gems)]
    while todo:
        c, gm = todo.pop()
        if fx is not None:
            fx.append(("boom", c, 1 if gm else 0))
        for k in (c - W - 1, c - W, c - W + 1, c - 1, c, c + 1, c + W - 1, c + W, c + W + 1):
            t = g[k]
            if t == STEEL or t == DOOR or t == EXIT or t >= BOOM:
                continue
            if t == DIGGER:
                if s.alive:
                    s.alive = False
                    s.cause = why
            elif t == GLOW and k != c:
                todo.append((k, True))
            elif t == HUNTER and k != c:
                todo.append((k, False))
            g[k] = SPARK if gm else BOOM
            s.f[k] = 0
            s.boom.append([k, 0, gm])


def burn(s):
    # explosions go through their stages, then leave nothing (or gems)
    if not s.boom:
        return
    g = s.g
    keep = []
    for b in s.boom:
        b[1] += 1
        if b[1] >= 4:
            g[b[0]] = GEM if b[2] else EMPTY
        else:
            g[b[0]] = (SPARK if b[2] else BOOM) + b[1]
            keep.append(b)
    s.boom = keep


def grow(s, rnd, fx):
    # the moss creeps on; boxed in, it turns to gems; grown too big, to boulders
    moss(s.g, s.f, s.W, s.H, rnd, MOSS_OUT)
    total, free = MOSS_OUT[0], MOSS_OUT[1]
    if total == 0:
        return 0
    if free == 0:
        swap(s.g, s.W * s.H, MOSS, GEM)
        if fx is not None:
            fx.append(("moss", 0, 1))
        return 0
    if total > s.W * s.H // 12:
        swap(s.g, s.W * s.H, MOSS, BOULDER)
        if fx is not None:
            fx.append(("moss", 0, 0))
        return 0
    return total


# ------------------------------------------------------------------ making a cave
def generate(level, size, seed):
    # a cave all at once (the tools, and after a crash)
    for made in making(level, size, seed):
        pass
    return made


def making(level, size, seed):
    # a cave a little at a time, so no frame takes long: yields None while it works, then
    # (state, info). a cave the digger can't finish is thrown away and made again
    W, H = SIZES.get(size, SIZES["normal"])
    made = None
    for attempt in range(16):
        for made in make(level, W, H, seed + attempt * 7777):
            if made is None:
                yield None
        if made[1] is not None:
            break
        yield None
    random.seed(seed * 31 + 17)  # and on from here differently each cave
    if made[1] is None:
        st = made[0]
        made = (st, {"quota": max(1, st.quota), "time": 2400, "moss": False})
    yield made


def make(level, W, H, seed):
    rng = Rng(seed)
    s = State(W, H)
    g = s.g
    n = W * H
    lv = min(level, 20)
    swap(g, n, EMPTY, DIRT)
    pb = 0.085 + 0.006 * lv  # boulders
    pg = 0.05  # gems
    pe = 0.04 + 0.004 * lv  # empty pockets
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            r = rng.random()
            if r < pb:
                g[y * W + x] = BOULDER
            elif r < pb + pg:
                g[y * W + x] = GEM
            elif r < pb + pg + pe:
                g[y * W + x] = EMPTY
        if y % 5 == 0:
            yield None
    # rock walls, mostly across
    for _ in range(n // 75):
        x, y = 1 + rng.below(W - 2), 2 + rng.below(H - 3)
        length = 3 + rng.below(7)
        across = rng.random() < 0.75
        for k in range(length):
            xx, yy = (x + k, y) if across else (x, y + k)
            if 0 < xx < W - 1 and 0 < yy < H - 1:
                g[yy * W + xx] = WALL
    yield None
    # caverns
    for _ in range(2 + lv // 3):
        w, h = 3 + rng.below(5), 2 + rng.below(2)
        x, y = 1 + rng.below(W - w - 1), 1 + rng.below(H - h - 1)
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                g[yy * W + xx] = EMPTY
    # a few steel blocks inside
    for _ in range(lv // 2):
        x, y = 2 + rng.below(W - 4), 2 + rng.below(H - 4)
        g[y * W + x] = STEEL
    # the edge
    for x in range(W):
        g[x] = STEEL
        g[(H - 1) * W + x] = STEEL
    for y in range(H):
        g[y * W] = STEEL
        g[y * W + W - 1] = STEEL
    # the start, top left, with solid ground round it
    sx, sy = 2 + rng.below(3), 2 + rng.below(3)
    for yy in range(sy - 1, sy + 2):
        for xx in range(sx - 1, sx + 2):
            if 0 < xx < W - 1 and 0 < yy < H - 1:
                g[yy * W + xx] = DIRT
    # the exit, far over on the right
    ex, ey = W - 3 - rng.below(max(1, W // 5)), 2 + rng.below(H - 4)
    for yy in range(ey - 1, ey + 2):
        for xx in range(ex - 1, ex + 2):
            if 0 < xx < W - 1 and 0 < yy < H - 1:
                g[yy * W + xx] = DIRT
    s.exit = ey * W + ex
    g[s.exit] = DOOR
    yield None
    # creatures, each in its own little tunnel, away from the start
    glows = min(6, 1 + lv // 2)
    hunters = 0 if lv < 3 else min(5, 1 + (lv - 3) // 3)
    for kind, count in ((GLOW, glows), (HUNTER, hunters)):
        for _ in range(count):
            for tries in range(30):
                length = 4 + rng.below(4) if kind == GLOW else 2
                x, y = 2 + rng.below(W - 4 - length), 3 + rng.below(H - 6)
                if abs(x - sx) + abs(y - sy) < 14 or abs(x - ex) + abs(y - ey) < 4:
                    continue
                ok = True
                for xx in range(x - 1, x + length + 1):
                    for yy in (y - 1, y, y + 1):
                        if g[yy * W + xx] in (STEEL, DOOR, GLOW, HUNTER):
                            ok = False
                if not ok:
                    continue
                for xx in range(x, x + length):
                    g[y * W + xx] = EMPTY
                    if kind == GLOW:
                        g[(y - 1) * W + xx] = WALL  # a roof, so they aren't crushed straight away
                        if g[(y + 1) * W + xx] in (EMPTY, GEM, BOULDER):
                            g[(y + 1) * W + xx] = DIRT
                    elif g[(y - 1) * W + xx] in (BOULDER, GEM):
                        g[(y - 1) * W + xx] = DIRT
                g[y * W + x] = kind
                s.mons.append([kind, x, y, LEFT if kind == GLOW else UP, 2, x, y])
                break
            yield None
    # crystal moss in the deeper caves
    has_moss = lv >= 4 and rng.random() < 0.6
    if has_moss:
        # in a cavern, or a new one
        best = None
        for tries in range(40):
            x, y = 3 + rng.below(W - 6), 3 + rng.below(H - 6)
            if abs(x - sx) + abs(y - sy) < 12 or g[y * W + x] != EMPTY:
                continue
            room = 0
            for yy in (y - 1, y, y + 1):
                for xx in (x - 1, x, x + 1):
                    if g[yy * W + xx] == EMPTY:
                        room += 1
            if best is None or room > best[0]:
                best = (room, x, y)
        if best is None or best[0] < 4:
            x, y = W // 2 + rng.below(W // 3), 3 + rng.below(H - 7)
            for yy in range(y, y + 3):
                for xx in range(x - 2, x + 2):
                    if g[yy * W + xx] not in (STEEL, DOOR, GLOW, HUNTER):
                        g[yy * W + xx] = EMPTY
            best = (9, x, y)
        g[best[2] * W + best[1]] = MOSS
    yield None
    # let everything loose settle
    ev = EV
    for k in range(50):
        unflag(s.f, n)
        fall(g, s.f, W, H, ev)
        if k % 10 == 9:
            yield None
    s.f = bytearray(n)
    s.mons = [m for m in s.mons if g[m[2] * W + m[1]] == m[0]]
    start = sy * W + sx
    g[start] = DIGGER
    if g[start - W] in (BOULDER, GEM):
        g[start - W] = DIRT
    s.px, s.py = sx, sy
    s.lx, s.ly = sx, sy
    # how many gems can be reached, and the exit?
    seen = bytearray(n)
    stack = [start]
    seen[start] = 1
    gems = 0
    reach_exit = False
    steps = 0
    while stack:
        steps += 1
        if steps % 120 == 0:
            yield None
        c = stack.pop()
        for k in (c - W, c + 1, c + W, c - 1):
            if seen[k]:
                continue
            t = g[k]
            if t == DOOR:
                reach_exit = True
            if t in (EMPTY, DIRT, GEM, MOSS):
                seen[k] = 1
                if t == GEM:
                    gems += 1
                stack.append(k)
    s.quota = max(6, int(gems * min(0.75, 0.42 + 0.025 * lv)))
    if not reach_exit or gems < 10:
        yield s, None
        return
    time = int((s.quota * 14 + 160) * (1.8 - 0.03 * min(lv, 14)))
    s.pace = 2 if lv < 8 else 3  # hunters: ticks a step (3: alternately one and two)
    yield s, {"quota": s.quota, "time": time, "moss": has_moss}
