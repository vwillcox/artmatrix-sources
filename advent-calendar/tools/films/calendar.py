"""The calendar's picture: a snowy village at night under the stars, a moon over the church.
The doors are drawn over it by the plugin, so it's a little dark and calm, for the numbers."""
from kit import *  # noqa: F401,F403


def church(at):
    root = group(at)
    box("#d8d2c4", (0, 0, 1.3), (2.2, 3.2, 2.6), root, round=0.04)
    roof("#4a3a40", (0, 0, 2.58), 2.5, 3.5, 1.3, root, turn=(0, 0, 90))
    roof(WHITE, (0, 0, 2.7), 2.6, 3.4, 1.3, root, turn=(0, 0, 90))
    box("#d8d2c4", (0, -1.0, 3.6), (1.0, 1.0, 2.4), root, round=0.03)
    cone("#4a3a40", (0, -1.0, 4.8), 0.75, 0.0, 2.2, root, sides=4, turn=(0, 0, 45))
    cone(WHITE, (0, -1.0, 4.8), 0.62, 0.0, 1.0, root, sides=4, turn=(0, 0, 45))
    glass = mat(WARM, 0.4, 4.0)
    for z in (1.2, 3.8):
        box(glass, (0, -1.62 if z > 2 else -1.61, z), (0.42, 0.06, 0.8), root, round=0.15)
    ball(GOLD, (0, -1.0, 7.05), 0.12, root)
    return root


def build():
    sky("#02061c", "#1a3068")
    stars(110, seed=8, box_=((-18, 18), (14, 22), (4, 18)), size=0.06)
    moon((5.5, 20, 11.5), 1.5)
    ground(SNOW)
    drifts(((-6, 1, 4, 0.7), (6, 0.5, 4, 0.8), (0, -3, 5, 0.4), (-3, 8, 5, 1.0), (4, 9, 5, 1.1)))
    church((1.2, 9.5, 0))
    walls = ("#a8402c", "#2f5f8a", "#6b8f3a", "#b5793a", "#7a3a6a", "#a8402c", "#3c6e6e")
    spots = ((-6.2, 6.5, 15), (-3.2, 7.4, -5), (4.6, 7.0, 8), (7.6, 6.2, -12), (-8.6, 9.5, 5), (-1.6, 11.5, 0), (6.5, 11, -6))
    for i, (x, y, turn) in enumerate(spots):
        cabin((x, y, 0), wide=2.6, deep=2.0, tall=1.5, wall=walls[i], turn=(0, 0, turn), chimney=i % 2 == 0)
    for x, y, tall, seed in ((-7.5, 1.5, 3.4, 2), (-5.4, 0.2, 2.6, 3), (7.2, 1.2, 3.6, 4), (5.0, -0.4, 2.4, 5),
                             (-1.8, 4.0, 2.0, 6), (2.2, 4.4, 2.2, 7), (-9.5, 4.5, 3.0, 8), (9.6, 4.0, 3.0, 9),
                             (0.0, 14, 3.0, 10), (-4.5, 13, 3.2, 11), (3.8, 14.5, 3.4, 12)):
        tree((x, y, 0), tall, lights=6 if seed in (3, 6, 7) else 0, seed=seed)
    flakes, _ = snowfall(60, seed=4, region=((-7, 7), (-4, 4), (0, 7)), size=0.03)

    light("SUN", (0, 0, 10), 1.0, "#8fa8ff", 4, aim=(3, 6, 0))
    light("POINT", (0, 2, 3), 150, WARM, 2.0)
    light("POINT", (5.5, 16, 10), 900, "#c8d4ff", 2.0)
    camera((0, -13, 4.4), (0, 6, 3.6), lens=40)

    def pose(t):
        pass

    return 1, pose
