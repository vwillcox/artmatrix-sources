# Delve's pictures: every tile and sprite is drawn here, 8x8 pixels, from little
# character maps and patterns, in each cave's colours. "." is see-through
V = None  # vec.py

NT = 40
EMPTY_T = 0
DIRT_T = 1  # 3 kinds
WALL_T = 4  # 2
STEEL_T = 6  # the bedrock round the edge
BOULDER_T = 7
GEM_T = 8  # 4 frames: plain, then three glints
DOOR_T = 12  # the exit, shut
EXIT_T = 13  # 4 frames
MOSS_T = 17  # 2 frames
BOOM_T = 19  # 4 stages
SPARK_T = 23  # 4 stages
DIGGER_T = 27  # facing right: walking 0, walking 1, still; facing left: walking 0, walking 1, still
GLOW_T = 33  # 4 frames
HUNTER_T = 37  # 2 frames
SPARE_T = 39

# each cave's colours: background, soil (base, light, dark), inner rock (base, light,
# dark) and what runs through it (vein colour, its glint, and the style: crystal shards,
# roots or glowing seams), the bedrock round the edge (base, light, dark), boulders
# (base, light, dark), gems (base, light, dark), moss (base, light), the exit's glow
THEMES = (
    {"bg": (2, 4, 9), "dirt": ((34, 78, 96), (52, 108, 124), (20, 50, 64)),
     "wall": ((44, 40, 74), (70, 64, 108), (22, 20, 40)), "vein": ((170, 120, 255), (235, 215, 255), "crystal"),
     "steel": ((30, 36, 56), (62, 72, 104), (12, 14, 24)), "rock": ((112, 124, 150), (176, 188, 212), (62, 68, 92)),
     "gem": ((255, 178, 40), (255, 238, 170), (190, 96, 10)), "moss": ((110, 255, 200), (220, 255, 240)),
     "exit": (140, 255, 225)},
    {"bg": (3, 6, 2), "dirt": ((58, 84, 36), (84, 114, 52), (36, 56, 22)),
     "wall": ((46, 36, 28), (74, 60, 46), (22, 16, 12)), "vein": ((178, 132, 70), (232, 196, 130), "roots"),
     "steel": ((40, 44, 34), (78, 84, 66), (16, 18, 12)), "rock": ((176, 166, 130), (222, 214, 182), (110, 100, 74)),
     "gem": ((240, 40, 80), (255, 190, 205), (150, 10, 40)), "moss": ((230, 120, 255), (250, 210, 255)),
     "exit": (255, 236, 150)},
    {"bg": (6, 2, 8), "dirt": ((86, 46, 112), (114, 68, 146), (56, 28, 78)),
     "wall": ((34, 30, 46), (60, 54, 80), (16, 14, 22)), "vein": ((90, 255, 170), (210, 255, 230), "crystal"),
     "steel": ((42, 30, 56), (80, 62, 104), (18, 12, 26)), "rock": ((150, 140, 176), (206, 198, 230), (90, 82, 116)),
     "gem": ((70, 240, 120), (210, 255, 225), (16, 150, 60)), "moss": ((255, 210, 80), (255, 245, 200)),
     "exit": (200, 255, 210)},
    {"bg": (6, 3, 2), "dirt": ((58, 46, 46), (82, 66, 64), (38, 28, 28)),
     "wall": ((30, 24, 24), (54, 44, 42), (14, 10, 10)), "vein": ((255, 110, 30), (255, 220, 120), "seams"),
     "steel": ((36, 30, 30), (70, 60, 58), (14, 10, 10)), "rock": ((86, 80, 84), (136, 128, 132), (46, 42, 46)),
     "gem": ((70, 120, 255), (200, 216, 255), (24, 50, 180)), "moss": ((255, 90, 60), (255, 200, 170)),
     "exit": (255, 170, 80)},
    {"bg": (3, 5, 8), "dirt": ((96, 120, 146), (126, 150, 176), (66, 86, 110)),
     "wall": ((70, 92, 120), (110, 136, 166), (40, 54, 74)), "vein": ((200, 250, 255), (255, 255, 255), "crystal"),
     "steel": ((50, 62, 82), (94, 110, 136), (24, 30, 42)), "rock": ((210, 220, 232), (250, 252, 255), (140, 152, 170)),
     "gem": ((255, 70, 200), (255, 200, 240), (160, 20, 120)), "moss": ((120, 200, 255), (220, 240, 255)),
     "exit": (255, 255, 255)},
    {"bg": (7, 5, 2), "dirt": ((150, 116, 60), (184, 148, 86), (110, 82, 40)),
     "wall": ((112, 74, 52), (150, 106, 78), (70, 44, 30)), "vein": ((255, 236, 170), (255, 255, 230), "seams"),
     "steel": ((84, 62, 46), (130, 104, 80), (44, 30, 22)), "rock": ((120, 104, 90), (172, 156, 140), (74, 62, 52)),
     "gem": ((40, 210, 190), (190, 255, 245), (10, 130, 120)), "moss": ((150, 255, 90), (230, 255, 200)),
     "exit": (255, 250, 210)},
    {"bg": (1, 3, 6), "dirt": ((20, 34, 62), (32, 52, 88), (12, 20, 40)),
     "wall": ((16, 26, 40), (32, 46, 66), (8, 12, 20)), "vein": ((60, 255, 200), (200, 255, 240), "roots"),
     "steel": ((20, 28, 44), (44, 58, 84), (8, 10, 18)), "rock": ((96, 110, 140), (150, 166, 196), (54, 62, 84)),
     "gem": ((255, 120, 180), (255, 214, 232), (180, 40, 100)), "moss": ((255, 240, 90), (255, 252, 210)),
     "exit": (120, 255, 220)},
    {"bg": (2, 6, 4), "dirt": ((36, 110, 82), (56, 142, 108), (20, 76, 56)),
     "wall": ((26, 54, 46), (46, 84, 72), (12, 28, 24)), "vein": ((255, 210, 80), (255, 245, 190), "crystal"),
     "steel": ((24, 46, 40), (52, 84, 74), (10, 22, 18)), "rock": ((160, 176, 150), (214, 226, 204), (98, 112, 90)),
     "gem": ((170, 90, 255), (230, 205, 255), (100, 30, 190)), "moss": ((255, 140, 90), (255, 215, 190)),
     "exit": (255, 240, 200)},
)

