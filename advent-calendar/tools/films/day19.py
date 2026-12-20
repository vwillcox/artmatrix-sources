"""Day 19: a cracker pulled - a tug, a BANG of sparks, a paper crown flies up and floats down."""
from kit import *  # noqa: F401,F403

FRAMES = 54

Z = 0.62          # height the cracker is held at
BANG = 0.22       # when it goes off
LAND = 0.72       # when the crown lands on the table
DARK = 0.88       # the picture fades to dark around here and comes back with the cracker whole

# half a cracker from its middle (height 0) out to its end, spun about z: (radius, height)
HALF = ((0.0, 0.0), (0.16, 0.0), (0.16, 0.36), (0.13, 0.43), (0.075, 0.5), (0.08, 0.55), (0.13, 0.65), (0.155, 0.76), (0.0, 0.76))


def lathe(material, outline, parent=None, around=28, turn=(0, 0, 0)):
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
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return place(from_bmesh(bm, material), (0, 0, 0), 1, turn, parent)


def star_shape(material, size=0.1, parent=None, thick=0.35, points=5, inner=0.45):
    """A star flat in its xz plane (facing -y), size from middle to point."""
    bm = bmesh.new()
    front, back = [], []
    for i in range(2 * points):
        a = math.pi / 2 + math.pi * i / points
        r = 1.0 if i % 2 == 0 else inner
        front.append(bm.verts.new((r * math.cos(a), -thick / 2, r * math.sin(a))))
        back.append(bm.verts.new((r * math.cos(a), thick / 2, r * math.sin(a))))
    mid_f, mid_b = bm.verts.new((0, -thick, 0)), bm.verts.new((0, thick, 0))
    n = 2 * points
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[j], front[i], mid_f))
        bm.faces.new((back[i], back[j], mid_b))
        bm.faces.new((front[i], front[j], back[j], back[i]))
    return place(from_bmesh(bm, material, smooth=False), (0, 0, -50), size, (0, 0, 0), parent)


