"""Day 23: a lit Christmas tree twinkling in a cottage window at night, snow falling outside.

We stand in the snow outside; through the window a warm room and its tree, the lights
twinkling and the star pulsing, the glow spilling onto the snowy sill.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

RENDER = "#b9a990"  # the cottage's outside wall
SHUTTER = "#2c5a44"
FRAME = "#efe6d2"
WIN_X, WIN_LOW, WIN_HIGH = 0.95, 0.9, 2.7  # the window's opening: half its width, its sill, its head


def build():
    sky("#030820", "#1a3470")
    ground(SNOW)
    # the room inside: warm walls, the tree in the middle, presents at its foot
    inside = mat("#7a3a24", 0.9)
    box(inside, (0, 3.2, 2), (6, 0.2, 4), round=0)
    for x in (-2.6, 2.6):
        box(inside, (x, 1.7, 2), (0.2, 3.2, 4), round=0)
    box(mat("#5a2a1a", 0.9), (0, 1.7, 3.4), (6, 3.2, 0.2), round=0)
    box(mat("#4a2c1c", 0.8), (0, 1.7, 0.02), (6, 3.2, 0.04), round=0)
    bulbs = tree((0.0, 1.7, 0.04), 2.75, lights=16, snowy=False, star=True, seed=23)
    star = bulbs.pop()
    string = string_lights((-1.5, 3.05, 2.85), (1.5, 3.05, 2.85), 5, 0.3)

    # the outside wall, built round the window's opening
    wall = mat(RENDER, 0.95)
    box(wall, (-(WIN_X + 3.5) / 2 - 0.0, 0.15, 1.6), (3.5 - WIN_X, 0.3, 3.2), round=0)
    box(wall, ((WIN_X + 3.5) / 2, 0.15, 1.6), (3.5 - WIN_X, 0.3, 3.2), round=0)
    box(wall, (0, 0.15, WIN_LOW / 2), (2 * WIN_X, 0.3, WIN_LOW), round=0)
    box(wall, (0, 0.15, (WIN_HIGH + 3.2) / 2), (2 * WIN_X, 0.3, 3.2 - WIN_HIGH), round=0)
    # the eaves above, snow on them and icicles hanging
    box(mat(DARK_BROWN, 0.8), (0, -0.25, 3.25), (7.5, 0.7, 0.18), round=0.03)
    ball(mat(WHITE, 0.9), (0, -0.25, 3.36), (3.8, 0.4, 0.12))
    ice = mat("#cfe4ff", 0.15, 0.6)
    for x, long in ((-1.6, 0.32), (-1.05, 0.22), (-0.35, 0.4), (0.3, 0.26), (0.95, 0.36), (1.55, 0.2)):
        cone(ice, (x, -0.52, 3.16), 0.04, 0.0, long, turn=(180, 0, 0), sides=6)
    # the window's frame and shutters
    paint = mat(FRAME, 0.6)
    for x in (-WIN_X, WIN_X):
        box(paint, (x, -0.02, (WIN_LOW + WIN_HIGH) / 2), (0.14, 0.12, WIN_HIGH - WIN_LOW + 0.14), round=0.02)
    for z in (WIN_LOW, WIN_HIGH):
        box(paint, (0, -0.02, z), (2 * WIN_X + 0.14, 0.12, 0.14), round=0.02)
    box(paint, (0, -0.12, WIN_LOW - 0.06), (2 * WIN_X + 0.4, 0.3, 0.08), round=0.02)
    ball(mat(WHITE, 0.9), (0, -0.16, WIN_LOW + 0.0), (WIN_X + 0.15, 0.17, 0.08))
    ball(mat(WHITE, 0.9), (0, -0.06, WIN_HIGH + 0.08), (WIN_X + 0.05, 0.08, 0.05))
    for side in (-1, 1):
        x = side * (WIN_X + 0.45)
        box(mat(SHUTTER, 0.7), (x, -0.06, (WIN_LOW + WIN_HIGH) / 2), (0.62, 0.06, WIN_HIGH - WIN_LOW), round=0.02)
        ball(mat(WHITE, 0.9), (x, -0.08, WIN_HIGH + 0.02), (0.32, 0.07, 0.04))
    drifts(((-2.0, -0.4, 1.4, 0.55), (1.9, -0.5, 1.5, 0.5), (0, -0.6, 1.4, 0.38)))
    snow = snowfall(20, seed=23, region=((-2.2, 2.2), (-1.7, -0.5), (0.2, 3.6)), size=0.026)

    light("SUN", (0, 0, 10), 1.0, "#9db8ff", 4, aim=(3, 6, 0))
    light("POINT", (-2.4, -3.0, 3.0), 90, "#a8c0ff", 1.5)
    room = light("POINT", (0.9, 1.1, 2.4), 260, "#ffb060", 0.6)
    spill = light("POINT", (0.0, 0.7, 1.6), 140, "#ffc070", 0.4)  # what reaches the sill
    camera((0.25, -4.4, 1.75), (0.05, 0.5, 1.85), lens=46)

    def pose(t):
        fall(snow, t)
        blink(bulbs, t, 2, low=1.0, high=7.0)
        blink(string, t, 2, low=1.0, high=5.0)
        glow_of(star, 5.0 + 2.5 * wave(t, 3))
        room.data.energy = 260 * (1 + 0.06 * wave(t, 4) + 0.04 * wave(t, 7, 0.3))
        spill.data.energy = 140 * (1 + 0.08 * wave(t, 4))

    return FRAMES, pose
