"""Day 6: a penguin sliding on its belly across the ice, snow spraying up behind it."""
from kit import *  # noqa: F401,F403

FRAMES = 54

ICE = "#7a9ed2"
ICE_DEEP = "#46689f"


def penguin():
    """A penguin lying on its belly, heading +x. Returns its parts, to move."""
    black, white, orange = mat("#1a1c26", 0.45), mat("#f6f8ff", 0.5), mat("#ff9a1e", 0.45)
    root = group()
    body = group((0, 0, 0.26), root)
    ball(black, (0, 0, 0.02), (0.6, 0.3, 0.25), body)
    ball(white, (0.04, 0, -0.04), (0.56, 0.28, 0.21), body)  # the white belly, underneath and in front
    head = group((0.52, 0, 0.12), body)
    ball(black, (0, 0, 0), 0.22, head)
    for side in (-1, 1):
        ball(white, (0.05, side * 0.11, -0.03), (0.13, 0.12, 0.13), head)
        ball(BLACK, (0.1, side * 0.17, 0.06), 0.035, head)
        ball(mat(WHITE, 0.3, 2.0), (0.115, side * 0.195, 0.075), 0.011, head)
    cone(orange, (0.17, 0, 0.0), 0.06, 0.005, 0.2, head, turn=(0, 90, 0), sides=12, size=(1, 0.7, 1))
    flippers = []
    for side in (-1, 1):
        joint = group((0.12, side * 0.26, 0.04), body)
        ball(black, (-0.22, side * 0.08, 0), (0.28, 0.07, 0.035), joint, turn=(0, 0, side * 20))
        flippers.append((joint, side))
    feet = []
    for side in (-1, 1):
        joint = group((-0.56, side * 0.1, -0.06), body)
        ball(orange, (-0.08, 0, 0), (0.11, 0.06, 0.03), joint)
        feet.append(joint)
    ball(black, (-0.62, 0, 0.0), (0.1, 0.07, 0.04), body)  # its tail
    return {"root": root, "body": body, "head": head, "flippers": flippers, "feet": feet}


def build():
    sky("#22367c", "#ee9c78", 0.8)
    ground(ICE, rough=0.25)
    # far snowy hills and an iceberg, so far off they barely move
    for x, y, w, h in ((-9, 26, 9, 2.6), (2, 30, 12, 3.4), (12, 26, 8, 2.2)):
        ball(mat("#c4cdee", 0.9), (x, y, 0), (w, 3, h))
    cone(mat("#a8c4f0", 0.5), (6.5, 20, 0), 2.2, 0.6, 2.4, sides=6, turn=(0, 0, 20))

    rng = random.Random(6)
    near = []  # streaks and lumps on the ice, sliding past
    streak = mat("#dfe8ff", 0.2, 0.1)
    deep = mat(ICE_DEEP, 0.2)
    for i in range(12):
        x0 = i * 10 / 12 + rng.uniform(0, 0.5)
        y = rng.uniform(-1.3, 1.6)
        m = streak if i % 2 else deep
        near.append((box(m, (0, y, 0.004), (rng.uniform(0.4, 1.0), 0.04, 0.006), round=0), x0, y, 0.004))
    for i in range(4):
        x0 = i * 2.5 + 1.2
        y = rng.choice((-1.1, 1.3, 1.8))
        near.append((ball(mat("#d8e2fa", 0.9), (0, y, 0), (0.3, 0.22, 0.12)), x0, y, 0))
    mid = []  # drifts and blocks of ice further back
    for i in range(6):
        x0 = i * 16 / 6 + rng.uniform(0, 1)
        y = rng.uniform(4.5, 6.5)
        if i % 2:
            obj = ball(mat("#ccd6f4", 0.9), (0, y, 0), (rng.uniform(0.8, 1.4), 0.6, rng.uniform(0.25, 0.45)))
        else:
            obj = box(mat("#8cb6e8", 0.3), (0, y, 0.2), (0.6, 0.5, 0.5), turn=(0, 0, rng.uniform(0, 45)), round=0.08)
        mid.append((obj, x0, y, obj.location.z))

    bird = penguin()
    spray = [(ball(mat("#ffffff", 0.6, 0.8), (0, 0, -50), 0.03), rng.random(), rng.random(), rng.random()) for _ in range(16)]

    light("SUN", (0, 0, 10), 2.4, "#ffc89a", 3, aim=(4, 3, -2.5))
    light("POINT", (-1.0, -2.2, 1.4), 60, "#e0f0ff", 0.6)
    camera((0.35, -3.5, 1.05), (0.35, 0, 0.3), lens=50)

    def scroll(layer, span, t):
        for obj, x0, y, z in layer:
            obj.location = ((x0 - span * t) % span - span / 2, y, z)

    def pose(t):
        scroll(near, 10, t)
        scroll(mid, 16, t)
        body, head = bird["body"], bird["head"]
        body.location = (0, 0, 0.26 + 0.02 * abs(wave(t, 3)))
        body.rotation_euler = (math.radians(3 * wave(t, 2)), math.radians(-3 + 2 * wave(t, 3, 0.2)), 0)
        head.rotation_euler = (math.radians(6 * wave(t, 1)), math.radians(-8 + 4 * wave(t, 2)), math.radians(10 * wave(t, 1, 0.25)))
        for joint, side in bird["flippers"]:
            joint.rotation_euler = (math.radians(side * (25 + 15 * wave(t, 2))), 0, 0)
        for i, joint in enumerate(bird["feet"]):
            joint.rotation_euler = (0, math.radians(20 * wave(t, 4, i * 0.5)), 0)
        # snow kicked up from under its belly, flying back and settling
        for s, a, b, c in spray:
            age = (3 * t + a) % 1.0
            s.location = (-0.3 - 1.4 * age, (b - 0.5) * 0.6, 0.05 + 0.5 * age * (0.4 + c) - 0.6 * age * age)
            k = 0.05 * (1 - age) * (0.6 + 0.8 * c)
            s.scale = (k, k, k)

    return FRAMES, pose
