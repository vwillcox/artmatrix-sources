"""Day 10: a mug of hot cocoa, marshmallows bobbing round on top, steam curling up."""
from kit import *  # noqa: F401,F403

FRAMES = 54

COCOA = "#5a2e1a"
MUG = "#c81c2a"
WOOD = "#7a4a2a"
MALLOWS = ("#fff4ee", "#ffc8d6", "#fff4ee", "#ffd9e4", "#fff4ee")
SURFACE = 1.42


def build():
    sky("#1a0d08", "#2c160c", 0.5)
    box(mat("#3a2016", 0.9), (0, 6, 2), (20, 0.4, 8), round=0)  # the far wall, in the dark
    box(mat(WOOD, 0.55), (0, 0, -0.2), (12, 8, 0.4), round=0.02)  # the table
    # fairy lights far behind, out of focus
    rng = random.Random(10)
    for i in range(12):
        c = (WARM, RED, GOLD, "#ff9a5a", GREEN)[i % 5]
        ball(mat(c, 0.5, 6.0), (-5 + i * 0.9 + rng.uniform(-0.2, 0.2), 5.6, 2.6 + 0.5 * math.sin(i * 0.9)), 0.13)

    # the mug: a solid body up to the cocoa, a rounded rim just above it, a handle
    red = mat(MUG, 0.35)
    cone(red, (0, 0, 0), 0.8, 0.85, SURFACE, sides=40)
    ring(red, (0, 0, SURFACE + 0.05), 0.83, 0.06)
    for z in (0.22, 1.12):
        cone(mat(WHITE, 0.4), (0, 0, z), 0.81 + z * 0.035, 0.815 + z * 0.035, 0.1, sides=40)
    ring(red, (-0.92, 0, 0.72), 0.36, 0.1, turn=(90, 0, 0), size=(1, 1, 1.15))
    cocoa = mat(COCOA, 0.25)
    cone(cocoa, (0, 0, SURFACE - 0.04), 0.82, 0.82, 0.06, sides=40)
    cone(mat("#8a5232", 0.3), (0, 0, SURFACE - 0.035), 0.5, 0.5, 0.06, sides=40)  # froth in the middle
    # a saucer
    cone(mat(CREAM, 0.4), (0, 0, 0), 1.25, 1.3, 0.06, sides=40)

    mallows = []
    for i, c in enumerate(MALLOWS):
        m = box(mat(c, 0.7, 0.15), (0, 0, 0), (0.34, 0.34, 0.26), round=0.09)
        mallows.append((m, i / len(MALLOWS), 0.42 + 0.12 * (i % 2)))

    # steam: soft puffs in three curling columns, each rising and fading
    steam = mat("#fff8f0", 0.9, 0.5, alpha=0.16)
    puffs = []
    for col, x in enumerate((-0.32, 0.05, 0.38)):
        for i in range(10):
            puffs.append((ball(steam, (0, 0, -9), 1), x, col * 0.37, i / 10))

    light("AREA", (-2.0, -3.0, 4.0), 320, "#ffe0b8", 3.0, aim=(0, 0, 1.0))
    light("POINT", (1.5, 2.0, 3.0), 220, "#ffb070", 1.0)  # behind: lights up the steam
    light("POINT", (2.5, -1.5, 1.0), 60, "#ffd0a0", 1.0)
    cam = camera((0, -4.6, 3.0), (0, 0, 1.6), lens=46)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 4.6
    cam.data.dof.aperture_fstop = 2.0

    def pose(t):
        for m, phase, r in mallows:
            a = TAU * (t + phase)
            m.location = (r * math.cos(a), r * math.sin(a) * 0.9, SURFACE + 0.04 + 0.035 * wave(t, 3, phase))
            m.rotation_euler = (math.radians(12 * wave(t, 3, phase + 0.2)), math.radians(10 * wave(t, 3, phase)),
                                a + phase * 2)
        for puff, x, phase, offset in puffs:
            age = (2 * t + offset) % 1.0
            z = SURFACE + 0.15 + 1.9 * age
            curl = 0.26 * age + 0.04
            puff.location = (x + curl * math.sin(TAU * (age * 1.3 + phase)), 0.1 * math.cos(TAU * (age + phase)), z)
            k = (0.07 + 0.13 * age) * math.sin(math.pi * age) ** 0.6
            puff.scale = (k, k, k * 1.2)

    return FRAMES, pose
