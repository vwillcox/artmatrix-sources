"""Day 1: a snowman waving in the falling snow, a cabin's window glowing behind him."""
from kit import *  # noqa: F401,F403

FRAMES = 54  # 4.5 s at 12 frames a second


def build():
    star_list = night("#030820", "#1a3470", 50, moon_at=(-3.5, 16, 7.5))
    ground(SNOW)
    drifts(((-2.5, 2.5, 2.2, 0.5), (2.8, 3.0, 2.5, 0.6), (0, 5, 4, 0.8)))
    cabin((2.6, 6.5, 0), wide=2.8, deep=2.2, tall=1.6, turn=(0, 0, -12))
    tree((-2.6, 4.2, 0), 2.8, seed=2)
    tree((-3.8, 6.0, 0), 3.2, seed=3)
    tree((5.0, 4.0, 0), 2.4, lights=8, seed=4)

    man = snowman((0, 0, 0), size=1.0, turn=(0, 0, 8))
    root, head = man["root"], man["head"]
    twig = mat("#9a6a42", 0.8)
    mitten = mat(RED, 0.7)
    # the still arm, down to his left; the waving arm hangs from a shoulder joint
    stick(twig, (-0.28, -0.02, 1.05), (-0.78, -0.05, 0.75), 0.036, root)
    ball(mitten, (-0.8, -0.05, 0.73), 0.085, root)
    shoulder = group((0.28, -0.02, 1.07), root)
    stick(twig, (0, 0, 0), (0.55, 0, 0.0), 0.036, shoulder)
    ball(mitten, (0.58, 0, 0), (0.1, 0.07, 0.09), shoulder)
    ball(mitten, (0.56, 0, 0.08), (0.035, 0.035, 0.05), shoulder)
    snow = snowfall(45, seed=7, region=((-3, 3), (-1.5, 2.5), (0, 3.6)), size=0.028)

    light("SUN", (0, 0, 10), 1.4, "#9db8ff", 4, aim=(2, 6, 0))
    light("POINT", (-1.5, -2.5, 2.2), 120, "#ffd9a0", 1.0)
    light("POINT", (2.4, 5.0, 1.0), 120, WARM, 0.6)
    light("POINT", (0.6, 1.6, 2.4), 90, "#bcd0ff", 0.4)  # from behind: an edge of light round him
    camera((0.3, -4.6, 1.4), (0.25, 0, 1.1), lens=50)

    def pose(t):
        twinkle(star_list, t)
        fall(snow, t)
        # three waves a loop, the arm swinging between straight out and up high
        shoulder.rotation_euler = (0, math.radians(-35 - 35 * (0.5 + 0.5 * wave(t, 3))), 0)
        head.rotation_euler = (math.radians(3 * wave(t, 1)), math.radians(6 * wave(t, 3, 0.25)), math.radians(8 * wave(t, 1)))
        root.rotation_euler = (0, math.radians(2 * wave(t, 3, 0.1)), math.radians(8))

    return FRAMES, pose
