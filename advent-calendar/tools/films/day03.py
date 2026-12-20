"""Day 3: a candle flickering in a frosty window, snow falling on the night outside."""
from kit import *  # noqa: F401,F403

FRAMES = 54


def build():
    # the room side: a wall, the window in it, and a deep sill
    sky("#050b26", "#1d3a78", 1.0)
    wall = mat("#5a3a2c", 0.9)
    box(wall, (0, 0.2, 3.2), (8, 0.3, 1.6), round=0)
    box(wall, (0, 0.2, -0.75), (8, 0.3, 1.5), round=0)
    box(wall, (-2.6, 0.2, 1.2), (2.4, 0.3, 3), round=0)
    box(wall, (2.6, 0.2, 1.2), (2.4, 0.3, 3), round=0)
    frame = mat("#efe8da", 0.6)
    box(frame, (0, 0.1, -0.05), (3.0, 0.9, 0.12), round=0.03)  # the sill
    for x in (-1.42, 0, 1.42):
        box(frame, (x, 0.2, 1.2), (0.12 if x else 0.08, 0.16, 2.9), round=0.02)
    for z in (-0.25, 1.2, 2.62):
        box(frame, (0, 0.2, z), (2.96, 0.16, 0.12 if z != 1.2 else 0.08), round=0.02)
    # frost in the corners of the panes
    rng = random.Random(3)
    frost = mat("#dfeaff", 0.4, 0.9)
    for cx, cz in ((-1.36, -0.2), (1.36, -0.2), (-0.06, -0.2), (0.06, -0.2), (-1.36, 2.56), (1.36, 2.56), (-1.36, 1.26), (1.36, 1.26)):
        for _ in range(12):
            r = rng.random() ** 2 * 0.55
            a = rng.uniform(0, math.tau)
            ball(frost, (cx + abs(r * math.cos(a)) * (1 if cx < 0 else -1) * (1 if abs(cx) > 0.5 else 1),
                         0.14, cz + abs(r * math.sin(a)) * (1 if cz < 1 else -1)), rng.uniform(0.04, 0.08))
    # outside: snowy ground, a lit cottage far off, trees
    ground(SNOW, at=(0, 0, -0.4))
    cabin((1.6, 9, -0.4), wide=2.2, deep=1.8, tall=1.3, turn=(0, 0, -15), chimney=True)
    tree((-2.4, 7, -0.4), 2.6, seed=2)
    tree((-1.2, 10, -0.4), 3.0, seed=4)
    star_list = stars(20, seed=6, box_=((-8, 8), (14, 18), (3, 9)))
    snow = snowfall(24, seed=9, region=((-1.4, 1.4), (1.0, 4.0), (-0.3, 2.6)), size=0.025)

    # the candle on the sill, with holly
    cone(mat(GOLD, 0.3, 0, 0.8), (0, -0.05, 0.01), 0.3, 0.26, 0.06)
    cone(mat("#c8202c", 0.5), (0, -0.05, 0.06), 0.15, 0.15, 0.8)
    cone(mat("#f2e8d0", 0.6), (0, -0.05, 0.86), 0.012, 0.012, 0.08, sides=6)
    flame = group((0, -0.05, 0.92))
    ball(mat("#ffb43a", 0.5, 12.0), (0, 0, 0.1), (0.055, 0.055, 0.13), flame)
    ball(mat("#fff2c0", 0.5, 20.0), (0, 0, 0.07), (0.028, 0.028, 0.06), flame)
    leaf = mat("#1f6a34", 0.4)
    for a in (200, 240, 290, 330):
        r = math.radians(a)
        ball(leaf, (0.36 * math.cos(r), -0.05 + 0.25 * math.sin(r), 0.06), (0.16, 0.07, 0.025), turn=(0, 0, a))
    for x, y in ((-0.24, -0.25), (-0.18, -0.3), (0.26, -0.24)):
        ball(mat(RED, 0.3, 0.6), (x, y, 0.1), 0.045)
    lamp = light("POINT", (0, -0.25, 1.05), 18, "#ffa040", 0.08)

    light("SUN", (0, 10, 10), 0.6, "#8fa8ff", 4, aim=(0, 0, 0))
    camera((0.3, -3.6, 0.95), (0.05, 0.3, 0.9), lens=56)

    def pose(t):
        twinkle(star_list, t)
        fall(snow, t)
        k = 1 + 0.16 * wave(t, 7) + 0.09 * wave(t, 13, 0.3) + 0.05 * wave(t, 23, 0.6)
        flame.scale = (1 - 0.3 * (k - 1), 1 - 0.3 * (k - 1), k)
        flame.rotation_euler = (math.radians(4 * wave(t, 5, 0.2)), math.radians(7 * wave(t, 3) + 3 * wave(t, 11)), 0)
        lamp.data.energy = 18 * (0.8 + 0.25 * k)

    return FRAMES, pose