def crown(material, points=7, across=0.2, tall=0.13):
    """A paper crown: a band with a zigzag top."""
    bm = bmesh.new()
    low, high = [], []
    n = 2 * points
    for i in range(n):
        a = TAU * i / n
        x, y = across * math.cos(a), across * math.sin(a)
        low.append(bm.verts.new((x, y, 0)))
        high.append(bm.verts.new((x * 1.04, y * 1.04, tall if i % 2 == 0 else tall * 0.4)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((low[i], low[j], high[j], high[i]))
    return place(from_bmesh(bm, material, smooth=False), (0, 0, -50))


def half(side, paper, gold):
    """One half of the cracker and the hand pulling it, its middle at the group's origin."""
    root = group((0, 0, Z))
    lathe(paper, HALF, root, turn=(0, side * 90, 0))
    for x, r, w in ((0.06, 0.163, 0.018), (0.3, 0.163, 0.018), (0.74, 0.158, 0.02)):
        ring(gold, (side * x, 0, 0), r, w, root, turn=(0, 90, 0))
    for k in range(3):  # gold stars stuck on the paper
        star_shape(gold, 0.035, root, 0.2).location = (side * (0.13 + 0.08 * k), -0.16, 0.05 * (1 if k % 2 else -1))
    sleeve = mat(GREEN if side < 0 else RED, 0.8)
    hand = group((side * 0.84, 0, 0), root)
    ball(SKIN, (0, 0, 0), (0.12, 0.11, 0.12), hand)
    ball(SKIN, (-side * 0.06, -0.08, 0.05), (0.045, 0.04, 0.04), hand)  # thumb round the front
    cone(sleeve, (side * 0.1, 0, 0), 0.14, 0.15, 0.9, hand, turn=(0, side * 90, 0))
    ring(WHITE, (side * 0.12, 0, 0), 0.14, 0.04, hand, turn=(0, 90, 0))
    return root


def build():
    sky("#1a0a08", "#30140e", 0.6)
    ground("#123a26", rough=0.8)  # a green tablecloth
    rng = random.Random(19)
    for _ in range(4):
        ball(mat(rng.choice(("#c87830", "#b85a30", "#d8a040")), 0.5, 0.4), (rng.uniform(-2.4, 2.4), rng.uniform(3.5, 5), rng.uniform(0.8, 2.0)), rng.uniform(0.2, 0.3))
    paper, gold = mat("#d0182a", 0.4), mat(GOLD, 0.3, 0.3, 0.6)
    left, right = half(-1, paper, gold), half(1, paper, gold)

    hat = crown(mat("#ffd23c", 0.6, 0.5))
    hat_spot = (0.0, -0.1, 0.0)  # on the table under the cracker's gap (it stands 0.13 high; the cracker is 0.46 up)
    FRONT = -0.45  # the crown's y while it's level with the cracker: well in front of it (paper 0.16 + crown 0.21)
    boom = star_shape(mat("#fff0a0", 0.4, 9.0), 0.1, None, 0.1, points=9, inner=0.5)
    flash = light("POINT", (0, -0.4, Z), 0, "#fff0c0", 0.3)
    spark_gold, spark_pale = mat(GOLD, 0.4, 7.0), mat("#fff4c8", 0.4, 9.0)
    sparks = []
    for i in range(16):
        s = star_shape(spark_pale if i % 3 == 0 else spark_gold, 0.05, None, 0.3)
        a = TAU * i / 16 + rng.uniform(-0.15, 0.15)
        sparks.append((s, a, rng.uniform(0.9, 1.6), rng.uniform(0, 0.04), rng.choice((-1, 1)) * rng.uniform(2, 5)))

    light("AREA", (-1.2, -2.6, 2.6), 110, "#ffe2c0", 2.5, aim=(0, 0, Z))
    light("POINT", (1.3, 1.2, 1.4), 40, "#ff9a5a", 0.6)
    cam = camera((0, -2.45, 1.08), (0, 0, 0.7), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 2.45
    cam.data.dof.aperture_fstop = 1.0
    # a dark veil just in front of the lens for the fade back to the start
    veil = mat("#0a0504", 1.0, alpha=0.0, own=True)
    sheet = box(veil, (0, 0, 0), (2, 0.01, 2), cam, round=0)
    sheet.location, sheet.rotation_euler = (0, 0, -0.3), (math.radians(90), 0, 0)

    def pose(t):
        live = t < 0.94  # once dark, everything is back as it started
        tug = bump(t, 0.04, BANG) if live else 0
        apart = (between(t, BANG, BANG + 0.04) if live else 0)
        settle = between(t, BANG + 0.04, BANG + 0.2) if live else 0
        shake = 0.012 * tug * wave(t, 20)
        for side, part in ((-1, left), (1, right)):
            x = side * (0.03 * tug + 0.32 * apart - 0.08 * settle) + shake * side
            part.location = (x, 0, Z + 0.06 * apart * (1 - settle) + 0.01 * wave(t, 2, side * 0.2))
            part.rotation_euler = (0, math.radians(side * (-3 * tug * wave(t, 6) + 22 * apart - 14 * settle)), math.radians(side * 6 * apart))
        # the bang: a burst, a flash and sparks
        b = bump(t, BANG - 0.01, BANG + 0.09) if live else 0
        boom.location = (0, -0.55, Z) if b > 0 else (0, 0, -50)  # in front of the crown it throws out
        k = 0.38 * b
        boom.scale = (k, k, k)
        boom.rotation_euler = (0, 2 * t, 0)
        flash.data.energy = 900 * b
        for s, a, speed, delay, spin in sparks:
            age = (t - BANG - delay) / 0.32
            if live and 0 < age < 1:
                s.location = (speed * math.cos(a) * age, -0.3 - 0.2 * age, Z + speed * math.sin(a) * age * 0.8 - 0.6 * age * age)
                k = 0.05 * min(1, age * 6) * (1 - age ** 2)
                s.scale = (k, k, k)
                s.rotation_euler = (0, spin * age, 0)
            else:
                s.location = (0, 0, -50)
        # the crown: up out of the middle, then down like a leaf onto the table
        if not live or t < BANG:
            hat.location = (0, 0, -50)
        elif t < BANG + 0.12:
            # up out of the bang, in front of the cracker, never through it
            u = (t - BANG) / 0.12
            hat.location = (0, FRONT, Z + 0.75 * (1 - (1 - u) ** 2))
            hat.rotation_euler = (math.radians(70 * (1 - u) + 20), math.radians(200 * u), math.radians(90 * u))
        elif t < LAND:
            # swaying down in front of the cracker; only once it's below the cracker (its top
            # under 0.46) does it drift back to land under the gap
            u = (t - BANG - 0.12) / (LAND - BANG - 0.12)
            sway = math.sin(math.pi * 3 * u)
            back = between(u, 0.8, 1.0)
            hat.location = (0.25 * sway + hat_spot[0] * u, FRONT + (hat_spot[1] - FRONT) * back, (Z + 0.75) * (1 - u) + hat_spot[2] * u)
            hat.rotation_euler = (math.radians(20 * (1 - u)), math.radians(25 * sway * (1 - u)), math.radians(90 + 40 * u))
        else:
            hat.location = hat_spot
            hat.rotation_euler = (0, 0, math.radians(130))
        # fade to dark and back
        principled(veil).inputs["Alpha"].default_value = between(t, DARK, 0.94) if t < 0.94 else 1 - between(t, 0.94, 1.0)

    return FRAMES, pose
