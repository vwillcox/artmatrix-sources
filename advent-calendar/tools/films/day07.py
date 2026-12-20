"""Day 7: a shiny bauble spinning on a fir branch, the tree's lights gleaming in it."""
from kit import *  # noqa: F401,F403

FRAMES = 54

GLASS = "#b8102a"


def fir_branch(start, end, seed=7, sprigs=14):
    """A twig with needles in tufts along it and a dusting of snow."""
    rng = random.Random(seed)
    stick(mat("#4a3020", 0.9), start, end, 0.05)
    dark, pale = mat(DARK_GREEN, 0.6), mat("#1f7a44", 0.6)
    for i in range(sprigs):
        u = (i + 0.5) / sprigs
        at = [a + (b - a) * u for a, b in zip(start, end)]
        for side in (-1, 1):
            ball(dark if (i + side) % 2 else pale, (at[0], at[1] + side * 0.1, at[2] - 0.02),
                 (0.25, 0.055, 0.035), turn=(rng.uniform(-20, 20), side * 10, side * 40 + rng.uniform(-10, 10) - 20))


def build():
    sky("#04140e", "#0f2a22", 0.8)
    rng = random.Random(7)
    far = []
    for _ in range(18):
        c = rng.choice((WARM, GOLD, RED, "#7ab8ff", "#ff9a5a", PURPLE))
        m = mat(c, 0.5, 6.0, own=True)
        x, z = rng.uniform(-5, 5), rng.uniform(-2, 4)
        if abs(x) < 1.2 and z > 1.2:
            x += 2.4 if x > 0 else -2.4  # not just behind the bauble's cap
        ball(m, (x, rng.uniform(4, 8), z), rng.uniform(0.18, 0.32))
        far.append(m)
    fir_branch((-2.2, 0.3, 2.35), (1.8, 0.2, 2.05), seed=7, sprigs=16)
    fir_branch((-0.6, 0.25, 2.25), (-1.6, 0.0, 1.6), seed=8, sprigs=6)
    fir_branch((1.0, 0.25, 2.12), (2.0, 0.4, 1.5), seed=9, sprigs=6)

    hang = group((0.1, 0.22, 2.16))
    gold = mat(GOLD, 0.25, 0.0, 0.8)
    stick(gold, (0, 0, 0), (0, 0, -0.42), 0.006, hang)
    spin = group((0, 0, -0.42), hang)
    ring(gold, (0, 0, -0.03), 0.04, 0.012, spin, turn=(90, 0, 0))
    cone(gold, (0, 0, -0.16), 0.11, 0.1, 0.12, spin, sides=16)
    R = 0.52
    centre = (0, 0, -0.14 - R)
    ball(mat(GLASS, 0.12, 0.0, 0.35), centre, R, spin)
    # a gold band and two rings of dots: the pattern that shows it spinning
    ring(gold, centre, R * 0.995, 0.03, spin)
    white = mat("#f4f0e8", 0.3, 0.6)
    for i in range(8):
        a = TAU * i / 8
        for lat, m, size in ((28, gold, 0.06), (-28, white, 0.05)):
            b = math.radians(lat)
            off = 0 if lat > 0 else TAU / 16
            ball(m, (centre[0] + R * math.cos(b) * math.cos(a + off), centre[1] + R * math.cos(b) * math.sin(a + off),
                     centre[2] + R * math.sin(b)), size, spin)

    # coloured lights round it: their highlights are the lights it reflects
    gleams = []
    for at, c in (((-1.6, -1.2, 2.2), "#ff6a3a"), ((1.5, -1.0, 2.0), "#5aa8ff"), ((-1.2, -1.4, 0.4), WARM),
                  ((1.3, -1.5, 0.6), "#ff5ad0"), ((0.2, -1.8, 2.6), "#fff2d0")):
        gleams.append((light("POINT", at, 40, c, 0.05), len(gleams)))
    light("AREA", (-1.0, -2.6, 2.6), 120, "#ffe6c8", 2.0, aim=(0, 0, 1.4))
    light("POINT", (0.4, 1.4, 1.6), 50, "#ffd8a0", 0.4)
    cam = camera((0, -3.2, 1.45), (0, 0, 1.45), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.2
    cam.data.dof.aperture_fstop = 0.6

    def pose(t):
        blink(far, t, times=1, low=2.5, high=7.0)
        for lamp, i in gleams:
            lamp.data.energy = 40 * (0.6 + 0.4 * math.sin(TAU * (2 * t + i * 0.37)))
        hang.rotation_euler = (math.radians(3 * wave(t, 2)), math.radians(2.5 * wave(t, 1, 0.25)), 0)
        spin.rotation_euler = (0, 0, -TAU * t)  # one whole turn a loop

    return FRAMES, pose
