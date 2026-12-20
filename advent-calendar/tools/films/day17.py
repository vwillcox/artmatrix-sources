"""Day 17: an elf at a workbench hammering a wooden toy engine, sparks at every blow."""
from kit import *  # noqa: F401,F403

FRAMES = 54

BENCH = 0.34      # height of the bench top
STRIKE = -60      # the hammer arm's angle (about x) when the hammer lands
RAISED = -138     # ... and wound up


def engine(at):
    """A little wooden toy engine on the bench, facing -x. Returns its group."""
    root = group(at)
    red, wood, gold = mat("#d42a2a", 0.5), mat("#c8935a", 0.7), mat(GOLD, 0.3, 0, 0.6)
    box(wood, (0, 0, 0.03), (0.56, 0.24, 0.05), root, round=0.015)
    cone(red, (-0.08, 0, 0.13), 0.085, 0.085, 0.3, root, turn=(0, -90, 0))  # boiler along -x
    box(red, (0.17, 0, 0.13), (0.18, 0.22, 0.2), root, round=0.02)  # cab
    box(mat("#2a2a40", 0.5), (0.17, 0, 0.245), (0.22, 0.26, 0.03), root, round=0.01)  # its roof
    cone(mat("#2a2a40", 0.5), (-0.17, 0, 0.18), 0.035, 0.05, 0.12, root)  # chimney
    ring(gold, (-0.38, 0, 0.13), 0.06, 0.012, root, turn=(0, 90, 0))
    for x in (-0.18, 0.0, 0.17):
        for side in (-1, 1):
            cone(mat(GOLD, 0.4), (x, side * 0.11, 0.06), 0.06, 0.06, 0.03, root, turn=(side * 90, 0, 0), sides=16)
    return root


def build():
    room("#5a3424", "#4a2c1a", rug=None)
    window((-1.6, 2.95, 1.7), 1.1, 1.1)
    for x, colours in ((1.3, (GREEN, RED)), (1.75, (BLUE, WHITE)), (2.15, (PURPLE, GOLD))):
        present((x, 2.75, 1.42), 0.36, colours)
    box(DARK_BROWN, (1.7, 2.8, 1.38), (1.5, 0.4, 0.06), round=0.01)  # a shelf of finished toys

    wood, dark = mat("#9a6236", 0.7), mat("#5c3a20", 0.8)
    box(wood, (0, -0.5, BENCH - 0.03), (2.2, 0.9, 0.06), round=0.02)
    box(dark, (0, -0.94, BENCH / 2 - 0.03), (2.2, 0.04, BENCH - 0.06), round=0.01)
    for x, y, turn in ((-0.75, -0.55, 20), (-0.6, -0.75, -30)):  # bits on the bench
        box(mat("#e0b070", 0.7), (x, y, BENCH + 0.03), (0.16, 0.08, 0.06), turn=(0, 0, turn), round=0.01)
    cone(mat("#3a7ad8", 0.5), (0.75, -0.6, BENCH), 0.06, 0.06, 0.1)  # a pot of paint
    cone(mat("#5aa0ff", 0.4), (0.75, -0.6, BENCH + 0.1), 0.05, 0.05, 0.005)

    toy = engine((0.08, -0.5, BENCH))
    e = elf((0, 0.05, 0), size=1.0)
    body, head, hat = e["body"], e["head"], e["hat"]
    left, right = e["arms"]
    # the hammer, held in the right hand: a handle on from the fist and a head across it
    end = (0, -0.16, -0.57)
    stick(mat("#b07840", 0.6), (0, 0, -0.36), end, 0.025, right)
    across = (0, 0.8, -0.6)
    stick(mat("#8890a0", 0.3, 0, 0.8), tuple(p - 0.08 * a for p, a in zip(end, across)), tuple(p + 0.08 * a for p, a in zip(end, across)), 0.05, right)

    sparks = sparkles(10, GOLD, 8.0, seed=17)
    lamp = light("POINT", (0.1, -0.7, 1.7), 40, "#ffd090", 0.4)
    light("AREA", (-1.4, -2.4, 2.4), 85, "#ffe2c0", 2.0, aim=(0, -0.3, 0.7))
    light("POINT", (1.2, 1.0, 1.6), 40, "#9ab8ff", 0.5)  # cool rim from the window side
    cam = camera((0.1, -2.85, 1.35), (0.08, -0.2, 0.82), lens=50)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 2.65
    cam.data.dof.aperture_fstop = 1.0

    def arm_angle(p):
        if p < 0.5:
            return STRIKE + (RAISED - STRIKE) * ease(p / 0.5)
        if p < 0.6:
            return RAISED
        if p < 0.72:
            u = (p - 0.6) / 0.12
            return RAISED + (STRIKE - RAISED) * u * u
        return STRIKE - 10 * bump(p, 0.72, 0.86)

    def pose(t):
        p = (3 * t + 0.5) % 1.0  # three blows a loop; frame 0 has the hammer up
        right.rotation_euler = (math.radians(arm_angle(p)), 0, math.radians(-5))
        left.rotation_euler = (math.radians(-52), 0, math.radians(-24))
        hit = bump(p, 0.72, 0.84)
        toy.scale = (1 + 0.08 * hit, 1 + 0.08 * hit, 1 - 0.12 * hit)
        body.rotation_euler = (math.radians(4 * hit + 3 * between(p, 0.0, 0.5) * (1 - between(p, 0.6, 0.72))), 0, math.radians(-4 * wave(t, 1)))
        head.rotation_euler = (math.radians(8 * hit + 5 * wave(t, 3, 0.2)), 0, math.radians(10 * wave(t, 1, 0.1)))
        hat.rotation_euler = (math.radians(18 * bump(p, 0.72, 0.95) * wave(t, 12)), math.radians(-30), 0)
        lamp.data.energy = 40 + 40 * hit
        for i, (s, a, b, c) in enumerate(sparks):
            age = (p - 0.72) / 0.2
            if 0 <= age < 1:
                ang = math.pi * (0.1 + 0.8 * a)
                s.location = (0.25 + 0.5 * age * math.cos(ang) * (0.6 + 0.6 * b), -0.55 - 0.1 * c,
                              BENCH + 0.28 + 0.45 * age * math.sin(ang) * (0.6 + 0.6 * b) - 0.3 * age * age)
                k = 0.05 * (1 - age) * (0.7 + 0.6 * c)
                s.scale = (k, k, k)
            else:
                s.location = (0, 0, -50)

    return FRAMES, pose
