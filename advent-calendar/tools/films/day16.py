"""Day 16: a polar bear catching snowflakes, one on its tongue, one between its paws."""
from kit import *  # noqa: F401,F403

FRAMES = 54

FUR = "#f2ede0"
PAD = "#2a2630"

# where the two big flakes are caught, in the bear's space (worked out from the poses below)
TONGUE_AT = (0.0, -0.46, 1.4)
PAWS_AT = (0.0, -0.68, 0.98)


def flake(material, size=0.1):
    """A six-armed snowflake, flat in its xz plane (facing the camera)."""
    root = group((0, 0, -50))
    for i in range(6):
        a = TAU * i / 6
        end = (math.cos(a), 0, math.sin(a))
        stick(material, (0, 0, 0), end, 0.09, root)
        for side in (-1, 1):
            b = a + side * 0.7
            mid = (0.55 * end[0], 0, 0.55 * end[2])
            stick(material, mid, (mid[0] + 0.32 * math.cos(b), 0, mid[2] + 0.32 * math.sin(b)), 0.07, root)
    ball(material, (0, 0, 0), 0.18, root)
    root.scale = (size, size, size)
    return root


def bear(at=(0, 0, 0)):
    fur = mat(FUR, 0.8)
    shade = mat("#d8d2c4", 0.85)
    pad = mat(PAD, 0.6)
    root = group(at)
    ball(fur, (0, 0.12, 0.6), (0.58, 0.5, 0.62), root)  # sitting body
    ball(fur, (0, -0.12, 0.42), (0.46, 0.4, 0.42), root)  # belly
    for side in (-1, 1):  # hind legs and feet, soles to the camera
        ball(shade, (side * 0.36, -0.2, 0.17), (0.22, 0.34, 0.17), root)
        ball(fur, (side * 0.38, -0.5, 0.17), (0.17, 0.08, 0.17), root)
        ball(pad, (side * 0.38, -0.57, 0.15), (0.1, 0.03, 0.09), root)
        for k in (-1, 0, 1):
            ball(pad, (side * 0.38 + k * 0.07, -0.57, 0.28 - 0.015 * abs(k)), (0.03, 0.02, 0.03), root)
    neck = group((0, -0.08, 1.02), root)
    head = group((0, -0.06, 0.22), neck)
    ball(fur, (0, 0, 0), (0.3, 0.3, 0.27), head)
    ball(fur, (0, -0.25, -0.06), (0.15, 0.17, 0.12), head)  # snout
    ball(pad, (0, -0.41, -0.01), (0.05, 0.035, 0.04), head)  # nose
    for side in (-1, 1):
        ball(pad, (side * 0.11, -0.24, 0.07), 0.035, head)
        ball(fur, (side * 0.2, 0.02, 0.2), (0.08, 0.05, 0.08), head)
        ball(mat("#c8b8b0", 0.8), (side * 0.2, -0.02, 0.2), (0.045, 0.02, 0.045), head)
    tongue = group((0, -0.33, -0.13), head)
    ball(mat("#e86a80", 0.4), (0, -0.04, 0), (0.05, 0.075, 0.022), tongue)
    arms = []
    for side in (-1, 1):
        arm = limb(fur, 0.5, 0.12, root, (side * 0.3, -0.2, 0.92), fur, 0.14)
        ball(pad, (side * -0.1, 0, -0.52), (0.03, 0.08, 0.07), arm)
        arms.append(arm)
    return root, neck, head, tongue, arms


