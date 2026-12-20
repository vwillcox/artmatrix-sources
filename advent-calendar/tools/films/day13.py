"""Day 13: a candy cane twirling on a ribbon under a snowy fir branch, lights glowing far behind."""
from kit import *  # noqa: F401,F403

FRAMES = 54


def cane(shaft=1.5, hook=0.3, thick=0.11, pitch=0.5, parent=None, colours=(RED, WHITE)):
    """A striped candy cane. Its origin is the top of the hook, where it hangs from."""
    bm = bmesh.new()
    # the path, in the xz plane: up the shaft, round the hook, a little way down the far side
    path = []
    steps = 60
    for i in range(steps):
        path.append((-hook, -hook - shaft + shaft * i / steps))
    arc = 40
    for i in range(arc + 1):
        a = math.pi - math.pi * i / arc
        path.append((hook * math.cos(a), -hook + hook * math.sin(a)))
    for i in range(1, 9):
        path.append((hook, -hook - 0.3 * hook * i / 8))
    around = 24
    rings, s = [], 0.0
    for i, (x, z) in enumerate(path):
        if i:
            s += math.hypot(x - path[i - 1][0], z - path[i - 1][1])
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(tx, tz)
        tx, tz = tx / n, tz / n
        nx, nz = tz, -tx  # the normal, in the plane; y is the other
        rings.append(([bm.verts.new((x + thick * math.cos(q) * nx, thick * math.sin(q), z + thick * math.cos(q) * nz))
                       for q in (TAU * j / around for j in range(around))], s))
    for i in range(len(rings) - 1):
        (r0, s0), (r1, s1) = rings[i], rings[i + 1]
        for j in range(around):
            f = bm.faces.new((r0[j], r1[j], r1[(j + 1) % around], r0[(j + 1) % around]))
            twist = ((s0 + s1) / 2) / pitch - (j + 0.5) / around
            f.material_index = int(math.floor(2 * twist)) % 2
    obj = from_bmesh(bm, mat(colours[0], 0.22))
    obj.data.materials.append(mat(colours[1], 0.22))
    if parent is not None:
        obj.parent = parent
    for x, z in (path[0], path[-1]):
        ball(mat(colours[1], 0.22), (x, 0, z), thick * 0.98, parent)
    return obj


def build():
    sky("#060f2c", "#21407a")
    rng = random.Random(13)
    glows = []
    for _ in range(16):
        c = rng.choice((WARM, GOLD, RED, "#7ab8ff", "#ff9a5a", GREEN))
        m = mat(c, 0.5, 6.0, own=True)
        ball(m, (rng.uniform(-5, 5), rng.uniform(4, 8), rng.uniform(-1.5, 4.2)), rng.uniform(0.16, 0.3))
        glows.append(m)

    # the fir branch across the top, needles in sprigs and snow along it
    wood = mat("#4a3020", 0.9)
    stick(wood, (-2.0, 0.25, 2.42), (2.0, 0.15, 2.3), 0.06)
    stick(wood, (-0.9, 0.22, 2.4), (-1.5, 0.05, 2.0), 0.03)
    stick(wood, (1.0, 0.18, 2.33), (1.6, 0.3, 2.0), 0.03)
    needles = mat(DARK_GREEN, 0.6)
    pale = mat("#1f7a44", 0.6)
    for i in range(18):
        x = -1.9 + i * 0.22
        for side in (-1, 1):
            ball(needles if (i + side) % 2 else pale, (x, 0.2 + side * 0.12, 2.33 - 0.002 * i),
                 (0.26, 0.06, 0.035), turn=(rng.uniform(-15, 15), 0, side * 35 + rng.uniform(-10, 10)))
    for i in range(16):
        ball(SNOW, (-1.8 + i * 0.24, 0.2, 2.44 - 0.03 * (i % 2)), (0.2, 0.14, 0.06))
    # the ribbon, tied in a bow on the branch
    ribbon = mat(RED, 0.4)
    stick(ribbon, (0.0, 0.1, 2.32), (0.0, 0.1, 1.98), 0.012)
    for side in (-1, 1):
        ball(ribbon, (side * 0.09, 0.08, 2.33), (0.09, 0.03, 0.05), turn=(0, side * 25, 0))
    ball(ribbon, (0, 0.06, 2.33), 0.035)

    hang = group((0, 0.1, 1.98))
    sway = group((0, 0, 0), hang)
    tilt = group((0, 0, 0), sway, turn=(0, 12, 0))  # hangs a little crooked, its weight under the knot
    cane(parent=tilt)
    snow = snowfall(12, seed=13, region=((-1.4, 1.4), (-0.8, 1.2), (-0.2, 2.4)), size=0.02)

    light("SUN", (0, 0, 10), 1.5, "#a8c0ff", 4, aim=(0, 2, 0))
    light("POINT", (-1.2, -2.0, 2.0), 160, "#ffe2c0", 0.6)
    light("POINT", (1.4, -1.2, 0.6), 60, "#ffd0a0", 0.5)
    light("POINT", (0.4, 1.2, 1.6), 40, "#9db8ff", 0.3)
    cam = camera((0, -3.7, 1.22), (0, 0, 1.22), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.75
    cam.data.dof.aperture_fstop = 0.5

    def pose(t):
        fall(snow, t)
        blink(glows, t, times=1, low=3.0, high=8.0)
        hang.rotation_euler = (0, 0, TAU * t)  # one whole turn a loop
        sway.rotation_euler = (math.radians(3 * wave(t, 2)), math.radians(2 * wave(t, 1, 0.25)), 0)

    return FRAMES, pose
