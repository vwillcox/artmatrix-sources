"""Day 8: a stocking on the mantelpiece, sweets dropping in one after another."""
from kit import *  # noqa: F401,F403

FRAMES = 54

HOOK = (0.0, 1.82, 2.3)


def stocking(parent):
    """A red stocking hanging from parent's origin, its toe to the right."""
    felt, cuff, trim = mat("#c8182a", 0.85), mat("#f6f2ea", 1.0), mat(GREEN, 0.8)
    cone(felt, (0, 0, -0.95), 0.25, 0.25, 0.75, parent, sides=24, size=(1, 0.62, 1))
    for z in (-0.5, -0.66):
        cone(trim, (0, 0, z), 0.255, 0.255, 0.06, parent, sides=24, size=(1, 0.63, 1))
    ball(felt, (-0.04, 0, -0.95), (0.27, 0.16, 0.24), parent)  # the heel
    ball(felt, (0.2, 0, -1.02), (0.36, 0.165, 0.2), parent, turn=(0, 8, 0))  # the foot
    ball(trim, (0.47, 0, -1.04), (0.14, 0.15, 0.16), parent)  # the toe
    ball(trim, (-0.14, 0, -1.0), (0.13, 0.14, 0.15), parent)  # a patch on the heel
    cone(cuff, (0, 0, -0.27), 0.31, 0.31, 0.27, parent, sides=24, size=(1, 0.66, 1))
    for i in range(10):
        a = TAU * i / 10
        ball(cuff, (0.31 * math.cos(a), 0.2 * math.sin(a), -0.13 + 0.04 * (i % 2)), 0.06, parent)  # fluff
    stick(mat(GOLD, 0.3, 0, 0.8), (0, 0.0, 0.0), (0, 0.0, -0.08), 0.015, parent)


def wrapped(colour, parent=None):
    root = group((0, 0, -50), parent)
    ball(colour, (0, 0, 0), (0.11, 0.08, 0.08), root)
    for side in (-1, 1):
        cone(colour, (side * 0.1, 0, 0), 0.0, 0.06, 0.09, root, turn=(0, side * 90, 0), sides=8)
    return root


def lolly(colour, parent=None):
    root = group((0, 0, -50), parent)
    stick(mat(WHITE, 0.5), (0, 0, 0), (0, 0, -0.3), 0.012, root)
    cone(colour, (0, -0.03, 0.0), 0.11, 0.11, 0.06, root, turn=(90, 0, 0))
    ring(WHITE, (0, -0.062, 0.03), 0.06, 0.012, root, turn=(90, 0, 0))
    return root


def coin(parent=None):
    root = group((0, 0, -50), parent)
    cone(mat(GOLD, 0.25, 0, 0.9), (0, 0.025, 0), 0.1, 0.1, 0.05, root, turn=(90, 0, 0))
    return root


def cane(parent=None):
    root = group((0, 0, -50), parent)
    for i in range(6):
        cone(RED if i % 2 else WHITE, (0, 0, -0.3 + i * 0.06), 0.022, 0.022, 0.062, root, sides=10)
    ring(RED, (0.06, 0, 0.06), 0.06, 0.022, root, turn=(90, 0, 0))
    return root


def build():
    room("#7a3a2c", "#5a3520", rug=None)
    fire = fireplace((0, 2.6, 0))
    bulbs = string_lights((-1.4, 2.0, 2.42), (1.4, 2.0, 2.42), count=9, sag=0.12)
    for x in (-1.0, 1.0):
        for a in (0, 70, 140):
            r = math.radians(a)
            ball(mat("#1f6a34", 0.4), (x + 0.16 * math.cos(r), 2.3 + 0.1 * math.sin(r), 2.45), (0.17, 0.07, 0.02), turn=(0, 0, a))
        ball(mat(RED, 0.3), (x, 2.3, 2.5), 0.05)

    hook = group(HOOK)
    sock = group((0, 0, 0), hook)
    stocking(sock)
    # sweets already poking out of the top, which jiggle with it
    top = cane(sock)
    top.location, top.rotation_euler = (-0.12, 0.0, 0.12), (0, math.radians(-15), 0)
    pop = lolly(RED, sock)
    pop.location, pop.rotation_euler = (0.13, 0.02, 0.2), (0, math.radians(18), 0)
    peek = wrapped(PURPLE, sock)
    peek.location, peek.rotation_euler = (0.0, -0.08, 0.04), (0, 0, math.radians(20))

    rng = random.Random(8)
    falling = []
    makers = (lambda: wrapped(GOLD), coin, lambda: wrapped(BLUE), cane, lambda: lolly(GREEN), lambda: wrapped(RED))
    for i, make in enumerate(makers):
        falling.append((make(), i / len(makers), rng.uniform(-0.12, 0.12), rng.uniform(-1, 1) * 400, rng.uniform(0, 360)))

    light("AREA", (-0.6, -0.6, 3.4), 70, "#ffe2c0", 2.0, aim=(0, 1.95, 1.9))
    light("POINT", (1.2, 0.6, 1.2), 30, "#ffb070", 0.6)
    camera((0, -1.0, 1.95), (0, 2.0, 1.9), lens=46)

    def pose(t):
        flicker(fire, t, power=220)
        blink(bulbs, t, times=1, low=2.0, high=6.0)
        swing = squash = 0.0
        for obj, start, dx, spin, turn in falling:
            u = ((t - start) % 1.0) / 0.22
            if u < 1:
                obj.location = (HOOK[0] + dx * (1 - u), HOOK[1] - 0.02, HOOK[2] + 1.35 - 1.45 * u * u)
                obj.rotation_euler = (math.radians(turn * 0.3), math.radians(turn + spin * u), 0)
            else:
                obj.location = (0, 0, -50)
            # each landing gives the stocking a little dip and swing
            after = ((t - start - 0.22) % 1.0)
            if after < 0.2:
                d = math.exp(-after * 18)
                squash += 0.06 * d * math.cos(after * 60)
                swing += 5 * d * math.sin(after * 50) * (1 if dx > 0 else -1)
        sock.location = (0, 0, -0.04 * squash)
        sock.scale = (1 + 0.5 * squash, 1, 1 - squash)
        hook.rotation_euler = (0, math.radians(swing), 0)

    return FRAMES, pose