# the digger: a stout miner with a big domed helmet and lamp, a pack on the back and a
# teal coat, facing right
DIGGER_A = ("..hhhh..", ".hhhhhhL", "..ssse..", "ppcccc..", "ppccccg.", "ppcccc..", ".c...c..", "bb...bb.")
DIGGER_B = ("..hhhh..", ".hhhhhhL", "..ssse..", "ppcccc..", "ppccccg.", "ppcccc..", "..c.c...", "..bbb...")
DIGGER_S = ("..hhhh..", ".hhhhhhL", "..ssse..", "ppcccc..", "ppcccc..", "ppccccg.", "..c.c...", ".bb.bb..")
DIGGER_PAL = {"h": (236, 232, 214), "L": (255, 246, 120), "s": (238, 186, 146), "e": (30, 20, 24),
              "c": (40, 186, 156), "p": (96, 80, 70), "g": (255, 206, 80), "b": (70, 56, 60)}
HELMET = (236, 232, 214)
LAMP = (255, 246, 120)
# boulders: a rounded stone, flat beneath, with a crack
BOULDER = ("..aaaa..", ".abbaaa.", "abbaaaac", "abaadaac", "aaaadacc", "aaaaaccc", ".aaaccc.", "..cccc..")
# gems: an upright six-sided crystal with a bright face
GEM = ("...ab...", "..abbc..", ".abwbcc.", ".abbbcc.", ".abbbcc.", ".abbbcc.", "..abcc..", "...cc...")
# glowmites: a round glowing mite on little legs
GLOWMITE = (
    ("........", ".l....l.", "..lccl..", ".lcCCcl.", ".lcCCcl.", "..lccl..", ".l....l.", "........"),
    ("........", "........", "l.lccl.l", ".lcCCcl.", ".lcCCcl.", "l.lccl.l", "........", "........"),
)
GLOW_PAL = ({"l": (110, 200, 230), "c": (90, 220, 255), "C": (255, 255, 255)},
            {"l": (200, 140, 230), "c": (240, 150, 255), "C": (255, 255, 255)})
# hunters: a squat red beetle with pincers that snap, and yellow eyes
HUNTER = (
    ("p......p", ".p....p.", "..rrrr..", ".rwrrwr.", "lrrrrrrl", ".rrddrr.", "l.rrrr.l", "........"),
    ("........", "..p..p..", "..rrrr..", ".rwrrwr.", ".rrrrrr.", "lrrddrrl", ".lrrrrl.", "........"),
)
HUNTER_PAL = {"r": (200, 30, 50), "w": (255, 230, 80), "d": (120, 10, 30), "l": (150, 24, 36),
              "p": (255, 140, 90)}


