"""Day 2: a robin hopping along a snowy branch, looking about, lights glowing far behind."""
from kit import *  # noqa: F401,F403

FRAMES = 54

BROWN_FEATHER = "#7a5232"
BREAST = "#ec5a24"


def robin():
    """A robin facing +x, standing at its origin. Returns its parts, to move."""
    root = group()
    body = group((0, 0, 0.18), root)
    ball(BROWN_FEATHER, (0, 0, 0), (0.24, 0.17, 0.18), body)
    ball(BREAST, (0.11, 0, -0.02), (0.15, 0.168, 0.15), body)
    ball("#efe6d8", (0.02, 0, -0.1), (0.13, 0.11, 0.07), body)
    ball("#6a4528", (-0.05, 0, 0.05), (0.18, 0.18, 0.12), body, turn=(0, -10, 0))  # wing
    tail = group((-0.2, 0, 0.04), body)
    box(BROWN_FEATHER, (-0.1, 0, 0), (0.22, 0.09, 0.03), tail, round=0.012)
    head = group((0.14, 0, 0.15), body)
    ball(BROWN_FEATHER, (0, 0, 0), 0.115, head)
    ball(BREAST, (0.055, 0, -0.025), (0.08, 0.118, 0.08), head)
    cone("#2a2018", (0.1, 0, 0.005), 0.025, 0, 0.08, head, turn=(0, 90, 0), sides=8)
    for side in (-1, 1):
        ball(BLACK, (0.065, side * 0.08, 0.03), 0.022, head)
        ball(mat(WHITE, 0.3, 2.0), (0.072, side * 0.095, 0.04), 0.006, head)
        stick("#3a2a20", (0.02, side * 0.04, 0.03), (0.03, side * 0.045, -0.02), 0.012, root)
    return {"root": root, "body": body, "head": head, "tail": tail}


def build():
    sky("#06102e", "#24407a")
    # far-off lights, out of focus
    rng = random.Random(5)
    for _ in range(26):
        c = rng.choice((WARM, GOLD, RED, "#7ab8ff", "#ff9a5a"))
        ball(mat(c, 0.5, 6.0), (rng.uniform(-6, 6), rng.uniform(5, 9), rng.uniform(-0.5, 3.5)), rng.uniform(0.12, 0.25))
    wood = mat("#4a3020", 0.9)
    stick(wood, (-2.2, 0, 0.0), (2.2, 0.15, 0.08), 0.07)
    stick(wood, (0.9, 0.1, 0.04), (1.6, 0.2, 0.6), 0.035)
    stick(wood, (-1.1, 0.05, 0.02), (-1.7, 0.1, 0.5), 0.03)
    for x in range(-11, 12):
        ball(SNOW, (x * 0.2, 0.06, 0.07 + 0.002 * x), (0.16, 0.08, 0.045))
    for x, y, z in ((1.25, 0.2, 0.35), (1.3, 0.12, 0.4), (-1.42, 0.0, 0.27), (-1.36, 0.1, 0.3)):
        ball(mat(RED, 0.3, 0.4), (x, y, z), 0.04)
    bird = robin()
    snow = snowfall(30, seed=11, region=((-1.6, 1.6), (-0.8, 1.2), (-0.6, 1.4)), size=0.02)

    light("SUN", (0, 0, 10), 1.6, "#a8c0ff", 4, aim=(0, 2, 0))
    light("POINT", (-0.8, -1.6, 1.0), 110, "#ffe2c0", 0.6)
    light("POINT", (0.5, 1.2, 0.8), 25, "#9db8ff", 0.3)
    cam = camera((0, -2.6, 0.5), (0, 0, 0.34), lens=72)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 2.6
    cam.data.dof.aperture_fstop = 1.4

    root, body, head, tail = bird["root"], bird["body"], bird["head"], bird["tail"]

    def hop(t, a, b, x0, x1):
        u = between(t, a, b)
        return x0 + (x1 - x0) * u, 0.32 * math.sin(math.pi * min(max((t - a) / (b - a), 0), 1))

    def pose(t):
        fall(snow, t)
        # hop right, look about, turn round, hop back left, look about, turn back
        if t < 0.4:
            x, z = hop(t, 0.06, 0.2, -0.3, 0.22)
            face = 0
        elif t < 0.86:
            x, z = hop(t, 0.52, 0.66, 0.22, -0.3)
            face = -180 * between(t, 0.4, 0.48)
        else:
            x, z = -0.3, 0
            face = -180 + 180 * between(t, 0.86, 0.94)
        root.location = (x, 0.06, 0.1 + z)
        root.rotation_euler = (0, 0, math.radians(face))
        squash = 1 - 0.12 * bump(t % 0.46, 0.18, 0.24) + 0.08 * bump(t % 0.46, 0.06, 0.12)
        body.scale = (1 / squash ** 0.5, 1 / squash ** 0.5, squash)
        head.rotation_euler = (0, math.radians(-12 * bump(t, 0.26, 0.34) + 10 * bump(t, 0.72, 0.8)),
                               math.radians(35 * bump(t, 0.24, 0.38) - 30 * bump(t, 0.7, 0.84)))
        tail.rotation_euler = (0, math.radians(-25 * (bump(t, 0.2, 0.26) + bump(t, 0.66, 0.72)) + 4 * wave(t, 4)), 0)

    return FRAMES, pose
