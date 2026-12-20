"""Day 22: an ice skater twirling on a frozen pond at dusk, fir trees and a lamp post behind.

She spins three times a loop (a little faster and slower in turn, arms rising as she speeds
up, her skirt flaring), gliding round a small circle on the ice once a loop.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

COAT = "#c8283a"
TIGHTS = "#2a2440"
HAIR = "#5a3420"


def lamp_post(at, tall=2.6):
    x, y = at
    iron = mat("#1c1a22", 0.5, 0, 0.6)
    cone(iron, (x, y, 0), 0.09, 0.05, tall, sides=10)
    cone(iron, (x, y, 0), 0.16, 0.1, 0.3, sides=10)
    glass = mat(WARM, 0.3, 7.0)
    box(glass, (x, y, tall + 0.18), (0.24, 0.24, 0.32), round=0.02)
    for dx in (-0.12, 0.12):
        for dy in (-0.12, 0.12):
            box(iron, (x + dx, y + dy, tall + 0.18), (0.035, 0.035, 0.34), round=0)
    cone(iron, (x, y, tall + 0.34), 0.22, 0.03, 0.2, sides=10)
    cone(mat(SNOW, 0.9), (x, y, tall + 0.38), 0.18, 0.02, 0.14, sides=10)
    light("POINT", (x, y - 0.2, tall + 0.1), 220, "#ffc070", 0.3)


def skater(at):
    root = group(at)
    body = group((0, 0, 0), root)
    blade = mat("#d8dce6", 0.2, 0, 0.9)
    boot = mat(WHITE, 0.5)
    tights = mat(TIGHTS, 0.6)
    # the leg she spins on
    cone(tights, (0.05, 0, 0.18), 0.055, 0.07, 0.6, body, sides=12)
    box(boot, (0.05, -0.04, 0.12), (0.11, 0.2, 0.18), body, round=0.05)
    box(blade, (0.05, -0.04, 0.02), (0.02, 0.3, 0.04), body, round=0.01)
    # the other one, lifted behind her
    free = group((-0.06, 0, 0.72), body, turn=(38, 0, -8))
    cone(tights, (0, 0, -0.56), 0.055, 0.07, 0.56, free, sides=12)
    box(boot, (0, -0.04, -0.62), (0.11, 0.2, 0.18), free, round=0.05)
    box(blade, (0, -0.04, -0.72), (0.02, 0.3, 0.04), free, round=0.01)
    skirt = group((0, 0, 0.66), body)
    cone(mat(COAT, 0.55), (0, 0, 0), 0.3, 0.13, 0.4, skirt)
    ring(WHITE, (0, 0, 0.02), 0.29, 0.045, skirt)
    cone(mat(COAT, 0.55), (0, 0, 0.98), 0.17, 0.13, 0.34, body)
    ring(mat(GOLD, 0.6), (0, 0, 1.3), 0.12, 0.06, body)  # the scarf
    tail = group((0, 0.1, 1.28), body)
    box(mat(GOLD, 0.6), (0, 0, -0.18), (0.1, 0.03, 0.36), tail, round=0.015)
    head = group((0, 0, 1.46), body)
    ball(SKIN, (0, 0, 0), 0.15, head)
    ball(HAIR, (0, 0.04, 0.01), (0.16, 0.15, 0.15), head)
    for side in (-1, 1):
        ball(BLACK, (side * 0.055, -0.135, 0.02), 0.022, head)
        ball(PINK, (side * 0.09, -0.11, -0.04), (0.03, 0.015, 0.022), head)
    ball(DARK_RED, (0, -0.145, -0.055), (0.025, 0.012, 0.012), head)
    ring(WHITE, (0, 0, 0.07), 0.14, 0.04, head)
    cone(mat(COAT, 0.7), (0, 0, 0.08), 0.15, 0.03, 0.2, head)
    ball(WHITE, (0, 0, 0.3), 0.06, head)
    arms = []
    for side in (-1, 1):
        arm = limb(mat(COAT, 0.55), 0.42, 0.045, body, (side * 0.15, 0, 1.24), mat(WHITE, 0.6), 0.06)
        arms.append(arm)
    return root, body, skirt, tail, arms


def build():
    sky("#120c36", "#6c3c60")
    star_list = stars(16, seed=22, box_=((-12, 12), (16, 22), (6, 14)))
    ground("#bfc4e6")
    drifts(((-3.4, 3.6, 2.4, 0.5), (3.6, 4.2, 2.6, 0.6)), "#c8cdee")
    tree((-2.4, 4.2, 0), 3.2, seed=22)
    tree((-3.8, 5.8, 0), 3.8, seed=23)
    tree((3.4, 5.4, 0), 3.6, seed=24)
    tree((0.6, 7.4, 0), 3.0, seed=25)
    lamp_post((1.9, 2.4), 2.0)
    # the pond: a disc of ice with a rim of snow
    cone(mat("#3f6c9e", 0.06, 0.05, 0.35), (0, 0.4, 0), 3.0, 3.0, 0.03, sides=56, size=(1.3, 1, 1))
    for r, x, y in ((0.9, 0.3, 0.2), (1.5, -0.2, 0.6)):  # marks left by skates
        ring(mat("#7a9cc6", 0.3, 0.1), (x, y, 0.032), r, 0.008, size=(1.3, 0.8, 0.2))
    ring(mat("#d4d8f2", 0.9), (0, 0.4, 0.02), 3.0, 0.12, size=(1.3, 1, 0.8))

    root, body, skirt, tail, arms = skater((0, 0, 0.03))

    light("SUN", (0, 0, 10), 1.2, "#b0a8ff", 4, aim=(-2, 6, 0))
    light("POINT", (-2.0, -2.6, 2.6), 160, "#ffd8b8", 1.0)
    light("POINT", (0.5, 1.6, 2.4), 100, "#d0b0ff", 0.4)  # from behind: an edge of light
    camera((0, -3.9, 1.25), (0, 0.3, 0.95), lens=50)

    def pose(t):
        twinkle(star_list, t)
        fast = 0.5 + 0.5 * wave(t, 1, 0.25)  # 1 at t = 0: the thumbnail is mid-spin, arms up
        spin = TAU * 3 * t + 0.55 * math.sin(TAU * t)
        root.location = (0.45 * math.sin(TAU * t), 0.25 - 0.25 * math.cos(TAU * t), 0.03)
        body.rotation_euler = (0, math.radians(3 * wave(t, 3)), spin)
        k = 1 + 0.22 * fast
        skirt.scale = (k, k, 1 - 0.12 * fast)
        tail.rotation_euler = (math.radians(30 + 45 * fast), 0, math.radians(-25))
        for i, arm in enumerate(arms):
            side = -1 if i == 0 else 1
            arm.rotation_euler = (0, math.radians(-side * (80 + 70 * fast)), 0)

    return FRAMES, pose
