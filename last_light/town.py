# the little harbour town, as numbers only (no drawing): where the quay, the sea, the
# three lighthouses and the ten buildings are, and where every window sits. game.py aims
# at these and art.py paints them
QUAY = 112  # the top row of the quay the town stands on
SEA = 114  # the first row of the sea
W = 128
H = 128

# the lighthouses: lamp x, lamp y, and where flares leave from
BEACONS = (9, 64, 118)
LAMP_Y = 93
LAUNCH_Y = 90

FLAT, GABLE, SPIRE, STEP = range(4)

# x, width, height (above the quay), roof
BUILDINGS = (
    (15, 8, 12, GABLE),
    (24, 6, 24, SPIRE),
    (31, 10, 15, FLAT),
    (42, 7, 20, STEP),
    (50, 9, 11, GABLE),
    (70, 9, 13, GABLE),
    (80, 7, 22, STEP),
    (88, 10, 16, FLAT),
    (99, 6, 27, SPIRE),
    (106, 7, 12, GABLE),
)
COUNT = len(BUILDINGS)


def top(b):
    # the row of a building's flat top (its roof sits above this)
    return QUAY - BUILDINGS[b][2]


def roof_height(b):
    x, w, h, roof = BUILDINGS[b]
    if roof == GABLE:
        return (w + 1) // 2
    if roof == SPIRE:
        return 6
    if roof == STEP:
        return 3
    return 1


def roof_at(b, x):
    # the highest solid row of building b at column x (where a falling thing lands)
    bx, w, h, roof = BUILDINGS[b]
    t = QUAY - h
    if roof == GABLE:
        mid = bx + (w - 1) / 2
        return int(t - (w + 1) // 2 + abs(x - mid) + 0.5)
    if roof == SPIRE:
        mid = bx + (w - 1) // 2
        return t - 6 if abs(x - mid) < 1 else t - 1
    if roof == STEP:
        return t - 3 if bx + 2 <= x <= bx + w - 3 else t
    return t


def _windows(b):
    # a grid of one-pixel windows, a column every 2 pixels and a floor every 3 rows,
    # with a few left dark for good (empty rooms), chosen the same way every time
    bx, w, h, roof = BUILDINGS[b]
    t = QUAY - h
    cols = list(range(bx + 1, bx + w - 1, 2))
    if len(cols) > 1 and cols[-1] > bx + w - 2:
        cols.pop()
    out = []
    seed = b * 7919 + 17
    y = t + 2
    while y <= QUAY - 3:
        for x in cols:
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            if (seed >> 16) % 100 >= 18:
                out.append((x, y))
        y += 3
    return tuple(out)


WINDOWS = tuple(_windows(b) for b in range(COUNT))
LIGHTS = tuple(len(w) for w in WINDOWS)  # lit windows in each building
ALL_LIGHTS = sum(LIGHTS)


def gaps():
    # stretches of bare quay between things, where a stray can land harmlessly
    taken = [False] * W
    for bx, w, h, roof in BUILDINGS:
        for x in range(bx - 1, bx + w + 1):
            if 0 <= x < W:
                taken[x] = True
    for k in BEACONS:
        for x in range(k - 4, k + 5):
            if 0 <= x < W:
                taken[x] = True
    return tuple(x for x in range(2, W - 2) if not taken[x])


GAPS = gaps()
