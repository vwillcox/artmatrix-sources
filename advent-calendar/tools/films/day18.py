"""Day 18: a holly wreath with a red bow on a front door, snow falling, the window glowing warm."""
from kit import *  # noqa: F401,F403

FRAMES = 54

DOOR = "#1d3566"
TRIM = "#e8dfcc"
WREATH_AT = (0.0, -0.1, 1.5)


def wreath(at):
    """A wreath hanging on the door from a hook at its top. Returns its group and the bow's tails."""
    hook = group((at[0], at[1], at[2] + 0.34))
    root = group((0, 0, -0.34), hook)
    ring(mat("#0c3a1e", 0.8), (0, 0, 0), 0.25, 0.07, root, turn=(90, 0, 0))
    greens = (mat("#0f5a2c", 0.5), mat("#1b7a3a", 0.5), mat("#0b4a26", 0.6))
    rng = random.Random(18)
    for i in range(26):
        a = TAU * i / 26 + rng.uniform(-0.05, 0.05)
        r = 0.25 + (0.06 if i % 2 else -0.05)
        ball(greens[i % 3], (r * math.cos(a), -0.05, r * math.sin(a)), (0.12, 0.035, 0.05), root,
             turn=(0, -math.degrees(a) - 90 + rng.uniform(-35, 35), 0))
    for i in range(7):  # clusters of berries
        a = TAU * i / 7 + 0.4
        for k in range(3):
            b = a + 0.12 * (k - 1)
            ball(mat("#e0101e", 0.25, 0.3), (0.26 * math.cos(b) + 0.02 * k, -0.11, 0.26 * math.sin(b) + 0.02 * (k % 2)), 0.028, root)
    snow = mat(WHITE, 0.7)
    for a in (1.2, 1.5, 1.85, 2.2):  # snow lying on its top
        ball(snow, (0.28 * math.cos(a), -0.08, 0.28 * math.sin(a) + 0.04), (0.08, 0.05, 0.03), root)
    # the bow at the bottom
    red = mat("#d01a24", 0.45)
    bow = group((0, -0.12, -0.27), root)
    for side in (-1, 1):
        ball(red, (side * 0.1, 0, 0.03), (0.11, 0.04, 0.065), bow, turn=(0, side * -20, 0))
    ball(red, (0, -0.02, 0), (0.045, 0.04, 0.045), bow)
    tails = []
    for side in (-1, 1):
        tail = group((side * 0.02, 0, -0.02), bow)
        box(red, (side * 0.04, 0, -0.12), (0.06, 0.015, 0.24), tail, turn=(0, side * -18, 0), round=0.005)
        tails.append(tail)
    return hook, tails


def build():
    sky("#030818", "#0c1a40", 0.6)
    ground(SNOW)
    wall = mat("#6a3e36", 0.85)
    box(wall, (0, 0.15, 2.0), (6, 0.3, 4.0), round=0)
    box(mat(TRIM, 0.6), (0, -0.02, 1.15), (1.24, 0.08, 2.4), round=0.02)  # the door frame
    box(mat(DOOR, 0.45), (0, -0.05, 1.08), (1.0, 0.08, 2.16), round=0.02)
    for x in (-0.23, 0.23):  # raised panels
        for z, h in ((0.55, 0.7), (1.5, 0.8)):
            box(mat("#24407a", 0.45), (x, -0.1, z), (0.36, 0.03, h), round=0.02)
    brass = mat(GOLD, 0.25, 0, 0.9)
    ball(brass, (0.38, -0.12, 1.02), 0.04)  # knob
    box(brass, (0, -0.1, 0.95), (0.3, 0.02, 0.07), round=0.01)  # letterbox
    fan = mat("#ffa850", 0.5, 1.8, own=True)
    cone(fan, (0, 0.02, 2.35), 0.42, 0.42, 0.04, turn=(90, 0, 0), sides=32)  # fanlight (half hidden by the frame top)
    box(mat(TRIM, 0.6), (0, -0.06, 2.37), (1.24, 0.1, 0.06), round=0.01)
    # the window to the right, warm inside
    win = mat("#ff9a40", 0.5, 1.4, own=True)
    box(mat(TRIM, 0.6), (1.35, -0.02, 1.45), (0.92, 0.08, 1.12), round=0.02)
    box(win, (1.35, -0.05, 1.45), (0.78, 0.06, 0.98), round=0)
    for x, z, w, h in ((1.35, 1.45, 0.05, 0.98), (1.35, 1.45, 0.78, 0.05)):
        box(mat(TRIM, 0.6), (x, -0.09, z), (w, 0.04, h), round=0)
    box(mat(TRIM, 0.6), (1.35, -0.1, 0.92), (1.0, 0.18, 0.05), round=0.01)
    ball(mat(WHITE, 0.8), (1.35, -0.12, 0.95), (0.5, 0.1, 0.05))  # snow on the sill
    # a lantern beside the door
    lantern = group((-0.85, -0.12, 1.75))
    box(mat("#202028", 0.4, 0, 0.6), (0, 0, 0.17), (0.18, 0.18, 0.04), lantern, round=0.01)
    box(mat("#202028", 0.4, 0, 0.6), (0, 0, -0.15), (0.16, 0.16, 0.03), lantern, round=0.01)
    flame = mat("#ffc060", 0.5, 6.0, own=True)
    ball(flame, (0, 0, 0), (0.05, 0.05, 0.08), lantern)
    box(mat("#fff0d0", 0.2, 0.6, alpha=0.35), (0, 0, 0.01), (0.15, 0.15, 0.3), lantern, round=0.01)
    # the step, snowy
    box(mat("#8a8490", 0.8), (0, -0.35, 0.06), (1.6, 0.5, 0.12), round=0.02)
    ball(mat(WHITE, 0.8), (0.3, -0.4, 0.12), (0.6, 0.25, 0.05))

    hook, tails = wreath(WREATH_AT)
    snow = snowfall(36, seed=18, region=((-1.1, 1.3), (-1.1, -0.3), (0.4, 2.8)), size=0.018)

    lamp = light("POINT", (-0.85, -0.3, 1.75), 30, "#ffb050", 0.3)
    glow = light("AREA", (1.35, -0.6, 1.45), 25, "#ffa040", 0.9, aim=(1.2, 0, 1.4))
    light("AREA", (0.2, -2.0, 2.4), 45, "#c8d8ff", 2.5, aim=(0, 0, 1.4))
    light("SUN", (0, 0, 10), 0.6, "#8aa0ff", 4, aim=(0.5, 2, 0))
    camera((0.2, -2.6, 1.55), (0.2, 0, 1.58), lens=46)

    def pose(t):
        fall(snow, t)
        k = 1 + 0.1 * wave(t, 3) + 0.06 * wave(t, 7, 0.3)
        glow_of(win, 1.4 * k)
        glow_of(fan, 1.8 * k)
        glow.data.energy = 25 * k
        f = 1 + 0.15 * wave(t, 5) + 0.08 * wave(t, 11, 0.2)
        glow_of(flame, 6.0 * f)
        lamp.data.energy = 30 * f
        hook.rotation_euler = (0, math.radians(2.0 * wave(t, 1)), 0)
        for i, tail in enumerate(tails):
            tail.rotation_euler = (math.radians(6 * wave(t, 2, i * 0.3)), math.radians(5 * wave(t, 2, 0.25 + i * 0.3)), 0)

    return FRAMES, pose
