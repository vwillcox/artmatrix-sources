"""Day 4: gingerbread biscuits cooling on a tray; one sits up, waves, and lies back down."""
from kit import *  # noqa: F401,F403

FRAMES = 54

GINGER = "#b8692c"
ICING = "#fbf6ec"


def biscuit(at, turn=0, parent=None, buttons=(RED, GREEN)):
    """A gingerbread man lying face up, his feet towards -y. Returns him and his right arm."""
    dough = mat(GINGER, 0.75)
    root = group(at, parent, turn=(0, 0, turn))
    body = group((0, 0, 0), root)  # turns about his feet to sit up
    core = group((0, 0.42, 0.05), body)
    ball(dough, (0, 0.38, 0), (0.2, 0.2, 0.05), core)
    ball(dough, (0, 0.05, 0), (0.17, 0.23, 0.05), core)
    for side in (-1, 1):
        ball(dough, (side * 0.1, -0.27, 0), (0.08, 0.17, 0.05), core, turn=(0, 0, side * -12))
    ball(dough, (-0.2, 0.12, 0), (0.16, 0.07, 0.05), core, turn=(0, 0, 20))
    arm = group((0.12, 0.14, 0), core)
    ball(dough, (0.1, 0, 0), (0.15, 0.07, 0.05), arm)
    ice = mat(ICING, 0.5, 0.2)
    for side in (-1, 1):
        ball(BLACK, (side * 0.065, 0.42, 0.045), 0.025, core)
    for i in range(5):
        a = math.radians(200 + i * 35)
        ball(ice, (0.08 * math.cos(a), 0.36 + 0.06 * math.sin(a), 0.045), 0.012, core)
    for i, c in enumerate(buttons + (buttons[0],)):
        ball(mat(c, 0.4), (0, 0.13 - i * 0.1, 0.05), (0.03, 0.03, 0.015), core)
    for x in (-0.3, 0.32):
        ball(ice, (x, 0.12, 0.04), (0.012, 0.05, 0.01), core)
    return root, body, arm


def build():
    room("#5a3a2c", "#6b4630", rug=None)
    box(mat("#8a5a36", 0.6), (0, 0, 0.4), (8, 6, 0.8), round=0.05)  # the table
    tray = mat("#b8bcc4", 0.3, 0, 0.9)
    box(tray, (0, 0, 0.82), (3.0, 2.2, 0.04), round=0.02)
    for x, y, sx, sy in ((0, 1.1, 3.0, 0.06), (0, -1.1, 3.0, 0.06), (1.5, 0, 0.06, 2.2), (-1.5, 0, 0.06, 2.2)):
        box(tray, (x, y, 0.88), (sx, sy, 0.1), round=0.02)
    others = [((-0.95, 0.15, 0.84), 8, (RED, GREEN)), ((0.95, 0.2, 0.84), -6, (GREEN, GOLD)),
              ((-0.45, -0.75, 0.84), 82, (BLUE, RED)), ((0.6, -0.72, 0.84), -95, (GOLD, RED))]
    for at, turn, buttons in others:
        biscuit(at, turn, buttons=buttons)
    hero, body, arm = biscuit((0.0, -0.2, 0.84), 0, buttons=(RED, GOLD))
    # a sprig of holly and a mug at the edge of the table
    for a in (0, 60, 120):
        ball(mat("#1f6a34", 0.4), (2.0 + 0.2 * math.cos(math.radians(a)), 1.0 + 0.12 * math.sin(math.radians(a)), 0.82),
             (0.2, 0.08, 0.02), turn=(0, 0, a))
    ball(mat(RED, 0.3), (2.0, 1.0, 0.86), 0.05)

    light("AREA", (0.5, -1.5, 4.5), 260, "#ffe2b8", 3.0, aim=(0, 0, 0.8))
    light("POINT", (-2.5, 1.5, 2.0), 80, "#ffb070", 1.0)
    camera((0, -3.0, 3.2), (0, -0.05, 0.95), lens=52)

    def pose(t):
        up = between(t, 0.12, 0.3) * (1 - between(t, 0.72, 0.9))
        body.rotation_euler = (math.radians(76 * up), 0, 0)
        hero.location = (0, -0.2 - 0.12 * up, 0.84)
        waving = between(t, 0.3, 0.36) * (1 - between(t, 0.64, 0.7))
        arm.rotation_euler = (0, 0, math.radians(50 * waving + 28 * waving * wave(t, 6)))

    return FRAMES, pose
