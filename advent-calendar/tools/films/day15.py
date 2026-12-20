"""Day 15: a Christmas pudding on a plate, holly on top, blue brandy flames licking over its upper half."""
from kit import *  # noqa: F401,F403

FRAMES = 54

HOLLY = "#11612e"

# the pudding's outline from the top down to its foot: (radius, height)
DOME = ((0.0, 0.66), (0.2, 0.645), (0.36, 0.58), (0.48, 0.47), (0.56, 0.33), (0.6, 0.19), (0.6, 0.07), (0.55, 0.0), (0.0, 0.0))
# a teardrop flame standing on its base
FLAME = ((0.0, 0.0), (0.09, 0.02), (0.13, 0.07), (0.12, 0.14), (0.08, 0.22), (0.035, 0.3), (0.0, 0.36))


def lathe(material, outline, parent=None, around=32, at=(0, 0, 0)):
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
    return place(from_bmesh(bm, material), at, 1, (0, 0, 0), parent)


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
    return place(from_bmesh(bm, material, smooth=False), at, 1, turn, parent)


def surface(a, z):
    """A point on the pudding at angle a and height z, and its radius there."""
    for (r0, z0), (r1, z1) in zip(DOME, DOME[1:]):
        if z1 <= z <= z0:
            r = r0 + (r1 - r0) * (z0 - z) / max(z0 - z1, 1e-6)
            return (r * math.cos(a), r * math.sin(a), z), r
    return (0, 0, z), 0


def build():
    sky("#1a0a0a", "#341612", 0.7)
    ground("#5c1420", rough=0.8)  # a red tablecloth
    rng = random.Random(15)
    for _ in range(4):  # warm lights far behind, out of focus
        ball(mat(rng.choice(("#c87830", "#b85a30", "#d89840")), 0.5, 0.5), (rng.uniform(-2.6, 2.6), rng.uniform(4, 5.5), rng.uniform(0.9, 1.9)), rng.uniform(0.2, 0.32))

    PLATE = 0.06
    cone(mat("#eef0f6", 0.25), (0, 0, 0), 1.0, 1.05, PLATE, sides=48)
    ring(mat(GOLD, 0.3, 0, 0.7), (0, 0, PLATE), 0.93, 0.025)

    pud = group((0, 0, PLATE))
    lathe(mat("#4a2212", 0.45), DOME, pud)
    for i in range(8):  # fruit
        a = rng.uniform(0, TAU)
        p, r = surface(a, rng.uniform(0.08, 0.42))
        ball(mat("#1e0a06" if i % 3 else "#8a1a12", 0.4), (p[0] * 1.0, p[1] * 1.0, p[2]), rng.uniform(0.025, 0.04), pud)
    # brandy butter over the top, dripping down
    cream = mat("#f6ecd2", 0.35)
    lathe(cream, [(r + 0.015, z + 0.012) for r, z in DOME[:3]] + [(0.37, 0.56), (0.0, 0.56)], pud)
    for i in range(13):
        a = TAU * i / 13 + rng.uniform(-0.1, 0.1)
        drop = rng.uniform(0.08, 0.2)
        p, r = surface(a, 0.6 - drop / 2)
        ball(cream, (p[0] * 1.0, p[1] * 1.0, p[2]), (0.085, 0.085, drop / 2 + 0.06), pud, turn=(0, 0, math.degrees(a)))
        ball(cream, (p[0] * 1.03, p[1] * 1.03, p[2] - drop / 2 + 0.01), 0.045, pud)
    # holly on top
    leaf = mat(HOLLY, 0.35)
    for k, turn in enumerate((20, 140, 260)):
        holly_leaf(leaf, (0, 0, 0.7), 0.46, 0.22, pud, turn=(0, -12, turn - 30))
    for dx, dy in ((0.0, -0.07), (0.07, 0.01), (-0.06, 0.02)):
        ball(mat("#e8101c", 0.25, 0.4), (dx, dy, 0.76), 0.065, pud)

    # the brandy flame: tongues licking up all over its upper half, each with a pale core
    blue = mat("#2f63ff", 0.5, 4.0, alpha=0.35, own=True)
    core = mat("#9cc4ff", 0.5, 5.0, alpha=0.4, own=True)
    flames = []
    # two rings of tongues all the way round, the front too (they're see-through, so the pudding
    # shows behind them), from its middle up over the top
    for ring_i, (count, z_lo, z_hi, s_lo, s_hi) in enumerate(((9, 0.3, 0.37, 0.8, 1.0), (7, 0.44, 0.52, 0.9, 1.1))):
        for i in range(count):
            a = TAU * (i + 0.5 * ring_i) / count + rng.uniform(-0.12, 0.12)
            p, r = surface(a, rng.uniform(z_lo, z_hi))
            lean = 6 + 6 * ring_i  # flames rise: they lean out only a little
            f = group((p[0] * 1.04, p[1] * 1.04, p[2]), pud, turn=(0, 0, 0))
            f.rotation_euler = (0, math.radians(lean), a)
            lathe(blue, FLAME, f, 16)
            if ring_i:  # pale cores only in the upper tongues: over the dark pudding they cost too much JPEG
                lathe(core, [(r * 0.5, z * 0.55) for r, z in FLAME], f, 12)
            # tall, thin tongues that lick up over the pudding rather than sit on it like drops
            flames.append((f, a, lean, rng.uniform(s_lo, s_hi), rng.random(), rng.choice((3, 4, 5)), rng.choice((7, 8, 9)), 0.85, 1.5))
    for x, y, size, ph in ((-0.12, 0.12, 1.5, 0.3), (0.14, 0.1, 1.3, 0.7)):  # behind the holly
        top = group((x, y, 0.64), pud)
        lathe(blue, FLAME, top, 16)
        lathe(core, [(r * 0.5, z * 0.55) for r, z in FLAME], top, 12)
        flames.append((top, 0, 0, size, ph, 4, 7, 1.0, 1.0))

    glow = light("POINT", (0, -0.3, 1.2), 45, "#5a86ff", 0.6)
    light("AREA", (-1.6, -2.6, 2.8), 110, "#ffd8b0", 2.0, aim=(0, 0, 0.4))
    light("POINT", (1.4, 1.6, 1.4), 40, "#ff9a5a", 0.6)  # warm rim from behind
    cam = camera((0, -2.35, 1.15), (0, 0, 0.48), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 2.45
    cam.data.dof.aperture_fstop = 0.9

    def pose(t):
        for f, a, lean, size, ph, k1, k2, thin, tall in flames:
            h = tall * size * (1 + 0.28 * wave(t, k1, ph) + 0.14 * wave(t, k2, ph * 3))
            f.scale = (thin * size * (1 - 0.1 * wave(t, k1, ph)), thin * size, h)
            f.rotation_euler = (math.radians(6 * wave(t, k2 - 4, ph)), math.radians(lean + 8 * wave(t, 3, ph)), a)
        k = 1 + 0.18 * wave(t, 5) + 0.1 * wave(t, 9, 0.3)
        glow_of(blue, 4.0 * k)
        glow_of(core, 5.0 * k)
        glow.data.energy = 45 * k

    return FRAMES, pose
