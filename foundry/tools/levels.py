"""Compiles the level maps in levels/*.txt into foundry/data/lvN.bin for the board:
the grid, the things on it, light baked onto every corner of every face (glow from the
molten metal, furnaces, panels and the exit), and for every open cell the cells that can
be seen from it (its potentially visible set), nearest first, so the board draws only
those. Also draws a map of each level to previews/map_N.png.

    uv run --with numpy --with pillow python tools/levels.py [level numbers...]

Map key (one character a cell):
  walls   # steel   % rust   | pipes   B brick   H girder   & panel (cyan glow)
          F furnace (orange glow)   V vat
  floors  . plates   , grating   ~ molten channel (impassable, glows)
          > v < ^ conveyor pushing east, south, west, north   X exit
  doors   D plain   C cyan   M magenta   G green (need that key)
  things  @ start   s spark drone   d crusher drum   w welding arm (on a wall)
          W press-walker   + repair kit   * charge cell   c m g keys
"""
import math
import struct
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "foundry"))
import cells as C  # noqa: E402

E_DRONE, E_DRUM, E_ARM, E_WALKER = 1, 2, 3, 4
I_KIT, I_CELL, I_KEY = 10, 11, 12
WALLS = {"#": 0, "%": 1, "|": 2, "B": 3, "H": 4, "&": 5, "F": 6, "V": 7}
FLOORS = {".": (C.FLOOR, 0), ",": (C.FLOOR, 1), "~": (C.LAVA, 0), ">": (C.CONV, 0), "v": (C.CONV, 1),
          "<": (C.CONV, 2), "^": (C.CONV, 3), "D": (C.DOOR, 0), "C": (C.DOOR, 1), "M": (C.DOOR, 2),
          "G": (C.DOOR, 3), "X": (C.EXIT, 0)}
THINGS = {"s": (E_DRONE, 0), "d": (E_DRUM, 0), "w": (E_ARM, 0), "W": (E_WALKER, 0), "+": (I_KIT, 0),
          "*": (I_CELL, 0), "c": (I_KEY, 1), "m": (I_KEY, 2), "g": (I_KEY, 3)}
VIEW = 10.0  # how far the robot can see (the fog is black by then)

# light: colours of the glows and the ambient
LAVA_GLOW = np.array([255, 105, 22], float)
FURNACE_GLOW = np.array([255, 80, 18], float)
PANEL_GLOW = np.array([40, 170, 255], float)
EXIT_GLOW = np.array([60, 255, 120], float)
AMBIENT = np.array([205, 205, 222], float)
LAVA_SELF = np.array([255, 235, 205], float)


def parse(path):
    rows = [r.rstrip() for r in path.read_text().splitlines() if r.strip() and not r.startswith(";") and not r.startswith("# ")]
    w = max(len(r) for r in rows)
    h = len(rows)
    grid = bytearray(w * h)
    ents = []
    start = None
    problems = []
    for j, row in enumerate(rows):
        if len(row) != w:
            problems.append("row %d is %d wide, not %d" % (j, len(row), w))
        for i in range(w):
            ch = row[i] if i < len(row) else "#"
            if ch in WALLS:
                v = (C.SOLID << 4) | WALLS[ch]
            elif ch in FLOORS:
                k, var = FLOORS[ch]
                v = (k << 4) | var
            else:
                v = C.FLOOR << 4
                if ch == "@":
                    start = (i, j)
                elif ch in THINGS:
                    kind, param = THINGS[ch]
                    ents.append([kind, i, j, param])
                else:
                    problems.append("unknown %r at %d,%d" % (ch, i, j))
            if (i == 0 or j == 0 or i == w - 1 or j == h - 1) and (v >> 4) != C.SOLID:
                problems.append("open border cell at %d,%d" % (i, j))
            grid[j * w + i] = v
    if start is None:
        problems.append("no start")
    return w, h, grid, ents, start, problems


def at(grid, w, h, i, j):
    return C.cell(grid, w, h, i, j)


