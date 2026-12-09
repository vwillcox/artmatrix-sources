"""Works out how to build each digit from falling pieces, and writes stack_clock/font.py.

Each digit is a 6x10 block shape. A tiling cuts it into pieces of 3 to 5 blocks (mostly 4,
the odd 2 when nothing else fits), in an order where every piece can fall straight down
into place without passing through one already there, and lands on the floor or on
another piece (or wedges against the side of one). Several different tilings are kept for each digit, so the same digit is
built differently each time. PC only.

    python3 tools/tile.py [tilings per digit] [seed]
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEEP = int(sys.argv[1]) if len(sys.argv) > 1 else 6
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
W, H = 6, 10

GLYPHS = {
    "0": ["######", "######", "##..##", "##..##", "##..##", "##..##", "##..##", "##..##", "######", "######"],
    "1": [".###..", "####..", "..##..", "..##..", "..##..", "..##..", "..##..", "..##..", "######", "######"],
    "2": ["######", "######", "....##", "....##", "######", "######", "##....", "##....", "######", "######"],
    "3": ["######", "######", "....##", "....##", ".#####", ".#####", "....##", "....##", "######", "######"],
    "4": ["##..##", "##..##", "##..##", "##..##", "######", "######", "....##", "....##", "....##", "....##"],
    "5": ["######", "######", "##....", "##....", "######", "######", "....##", "....##", "######", "######"],
    "6": ["######", "######", "##....", "##....", "######", "######", "##..##", "##..##", "######", "######"],
    "7": ["######", "######", "....##", "....##", "....##", "....##", "....##", "....##", "....##", "....##"],
    "8": ["######", "######", "##..##", "##..##", "######", "######", "##..##", "##..##", "######", "######"],
    "9": ["######", "######", "##..##", "##..##", "######", "######", "....##", "....##", "######", "######"],
    "-": ["......", "......", "......", "......", ".####.", ".####.", "......", "......", "......", "......"],
}

BASE = {
    "I3": [(0, 0), (1, 0), (2, 0)],
    "V3": [(0, 0), (1, 0), (0, 1)],
    "I4": [(0, 0), (1, 0), (2, 0), (3, 0)],
    "O4": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "T4": [(0, 0), (1, 0), (2, 0), (1, 1)],
    "S4": [(1, 0), (2, 0), (0, 1), (1, 1)],
    "Z4": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "L4": [(0, 0), (0, 1), (0, 2), (1, 2)],
    "J4": [(1, 0), (1, 1), (1, 2), (0, 2)],
    "P5": [(0, 0), (1, 0), (0, 1), (1, 1), (0, 2)],
    "D2": [(0, 0), (1, 0)],
}
COST = {"I3": 2, "V3": 2, "D2": 9, "P5": 1}  # everything else 0: four-block pieces are best


def orientations(cells):
    out = set()
    pts = cells
    for _ in range(4):
        pts = [(-y, x) for x, y in pts]
        for flip in (False, True):
            q = [(-x, y) for x, y in pts] if flip else pts
            mx = min(x for x, y in q)
            my = min(y for x, y in q)
            out.add(tuple(sorted((x - mx, y - my) for x, y in q)))
    return out


SHAPES = []
for name, cells in BASE.items():
    for o in orientations(cells):
        # anchor: the first cell in reading order (row, then column)
        first = min(o, key=lambda c: (c[1], c[0]))
        SHAPES.append((name, [(x - first[0], y - first[1]) for x, y in o]))


def cells_of(glyph):
    return {(x, y) for y, row in enumerate(glyph) for x, ch in enumerate(row) if ch == "#"}


def tile(cells, budget):
    # random-order exact cover: the first empty cell in reading order, every piece that covers it
    left = set(cells)
    pieces = []
    steps = [0]

    def go():
        steps[0] += 1
        if steps[0] > budget:
            return False
        if not left:
            return True
        x0, y0 = min(left, key=lambda c: (c[1], c[0]))
        opts = SHAPES[:]
        random.shuffle(opts)
        opts.sort(key=lambda s: COST.get(s[0], 0) + random.random() * 1.5)
        for name, shape in opts:
            cov = [(x0 + dx, y0 + dy) for dx, dy in shape]
            if all(c in left for c in cov):
                for c in cov:
                    left.discard(c)
                pieces.append((name, cov))
                if go():
                    return True
                pieces.pop()
                for c in cov:
                    left.add(c)
        return False

    return pieces if go() else None


def order(pieces, floor=H - 1):
    # an order to drop them in: each falls straight down past nothing already placed, and
    # lands on the floor or on a placed piece (or wedges against one's side). lowest first where there's a choice
    placed = set()
    done = []
    rest = list(range(len(pieces)))

    def ok(i):
        cov = pieces[i][1]
        cols = {}
        for x, y in cov:
            cols[x] = min(cols.get(x, 99), y)
        for x, top in cols.items():
            if any(px == x and py < top for (px, py) in placed):
                return False
        if any(y == floor or (x, y + 1) in placed for x, y in cov):
            return True
        # or wedged against the side of a placed piece
        return any((x - 1, y) in placed or (x + 1, y) in placed for x, y in cov)

    def go():
        if not rest:
            return True
        cands = [i for i in rest if ok(i)]
        cands.sort(key=lambda i: (-max(y for x, y in pieces[i][1]), random.random()))
        for i in cands[:3]:
            rest.remove(i)
            done.append(i)
            placed.update(pieces[i][1])
            if go():
                return True
            placed.difference_update(pieces[i][1])
            done.pop()
            rest.append(i)
        return False

    return [pieces[i] for i in done] if go() else None


def main():
    out = {}
    for ch, glyph in GLYPHS.items():
        cells = cells_of(glyph)
        found = []
        seen = set()
        tries = 0
        while len(found) < KEEP and tries < 4000:
            tries += 1
            t = tile(cells, 20000)
            if t is None:
                continue
            key = tuple(sorted(tuple(sorted(c)) for _, c in t))
            if key in seen:
                continue
            seen.add(key)
            o = order(t, max(y for x, y in cells))
            if o is None:
                continue
            found.append(o)
        found.sort(key=lambda t: sum(COST.get(n, 0) for n, _ in t))
        out[ch] = found
        names = [n for n, _ in found[0]] if found else []
        print("%s: %d cells, %d tilings (tries %d), first: %d pieces %s" % (
            ch, len(cells), len(found), tries, len(names), " ".join(names)))
        if not found:
            raise SystemExit("no tiling for " + ch)
    lines = [
        "# Stack Clock's digits, made by tools/tile.py: each is a 6x10 block shape, and the ways",
        "# found to build it from falling pieces. a tiling is its pieces in the order they drop;",
        "# a piece is its blocks, each as column + 6 * row in the digit's box",
        "W, H = %d, %d" % (W, H),
        "GLYPHS = {",
    ]
    for ch, glyph in GLYPHS.items():
        lines.append("    %r: %r," % (ch, tuple(glyph)))
    lines.append("}")
    lines.append("TILINGS = {")
    for ch, tilings in out.items():
        lines.append("    %r: (" % ch)
        for t in tilings:
            lines.append("        (%s)," % ", ".join(repr(bytes(x + W * y for x, y in sorted(c, key=lambda c: (c[1], c[0])))) for _, c in t))
        lines.append("    ),")
    lines.append("}")
    (ROOT / "stack_clock" / "font.py").write_text("\n".join(lines) + "\n")
    print("wrote", ROOT / "stack_clock" / "font.py")


main()
