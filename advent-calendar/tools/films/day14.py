"""Day 14: two golden bells ringing under a sprig of holly, sparkles flying at every clang."""
from kit import *  # noqa: F401,F403

FRAMES = 54

HOLLY = "#11612e"
HOLLY_PALE = "#1d7a3c"

# the bell's outline from its top down to the lip and back up inside: (radius, height)
BELL = ((0.0, 0.0), (0.1, -0.015), (0.17, -0.07), (0.2, -0.16), (0.21, -0.3), (0.24, -0.42), (0.3, -0.52),
        (0.37, -0.59), (0.38, -0.63), (0.34, -0.62), (0.28, -0.56), (0.21, -0.45), (0.18, -0.3), (0.16, -0.12), (0.0, -0.08))


def lathe(material, outline, parent=None, around=32):
    """Spins an outline of (radius, height) about z. Points of radius 0 close it."""
    bm = bmesh.new()
    rows = []
    for r, z in outline:
        if r == 0:
            rows.append([bm.verts.new((0, 0, z))])
        else:
            rows.append([bm.verts.new((r * math.cos(TAU * j / around), r * math.sin(TAU * j / around), z)) for j in range(around)])
    for a, b in zip(rows, rows[1:]):
        for j in range(around):
            k = (j + 1) % around
            if len(a) == 1:
                bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[j], a[k], b[0]))
            else:
                bm.faces.new((a[j], a[k], b[k], b[j]))
    obj = from_bmesh(bm, material)
    if parent is not None:
        obj.parent = parent
    return obj


def holly_leaf(material, at, long=0.7, wide=0.26, parent=None, turn=(0, 0, 0)):
    """A spiky holly leaf along +x from its stalk at `at`, its edges curling down."""
    bm = bmesh.new()
    n = 12
    rows = []
    for i in range(n + 1):
        u = i / n
        w = wide * 0.5 * math.sin(math.pi * u) ** 0.7 * (1.0 if i % 2 else 0.62)
        x = long * u
        rows.append((bm.verts.new((x, -w, -0.35 * w)), bm.verts.new((x, 0, 0.03 * math.sin(math.pi * u))),
                     bm.verts.new((x, w, -0.35 * w))))
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
        bm.faces.new((a[1], b[1], b[2], a[2]))
    obj = from_bmesh(bm, material, smooth=False)
    return place(obj, at, 1, turn, parent)


def bell(parent, sparks):
    """A bell hanging from `parent`'s origin, with a clapper. Returns the clapper's joint."""
    gold = mat(GOLD, 0.28, 0.0, 0.55)
    lathe(gold, BELL, parent)
    ring(gold, (0, 0, 0.03), 0.06, 0.02, parent, turn=(90, 0, 0))
    ring(mat("#e0a020", 0.3, 0, 0.6), (0, 0, -0.6), 0.36, 0.03, parent)
    joint = group((0, 0, -0.1), parent)
    stick(mat("#8a6a30", 0.5, 0, 0.5), (0, 0, 0), (0, 0, -0.5), 0.015, joint)
    ball(mat("#b08030", 0.35, 0, 0.6), (0, 0, -0.56), 0.075, joint)
    glint = mat("#fff2b0", 0.4, 10.0)
    made = []
    for i in range(7):
        s = ball(glint, (0, 0, -50), 0.04, parent)
        made.append((s, TAU * i / 7 + 0.3, 0.6 + 0.4 * ((i * 5) % 7) / 7))
    sparks.append(made)
    return joint


def build():
    sky("#1c0a08", "#3c1c12", 0.8)
    rng = random.Random(14)
    glows = []
    for _ in range(16):
        c = rng.choice((WARM, GOLD, "#ff9a5a", RED, WARM))
        m = mat(c, 0.5, 5.0, own=True)
        ball(m, (rng.uniform(-5, 5), rng.uniform(4, 8), rng.uniform(-1.8, 4.0)), rng.uniform(0.18, 0.32))
        glows.append(m)

    top = (0, 0, 1.72)
    # holly leaves fanning out from the top, berries and a bow in the middle
    leaves = mat(HOLLY, 0.3)
    pale = mat(HOLLY_PALE, 0.3)
    for a, long, tilt, m in ((10, 0.8, 10, leaves), (40, 0.7, 5, pale), (75, 0.6, -5, leaves), (105, 0.6, -5, pale),
                             (140, 0.7, 5, leaves), (170, 0.8, 10, pale), (-20, 0.62, 20, pale), (200, 0.62, 20, leaves)):
        holly_leaf(m, (top[0], top[1] + 0.08, top[2]), long, 0.3, turn=(90 - tilt, -a, 0))
    ribbon = mat(RED, 0.4)
    for side in (-1, 1):
        ball(ribbon, (side * 0.13, -0.02, top[2] - 0.02), (0.13, 0.04, 0.08), turn=(0, side * 20, 0))
        stick(ribbon, (side * 0.03, -0.02, top[2] - 0.04), (side * 0.14, -0.04, top[2] - 0.3), 0.025)
    berry = mat("#e01a28", 0.2)
    for x, z in ((-0.05, 0.1), (0.07, 0.12), (0.0, 0.2), (-0.12, 0.2), (0.13, 0.22), (0.05, 0.28)):
        ball(berry, (x, -0.06, top[2] + z), 0.06)

    sparks = []
    swings, joints = [], []
    for side in (-1, 1):
        pivot = group((side * 0.02, -0.02, top[2] - 0.06))
        hang = group((0, 0, -0.32), pivot)
        stick(ribbon, (0, 0, 0), (0, 0, 0.32), 0.014, hang)
        joints.append(bell(hang, sparks))
        swings.append(pivot)

    light("AREA", (-1.2, -2.6, 2.8), 260, "#ffe6c0", 2.0, aim=(0, 0, 1.2))
    light("POINT", (1.6, -1.2, 0.6), 80, "#ffc890", 0.5)
    light("POINT", (0.0, 1.0, 2.0), 90, "#ffd8a0", 0.4)  # from behind: a gold edge round the bells
    cam = camera((0, -3.2, 1.38), (0, 0, 1.38), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.2
    cam.data.dof.aperture_fstop = 0.5

    def pose(t):
        blink(glows, t, times=1, low=2.5, high=7.0)
        for side, pivot, joint, made in zip((-1, 1), swings, joints, sparks):
            # each bell rests leaning out and swings in and out three times a loop, the two mirrored
            swing = math.sin(TAU * 3 * t)
            angle = side * (37 + 14 * swing)  # at the inside end the lips knock together
            pivot.rotation_euler = (0, math.radians(-angle), 0)
            # the clapper lags behind, so it strikes the side at each end of the swing
            lag = math.sin(TAU * (3 * t - 0.12))
            joint.rotation_euler = (0, math.radians(side * 26 * lag), 0)
            # sparkles burst from the lip at each strike (twice a swing)
            age = (6 * t - 0.5 - 0.12 * 2) % 1.0
            for s, a, k in made:
                if age < 0.55:
                    r = 0.42 + 0.9 * age * k
                    s.location = (r * math.cos(a) * 0.9, r * math.sin(a) * 0.5 - 0.1, -0.62 + 0.25 * age * k * math.sin(a) ** 2)
                    z = 0.085 * k * (1 - age / 0.55)
                    s.scale = (z, z, z)
                else:
                    s.location = (0, 0, -50)

    return FRAMES, pose