def mix(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def put(tiles, idx, rows, pal, mirror=False):
    base = idx * 64
    for y in range(8):
        row = rows[y]
        for x in range(8):
            ch = row[7 - x] if mirror else row[x]
            c = pal.get(ch)
            tiles[base + y * 8 + x] = 0 if c is None else V.ink(c[0], c[1], c[2])


def fill(tiles, idx, fn):
    # a tile from a function of (x, y) giving a colour, or None for see-through
    base = idx * 64
    for y in range(8):
        for x in range(8):
            c = fn(x, y)
            tiles[base + y * 8 + x] = 0 if c is None else V.ink(c[0], c[1], c[2])


def noise(x, y, k):
    # a repeatable speckle, 0-255 (small numbers only: the board's small integers are 31-bit)
    h = (x * 31 + y * 17 + k * 101 + 7) & 0x7FFF
    h = (h * 25173 + 13849) & 0x7FFF
    h = ((h ^ (x * 7 + y * 3)) * 25173 + 13849) & 0x7FFF
    return (h >> 7) & 255


# where the veins run in the inner rock, two ways for each style: the cells on a vein
# ("v"), its bright glint ("w") and the shadow beside it ("d")
VEINS = {
    "crystal": (("........", "......w.", ".....vd.", "..w.vd..", "..vvd...", ".vvd....", ".vd.....", "........"),
                ("........", ".w......", ".vd.....", "..vd.w..", "...vvd..", "....vvd.", ".....vd.", "........")),
    "roots": (("........", "vvd.....", "..vvd...", "....vvd.", "......vv", "...d....", "..vvvd..", "vvd..vvv"),
              ("......vv", "....vvd.", "..vvd...", "vvd.....", "........", ".....vvd", "vvvvd..v", "...vv..."),
              ),
    "seams": (("........", "...v....", "...vd...", "....vv..", ".....vd.", "..vvvv..", ".vd.....", "........"),
              ("........", ".....v..", "....vd..", "..vvd...", "..v.....", "..vd.vv.", "...vvd..", "........")),
}


def build(theme, tiles):
    # one theme's tiles, all at once
    for _ in build_steps(theme, tiles):
        pass


def build_steps(theme, tiles):
    # one theme's tiles a tile at a time (it yields after each), so the next cave's can be
    # made during play without a slow frame
    t = THEMES[theme % len(THEMES)]
    bg = t["bg"]
    d0, d1, d2 = t["dirt"]
    w0, w1, w2 = t["wall"]
    vc, vw, style = t["vein"]
    s0, s1, s2 = t["steel"]
    r0, r1, r2 = t["rock"]
    g0, g1, g2 = t["gem"]
    m0, m1 = t["moss"]
    ex = t["exit"]
    white = (255, 255, 255)
    # empty: a few faint specks
    fill(tiles, EMPTY_T, lambda x, y: mix(bg, d2, 0.3) if noise(x, y, 9) < 5 else None)
    yield
    # soil: soft lighter and darker patches with the odd pebble
    for v in range(3):
        def soil(x, y, v=v):
            n = noise(x, y, v)
            if n < 14:
                return d1  # a pebble
            if n > 242:
                return d2
            blot = noise((x + v) >> 1, (y + v * 2) >> 1, 70 + v)
            if blot < 60:
                return mix(d0, d1, 0.4)
            if blot > 200:
                return mix(d0, d2, 0.45)
            return d0
        fill(tiles, DIRT_T + v, soil)
        yield
    # inner rock: rough, with veins of crystal, roots or glowing seams through it
    for v in range(2):
        rows = VEINS[style][v]

        def rock(x, y, rows=rows, v=v):
            ch = rows[y][x]
            if ch == "w":
                return vw
            if ch == "v":
                return vc
            if ch == "d":
                return mix(w2, vc, 0.25)
            n = noise(x, y, 60 + v)
            if n < 50:
                return w1
            if n > 200:
                return w2
            return w0
        fill(tiles, WALL_T + v, rock)
        yield

    # bedrock round the edge: a cut facet, light above and dark below
    def bedrock(x, y):
        d = abs(x * 2 - 7) + abs(y * 2 - 7)
        if d >= 10:
            return s2 if x + y > 7 else s1
        if d >= 8:
            return mix(s0, s2, 0.5)
        if x + y < 6:
            return mix(s0, s1, 0.5)
        return s0
    fill(tiles, STEEL_T, bedrock)
    yield
    put(tiles, BOULDER_T, BOULDER, {"a": r0, "b": r1, "c": r2, "d": mix(r0, r2, 0.7)})
    yield
    gp = {"a": g1, "b": g0, "c": g2, "w": mix(g1, white, 0.6)}
    put(tiles, GEM_T, GEM, gp)
    yield
    for k, glint in enumerate(((3, 1), (4, 4), (2, 3))):
        put(tiles, GEM_T + 1 + k, GEM, gp)
        yield
        tiles[(GEM_T + 1 + k) * 64 + glint[1] * 8 + glint[0]] = V.ink(255, 255, 255)
        if k == 1:
            for (x, y) in ((4, 3), (5, 4), (4, 5), (3, 4)):
                tiles[(GEM_T + 1 + k) * 64 + y * 8 + x] = V.ink(*mix(g1, white, 0.6))

    # the exit: an arch in the bedrock, dark while shut, swirling with light once open
    def arch(x, y, k=-1):
        d = abs(x * 2 - 7)  # 1 middle .. 7 edge
        top = y < 3 and (x * 2 - 7) ** 2 + ((y - 3) * 2) ** 2 > 30
        if top:
            return s2
        inside = d <= 4 and y >= 2 if y < 3 else d <= 4
        if not inside:
            return s1 if x < 4 else s0
        if k < 0:
            return mix(bg, ex, 0.12) if (x + y) % 3 else mix(bg, ex, 0.25)
        ring = (y + k) % 4
        if ring == 0:
            return mix(ex, white, 0.5)
        if ring == 1:
            return ex
        return mix(bg, ex, 0.4 if ring == 2 else 0.6)
    fill(tiles, DOOR_T, arch)
    yield
    for k in range(4):
        fill(tiles, EXIT_T + k, lambda x, y, k=k: arch(x, y, k))
        yield
    # crystal moss: a crust of little facets, light on one side and dark on the other
    for k in range(2):
        def crust(x, y, k=k):
            f = (x + y * 2 + k * 3) % 5
            n = noise(x, y, 20 + k)
            if n < 18:
                return white
            if f == 0:
                return m1
            if f == 4:
                return mix(m0, bg, 0.55)
            return m0
        fill(tiles, MOSS_T + k, crust)
        yield
    # explosions: a white flash, a ball of fire, a ring of embers, drifting smoke
    fire = ((255, 255, 230), (255, 190, 60), (230, 80, 20), (90, 70, 64))
    for k in range(4):
        def burst(x, y, k=k):
            r2 = (x * 2 - 7) ** 2 + (y * 2 - 7) ** 2  # 2 .. 98
            n = noise(x, y, 40 + k)
            if k == 0:
                return fire[0] if r2 < 50 else fire[1]
            if k == 1:
                if r2 < 20:
                    return fire[0]
                return fire[1] if n < 220 else fire[2]
            if k == 2:
                if r2 < 26:
                    return fire[3] if n < 90 else None
                return fire[2] if n < 170 else None
            return fire[3] if n < 70 else None
        fill(tiles, BOOM_T + k, burst)
        yield

        def gemburst(x, y, k=k):
            r2 = (x * 2 - 7) ** 2 + (y * 2 - 7) ** 2
            n = noise(x, y, 50 + k)
            if k == 0:
                return white if r2 < 40 else g1
            if k == 1:
                return white if r2 < 12 else (g1 if r2 < 40 else (g0 if n < 190 else None))
            if k == 2:
                return g1 if r2 > 50 and n < 150 else None
            return g0 if r2 > 70 and n < 80 else None
        fill(tiles, SPARK_T + k, gemburst)
        yield
    # the digger, both ways
    for k, rows in enumerate((DIGGER_A, DIGGER_B, DIGGER_S)):
        put(tiles, DIGGER_T + k, rows, DIGGER_PAL)
        yield
        put(tiles, DIGGER_T + 3 + k, rows, DIGGER_PAL, True)
        yield
    for k in range(4):
        put(tiles, GLOW_T + k, GLOWMITE[k & 1], GLOW_PAL[k >> 1])
        yield
    for k in range(2):
        put(tiles, HUNTER_T + k, HUNTER[k], HUNTER_PAL)
        yield
    fill(tiles, SPARE_T, lambda x, y: None)
    yield


def table(tmap, anim):
    # which tile each kind of tile shows: 8 slots, picked by the animation frame (for the
    # kinds that move) or the tile's place (so soil and rock vary)
    from_kind = {
        0: (EMPTY_T,) * 8,
        1: (DIRT_T, DIRT_T + 1, DIRT_T, DIRT_T + 2, DIRT_T + 1, DIRT_T, DIRT_T + 2, DIRT_T),
        2: (WALL_T, WALL_T + 1) * 4,
        3: (STEEL_T,) * 8,
        4: (BOULDER_T,) * 8,
        5: (GEM_T,) * 5 + (GEM_T + 1, GEM_T + 2, GEM_T + 3),
        6: (DOOR_T,) * 8,
        7: (EXIT_T, EXIT_T + 1, EXIT_T + 2, EXIT_T + 3) * 2,
        8: (EMPTY_T,) * 8,  # creatures and the digger are drawn as sprites
        9: (EMPTY_T,) * 8,
        10: (EMPTY_T,) * 8,
        11: (MOSS_T, MOSS_T, MOSS_T + 1, MOSS_T + 1) * 2,
    }
    for k in range(4):
        from_kind[12 + k] = (BOOM_T + k,) * 8
        from_kind[16 + k] = (SPARK_T + k,) * 8
    for kind, slots in from_kind.items():
        for j in range(8):
            tmap[kind * 8 + j] = slots[j]
    for kind in (5, 7, 11):
        anim[kind] = 1