def check(w, h, grid, ents, start):
    problems = []
    doors = []
    for j in range(h):
        for i in range(w):
            v = grid[j * w + i]
            if v >> 4 == C.DOOR:
                ew = [at(grid, w, h, i + 1, j) >> 4, at(grid, w, h, i - 1, j) >> 4]
                ns = [at(grid, w, h, i, j + 1) >> 4, at(grid, w, h, i, j - 1) >> 4]
                ok_ew = C.SOLID not in ew and ns == [C.SOLID, C.SOLID]
                ok_ns = C.SOLID not in ns and ew == [C.SOLID, C.SOLID]
                if not (ok_ew or ok_ns):
                    problems.append("door at %d,%d is not in a straight corridor" % (i, j))
                doors.append((i, j))
    for e in ents:
        kind, i, j, _ = e
        if kind == E_ARM:
            best = None
            for d in range(4):
                dx, dz = C.DIRS[d]
                if at(grid, w, h, i + dx, j + dz) >> 4 == C.SOLID:
                    # the arm comes out of this wall: prefer the one facing the longest run
                    run = 0
                    x, z = i - dx, j - dz
                    while C.passable(at(grid, w, h, x, z)) and run < 12:
                        run += 1
                        x -= dx
                        z -= dz
                    if best is None or run > best[0]:
                        best = (run, d)
            if best is None:
                problems.append("arm at %d,%d has no wall" % (i, j))
            else:
                e[3] = best[1]
        elif kind == E_DRUM:
            runs = []
            for axis, (dx, dz) in enumerate(((1, 0), (0, 1))):
                n = 0
                for s in (1, -1):
                    x, z = i + dx * s, j + dz * s
                    while C.passable(at(grid, w, h, x, z)) and (at(grid, w, h, x, z) >> 4) != C.DOOR:
                        n += 1
                        x += dx * s
                        z += dz * s
                runs.append(n)
            e[3] = 0 if runs[0] >= runs[1] else 1
    if len(doors) > 14:
        problems.append("%d doors: at most 14" % len(doors))
    # can the exit be reached, collecting keys on the way?
    keys = {e[3]: (e[1], e[2]) for e in ents if e[0] == I_KEY}
    held = set()
    while True:
        seen = flood(w, h, grid, start, held)
        got = {k for k, p in keys.items() if p in seen} - held
        if not got:
            break
        held |= got
    exits = [(i, j) for j in range(h) for i in range(w) if grid[j * w + i] >> 4 == C.EXIT]
    if not exits:
        problems.append("no exit")
    elif not any(p in seen for p in exits):
        problems.append("the exit can't be reached (keys held: %s)" % sorted(held))
    for e in ents:
        if (e[1], e[2]) not in seen:
            problems.append("thing %d at %d,%d can't be reached" % (e[0], e[1], e[2]))
    return problems, doors


def flood(w, h, grid, start, held):
    seen = {start}
    q = deque([start])
    while q:
        i, j = q.popleft()
        for dx, dz in C.DIRS:
            x, z = i + dx, j + dz
            v = at(grid, w, h, x, z)
            if (x, z) in seen or not C.passable(v):
                continue
            if v >> 4 == C.DOOR and (v & 15) and (v & 15) not in held:
                continue
            seen.add((x, z))
            q.append((x, z))
    return seen


def solid_map(w, h, grid, doors_block):
    s = np.zeros((h, w), bool)
    for j in range(h):
        for i in range(w):
            k = grid[j * w + i] >> 4
            s[j, i] = k == C.SOLID or (doors_block and k == C.DOOR)
    return s


def los(solid, x0, z0, x1, z1):
    # True if nothing solid lies between two points on the floor plan
    d = math.hypot(x1 - x0, z1 - z0)
    n = max(2, int(d / 0.04))
    t = np.linspace(0, 1, n)
    xs = np.floor(x0 + (x1 - x0) * t).astype(int)
    zs = np.floor(z0 + (z1 - z0) * t).astype(int)
    return not solid[zs, xs].any()


def light_sources(w, h, grid):
    src = []
    for j in range(h):
        for i in range(w):
            v = grid[j * w + i]
            k = v >> 4
            if k == C.LAVA:
                src.append((i + 0.5, 0.3, j + 0.5, LAVA_GLOW, 1.0))
            elif k == C.EXIT:
                src.append((i + 0.5, 0.25, j + 0.5, EXIT_GLOW, 0.8))
            elif k == C.SOLID and (v & 7) in (5, 6):
                glow, power = (PANEL_GLOW, 0.4) if (v & 7) == 5 else (FURNACE_GLOW, 1.3)
                for dx, dz in C.DIRS:
                    n = at(grid, w, h, i + dx, j + dz)
                    if C.is_open(n):
                        src.append((i + 0.5 + dx * 0.62, 0.55, j + 0.5 + dz * 0.62, glow, power))
    return src


