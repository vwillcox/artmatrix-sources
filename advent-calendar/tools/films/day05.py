"""Day 5: a present wobbles, its bow pops, the lid lifts and a burst of stars flies out."""
from kit import *  # noqa: F401,F403

FRAMES = 54


def star_shape(material, size=0.1, parent=None, thick=0.35):
    """A five-pointed star, flat in its xz plane (facing -y), size from middle to point."""
    bm = bmesh.new()
    front, back = [], []
    for i in range(10):
        a = math.pi / 2 + math.pi * i / 5
        r = 1.0 if i % 2 == 0 else 0.45
        front.append(bm.verts.new((r * math.cos(a), -thick / 2, r * math.sin(a))))
        back.append(bm.verts.new((r * math.cos(a), thick / 2, r * math.sin(a))))
    mid_f, mid_b = bm.verts.new((0, -thick, 0)), bm.verts.new((0, thick, 0))
    for i in range(10):
        j = (i + 1) % 10
        bm.faces.new((front[j], front[i], mid_f))
        bm.faces.new((back[i], back[j], mid_b))
        bm.faces.new((front[i], front[j], back[j], back[i]))
    obj = from_bmesh(bm, material, smooth=False)
    return place(obj, (0, 0, -50), size, (0, 0, 0), parent)


def build():
    room("#6a3a2a", "#5a3520", rug=DARK_GREEN)
    bulbs = string_lights((-4.5, 2.7, 3.6), (4.5, 2.7, 3.6), count=14, sag=1.0)
    bulbs += string_lights((-4.5, 2.7, 2.2), (4.5, 2.7, 2.4), count=12, sag=0.7)
    paper, ribbon = RED, GOLD
    W, H = 1.0, 0.72
    box_root = group((0, -0.4, 0))
    box(paper, (0, 0, H / 2), (W, W, H), box_root, round=0.03)
    box(ribbon, (0, 0, H / 2), (W * 0.18, W * 1.02, H * 1.0), box_root, round=0.01)
    box(ribbon, (0, 0, H / 2), (W * 1.02, W * 0.18, H * 1.0), box_root, round=0.01)
    glow = mat("#ffe08a", 0.5, 0.0, own=True)  # inside the box, lit up when it opens
    box(glow, (0, 0, H - 0.02), (W * 0.94, W * 0.94, 0.02), box_root, round=0)

    lid = group((0, 0, H), box_root)
    box(paper, (0, 0, 0.09), (W * 1.08, W * 1.08, 0.18), lid, round=0.03)
    box(ribbon, (0, 0, 0.09), (W * 0.18, W * 1.1, 0.19), lid, round=0.01)
    box(ribbon, (0, 0, 0.09), (W * 1.1, W * 0.18, 0.19), lid, round=0.01)
    bow = group((0, 0, 0.18), lid)
    gold = mat(ribbon, 0.35)
    for side in (-1, 1):
        ball(gold, (side * 0.17, 0, 0.1), (0.2, 0.08, 0.13), bow, turn=(0, side * 30, 0))
        ball(gold, (side * 0.1, -0.08, 0.02), (0.06, 0.04, 0.12), bow, turn=(0, side * -20, 0))
    ball(gold, (0, 0, 0.06), 0.07, bow)

    inside = light("POINT", (0, -0.4, H + 0.1), 0, "#ffd070", 0.3)
    rng = random.Random(5)
    star_gold = mat(GOLD, 0.4, 6.0)
    star_pale = mat("#fff2b8", 0.4, 8.0)
    stars_ = []
    for i in range(16):
        s = star_shape(star_pale if i % 3 == 0 else star_gold, 0.1)
        a = (i / 15 - 0.5) * 2 + rng.uniform(-0.1, 0.1)
        stars_.append((s, 2.4 * a, rng.uniform(-1.0, 0.0), rng.uniform(2.8, 4.4), rng.uniform(0, 0.12),
                       rng.uniform(0.13, 0.2), rng.choice((-1, 1)) * rng.uniform(1, 2.5)))

    light("AREA", (-1.4, -3.4, 3.4), 300, "#ffe2c0", 2.5, aim=(0, -0.4, 0.5))
    light("POINT", (2.0, -1.5, 1.2), 60, "#ffb070", 0.6)
    cam = camera((0, -4.0, 1.2), (0, -0.4, 1.0), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.6
    cam.data.dof.aperture_fstop = 0.5

    def pose(t):
        blink(bulbs, t, times=1, low=2.0, high=6.0)
        # a little shake first: something inside wants out
        shake = bump(t, 0.02, 0.16)
        box_root.rotation_euler = (0, math.radians(4 * shake * wave(t, 18)), 0)
        box_root.location = (0, -0.4, 0.03 * shake * abs(wave(t, 9)))
        # the lid flies up (and wobbles), then drops back with a little bounce
        up = between(t, 0.17, 0.27) * (1 - between(t, 0.6, 0.72))
        bounce = 0.06 * bump(t, 0.72, 0.8) + 0.02 * bump(t, 0.8, 0.85)
        lid.location = (0, 0.3 * up, H + 0.6 * up + bounce)
        lid.rotation_euler = (math.radians(-38 * up + 6 * up * wave(t, 3)), math.radians(8 * up * wave(t, 2, 0.2)), 0)
        # the bow pops up first, springing, and settles once the lid is back
        pop = between(t, 0.12, 0.17) * (1 - between(t, 0.78, 0.9))
        spring = 1 + 0.25 * bump(t, 0.13, 0.22) - 0.1 * bump(t, 0.22, 0.3)
        bow.location = (0, 0, 0.18 + 0.08 * pop)
        bow.scale = (spring, spring, spring * (1 + 0.15 * pop))
        open_ = between(t, 0.18, 0.24) * (1 - between(t, 0.6, 0.7))
        glow_of(glow, 6.0 * open_)
        inside.data.energy = 220 * open_
        for s, vx, vy, vz, delay, size, spin in stars_:
            age = (t - 0.22 - delay) / 0.5
            if 0 < age < 1:
                s.location = (vx * age, -0.4 + vy * age, H + 0.1 + vz * age - 3.2 * age * age)
                k = size * min(1.0, age * 8) * (1 - age ** 3)
                s.scale = (k, k, k)
                s.rotation_euler = (0, spin * age * 4, 0)
            else:
                s.location = (0, 0, -50)

    return FRAMES, pose
