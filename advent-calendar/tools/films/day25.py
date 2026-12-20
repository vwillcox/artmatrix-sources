"""Day 25, Christmas Day: presents under a glowing tree on Christmas morning, the star on top
shining and bursting with sparkles.

The star turns a fifth of a turn each loop (which looks the same as a whole turn), pulses, and
throws out a little burst of gold sparkles twice a loop; the lights twinkle; morning light comes
through the window.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

TALL = 3.0
TREE_AT = (0.0, 0.4, 0.0)
STAR_Z = 2.32 * TALL / 2.4  # the star's height (kit's tree puts it at 2.32 on a 2.4 tree)
BURSTS = 2


def baubles(at, tall, seed=3):
    """Shiny baubles on the front of the tree's tiers (kit's tree's shape)."""
    s = tall / 2.4
    rng = random.Random(seed)
    tiers = ((0.35, 0.95, 0.95), (0.95, 0.75, 0.85), (1.5, 0.52, 0.75))
    colours = (RED, GOLD, BLUE, PURPLE, GOLD, RED)
    for i in range(9):
        z, wide, high = tiers[i % 3]
        up = rng.uniform(0.1, 0.5)
        r = wide * (1 - up) + 0.04
        a = math.radians(rng.uniform(205, 335))
        m = mat(colours[i % len(colours)], 0.22, 0.15, 0.7)
        ball(m, (at[0] + s * r * math.cos(a), at[1] + s * r * math.sin(a), at[2] + s * (z + up * high - 0.04)), 0.085 * s)


def build():
    # a warm room on Christmas morning (plain walls pack smoothly)
    sky("#1a0e08", "#2a1810", 0.7)
    ground("#4a2c1c", rough=0.7)
    box(mat("#5a2622", 0.9), (0, 3.2, 4), (16, 0.4, 8), round=0)
    window((2.15, 2.95, 2.3), wide=1.1, tall=1.3, glass="#6a84b8", glow=0.35)
    cone(mat(CREAM, 0.9), (0, -0.2, 0), 2.6, 2.6, 0.02, sides=48)
    cone(mat(DARK_RED, 0.9), (0, -0.2, 0.004), 2.5, 2.5, 0.02, sides=48)

    bulbs = tree(TREE_AT, TALL, lights=15, snowy=False, star=True, seed=7)
    star = bulbs.pop()
    baubles(TREE_AT, TALL)
    # the group holding the star's points: the parent of whatever wears the star's material
    star_group = next(o.parent for o in bpy.data.objects if o.type == "MESH" and o.data.materials and o.data.materials[0] == star)
    pile((0.0, -0.15, 0), count=3, seed=4, spread=1.0, size=0.55)
    present((-1.15, -0.85, 0), 0.55, (GREEN, RED), turn=(0, 0, 18), shape=(1.2, 1, 0.8))
    present((1.1, -0.9, 0), 0.5, (PURPLE, GOLD), turn=(0, 0, -22), shape=(1, 1, 1.15))
    present((0.35, -1.15, 0), 0.36, (RED, WHITE), turn=(0, 0, 40))

    sparks = sparkles(13, GOLD, 9.0, seed=25)
    rng = random.Random(25)
    directions = []
    for i, _ in enumerate(sparks):
        a = TAU * (i + rng.uniform(-0.3, 0.3)) / len(sparks)
        directions.append((math.cos(a), math.sin(a), rng.uniform(0.55, 1.0)))
    top = (TREE_AT[0], TREE_AT[1] - 0.05, TREE_AT[2] + STAR_Z)

    light("AREA", (-2.6, -3.6, 3.8), 520, "#ffe0b0", 3.0, aim=(0, 0, 1.2))  # morning sun
    light("POINT", (0, 1.6, 1.8), 120, WARM, 0.8)  # the tree's glow on the wall behind
    light("POINT", (2.2, 1.8, 2.4), 60, "#b8c8ff", 0.8)  # cool daylight from the window
    glint = light("POINT", (0, -0.4, STAR_Z), 40, "#ffd070", 0.2, shadow=False)
    camera((0, -6.0, 1.65), (0, 0, 1.55), lens=50)

    def pose(t):
        blink(bulbs, t, 2, low=1.2, high=5.0)
        pulse = 0.5 + 0.5 * wave(t, BURSTS, 0.25)  # brightest as each burst begins
        glow_of(star, 2.6 + 3.4 * pulse)
        k = 1.0 + 0.12 * pulse
        star_group.scale = (k, k, k)
        star_group.rotation_euler = (0, math.radians(72 * t), 0)
        glint.data.energy = 30 + 40 * pulse
        for (s, a, b, c), (dx, dz, speed) in zip(sparks, directions):
            age = (BURSTS * t + 0.08) % 1.0
            out = 0.95 * speed * (1 - (1 - age) ** 2)
            s.location = (top[0] + dx * out, top[1] - 0.15, top[2] + dz * out - 0.35 * age * age)
            r = 0.075 * (1 - age) ** 0.7 * (0.7 + 0.6 * b)
            s.scale = (r, r, r)

    return FRAMES, pose
