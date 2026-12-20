"""Day 20: an owl on a snowy branch at night, blinking and turning its head.

The loop: it looks at you, blinks, turns its head to one side, blinks, swings round to the
other side with a curious tilt, blinks twice and comes back to face you as at the start.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

FEATHER = "#8a6444"
DARK_FEATHER = "#5e4130"
FACE = "#e9dcc0"
BARK = "#4a3226"


def blink_at(t, starts, long=0.07):
    return max(bump(t, s, s + long) for s in starts)


def build():
    star_list = night("#030820", "#1a3470", 30, moon_at=(-4.3, 16, 8.4))
    ground(SNOW)
    drifts(((-3.0, 4.0, 2.6, 0.6), (3.2, 4.5, 2.8, 0.7)))
    tree((-2.6, 5.0, 0), 4.2, seed=20)
    tree((3.0, 5.5, 0), 4.8, seed=21)
    tree((0.4, 8.0, 0), 4.0, seed=22)

    # the branch, across the picture from a trunk on the right, snow along its top
    bark = mat(BARK, 0.85)
    snow_mat = mat(SNOW, 0.9)
    cone(bark, (2.15, 0.4, 0), 0.3, 0.24, 4.0, sides=14)
    stick(bark, (2.1, 0.35, 1.0), (-2.6, 0.0, 1.12), 0.13)
    stick(bark, (-1.3, 0.08, 1.09), (-2.2, -0.1, 1.55), 0.05)
    for x, z, w in ((-2.2, 1.24, 0.5), (-1.3, 1.21, 0.55), (0.9, 1.17, 0.6), (1.7, 1.15, 0.5)):
        ball(snow_mat, (x, 0.08 - 0.03 * x, z), (w, 0.13, 0.08))
    ball(snow_mat, (2.15, 0.4, 4.0), (0.27, 0.22, 0.1))

    owl = group((0, 0, 1.13))
    body = group((0, 0, 0), owl)
    ball(FEATHER, (0, 0, 0.42), (0.4, 0.34, 0.47), body)
    ball(FACE, (0, -0.17, 0.38), (0.3, 0.2, 0.36), body)
    for x, z in ((-0.09, 0.48), (0.09, 0.48), (0, 0.36), (-0.12, 0.27), (0.12, 0.27)):
        ball(DARK_FEATHER, (x, -0.36, z), (0.035, 0.02, 0.02), body)  # a few chevrons on the breast
    for side in (-1, 1):
        ball(DARK_FEATHER, (side * 0.36, 0.03, 0.42), (0.13, 0.27, 0.38), body, turn=(0, side * -10, 0))
        ball(mat(GOLD, 0.6), (side * 0.11, -0.16, 0.02), (0.07, 0.09, 0.05), body)
    cone(DARK_FEATHER, (0, 0.28, 0.1), 0.15, 0.04, 0.3, body, turn=(-120, 0, 0), sides=10)

    head = group((0, 0, 0.98), owl)
    ball(FEATHER, (0, 0, 0), (0.4, 0.35, 0.34), head)
    lids = []
    eye_glow = mat("#ffb52e", 0.3, 1.6)
    for side in (-1, 1):
        ball(FACE, (side * 0.15, -0.24, -0.02), (0.19, 0.09, 0.21), head, turn=(0, 0, side * 15))
        ball(eye_glow, (side * 0.15, -0.3, 0.02), 0.11, head)
        ball(BLACK, (side * 0.15, -0.38, 0.02), (0.065, 0.04, 0.065), head)
        ball(mat(WHITE, 0.3, 3.0), (side * 0.13, -0.42, 0.05), 0.018, head)
        lid = ball(FEATHER, (side * 0.15, -0.31, 0.02), 0.001, head)
        lids.append(lid)
        cone(FEATHER, (side * 0.22, 0.02, 0.2), 0.08, 0.0, 0.26, head, turn=(0, side * 32, 0), sides=8)
    cone(mat("#d8a030", 0.5), (0, -0.37, -0.06), 0.045, 0.0, 0.13, head, turn=(160, 0, 0), sides=8)
    snow = snowfall(32, seed=20, region=((-2.2, 2.2), (-1.5, 2.0), (0, 3.4)), size=0.026)

    light("SUN", (0, 0, 10), 1.3, "#9db8ff", 4, aim=(-1, 6, 0))
    light("POINT", (-1.6, -2.6, 2.8), 140, "#ffe2b8", 1.0)
    light("POINT", (0.8, 1.6, 2.6), 110, "#bcd0ff", 0.4)  # from behind: an edge of light
    camera((0.15, -3.5, 1.5), (0.05, 0, 1.88), lens=50)

    def pose(t):
        twinkle(star_list, t)
        fall(snow, t)
        turn = 45 * between(t, 0.2, 0.3) - 100 * between(t, 0.48, 0.6) + 55 * between(t, 0.82, 0.94)
        tilt = 16 * bump(t, 0.6, 0.86)
        nod = 4 * bump(t, 0.14, 0.24)
        head.rotation_euler = (math.radians(nod), math.radians(tilt), math.radians(turn))
        k = blink_at(t, (0.08, 0.38, 0.7, 0.78))
        for lid in lids:
            lid.scale = (0.118, 0.07, 0.118 * k) if k > 0.04 else (0.001, 0.001, 0.001)
        body.scale = (1 + 0.012 * wave(t, 3), 1, 1 + 0.012 * wave(t, 3))
        owl.rotation_euler = (0, 0, math.radians(3 * wave(t, 1)))

    return FRAMES, pose