def light_at(p, n, sources, solid, emissive=False):
    # (ambient rgb, glow rgb) at point p on a surface facing n
    y = p[1]
    amb = AMBIENT * min(1.0, 1.08 - 0.72 * min(1.0, max(0.0, y / C.WALL_H)))
    if emissive:
        return LAVA_SELF.copy(), np.zeros(3)
    glow = np.zeros(3)
    q = p + n * 0.04 if n is not None else p
    for sx, sy, sz, col, power in sources:
        L = np.array([sx, sy, sz]) - p
        d2 = float(L @ L)
        if d2 > 36:
            continue
        d = math.sqrt(d2)
        L = L / max(d, 1e-6)
        k = 0.2 + 0.8 * max(0.0, float(n @ L)) if n is not None else 0.8
        att = power / (1.0 + 1.1 * d2)
        if att < 0.01:
            continue
        if not los(SOLID_FOR_LIGHT, q[0], q[2], sx, sz):
            continue
        glow += col * k * att
    return amb, glow


def bake(w, h, grid, sources):
    # light for every corner of every face, in the order the board builds them
    rows = []
    cell_rows = []
    opens = [j * w + i for j in range(h) for i in range(w) if C.is_open(grid[j * w + i])]
    for ci in opens:
        i, j = ci % w, ci // w
        lava = grid[ci] >> 4 == C.LAVA
        for f, (tile, rot, cs) in enumerate(C.faces(grid, w, h, i, j)):
            pts = np.array(cs, float).reshape(4, 3)
            nrm = np.cross(pts[1] - pts[0], pts[3] - pts[0])
            nrm /= np.linalg.norm(nrm)
            centre = pts.mean(0)
            for p in pts:
                q = p + (centre - p) * 0.06
                rows.append(light_at(q, nrm, sources, None, emissive=(lava and f == 0)))
        cell_rows.append(light_at(np.array([i + 0.5, 0.5, j + 0.5]), None, sources, None))
    return opens, rows, cell_rows


def quantise(vecs, n=255, iters=25, seed=1):
    # k-means: a palette of n (ambient, glow) pairs, and each vector's entry
    x = np.array(vecs, float)
    uniq = np.unique(np.round(x), axis=0)
    if len(uniq) <= n:
        pal = uniq
    else:
        rng = np.random.default_rng(seed)
        pal = uniq[rng.choice(len(uniq), n, replace=False)]
        for _ in range(iters):
            d = ((x[:, None, :] - pal[None, :, :]) ** 2).sum(2)
            lab = d.argmin(1)
            for k in range(len(pal)):
                m = lab == k
                if m.any():
                    pal[k] = x[m].mean(0)
    d = ((x[:, None, :] - pal[None, :, :]) ** 2).sum(2)
    lab = d.argmin(1)
    return np.clip(np.round(pal), 0, 255).astype(np.uint8), lab.astype(np.uint8)


def pvs(w, h, grid, opens):
    # for every open cell: the set of open cells that can be seen from somewhere in it
    # (doors count as see-through, since they open), within VIEW
    solid = solid_map(w, h, grid, False)
    index = {ci: k for k, ci in enumerate(opens)}
    angles = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    dirs = np.stack([np.cos(angles), np.sin(angles)], 1)
    offs = [0.06, 0.3, 0.5, 0.7, 0.94]
    steps = np.arange(0.0, VIEW + 0.5, 0.03)
    sidx = np.arange(len(steps))[None, :]
    out = []
    for ci in opens:
        i, j = ci % w, ci // w
        found = []
        for ox in offs:
            for oz in offs:
                px = i + ox + dirs[:, 0][:, None] * steps[None, :]
                pz = j + oz + dirs[:, 1][:, None] * steps[None, :]
                xi = np.clip(np.floor(px).astype(int), 0, w - 1)
                zi = np.clip(np.floor(pz).astype(int), 0, h - 1)
                blocked = solid[zi, xi]
                first = np.where(blocked.any(1), blocked.argmax(1), blocked.shape[1])
                valid = sidx < first[:, None]
                found.append(np.unique((zi * w + xi)[valid]))
        cells = set(int(c) for c in np.unique(np.concatenate(found)))
        # the cell itself and its neighbours always (the camera can stand near an edge)
        cells.add(ci)
        for dx, dz in C.DIRS:
            cells.add((j + dz) * w + (i + dx))
        out.append({index[c] for c in cells if c in index})
    return out