def build():
    star_list = night("#030a22", "#123468", 20, seed=16)
    # a thin, soft ribbon of northern lights high in the sky: the bear is the star
    curtain = aurora((0, 18, 6.2), 26, 1.6, "#35f0a0", 2.0, seed=1, strength=0.4)
    ground(SNOW)
    drifts(((-2.6, 2.0, 1.6, 0.45), (2.4, 2.6, 2.0, 0.55), (0.4, 6, 4, 0.9)))
    ice = mat("#9fc4ec", 0.25)
    for x, y, h, w, tw in ((-2.2, 4.5, 1.1, 0.9, 15), (-1.4, 5.2, 0.7, 0.8, -10), (2.6, 4.8, 1.3, 1.0, 25)):
        box(ice, (x, y, h / 2), (w, 0.7, h), turn=(0, 4, tw), round=0.12)
    root, neck, head, tongue, arms = bear((0, 0, 0))
    snow = snowfall(30, seed=16, region=((-2.6, 2.6), (-1.2, 2.0), (0, 3.4)), size=0.025)
    glow = mat("#e8f2ff", 0.4, 4.0, own=True)
    big_a, big_b = flake(glow, 0.09), flake(glow, 0.09)
    sparks = sparkles(8, "#cfe4ff", 8.0, seed=16)

    light("SUN", (0, 0, 10), 1.6, "#a8c0ff", 4, aim=(1, 6, 0))
    light("AREA", (-1.4, -3.0, 2.6), 160, "#ffe6cc", 2.5, aim=(0, 0, 1.0))
    light("POINT", (0.8, 1.4, 2.4), 80, "#7af0c0", 0.5)  # aurora green on the edges
    light("AREA", (1.6, -2.8, 1.8), 70, "#d8ecff", 3.0, aim=(0, 0, 0.9))  # soft cool fill (the old broad aurora gave it)
    camera((0, -3.4, 0.95), (0, 0, 1.05), lens=48)

    def pose(t):
        twinkle(star_list, t)
        fall(snow, t)
        sway(curtain, t)
        # flake A drifts down onto the tongue (lands at t = 0.38)
        u = t / 0.38
        if u <= 1:
            big_a.location = (TONGUE_AT[0] + 0.5 * (1 - u) + 0.12 * math.sin(5 * u), TONGUE_AT[1], TONGUE_AT[2] + 1.6 * (1 - u))
            big_a.rotation_euler = (0, 3 * u, 0)
            s = 0.09 * (1 - between(u, 0.94, 1.0))
            big_a.scale = (s, s, s)
        else:
            big_a.location = (0, 0, -50)
        # flake B drifts down between the paws (caught at t = 0.8)
        u = (t - 0.44) / 0.36
        if 0 <= u <= 1:
            big_b.location = (PAWS_AT[0] - 0.45 * (1 - u) + 0.1 * math.sin(6 * u), PAWS_AT[1], PAWS_AT[2] + 1.0 * (1 - u))
            big_b.rotation_euler = (0, -3 * u, 0)
            s = 0.09 * (1 - between(u, 0.92, 1.0))
            big_b.scale = (s, s, s)
        else:
            big_b.location = (0, 0, -50)
        # looking up at A, tongue out; gulp, a happy wiggle; then up again for B
        look_a = between(t, 0.02, 0.15) * (1 - between(t, 0.42, 0.52))
        look_b = between(t, 0.5, 0.62) * (1 - between(t, 0.7, 0.8))
        tongue_out = between(t, 0.12, 0.2) * (1 - between(t, 0.38, 0.42))
        wiggle = bump(t, 0.4, 0.52)
        neck.rotation_euler = (math.radians(-34 * look_a - 30 * look_b + 18 * bump(t, 0.76, 0.98)),
                               math.radians(12 * wiggle * wave(t, 8)), math.radians(14 * look_a * (1 - between(t, 0.3, 0.38)) - 10 * look_b))
        k = 0.2 + 0.8 * tongue_out
        tongue.scale = (1, k, 1)
        tongue.location = (0, -0.3 - 0.06 * tongue_out, -0.13)
        # paws: up and open for B, a clap that holds it, then down again
        up = between(t, 0.5, 0.64) * (1 - between(t, 0.88, 1.0))
        clap = between(t, 0.76, 0.8) * (1 - between(t, 0.88, 0.98))
        for side, arm in zip((-1, 1), arms):
            rx = -20 * (1 - up) + up * (-115 + 20 * clap) + 3 * wave(t, 2)
            rz = up * side * (25 * (1 - clap) - 28 * clap)
            arm.rotation_euler = (math.radians(rx), math.radians(side * 12 * (1 - up)), math.radians(rz))
        root.location = (0, 0, 0.03 * bump(t, 0.4, 0.5) + 0.02 * bump(t, 0.8, 0.9))
        # a puff of sparkle at each catch
        for i, (s, a, b, c) in enumerate(sparks):
            start, where = (0.38, TONGUE_AT) if i % 2 else (0.8, PAWS_AT)
            age = (t - start) / 0.14
            if 0 <= age < 1:
                ang = TAU * a
                s.location = (where[0] + 0.35 * age * math.cos(ang), where[1] - 0.05, where[2] + 0.35 * age * math.sin(ang))
                k = 0.05 * (1 - age)
                s.scale = (k, k, k)
            else:
                s.location = (0, 0, -50)

    return FRAMES, pose
