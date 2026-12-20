"""Day 24, Christmas Eve: Santa's sleigh and reindeer crossing a big full moon over snowy rooftops.

Santa, his sleigh and the reindeer are the Santa Tracker's (kit.py has the same santa(), sleigh()
and reindeer() as santa-tracker/tools/kit.py); the team is built here so every reindeer is a
plain one. The sleigh crosses from right to left once a loop, a trail of gold dust behind it:
at t = 0 (the thumbnail) it is in the middle of the moon, and it is out of the picture at
t = 0.5, where it jumps from the left edge back to the right.
"""
from kit import *  # noqa: F401,F403

FRAMES = 54

RIG = 0.6  # the size of the sleigh and team
DEER = 3
GAP = 1.75  # between reindeer, in the rig's own space
LEAD = -2.6  # the nearest reindeer's place, in the rig's own space
DEER_SIZE = 0.85
HALF = 4.32  # half the picture's width where the sleigh flies (y = 0, 12 from the camera)
BASE_Z = 2.0


def plain_team(parent):
    """Like kit's team(), but no reindeer has a glowing nose. Returns them, lead first."""
    deer = []
    for i in range(DEER):
        x = LEAD - (DEER - 1 - i) * GAP
        deer.append(reindeer((x, 0, 0), parent, size=DEER_SIZE))
    far = LEAD - (DEER - 1) * GAP
    for side in (-1, 1):
        cone(DARK_BROWN, (far, side * 0.14, 1.05 * DEER_SIZE), 0.018, 0.018, -1.25 - far, parent, turn=(0, 90, 0), sides=6)
    return deer


def full_moon(at, radius):
    x, y, z = at
    ball(mat("#f2ead0", 0.6, 0.5), at, radius)
    for dx, dz, r in ((-1.4, 1.2, 0.8), (1.0, 1.7, 0.55), (1.7, -0.6, 0.9), (-0.6, -1.6, 0.6), (0.2, 0.3, 0.45)):
        dy = math.sqrt(radius * radius - dx * dx - dz * dz)
        ball(mat("#d8c690", 0.6, 0.32), (x + dx, y - dy + 0.05, z + dz), (r * 0.8, 0.12, r * 0.8))


def build():
    sky("#02051a", "#142a62")
    star_list = stars(40, seed=24, box_=((-12, 12), (17, 22), (-1, 15)))
    full_moon((0.3, 14, 4.0), 4.6)

    # the rooftops of a little town below
    glass = []
    for x, y, z, wide, wall, turn in ((-5.4, 1.0, -2.75, 2.6, "#8a3a2e", 6), (-2.5, 2.2, -2.45, 2.4, "#6a5a7a", -4),
                                      (0.4, 1.2, -2.85, 2.8, "#9a7a5a", 3), (3.3, 2.4, -2.5, 2.4, "#7a3a40", -6),
                                      (6.0, 1.4, -2.8, 2.6, "#5a6a7a", 4)):
        _, g = cabin((x, y, z), wide=wide, deep=2.0, tall=1.6, wall=wall, turn=(0, 0, turn))
        glass.append(g)

    rig = group((0, 0, BASE_Z), size=RIG)
    sled = sleigh(parent=rig)
    deer = plain_team(rig)
    dust = sparkles(24, GOLD, 9.0)
    front = (LEAD - (DEER - 1) * GAP - 0.95 * DEER_SIZE) * RIG  # the lead's nose, from the rig
    back = 1.35 * RIG  # the back of the sleigh
    start = HALF - front + 0.1  # rig x when the lead's nose is just past the right edge
    span = start + HALF + back + 0.1  # how far it goes in a loop

    light("SUN", (0, 0, 10), 0.9, "#9db8ff", 4, aim=(2, 6, -2), shadow=False)
    light("SUN", (0, 10, 6), 2.2, "#fff0c8", 3, aim=(0, 0, 1), shadow=False)  # moonlight from behind: edges
    light("SUN", (0, -10, 2), 0.5, "#ffd8b0", 3, aim=(0, 0, 2))  # a little from the front
    camera((0, -12, 1.0), (0, 0, 2.2), lens=50)

    def pose(t):
        twinkle(star_list, t)
        u = (t + 0.5) % 1.0  # 0.5 at t = 0: the middle of the crossing
        x = start - span * u
        z = BASE_Z + 0.7 * (u - 0.5) + 0.1 * wave(t, 2)
        rig.location = (x, 0, z)
        rig.rotation_euler = (0, math.radians(4 + 2 * wave(t, 2, 0.2)), 0)
        for i, d in enumerate(deer):
            gallop(d, 4 * t + i * 0.3)
            d["root"].location.z = 0.1 * wave(t, 4, i * 0.3)
        sled["santa"]["hat"].rotation_euler = (0, math.radians(38), math.radians(-45 + 14 * wave(t, 4)))
        sled["santa"]["arms"][0].rotation_euler = (0, math.radians(-60 + 8 * wave(t, 4)), 0)
        sled["santa"]["arms"][1].rotation_euler = (0, math.radians(60 + 8 * wave(t, 4)), 0)
        fade = 1 - between(u, 0.86, 0.99)  # the dust goes as the sleigh leaves, before the jump
        trail(dust, t, (x + back, 0, z + 0.25), back=(1, 0, 0.1), long=3.2, spread=0.9, times=3,
              size=0.06 * fade + 0.0001)
        for n, g in enumerate(glass):
            glow_of(g, 3.2 + 0.4 * wave(t, 2, n * 0.3))

    return FRAMES, pose
