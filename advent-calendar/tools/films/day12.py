"""Day 12: a reindeer munching a carrot in the snow, then dipping into the trough for another.

A plain reindeer (black nose). The loop: it chews a carrot down in three bites, lowers its head
into a wooden trough of carrots, and comes back up with a new one, as it was at the start.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

WOOD = "#8a5a34"


def carrot(parent, at):
    """A carrot with its leafy top at `at`, pointing out along the parent's -y. Returns its pivot."""
    pivot = group(at, parent)
    cone(mat(ORANGE, 0.5), (0, 0, 0), 0.075, 0.012, 0.5, pivot, turn=(90, 0, 0), sides=12)
    leaf = mat("#3aa040", 0.6)
    for a in (-30, 0, 30):
        cone(leaf, (0, 0.02, 0), 0.03, 0.0, 0.2, pivot, turn=(-70, a, 0), sides=6)
    return pivot


def build():
    star_list = night("#030820", "#1a3470", 30, moon_at=(-5.0, 16, 6.2))
    ground(SNOW)
    drifts(((-3.0, 3.0, 2.4, 0.6), (3.0, 3.5, 2.6, 0.7)))
    tree((-3.2, 4.5, 0), 3.0, seed=12)
    tree((3.4, 5.0, 0), 3.4, lights=8, seed=13)
    tree((-1.2, 7.0, 0), 2.6, seed=14)

    deer = reindeer((0.5, 0, 0), turn=(0, 0, 8))
    root, neck, head = deer["root"], deer["neck"], deer["head"]
    # a wooden trough in front of him, full of carrots (in his own space: he faces -x)
    wood = mat(WOOD, 0.8)
    trough = group((-1.05, 0, 0), root)
    box(wood, (0, 0, 0.3), (0.55, 0.95, 0.22), trough, round=0.04)
    for side in (-1, 1):
        box(wood, (0, side * 0.42, 0.12), (0.12, 0.1, 0.24), trough, round=0.02)
    box(mat(SNOW, 0.9), (0, 0, 0.43), (0.5, 0.9, 0.04), trough, round=0.03)
    for x, y, a in ((-0.16, 0.22, 12), (-0.05, 0.26, -10), (0.06, 0.2, 8), (0.16, 0.25, -14)):
        c = carrot(trough, (x, y, 0.5))
        c.rotation_euler = (math.radians(12), 0, math.radians(a))
    # the one in his mouth hangs from it, forwards and down, a little towards the camera
    held = carrot(head, (-0.38, -0.05, -0.12))
    held.rotation_euler = (math.radians(55), 0, math.radians(-52))
    snow = snowfall(30, seed=12, region=((-3, 3), (-1.5, 2.5), (0, 3.6)), size=0.03)

    light("SUN", (0, 0, 10), 1.4, "#9db8ff", 4, aim=(2, 6, 0))
    light("POINT", (-2.5, -2.5, 2.6), 260, "#ffe0b0", 1.0)
    light("POINT", (1.0, 1.8, 2.5), 110, "#bcd0ff", 0.4)  # from behind: an edge of light
    camera((-1.0, -5.0, 1.6), (-0.35, 0, 1.05), lens=56)

    def pose(t):
        twinkle(star_list, t)
        fall(snow, t)
        down = between(t, 0.56, 0.72) * (1 - between(t, 0.82, 0.98))
        chewing = 1 - between(t, 0.5, 0.58) + between(t, 0.92, 1.0)
        chew = 5 * wave(t, 12) * min(chewing, 1.0)
        nibble = 6 * wave(t, 12) * bump(t, 0.7, 0.84)
        neck.rotation_euler = (0, math.radians(-32 - 95 * down), 0)
        head.rotation_euler = (math.radians(-6 * (1 - down)), math.radians(32 + 50 * down + chew + nibble),
                               math.radians(18 * (1 - down)))
        # three bites, then gone; a new carrot comes up from the trough
        left = 1 - (between(t, 0.12, 0.15) + between(t, 0.26, 0.29) + between(t, 0.4, 0.43)) / 3
        if t > 0.74:
            left = 1.0
        held.scale = (1, max(0.001, left), 1) if left > 0.01 else (0.001, 0.001, 0.001)
        root.scale = [1 + 0.008 * wave(t, 3)] * 3  # breathing

    return FRAMES, pose
