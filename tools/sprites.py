"""Draws Coast Road's sprites (pixel art below, turbines by code) and writes them to
coast_road/atlas.py as one bytes string of palette indices, a table of where each
sprite is and how big it is in the world, and the sprite colours. Also saves
previews/atlas.png to look at. Run it after changing any art:

    uv run --with pillow python tools/sprites.py
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# pixels a segment at the player's car (the camera's focal length / the car's depth):
# a sprite drawn there at size 1 is as wide as its art. art.py's camera must match
PXREF = 30

# index: (key, day colour, night colour or None, glows always)
PALETTE = [
    (".", (0, 0, 0), None, False),
    ("k", (14, 14, 20), None, False),
    ("w", (238, 238, 232), None, False),
    ("l", (175, 178, 186), None, False),
    ("m", (118, 120, 128), None, False),
    ("d", (58, 60, 68), None, False),
    ("r", (215, 40, 40), None, False),
    ("R", (125, 22, 26), None, False),
    ("s", (72, 82, 104), None, False),
    ("t", (172, 74, 48), None, False),
    ("c", (236, 226, 198), None, False),
    ("p", (236, 150, 165), None, False),
    ("b", (125, 170, 220), None, False),
    ("y", (238, 206, 96), None, False),
    ("o", (44, 62, 92), (255, 196, 92), False),  # windows: lit at night
    ("g", (32, 112, 62), None, False),
    ("G", (16, 62, 36), None, False),
    ("e", (74, 150, 52), None, False),
    ("E", (36, 92, 32), None, False),
    ("n", (102, 66, 36), None, False),
    ("q", (134, 124, 108), None, False),
    ("Q", (78, 72, 64), None, False),
    ("u", (92, 122, 42), None, False),
    ("f", (250, 206, 40), None, False),
    ("a", (226, 202, 142), None, False),
    ("h", (40, 168, 170), None, False),
    ("j", (240, 138, 40), None, False),
    ("v", (40, 72, 160), None, False),
    ("x", (190, 52, 42), None, False),
    ("L", (205, 205, 180), (255, 232, 150), False),  # lamps
    ("T", (160, 24, 24), (255, 46, 36), False),  # tail lights
    ("A", (236, 196, 52), None, False),
    ("M", (120, 244, 206), None, False),  # the roadster
    ("N", (42, 190, 160), None, False),
    ("O", (18, 104, 92), None, False),
    ("S", (255, 60, 150), None, True),  # its tail-light strip
    ("K", (22, 22, 26), None, False),
    ("H", (70, 46, 30), None, False),
    ("I", (232, 182, 142), None, False),
    ("1", (54, 96, 206), None, False),
    ("2", (26, 46, 122), None, False),
    ("3", (236, 200, 44), None, False),
    ("4", (150, 120, 22), None, False),
    ("5", (190, 196, 206), None, False),
    ("6", (108, 114, 126), None, False),
    ("7", (150, 32, 62), None, False),
    ("8", (82, 16, 36), None, False),
    ("V", (228, 230, 226), None, False),
    ("W", (156, 160, 164), None, False),
    ("B", (40, 150, 92), None, False),
    ("C", (20, 88, 54), None, False),
    ("X", (58, 78, 108), None, False),
    ("D", (36, 82, 182), None, False),
    ("F", (28, 122, 62), None, False),
    ("Y", (255, 248, 214), (255, 250, 230), False),  # headlights
    ("i", (48, 98, 40), None, False),
    ("J", (162, 44, 32), None, False),
    ("9", (200, 120, 40), (255, 150, 40), False),  # reflectors
    ("Z", (90, 255, 220), None, True),  # gate lights
    ("0", (104, 162, 62), None, False),
    ("P", (150, 90, 140), None, False),
    ("U", (220, 240, 250), None, False),
    ("z", (255, 240, 170), None, True),  # a lighthouse's lamp
    ("#", (140, 90, 50), None, False),
]
KEY = {k: i for i, (k, *_rest) in enumerate(PALETTE)}
assert len(PALETTE) == 64 and len(KEY) == 64
assert PALETTE[58][0] == "Z" and PALETTE[2][0] == "w" and PALETTE[3][0] == "l"


def mirror(half, odd=False):
    # a symmetric picture from its left half (odd: the middle column is the half's last)
    out = []
    for row in half:
        right = row[::-1]
        if odd:
            right = right[1:]
        out.append(row + right.translate(str.maketrans("<>", "><")))
    return out


# ------------------------------------------------------------------ the roadster
ME_REAR = mirror([
    "..............",
    ".......HHH....",
    "......HHHHH...",
    "......OHHHO...",
    "...MMMMMMMMMMM",
    "..MMNNNNNNNNNN",
    ".MNNNNNNNNNNNN",
    "KSSSSSSSSSSSSS",
    "KONNNNNNNNNNNN",
    "KKOOOOOOOOOAAA",
    "KKKOdddddddddd",
    "KKKK..........",
])
ME_FRONT = mirror([
    "..............",
    ".......HHH....",
    "......HIIIH...",
    "....XXXXXXXXXX",
    "...MXXXXXXXXXX",
    "..MMMMMMMMMMMM",
    ".MNNNNNNNNNNNN",
    "KYYYNNNNNNNNNN",
    "KONNNNNNdkdkdk",
    "KKOOOOOOOOOOOO",
    "KKKOdddddddddd",
    "KKKK..........",
])
ME_SIDE = [
    ".................HHH..........",
    "................HHHHH.........",
    "..............X.HIIH..........",
    "....MMMMMMMMMMMXOOOMMMMMMM....",
    "..MMNNNNNNNNNNNNNNNNNNNNNNNM..",
    ".SNNNNNNNNNNNNNNNNNNNNNNNNNNY.",
    ".SOOOOKKKKOOOOOOOOOOOKKKKOOOO.",
    "..OOKKKKKKKOOOOOOOOOKKKKKKKO..",
    "....KKddKK...........KKddKK...",
    ".....KKKK.............KKKK....",
]


def lean(rows, d):
    # the roadster turning: its top half shifted a pixel
    out = []
    for i, row in enumerate(rows):
        if i < len(rows) // 2:
            row = (row[-d:] + row[:-d]) if d > 0 else (row[-d:] + row[:-d])
        out.append(row)
    return out


# -------------------------------------------------------------------- traffic
HATCH = mirror([
    "....%%%%%%",
    "...%@@@@@@",
    "...%XXXXXX",
    "..%@XXXXXX",
    "..%@XXXXXX",
    ".%@@@@@@@@",
    ".TT@@@@@@@",
    ".TT@@@@@AA",
    ".%@@@@@@AA",
    ".%%%%%%%%%",
    ".mmmmmmmmm",
    ".KKK......",
])
VAN = mirror([
    "..%%%%%%%%",
    ".%VVVVVVVV",
    ".VVXXXXXVV",
    ".VVXXXXXVV",
    ".VVXXXXXVV",
    ".VVVVVVVVW",
    ".VVVVVVVVW",
    ".VVVVVVVVW",
    ".VVVVVVVVW",
    ".VVVVVVVVW",
    ".TTVVVVVVW",
    ".TTVVVVVAA",
    ".WWWWWWWWW",
    ".mmmmmmmmm",
    ".KKK......",
])
BUS = mirror([
    "...CCCCCCCCCC",
    "..CBBBBBBBBBB",
    ".CBXXXXXXXXXX",
    ".CBXXXXXXXXXX",
    ".CBXXXXXXXXXX",
    ".CBXXXXXXXXXX",
    ".CBXXXXXXXXXX",
    ".CBBBBBBBBBBB",
    ".CBBBBBBBBBBB",
    ".CBBwwwwwwwww",
    ".CBBBBBBBBBBB",
    ".CBBBBBBBBBBB",
    ".CBBBdkdkdkdk",
    ".CBBBdkdkdkdk",
    ".CBBBdkdkdkdk",
    ".CTTBBBBBBBBB",
    ".CTTBBBBBBBAA",
    ".CTTBBBBBBBAA",
    ".CCCCCCCCCCCC",
    ".mmmmmmmmmmmm",
    ".KKKK........",
])
CAMPER = mirror([
    "...cccccccc",
    "..ccccccccc",
    ".ccXXXXcccc",
    ".ccXXXXcccc",
    ".ccXXXXcccc",
    ".cccccccccc",
    ".jjjjjjjjjj",
    ".jjjjjjjKKK",
    ".jjjjjjKddd",
    ".jjjjjKdmmm",
    ".TTjjjKdmmm",
    ".TTjjjjKddd",
    ".jjjjjjjjAA",
    ".dddddddddd",
    ".mmmmmmmmmm",
    ".KKK.......",
])

# -------------------------------------------------------------------- scenery
PINE = mirror([
    "......g",
    ".....gg",
    ".....gG",
    "....ggG",
    "....gGG",
    "...ggGG",
    ".....gG",
    "....ggG",
    "...ggGG",
    "..gggGG",
    "..ggGGG",
    "....ggG",
    "...ggGG",
    "..gggGG",
    ".ggggGG",
    ".gggGGG",
    "...gggG",
    "..ggggG",
    ".gggGGG",
    "ggggGGG",
    "gggGGGG",
    "GGGGGGG",
    "......n",
    "......n",
    ".....nn",
], odd=True)
TREE = mirror([
    "......eeee",
    "....eeeeee",
    "...eeeeeee",
    "..eeeeeEEe",
    ".eeeeeeeEE",
    ".eeEeeeeee",
    "eeEEeeeeee",
    "eeeeeeeeEE",
    "eeeeeEeeEE",
    ".eeeeEEeeE",
    ".EeeeeeeeE",
    "..EEeeeEEE",
    "...EEEEEEE",
    ".....EEnnE",
    "........nn",
    "........nn",
    "........nn",
    ".......nnn",
])
BUSH = mirror([
    "...uuu",
    "..uufu",
    ".ufuuu",
    "uuuuuf",
    "uufuuu",
    "uuuuuu",
])
ROCK = [
    "....qqqq....",
    "..qqqqqqqq..",
    ".qqqqqqqQQq.",
    "qqqqqqQQQQQQ",
    "qqqqQQQQQQQQ",
    ".QQQQQQQQQQ.",
]
TUFT = [
    ".0..0.",
    "0.00.0",
    ".0000.",
    "000000",
]
HEATHER = [
    "..P.P...",
    ".PuPuPP.",
    "PuuPuuPu",
    "uuuuuuuu",
]
STACK = [
    ".....qq.......",
    "....qqqq......",
    "....qqqQ......",
    "...qqqqQQ.....",
    "...qqqqQQ.....",
    "...qqqqqQ.....",
    "..qqqqqQQQ....",
    "..qqqqqQQQ....",
    "..qqqqqqQQ....",
    "..qqqqqqQQQ...",
    ".qqqqqqqQQQ...",
    ".qqqqqqqQQQQ..",
    ".qqqqqqqqQQQ..",
    "qqqqqqqqqQQQQ.",
    "qqqqqqqqqQQQQ.",
    "UUqqqqqqqQQQUU",
    "UUUUUUUUUUUUUU",
]
POST = [
    "ww",
    "99",
    "ww",
    "ww",
    "ww",
    "ww",
    "ww",
]
LAMP = [
    ".dddd.",
    "dLLLLd",
    ".dddd.",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "...d..",
    "..ddd.",
]
LIGHTHOUSE = mirror([
    "....k",
    "...kk",
    "..kzz",
    "..kzz",
    "..kzz",
    ".kkkk",
    "..www",
    "..www",
    "..rrr",
    "..rrr",
    "..rrr",
    "..www",
    "..www",
    "..www",
    ".rrrr",
    ".rrrr",
    ".rrrr",
    ".wwww",
    ".wwww",
    ".wwww",
    ".rrrr",
    ".rrrr",
    ".rrrr",
    "wwwww",
    "wwwww",
    "wwwww",
    "ddddd",
], odd=True)


def cottage(wall):
    return [
        "...............dd.......",
        "..ssssssssssssssddsss...",
        ".ssssssssssssssssssssss.",
        "ssssssssssssssssssssssss",
        ".WWWWWWWWWWWWWWWWWWWWWW.",
        ".WooWWWWWWooWWWWWWWooWW.",
        ".WooWWWWWWooWWWWWWWooWW.",
        ".WWWWWWWWWWWWWWWWWWWWWW.",
        ".WooWWWWWWWWnnWWWWWooWW.",
        ".WooWWWWWWWWnnWWWWWooWW.",
        ".WWWWWWWWWWWnnWWWWWWWWW.",
        ".mmmmmmmmmmmmmmmmmmmmmm.",
    ] if wall is None else [r.replace("W", wall) for r in cottage(None)]


def hut(c):
    return [r.replace("@", c) for r in [
        "....tt....",
        "...tttt...",
        "..tttttt..",
        ".tttttttt.",
        "tttttttttt",
        ".@w@w@w@w.",
        ".@w@w@w@w.",
        ".@w@kk@w@.",
        ".@w@kk@w@.",
        ".@w@kk@w@.",
        ".@w@kk@w@.",
        ".dddddddd.",
    ]]


BOAT = [
    "........k.........",
    "........k.........",
    "........k.........",
    ".......kk.........",
    "........k.###.....",
    "........k.#ww#....",
    "........k.#ow#....",
    "xxxxxxxxxxxxxxxxxx",
    ".vvvvvvvvvvvvvvvvv",
    "..vvvvvvvvvvvvvvv.",
    "...vvvvvvvvvvvvv..",
    "UUUUUUUUUUUUUUUUUU",
]
YACHT = [
    ".....k......",
    ".....kw.....",
    "....wkw.....",
    "....wkww....",
    "...wwkww....",
    "...wwkwww...",
    "..wwwkwww...",
    "..wwwkwwww..",
    ".wwwwkwwww..",
    ".wwwwkwwwww.",
    "......k.....",
    "wwwwwwwwwwww",
    ".vvvvvvvvvv.",
    "UUUUUUUUUUUU",
]
HEDGE = [
    ".iiiiiiiiiiiiii.",
    "iiiEiiiiiiEiiiii",
    "iiiiiiiEiiiiiiEi",
    "iEiiiiiiiiiiiiii",
    "iiiiiEiiiiiEiiii",
]
BARN = [
    "........JJJJJJJJ........",
    "......JJJJJJJJJJJJ......",
    "....JJJJJJJJJJJJJJJJ....",
    "..JJJJJJJJJJJJJJJJJJJJ..",
    "JJJJJJJJJJJJJJJJJJJJJJJJ",
    ".JJJJJJJJJJJJJJJJJJJJJJ.",
    ".JJJJJJwwwwwwwwwwJJJJJJ.",
    ".JJJJJJwJJJJJJJJwJJJJJJ.",
    ".JoJJJJwJwJJJJwJwJJJoJJ.",
    ".JJJJJJwJJwJJwJJwJJJJJJ.",
    ".JJJJJJwJJJwwJJJwJJJJJJ.",
    ".JJJJJJwJJwJJwJJwJJJJJJ.",
    ".JJJJJJwJwJJJJwJwJJJJJJ.",
    ".JJJJJJwwwwwwwwwwJJJJJJ.",
    ".dddddddddddddddddddddd.",
]
CHEVRON = [
    "kkkkkkkkkkkkk",
    "kkwkkkwkkkwkk",
    "kkkwkkkwkkkwk",
    "kkkkwkkkwkkkw",
    "kkkwkkkwkkkwk",
    "kkwkkkwkkkwkk",
    "kkkkkkkkkkkkk",
    "......d......",
    "......d......",
    "......d......",
]


def sign(icon, colour):
    # a route sign: a board on two posts with a picture of what is that way
    board = ["w" * 22] + ["w" + colour * 20 + "w" for _ in range(12)] + ["w" * 22]
    rows = [list(r) for r in board]
    for y, line in enumerate(icon):
        for x, ch in enumerate(line):
            if ch != ".":
                rows[1 + (12 - len(icon)) // 2 + y][1 + (20 - len(line)) // 2 + x] = ch
    rows = ["".join(r) for r in rows]
    return rows + ["...d..............d..."] * 6


ICON_SEA = [
    "..ww..........",
    ".w..w....ww...",
    "w....w..w..w..",
    "......ww....ww",
    "..ww..........",
    ".w..w....ww...",
    "w....w..w..w..",
    "......ww....ww",
]
ICON_WOOD = [
    "...w.......w...",
    "..www.....www..",
    ".wwwww...wwwww.",
    "..www.....www..",
    ".wwwww...wwwww.",
    "wwwwwww.wwwwwww",
    "...w.......w...",
    "...w.......w...",
]
ICON_TOWN = [
    "....w.....",
    "...www....",
    "..wwwww...",
    ".wwwwwww..",
    "wwwwwwwww.",
    ".w.www.w..",
    ".w.w.w.w..",
    ".wwwwwww..",
]
ICON_WIND = [
    "w.......w..",
    ".w.....w...",
    "..w...w....",
    "...w.w.....",
    "....w......",
    "....w......",
    "....w......",
    "....w......",
]


def turbine(frame, frames=4):
    # a wind turbine with three blades, turned by frame (120 degrees between blades)
    w, h = 41, 58
    grid = [["."] * w for _ in range(h)]
    hx, hy = 20, 19

    def put(x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < w and 0 <= y < h:
            grid[y][x] = c

    for y in range(hy + 2, h):
        t = (y - hy) / (h - hy)
        half = 0.6 + t * 1.0
        for x in range(int(hx - half + 0.5), int(hx + half + 0.5) + 1):
            put(x, y, "w" if x <= hx else "l")
    for k in range(3):
        a = math.radians(frame * 120 / frames + k * 120 - 90)
        for i in range(0, 190):
            r = i / 10
            width = 1.4 if r < 6 else 1.0 if r < 13 else 0.6
            for s in (-width / 2, 0, width / 2):
                put(hx + math.cos(a) * r - math.sin(a) * s * 0.8, hy + math.sin(a) * r + math.cos(a) * s * 0.8,
                    "w" if r < 17 else "l")
    for dx in range(-2, 3):
        for dy in (-1, 0, 1):
            put(hx + dx + 1, hy + dy, "l")
    put(hx, hy, "m")
    put(hx + 3, hy - 1, "T")  # the red light on top
    return ["".join(r) for r in grid]


# name: (rows, size, frames, flags); size: how big in the world compared with the art
# at the player's depth. flags: 1 mirrored on the left of the road, 2 a lighthouse
SPRITES = {}


def add(name, rows, size=1.0, flags=0):
    SPRITES[name] = ([rows] if isinstance(rows[0], str) else rows, size, flags)


add("me", ME_REAR)
add("me_l", lean(ME_REAR, -1))
add("me_r", lean(ME_REAR, 1))
add("me_front", ME_FRONT)
add("me_side", ME_SIDE)
for n, (c, d) in enumerate((("1", "2"), ("3", "4"), ("5", "6"), ("7", "8"))):
    add("car%d" % n, [r.replace("@", c).replace("%", d) for r in HATCH])
add("van0", [r.replace("%", "W") for r in VAN])
add("van1", [r.replace("%", "R").replace("V", "x").replace("W", "R") for r in VAN])
add("bus", BUS)
add("camper", CAMPER)
add("pine", PINE, 2.5)
add("tree", TREE, 2.3)
add("bush", BUSH, 1.6)
add("rock", ROCK, 1.9)
add("tuft", TUFT, 1.0)
add("heather", HEATHER, 1.2)
add("stack", STACK, 4.2, 1)
add("post", POST, 1.2)
add("lamp", LAMP, 1.9, 1)
add("lighthouse", LIGHTHOUSE, 4.2, 2)
add("cottage0", cottage("c"), 2.4, 1)
add("cottage1", cottage("p"), 2.4, 1)
add("cottage2", cottage("b"), 2.4, 1)
add("cottage3", cottage("y"), 2.4, 1)
add("hut0", hut("h"), 1.8)
add("hut1", hut("j"), 1.8)
add("hut2", hut("r"), 1.8)
add("boat", BOAT, 2.1, 1)
add("yacht", YACHT, 2.3, 1)
add("hedge", HEDGE, 1.4)
add("barn", BARN, 2.8, 1)
add("chev_r", CHEVRON, 1.3)
add("chev_l", [r[::-1] for r in CHEVRON], 1.3)
add("sign_sea", sign(ICON_SEA, "D"), 1.6)
add("sign_wood", sign(ICON_WOOD, "F"), 1.6)
add("sign_town", sign(ICON_TOWN, "D"), 1.6)
add("sign_wind", sign(ICON_WIND, "F"), 1.6)
add("turbine", [turbine(f) for f in range(4)], 5.2)


def build():
    data = bytearray()
    table = [0] * 8  # sprite 0 is nothing
    ids = {}
    previews = []
    for name, (frames, size, flags) in SPRITES.items():
        ids[name] = len(table) // 8
        for rows in frames:
            w = max(len(r) for r in rows)
            h = len(rows)
            off = len(data)
            for r in rows:
                for ch in r.ljust(w, "."):
                    if ch not in KEY:
                        raise ValueError("%s: unknown colour %r" % (name, ch))
                    data.append(KEY[ch])
            ww = round(w * size * 1024 / PXREF)
            wh = round(h * size * 1024 / PXREF)
            table += [off, w, h, ww, wh, len(frames), flags, 0]
            previews.append((name, w, h, data[off:off + w * h]))
    return data, table, ids, previews


def write(data, table, ids):
    out = ROOT / "coast_road" / "atlas.py"
    colours = [c[1] for c in PALETTE]
    night = {i: c[2] for i, c in enumerate(PALETTE) if c[2]}
    glow = bytes(1 if c[3] else 0 for c in PALETTE)
    with open(out, "w") as f:
        f.write("# Coast Road's sprites, made by tools/sprites.py from its pixel art: don't edit.\n")
        f.write("# DATA: palette indices (0 see-through). TABLE: 8 ints a sprite: where it starts,\n")
        f.write("# width, height, world width and height (1024 a segment), frames, flags (1 mirrored\n")
        f.write("# on the left, 2 a lighthouse), 0. COLOURS: day rgb; NIGHT: the ones that light up\n")
        f.write("PXREF = %d\n" % PXREF)
        f.write("DATA = %r\n" % bytes(data))
        f.write("TABLE = (\n")
        for i in range(0, len(table), 8):
            f.write("    %s,\n" % ", ".join(str(v) for v in table[i:i + 8]))
        f.write(")\n")
        f.write("IDS = {\n")
        for k, v in ids.items():
            f.write("    %r: %d,\n" % (k, v))
        f.write("}\n")
        f.write("COLOURS = (%s)\n" % ", ".join("(%d, %d, %d)" % c for c in colours))
        f.write("NIGHT = {%s}\n" % ", ".join("%d: (%d, %d, %d)" % (k, *v) for k, v in night.items()))
        f.write("GLOW = %r\n" % glow)
    return out


def preview(previews):
    from PIL import Image
    scale = 4
    pad = 3
    width = 520
    x = y = pad
    row_h = 0
    places = []
    for name, w, h, px in previews:
        if x + w * scale + pad > width:
            x = pad
            y += row_h + pad
            row_h = 0
        places.append((x, y))
        x += w * scale + pad
        row_h = max(row_h, h * scale)
    img = Image.new("RGB", (width, y + row_h + pad), (90, 120, 160))
    for (name, w, h, px), (ox, oy) in zip(previews, places):
        for j in range(h):
            for i in range(w):
                c = px[j * w + i]
                if c:
                    col = PALETTE[c][1]
                    for a in range(scale):
                        for b in range(scale):
                            img.putpixel((ox + i * scale + a, oy + j * scale + b), col)
    path = ROOT / "previews" / "atlas.png"
    path.parent.mkdir(exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":
    data, table, ids, previews = build()
    print("wrote", write(data, table, ids), "%d sprites, %d frames, %d bytes" % (len(ids), len(table) // 8 - 1, len(data)))
    print("preview", preview(previews))
