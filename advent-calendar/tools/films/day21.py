"""Day 21: a jack-in-the-box. The crank turns, the lid pops, a jester springs up and bobs, then
sinks back and the lid closes.

The story runs on its own clock s (0 to 1: closed, crank, pop, bob, sink, closed again); the
film starts part way through, with the jester up and bobbing, so the first frame (the door's
thumbnail) shows him.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54
START = 0.53  # where on the story's clock the film's first frame is
W = 1.2  # the box's size
FULL = 1.3  # the spring's length when he is up


def osc(s, at, rate=7.0, swings=3.0):
    """A boing that settles: 0 before `at`, then up past 1 and back, settling at 1."""
    if s <= at:
        return 0.0
    x = s - at
    return 1 - math.exp(-rate * x) * math.cos(TAU * swings * x)


def jester(parent):
    root = group((0, 0, 0), parent, size=1.45)
    ruff_colours = (RED, GOLD, GREEN, GOLD)
    cone(mat(PURPLE, 0.6), (0, 0, -0.18), 0.2, 0.16, 0.22, root)
    for i in range(10):
        a = TAU * i / 10
        ball(ruff_colours[i % 4], (0.2 * math.cos(a), 0.2 * math.sin(a), 0.04), (0.14, 0.14, 0.07), root,
             turn=(0, 0, math.degrees(a)))
    arms = []
    for side, colour in ((-1, RED), (1, GREEN)):
        arm = limb(colour, 0.36, 0.06, root, (side * 0.2, 0, -0.02), mat(WHITE, 0.6), 0.08)
        arms.append(arm)
    head = group((0, 0, 0.3), root)
    ball("#f6e4d4", (0, 0, 0), 0.25, head)
    ball(mat(RED, 0.3, 0.6), (0, -0.25, -0.01), 0.055, head)
    for side in (-1, 1):
        ball(BLACK, (side * 0.09, -0.21, 0.06), 0.035, head)
        ball(WHITE, (side * 0.08, -0.24, 0.08), 0.01, head)
        ball(PINK, (side * 0.15, -0.18, -0.05), (0.05, 0.03, 0.035), head)
    ball(DARK_RED, (0, -0.21, -0.12), (0.08, 0.04, 0.035), head)
    ring(GOLD, (0, 0, 0.14), 0.2, 0.04, head)
    for side, colour in ((-1, RED), (1, GREEN)):
        point = group((side * 0.06, 0, 0.15), head, turn=(0, side * 38, 0))
        cone(colour, (0, 0, 0), 0.15, 0.03, 0.46, point, sides=12)
        ball(mat(GOLD, 0.3, 0.8, 0.6), (0, 0, 0.48), 0.065, point)
    return root, head, arms


def build():
    # a plain warm room (smooth to pack), fairy lights along the wall
    sky("#1a0e08", "#2a1810", 0.6)
    ground("#4a2c1c", rough=0.7)
    box(mat("#22304e", 0.9), (0, 3.2, 4), (16, 0.4, 8), round=0)
    cone(mat(CREAM, 0.9), (0, 0, 0), 1.9, 1.9, 0.02, sides=48)
    cone(mat(DARK_GREEN, 0.9), (0, 0, 0.004), 1.8, 1.8, 0.02, sides=48)
    bulbs = string_lights((-3.6, 2.9, 3.4), (3.6, 2.9, 3.4), 9, 0.5)

    toy = group((0, 0, 0), turn=(0, 0, -28))
    h = W / 2
    box(mat(RED, 0.5), (0, 0, h), (W, W, W), toy, round=0.05)
    gold = mat(GOLD, 0.35, 0, 0.6)
    for x in (-h, h):
        for y in (-h, h):
            box(gold, (x, y, h), (0.08, 0.08, W + 0.02), toy, round=0.02)
    box(mat(BLUE, 0.45), (0, -h - 0.01, h), (0.5, 0.04, 0.5), toy, turn=(0, 45, 0), round=0.02)
    ball(gold, (0, -h - 0.04, h), (0.11, 0.03, 0.11), toy)
    box(mat(BLUE, 0.45), (h + 0.01, 0, h), (0.04, 0.5, 0.5), toy, turn=(45, 0, 0), round=0.02)
    # the crank on its right side
    crank = group((h + 0.04, 0, h), toy)
    stick(gold, (0, 0, 0), (0.14, 0, 0), 0.03, crank)
    stick(gold, (0.14, 0, 0), (0.14, 0, 0.3), 0.03, crank)
    stick(gold, (0.14, 0, 0.3), (0.26, 0, 0.3), 0.025, crank)
    ball(mat(RED, 0.4), (0.3, 0, 0.3), (0.07, 0.05, 0.05), crank)
    # the lid, hinged along the back edge
    hinge = group((0, h, W), toy)
    box(mat(BLUE, 0.45), (0, -h, 0.05), (W + 0.06, W + 0.06, 0.1), hinge, round=0.04)
    box(gold, (0, -h, 0.105), (0.3, 0.3, 0.02), hinge, turn=(0, 0, 45), round=0.01)

    base = group((0, 0, 0.15), toy)
    coil = group((0, 0, 0), base)
    steel = mat("#d0d4dc", 0.3, 0, 0.9)
    for i in range(9):
        ring(steel, (0, 0, i / 8), 0.17, 0.03, coil)
    top = group((0, 0, 0), base)
    jest, head, arms = jester(top)

    light("AREA", (-2.0, -3.5, 4.0), 420, "#ffe2c0", 3.0, aim=(0, 0, 1.2))
    light("POINT", (1.8, 1.5, 3.0), 160, "#a8c0ff", 1.0)  # from behind: an edge of light
    light("POINT", (0, 2.4, 2.6), 60, WARM, 1.5)  # the fairy lights on the wall
    camera((0.2, -4.0, 1.7), (0.0, 0, 1.45), lens=48)

    def pose(t):
        s = (t + START) % 1.0
        blink(bulbs, t, 2)
        crank.rotation_euler = (TAU * 3 * between(s, 0.05, 0.42), 0, 0)
        shake = 2.0 * bump(s, 0.32, 0.43) * wave(s, 40)
        toy.rotation_euler = (0, math.radians(shake), math.radians(-28))
        opened = between(s, 0.44, 0.46) * (1 - between(s, 0.86, 0.93))
        lid = -118 * opened + 14 * bump(s, 0.46, 0.53) - 6 * bump(s, 0.93, 0.97)
        hinge.rotation_euler = (math.radians(lid), 0, 0)
        up = osc(s, 0.44) * (1 - between(s, 0.72, 0.86))
        length = 0.05 + FULL * up
        coil.scale = (1, 1, length)
        top.location = (0, 0, length - 0.6 * (1 - up))  # deep in the box when down
        settle = math.exp(-6.0 * max(0.0, s - 0.44)) if s > 0.44 else 0.0
        sway = 14 * settle * math.sin(TAU * 2 * (s - 0.44)) * (1 - between(s, 0.72, 0.8))
        base.rotation_euler = (0, math.radians(sway), 0)
        head.rotation_euler = (0, math.radians(-0.6 * sway), math.radians(12 * bump(s, 0.5, 0.74) * math.sin(TAU * 2 * s)))
        hidden = s < 0.43 or s > 0.9
        jest.scale = (0.001, 0.001, 0.001) if hidden else (1, 1, 1)
        coil.hide_render = hidden
        for ring_ in coil.children:
            ring_.hide_render = hidden
        for i, arm in enumerate(arms):
            side = -1 if i == 0 else 1
            flap = 50 + 50 * up + 30 * settle * math.sin(TAU * 3 * (s - 0.44) + i)
            arm.rotation_euler = (0, math.radians(-side * flap), 0)

    return FRAMES, pose
