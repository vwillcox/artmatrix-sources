"""Day 11: a toy train puffing round and round a small decorated tree."""
from kit import *  # noqa: F401,F403

FRAMES = 54

R = 1.65  # the track's radius
SCALE = 0.85  # the train's size
START = -math.pi / 2 + 0.5  # the engine's place on the track at t = 0: in front, running right
CHIMNEY = (0.44, 0.0, 0.78)  # in the engine's own space, before SCALE


def wheels(parent, xs, colour=BLACK):
    for x in xs:
        for side in (-1, 1):
            cone(colour, (x, side * 0.2, 0.11), 0.11, 0.11, 0.05, parent, turn=(side * 90, 0, 0), sides=16)
            ball(GOLD, (x, side * 0.21, 0.11), 0.035, parent)


def engine(parent):
    """A toy steam engine facing +x, standing on its origin."""
    e = group((0, 0, 0), parent, size=SCALE)
    box(mat(BLACK, 0.5), (0.0, 0, 0.2), (1.0, 0.4, 0.1), e, round=0.03)
    cone(mat(RED, 0.3), (-0.1, 0, 0.42), 0.19, 0.19, 0.62, e, turn=(0, 90, 0))
    cone(mat(GOLD, 0.3, 0, 0.8), (0.52, 0, 0.42), 0.2, 0.2, 0.04, e, turn=(0, 90, 0))
    ball(mat(WARM, 0.3, 6.0), (0.57, 0, 0.42), 0.08, e)  # the lamp
    cone(mat(BLACK, 0.4), (0.38, 0, 0.55), 0.06, 0.1, 0.24, e)  # the chimney
    ball(mat(GOLD, 0.3, 0, 0.8), (0.15, 0, 0.62), 0.07, e)  # the dome
    box(mat(GREEN, 0.4), (-0.32, 0, 0.5), (0.36, 0.44, 0.5), e, round=0.04)  # the cab
    box(mat(DARK_RED, 0.5), (-0.32, 0, 0.78), (0.46, 0.52, 0.06), e, round=0.02)
    box(mat(WARM, 0.3, 2.5), (-0.32, -0.225, 0.58), (0.2, 0.01, 0.16), e, round=0)  # a lit window
    box(mat(WARM, 0.3, 2.5), (-0.32, 0.225, 0.58), (0.2, 0.01, 0.16), e, round=0)
    cone(mat(GOLD, 0.4), (0.56, 0, 0.2), 0.04, 0.0, 0.18, e, turn=(0, 90, 0), sides=6)  # buffer
    wheels(e, (0.3, 0.0, -0.3))
    return e


def wagon(parent, colour, load):
    w = group((0, 0, 0), parent, size=SCALE)
    box(mat(BLACK, 0.5), (0, 0, 0.2), (0.7, 0.4, 0.1), w, round=0.03)
    box(mat(colour, 0.4), (0, 0, 0.36), (0.66, 0.44, 0.24), w, round=0.04)
    wheels(w, (0.2, -0.2))
    load(w)
    return w


def presents_load(w):
    present((-0.13, 0, 0.48), 0.26, (BLUE, WHITE), w, turn=(0, 0, 10))
    present((0.15, 0.02, 0.48), 0.22, (RED, GOLD), w, turn=(0, 0, -15))


def tree_load(w):
    tree((0, 0, 0.46), 0.75, w, snowy=False)


def build():
    # a plain warm room (smoother to pack than kit's planked one)
    sky("#1a0e08", "#2a1810", 0.6)
    ground("#4a2c1c", rough=0.7)
    box(mat("#4a2a26", 0.9), (0, 3.2, 4), (16, 0.4, 8), round=0)
    cone(mat(CREAM, 0.9), (0, 0, 0), 2.5, 2.5, 0.02, sides=48)
    cone(mat(DARK_RED, 0.9), (0, 0, 0.004), 2.4, 2.4, 0.02, sides=48)
    # the track: two rails on sleepers
    steel = mat("#c8ccd6", 0.3, 0, 0.9)
    for r in (R - 0.12, R + 0.12):
        ring(steel, (0, 0, 0.05), r, 0.022)
    ring(mat("#5a3826", 0.9), (0, 0, 0.02), R, 0.22, size=(1, 1, 0.12))  # the track bed

    bulbs = tree((0, 0.1, 0), 2.3, lights=14, snowy=False, star=True, seed=11)
    for at, size, colours, turn in (((-0.6, -0.45, 0), 0.38, (RED, GOLD), 20), ((0.55, -0.5, 0), 0.32, (PURPLE, GOLD), -10),
                                    ((0.1, -0.75, 0), 0.26, (GREEN, RED), 35)):
        present(at, size, colours, turn=(0, 0, turn))

    cars = [group(), group(), group()]
    engine(cars[0])
    wagon(cars[1], GOLD, presents_load)
    wagon(cars[2], BLUE, tree_load)
    gaps = (0.0, 0.6, 1.1)  # radians behind the engine

    smoke = mat("#f4f0ec", 0.9, 0.4, alpha=0.6)
    puffs = [(ball(smoke, (0, 0, -9), 1), i / 7) for i in range(7)]

    light("AREA", (-1.5, -3.5, 4.5), 360, "#ffe2c0", 3.0, aim=(0, 0, 0.5))
    light("POINT", (0, 0.4, 1.4), 60, WARM, 0.5)  # the tree's own glow
    light("POINT", (2.5, 1.5, 2.5), 100, "#a8c0ff", 1.0)
    camera((0, -4.8, 3.1), (0, 0.0, 0.7), lens=44)

    def place_on_track(obj, a):
        obj.location = (R * math.cos(a), R * math.sin(a), 0)
        obj.rotation_euler = (0, 0, a + math.pi / 2)

    def chimney_at(a):
        h = a + math.pi / 2
        x, z = CHIMNEY[0] * SCALE, CHIMNEY[2] * SCALE
        return (R * math.cos(a) + x * math.cos(h), R * math.sin(a) + x * math.sin(h), z)

    def pose(t):
        a = START + TAU * t
        for car, gap in zip(cars, gaps):
            place_on_track(car, a - gap)
        blink(bulbs, t, 2)
        for puff, offset in puffs:
            age = (3 * t + offset) % 1.0
            x, y, z = chimney_at(a - TAU * age / 3)  # where the chimney was when it was puffed out
            puff.location = (x, y, z + 0.1 + 0.9 * age)
            k = (0.06 + 0.16 * age) * math.sin(math.pi * min(1.0, age * 1.1)) ** 0.5
            puff.scale = (k, k, k)

    return FRAMES, pose
