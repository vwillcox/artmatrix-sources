"""Day 9: a snowflake growing its crystal arms, glittering, against a deep blue night.

The loop: the finished flake turns and glitters, spins off into the night, and a new one grows
from a speck in the middle, arm by arm, branch by branch, back to the finished flake. It turns
60 degrees a loop (it looks the same every 60 degrees); the glints are timed so that the arm
that has moved into a place glints as the one before it did there.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

ICE = "#bfe8ff"
ICE_EDGE = "#6fc4ff"

# where the growing happens (by t) and how the rush away goes
GROW_START, GROW_END = 0.38, 0.98
RUSH_START, RUSH_END = 0.22, 0.36
GLINT_TIMES = 13 / 6  # glints go round 2 1/6 times while the flake turns one arm on


def piece(material, parent, at, angle, long, wide):
    """A crystal bar growing from `at` at `angle` (degrees, in the picture). Returns its pivot."""
    pivot = group(at, parent, turn=(0, angle, 0))
    box(material, (long / 2, 0, 0), (long, 0.04, wide), pivot, round=0.03)
    return pivot


def glint(parent, at, size=1.0):
    """A four-pointed sparkle in the picture's plane."""
    g = group(at, parent, size=size)
    m = mat(WHITE, 0.3, 12.0)
    ball(m, (0, -0.03, 0), (0.27, 0.01, 0.03), g)
    ball(m, (0, -0.03, 0), (0.03, 0.01, 0.27), g)
    ball(m, (0, -0.03, 0), 0.055, g)
    return g


def build():
    sky("#020616", "#123a8a")
    star_list = stars(14, seed=9, box_=((-9, 9), (14, 18), (-6.5, 6.5)), size=0.06)

    spin = group((0, 0, 0))  # turns about the camera's line of sight
    flake = group((0, 0, 0), spin)  # rushes towards the camera
    core = mat(ICE, 0.25, 1.6)
    edge = mat(ICE_EDGE, 0.25, 2.2)

    hub = group((0, 0, 0), flake)
    cone(core, (0, 0.02, 0), 0.3, 0.3, 0.04, hub, turn=(90, 0, 0), sides=6)
    cone(edge, (0, -0.005, 0), 0.17, 0.17, 0.04, hub, turn=(90, 30, 0), sides=6)

    growers = []  # (pivot, start, end) in growing time u, 0..1
    glints = []  # (glint, phase)
    for k in range(6):
        arm = group((0, 0, 0), flake, turn=(0, k * 60, 0))
        spine = piece(core, arm, (0.12, 0, 0), 0, 0.98, 0.1)
        growers.append((spine, 0.06, 0.62))
        for i, (p, long) in enumerate(((0.42, 0.42), (0.72, 0.28))):
            start = 0.06 + 0.56 * (p - 0.1)
            for side in (-1, 1):
                b = piece(edge, arm, (p, 0, 0), side * 58, long, 0.09)
                growers.append((b, start, start + 0.28))
                if i == 0 and side == 1:  # the same branch on every arm, or the turn would show
                    glints.append((glint(b, (long, 0, 0), 0.8), 0.15, 1))
        tip = group((1.1, 0, 0), arm)
        cone(edge, (0, 0, 0), 0.09, 0.09, 0.04, tip, turn=(90, 0, 0), sides=6)
        growers.append((tip, 0.6, 0.78))
        glints.append((glint(tip, (0, 0, 0)), 0.55, 0))
    # each glint's phase steps on a sixth per arm, so the turned flake glints as before
    glints = [(g, phase + (n // 2) / 6.0) for n, (g, phase, _) in enumerate(glints)]

    light("POINT", (-1.5, -3.0, 2.0), 150, "#ffffff", 0.5)
    light("POINT", (2.0, -2.0, -1.5), 80, "#8fc8ff", 0.5)
    camera((0, -4.1, 0), (0, 0, 0), lens=50)

    def pose(t):
        twinkle(star_list, t, 2)
        spin.rotation_euler = (0, math.radians(60 * t + 360 * between(t, RUSH_START, RUSH_END)), 0)
        flake.rotation_euler = (math.radians(10 * wave(t, 1)), 0, math.radians(8 * wave(t, 1, 0.25)))
        # flying away into the night, faster and faster, to a speck
        rush = min(max((t - RUSH_START) / (RUSH_END - RUSH_START), 0.0), 1.0) if t < GROW_START else 0.0
        flake.location = (0, 60 * rush ** 2, 0)
        # growing: u from 0 (a speck) to 1 (finished); finished all the while it's not growing
        u = 1.0 if t < GROW_START else min((t - GROW_START) / (GROW_END - GROW_START), 1.0)
        hub.scale = [0.12 + 0.88 * between(u, 0.0, 0.2)] * 3
        for pivot, start, end in growers:
            s = max(0.001, between(u, start, end))
            pivot.scale = (s, s, s)
        shine = between(u, 0.85, 1.0)
        for g, phase in glints:
            k = max(0.0, wave(t, GLINT_TIMES, phase)) ** 3 * shine
            g.scale = [max(0.001, k)] * 3
            g.rotation_euler = (0, math.radians(45 * k), 0)

    return FRAMES, pose