def clusters(w, h, grid, opens, vis):
    # the sets merged over 2 x 2 blocks of cells, as bitsets over the open cells: one for
    # every block, row by row (cw = ceil(w / 2) blocks a row)
    cw, ch = (w + 1) // 2, (h + 1) // 2
    nbytes = (len(opens) + 7) // 8
    bits = bytearray(cw * ch * nbytes)
    sizes = []
    for k, ci in enumerate(opens):
        i, j = ci % w, ci // w
        b = (j // 2) * cw + i // 2
        for o in vis[k]:
            bits[b * nbytes + (o >> 3)] |= 1 << (o & 7)
    for b in range(cw * ch):
        sizes.append(sum(bin(x).count("1") for x in bits[b * nbytes:(b + 1) * nbytes]))
    return bits, nbytes, [s for s in sizes if s]


def draw_map(path, w, h, grid, ents, start):
    colours = {C.SOLID: (60, 60, 70), C.FLOOR: (20, 20, 24), C.LAVA: (255, 110, 20), C.CONV: (90, 80, 40),
               C.DOOR: (200, 200, 200), C.EXIT: (60, 255, 120)}
    keycol = {0: (200, 200, 200), 1: (0, 230, 255), 2: (255, 40, 220), 3: (60, 255, 60)}
    im = np.zeros((h, w, 3), np.uint8)
    for j in range(h):
        for i in range(w):
            v = grid[j * w + i]
            im[j, i] = keycol[v & 3] if v >> 4 == C.DOOR else colours[v >> 4]
            if v >> 4 == C.SOLID and (v & 7) == 6:
                im[j, i] = (160, 50, 10)
    entcol = {E_DRONE: (80, 160, 255), E_DRUM: (255, 200, 0), E_ARM: (255, 120, 120), E_WALKER: (255, 0, 0),
              I_KIT: (255, 255, 255), I_CELL: (120, 120, 255)}
    for kind, i, j, p in ents:
        im[j, i] = keycol[p] if kind == I_KEY else entcol[kind]
    im[start[1], start[0]] = (255, 255, 0)
    Image.fromarray(im).resize((w * 8, h * 8), Image.NEAREST).save(path)


def compile_level(path, out):
    global SOLID_FOR_LIGHT
    w, h, grid, ents, start, problems = parse(path)
    more, doors = check(w, h, grid, ents, start) if not problems else ([], [])
    problems += more
    if problems:
        print("%s: PROBLEMS" % path.name)
        for p in problems:
            print("   ", p)
        return False
    SOLID_FOR_LIGHT = solid_map(w, h, grid, True)
    sources = light_sources(w, h, grid)
    opens, rows, cell_rows = bake(w, h, grid, sources)
    vecs = [np.concatenate(r) for r in rows] + [np.concatenate(r) for r in cell_rows]
    pal, lab = quantise(vecs)
    light = lab[:len(rows)]
    cell_light = lab[len(rows):]
    vis = pvs(w, h, grid, opens)
    bits, nbytes, sizes = clusters(w, h, grid, opens, vis)
    # facing at the start: towards the longest open run
    best = (-1, 0)
    for d, (dx, dz) in enumerate(C.DIRS):
        n, x, z = 0, start[0] + dx, start[1] + dz
        while C.passable(at(grid, w, h, x, z)):
            n += 1
            x += dx
            z += dz
        best = max(best, (n, -d))
    sdir = -best[1]
    blob = bytearray()
    header = struct.pack("<4s8B2H2I", b"FDY1", w, h, start[0], start[1], sdir, len(ents), len(pal) % 256,
                         len(doors), len(opens), nbytes, len(bits), len(light))
    blob += header

    def pad():
        while len(blob) % 4:
            blob.append(0)
    blob += grid
    pad()
    for e in ents:
        blob += bytes(e)
    pad()
    for i, j in doors:
        blob += bytes((i, j))
    pad()
    blob += pal.tobytes()
    pad()
    blob += bytes(cell_light)
    pad()
    blob += bytes(light)
    pad()
    blob += bits
    out.write_bytes(bytes(blob))
    print("%s: %dx%d, %d open cells, %d faces, %d doors, %d things, palette %d, view sets avg %.0f max %d, "
          "%d bytes" % (path.name, w, h, len(opens), len(rows) // 4, len(doors), len(ents), len(pal),
                        sum(sizes) / len(sizes), max(sizes), len(blob)))
    draw_map(ROOT / "previews" / ("map_" + out.stem + ".png"), w, h, grid, ents, start)
    return True


SOLID_FOR_LIGHT = None
if __name__ == "__main__":
    want = set(sys.argv[1:])
    (ROOT / "previews").mkdir(exist_ok=True)
    srcs = sorted((ROOT / "levels").glob("*.txt"))
    ok = True
    for n, src in enumerate(srcs, 1):
        num = src.name.split("_")[0]
        if want and num not in want:
            continue
        ok &= compile_level(src, ROOT / "foundry" / "data" / ("lv%s.bin" % num))
    sys.exit(0 if ok else 1)
