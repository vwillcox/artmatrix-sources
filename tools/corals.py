"""The reef itself: hard corals, sponges and rocks that stand still, and soft corals,
fans, anemones, seagrass and seaweed that sway (one picture per frame).

Each is drawn healthy, in the colours of a living reef. The board turns them pale,
bleached or dead from that, so the shapes are shared by every state.
Every sprite stands on the middle of its bottom edge.
"""

import math

import numpy as np

from canvas import Canvas, darker, lighter, mix

OUTLINE = (12, 24, 36)


def finish(c, mask, texture_seed=None, texture=0.25, rim=0.35):
    # light from above, a speckle of polyps, a dark rim to stand it off the water
    if texture_seed is not None and texture:
        n = c.noise(texture_seed, 0.6)
        c.shade(mask * (n > 0.7), texture)
        c.shade(mask * (n < 0.2), -texture * 0.8)
    c.emboss(mask, 0.3, 0.35, 0.6)
    # deeper toward the base, where less light reaches
    c.shade(mask * c.vgrad(c.h * 0.55, c.h), -0.25)
    c.outline(mask, OUTLINE, 0.5, rim)
    return c.image()


def sway_offset(phase, y, base, height, amount):
    # how far a point at y is pushed sideways: nothing at the base, most at the top
    k = max(0.0, (base - y) / height)
    return amount * math.sin(phase - k * 1.2) * k ** 1.6


# hard corals ----------------------------------------------------------------

def staghorn(w, h, base, tip, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    tips = []

    def grow(x, y, angle, length, width, depth):
        nonlocal m
        pts = [(x, y)]
        for _ in range(3):
            angle += rng.normal(0, 0.12)
            x += math.sin(angle) * length / 3
            y -= math.cos(angle) * length / 3
            pts.append((x, y))
        m = np.maximum(m, c.tapered(pts, width, width * 0.8))
        if depth == 0 or y < 3:
            tips.append((x, y, width))
            return
        for turn in (-0.42, 0.38):
            if rng.random() < 0.92:
                grow(x, y, angle + turn + rng.normal(0, 0.12), length * rng.uniform(0.62, 0.8), width * 0.85, depth - 1)

    for i in range(5):
        x0 = w / 2 + (i - 2) * w * 0.1
        grow(x0, h - 0.5, (i - 2) * 0.32 + rng.normal(0, 0.08), h * 0.36, 2.2, 3)
    c.paint(m, base)
    for x, y, wd in tips:
        c.paint(c.circle(x, y, wd * 0.7) * m, tip, 0.9)
    return finish(c, m, seed, 0.2)


def table(w, h, base, top, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    py = h * 0.35
    stalk = c.tapered([(w / 2, h - 0.5), (w / 2 + 0.6, py + 1)], 3.0, 2.2)
    plate = c.ellipse(w / 2, py, w / 2 - 1, 2.8)
    # a lumpy upper surface of short upright branchlets
    lumps = c.blank()
    for i in range(int(w / 2)):
        x = rng.uniform(2.5, w - 2.5)
        if abs(x - w / 2) < w / 2 - 2.5:
            lumps = np.maximum(lumps, c.circle(x, py - 1.6, rng.uniform(0.7, 1.1)))
    m = np.maximum.reduce([stalk, plate, lumps])
    c.paint(m, base)
    c.paint(np.maximum(plate, lumps) * (1 - c.vgrad(py - 2.5, py + 1.5)), top, 0.85)
    # the shade under the table
    c.shade(plate * c.vgrad(py, py + 2.5), -0.45)
    c.shade(stalk, -0.3)
    return finish(c, m, seed, 0.2)


def brain(w, h, base, groove, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    dome = c.ellipse(w / 2, h - 0.5, w / 2 - 1, h - 1.5)
    c.paint(dome, base)
    # meandering valleys
    for _ in range(int(w * 0.6)):
        x, y = rng.uniform(2, w - 2), rng.uniform(2, h - 1)
        a = rng.uniform(0, math.pi * 2)
        pts = [(x, y)]
        for _ in range(6):
            a += rng.normal(0, 0.7)
            x += math.cos(a) * 1.4
            y += math.sin(a) * 0.9
            pts.append((x, y))
        c.paint(c.line(pts, 0.35) * dome, groove, 0.75)
    return finish(c, dome, None, 0, 0.4)


def boulder(w, h, base, spot, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    n = 4
    for i in range(n):
        x = w * (0.2 + 0.6 * i / (n - 1)) + rng.normal(0, 1)
        r = rng.uniform(0.28, 0.42) * w
        hh = rng.uniform(0.55, 1.0) * (h - 1)
        m = np.maximum(m, c.ellipse(x, h - 0.5, min(r, x - 0.5, w - x - 0.5), hh))
    c.paint(m, base)
    c.paint(m * (c.noise(seed + 1, 2.2) > 0.6), mix(base, spot, 0.5), 0.6)
    c.paint(m * (c.noise(seed + 2, 0.5) > 0.82), spot, 0.8)
    return finish(c, m, seed, 0.2)


def plates(w, h, base, rim, seed):
    # foliose: whorls of thin plates stacked up
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    edges = c.blank()
    for i in range(5):
        y = h - 2 - i * (h - 4) / 5 + rng.normal(0, 0.5)
        x = w / 2 + rng.normal(0, w * 0.12)
        rx = (w / 2 - 1) * (1 - i * 0.12)
        cup = c.ellipse(x, y, rx, 2.2) * (c.Y < y + 0.6)
        m = np.maximum(m, cup)
        edges = np.maximum(edges, np.clip(cup - c.shift(cup, 0, 0.8), 0, 1))
    m = np.maximum(m, c.tapered([(w / 2, h - 0.5), (w / 2, h * 0.5)], 3, 2))
    c.paint(m, base)
    c.paint(edges, rim, 0.9)
    return finish(c, m, seed, 0.15)


def cauliflower(w, h, base, tip, seed):
    # pocillopora: a rounded clump of knobbly short branches
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    knobs = []
    for _ in range(int(w * h / 5)):
        x = rng.uniform(1.5, w - 1.5)
        top = h - (h - 1.5) * math.sqrt(max(0, 1 - ((x - w / 2) / (w / 2)) ** 2))
        y = rng.uniform(top + 0.5, h - 1)
        r = rng.uniform(0.9, 1.5)
        m = np.maximum(m, c.circle(x, y, r))
        knobs.append((x, y, r))
    c.paint(m, base)
    for x, y, r in knobs:
        c.paint(c.circle(x - 0.2, y - 0.3, r * 0.45) * m, tip, 0.5)
    return finish(c, m, seed, 0.15)


def fingers(w, h, base, tip, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    tops = []
    for i in range(int(w / 1.6)):
        x = 1.5 + i * (w - 3) / (w / 1.6 - 1) + rng.normal(0, 0.3)
        k = 1 - abs(x - w / 2) / (w / 2)
        top = h - 2 - (h - 4) * (0.35 + 0.65 * k) * rng.uniform(0.75, 1.0)
        lean = rng.normal(0, 0.8)
        m = np.maximum(m, c.tapered([(x, h - 0.5), (x + lean, top)], 2.0, 1.9))
        tops.append((x + lean, top))
    c.paint(m, base)
    for x, y in tops:
        c.paint(c.circle(x, y, 0.9) * m, tip, 0.8)
    return finish(c, m, seed, 0.15)


def elkhorn(w, h, base, tip, seed):
    # broad flattened branches reaching out and up like antlers
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    cx = w / 2
    trunk_top = (cx, h * 0.62)
    m = np.maximum(m, c.tapered([(cx, h - 0.5), trunk_top], 5, 4))
    ends = []
    for a in (-1.15, -0.55, 0.05, 0.6, 1.2):
        L = rng.uniform(0.38, 0.5) * w
        x1 = trunk_top[0] + math.sin(a) * L
        y1 = trunk_top[1] - math.cos(a) * L * 0.55
        mid = ((trunk_top[0] + x1) / 2, (trunk_top[1] + y1) / 2 - 1)
        m = np.maximum(m, c.tapered([trunk_top, mid, (x1, y1)], 4.2, 3.2))
        # palmate ends: two or three short lobes
        for b in (-0.5, 0.0, 0.5):
            x2 = x1 + math.sin(a + b) * 3
            y2 = y1 - math.cos(a + b) * 2.2
            m = np.maximum(m, c.tapered([(x1, y1), (x2, y2)], 2.6, 1.6))
            ends.append((x2, y2))
    m = m * (c.Y < h)
    c.paint(m, base)
    for x, y in ends:
        c.paint(c.circle(x, y, 1.3) * m, tip, 0.85)
    return finish(c, m, seed, 0.2)


def pillar(w, h, base, fuzz, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    for i in range(4):
        x = 2.5 + i * (w - 5) / 3 + rng.normal(0, 0.4)
        top = rng.uniform(2, h * 0.45)
        m = np.maximum(m, c.tapered([(x, h - 0.5), (x + rng.normal(0, 0.4), top)], 3.4, 3.0))
    # extended polyps make the columns look furry
    fur = np.clip(c.grow(m, 0.5) * (c.noise(seed, 0.35) > 0.45), 0, 1)
    c.paint(np.maximum(m, fur), base)
    c.paint(fur * (1 - m), fuzz, 0.9)
    return finish(c, np.maximum(m, fur), seed, 0.15, 0.3)


def tube_sponge(w, h, base, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    mouths = []
    for i in range(3):
        x = w / 2 + (i - 1) * w * 0.27 + rng.normal(0, 0.4)
        top = rng.uniform(1.5, h * 0.4)
        lean = (i - 1) * 1.2
        m = np.maximum(m, c.tapered([(x, h - 0.5), (x + lean, top + 1)], 2.6, 3.6))
        mouths.append((x + lean, top + 1))
    c.paint(m, base)
    for x, y in mouths:
        c.paint(c.ellipse(x, y, 1.3, 0.7), darker(base, 0.65))
    return finish(c, m, seed, 0.2)


def barrel_sponge(w, h, base, seed):
    c = Canvas(w, h)
    m = c.poly([(w * 0.25, h - 0.5), (w * 0.75, h - 0.5), (w - 0.8, 1.8), (0.8, 1.8)])
    m = np.maximum(m, c.ellipse(w / 2, 1.9, w / 2 - 0.8, 1.4))
    c.paint(m, base)
    for i in range(5):
        x = w * (0.2 + 0.15 * i)
        c.paint(c.line([(x + (x - w / 2) * 0.1, 3), (w / 2 + (x - w / 2) * 0.55, h - 1)], 0.5) * m, darker(base, 0.3), 0.7)
    c.paint(c.ellipse(w / 2, 1.9, w / 2 - 2, 0.9), darker(base, 0.7))
    return finish(c, m, 7, 0.2)


def clam(w, h, mantle, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    shell = c.ellipse(w / 2, h - 0.5, w / 2 - 0.5, h - 1)
    lips = []
    for i in range(13):
        x = 0.8 + i * (w - 1.6) / 12
        lips.append((x, h * 0.38 + (0.9 if i % 2 else -0.6)))
    mant = c.poly(lips + [(w - 1, h * 0.7), (1, h * 0.7)])
    c.paint(shell, (190, 180, 150))
    c.paint(mant, mantle)
    c.paint(mant * (c.noise(seed, 0.5) > 0.7), lighter(mantle, 0.5), 0.8)
    m = np.maximum(shell, mant)
    return finish(c, m, None, 0)


def rock(w, h, base, moss, seed):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(14):
        a = math.pi + i * math.pi / 13
        r = rng.uniform(0.8, 1.0)
        pts.append((w / 2 + math.cos(a) * (w / 2 - 0.5) * r, h - 0.5 + math.sin(a) * (h - 1) * r))
    m = c.poly(pts)
    c.paint(m, base)
    c.paint(m * (c.noise(seed, 1.2) > 0.55) * (1 - c.vgrad(0, h)), moss, 0.7)
    return finish(c, m, seed, 0.25)


def rubble(w, h, seed):
    # broken branches of dead coral on the sand
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    m = c.blank()
    for _ in range(int(w / 2.5)):
        x, y = rng.uniform(1, w - 1), rng.uniform(h * 0.4, h - 0.8)
        a = rng.uniform(-0.6, 0.6)
        L = rng.uniform(1.5, 3.5)
        m = np.maximum(m, c.tapered([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L * 0.4)], 1.1, 0.9))
    c.paint(m, (170, 165, 150))
    c.paint(m * (c.noise(seed, 0.6) > 0.5), (120, 115, 80), 0.6)
    return finish(c, m, seed, 0.2, 0.3)


def starfish(w, color):
    c = Canvas(w, w)
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = (w / 2 - 0.5) if i % 2 == 0 else w * 0.18
        pts.append((w / 2 + math.cos(a) * r, w / 2 + math.sin(a) * r * 0.6 + 0.5))
    m = c.poly(pts)
    c.paint(m, color)
    return finish(c, m, None, 0, 0.3)


def urchin(w):
    c = Canvas(w, w)
    m = c.ellipse(w / 2, w * 0.7, w * 0.25, w * 0.22)
    for i in range(11):
        a = math.pi + i * math.pi / 10
        m = np.maximum(m, c.line([(w / 2, w * 0.7), (w / 2 + math.cos(a) * w * 0.48, w * 0.7 + math.sin(a) * w * 0.55)], 0.3))
    c.paint(m, (25, 20, 35))
    c.outline(m, (70, 60, 90), 0.3, 0.5)
    return c.image()


# swaying things -------------------------------------------------------------

def soft_tree(w, h, polyp, seed, frame, frames):
    # dendronephthya: a pale see-through trunk under a crown of bright polyp puffs
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    phase = 2 * math.pi * frame / frames
    trunk = c.blank()
    knots = []
    base = h - 0.5

    def bend(x, y):
        return x + sway_offset(phase, y, base, h, 1.6), y

    def branch(x, y, angle, length, width, depth):
        nonlocal trunk
        x1 = x + math.sin(angle) * length
        y1 = y - math.cos(angle) * length
        trunk = np.maximum(trunk, c.tapered([bend(x, y), bend((x + x1) / 2, (y + y1) / 2), bend(x1, y1)], width, width * 0.7))
        if depth <= 2:
            for t in (0.5, 1.0):
                knots.append(bend(x + (x1 - x) * t, y + (y1 - y) * t))
        if depth == 0:
            return
        for turn in (-0.6, 0.0, 0.6):
            if rng.random() < 0.85:
                branch(x1, y1, angle + turn + rng.normal(0, 0.15), length * 0.72, width * 0.72, depth - 1)

    branch(w / 2, base, 0, h * 0.26, 2.8, 3)
    puff = c.blank()
    for x, y in knots:
        for _ in range(3):
            puff = np.maximum(puff, c.circle(x + rng.normal(0, 0.9), y + rng.normal(0, 0.7), rng.uniform(0.9, 1.4)))
    c.paint(trunk, (235, 225, 230), 0.55)
    c.paint(puff, polyp)
    c.paint(puff * (c.noise(seed, 0.5) > 0.6), lighter(polyp, 0.4), 0.7)
    c.paint(puff * (c.noise(seed + 1, 0.5) > 0.75), darker(polyp, 0.25), 0.6)
    c.emboss(puff, 0.3, 0.3, 0.5)
    c.outline(puff, OUTLINE, 0.4, 0.3)
    return c.image()


def sea_fan(w, h, color, seed, frame, frames):
    # a gorgonian: a flat fan of fine mesh on a short stem, bowing with the swell
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    phase = 2 * math.pi * frame / frames
    base = h - 0.5
    stem_top = h - 4

    def bend(x, y):
        return x + sway_offset(phase, y, base, h, 1.4), y

    # the fan's outline: a lopsided half disc
    outline = []
    for i in range(25):
        a = math.pi + i * math.pi / 24
        r = 1 + 0.08 * math.sin(i * 1.7 + seed)
        outline.append(bend(w / 2 + math.cos(a) * (w / 2 - 1) * r, stem_top + math.sin(a) * (stem_top - 1) * r))
    fan = c.poly(outline + [bend(w / 2 + 2, stem_top), bend(w / 2 - 2, stem_top)])
    # mesh: two sets of fine lines crossing
    mesh = c.blank()
    for k in range(-14, 15):
        for sgn in (-1, 1):
            x0 = w / 2 + k * 2.2
            pts = [bend(x0 + sgn * t * 0.5 * h, stem_top - t * h) for t in (0, 0.33, 0.66, 1.0)]
            mesh = np.maximum(mesh, c.line(pts, 0.22))
    # main branches radiating from the stem
    ribs = c.tapered([bend(w / 2, base), bend(w / 2, stem_top)], 1.4, 1.2)
    for i in range(7):
        a = math.pi * (0.12 + 0.76 * i / 6)
        pts = [bend(w / 2 + math.cos(math.pi + a) * r * (w / 2 - 2), stem_top + math.sin(math.pi + a) * r * (stem_top - 2))
               for r in (0, 0.35, 0.7, 1.0)]
        ribs = np.maximum(ribs, c.tapered(pts, 1.0, 0.5))
    c.paint(mesh * fan, color, 0.75)
    c.paint(fan, color, 0.25)
    c.paint(ribs, darker(color, 0.1))
    c.emboss(ribs, 0.3, 0.3, 0.4)
    c.outline(np.maximum(ribs, fan * 0.6), OUTLINE, 0.3, 0.25)
    return c.image()


def sea_rod(w, h, color, polyp, seed, frame, frames):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    phase = 2 * math.pi * frame / frames
    base = h - 0.5
    m = c.blank()

    def bend(x, y):
        return x + sway_offset(phase, y, base, h, 2.2), y

    def branch(x, y, angle, length, depth):
        nonlocal m
        pts = [(x, y)]
        for _ in range(4):
            angle += rng.normal(0, 0.1)
            x += math.sin(angle) * length / 4
            y -= math.cos(angle) * length / 4
            pts.append((x, y))
        m = np.maximum(m, c.tapered([bend(*p) for p in pts], 1.4, 1.0))
        if depth:
            for turn in (-0.45, 0.45):
                branch(x, y, angle + turn, length * 0.75, depth - 1)

    branch(w / 2, base, rng.normal(0, 0.1), h * 0.4, 2)
    fur = np.clip(c.grow(m, 0.4) * (c.noise(seed, 0.35) > 0.5), 0, 1)
    c.paint(np.maximum(m, fur), color)
    c.paint(fur * (1 - m), polyp, 0.8)
    c.emboss(m, 0.25, 0.3, 0.4)
    c.outline(np.maximum(m, fur), OUTLINE, 0.3, 0.3)
    return c.image()


def anemone(w, h, body, tip, seed, frame, frames):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    phase = 2 * math.pi * frame / frames
    base = h - 0.5
    disc_y = h * 0.62
    column = c.ellipse(w / 2, base, w * 0.22, h - disc_y)
    tentacles = c.blank()
    tips = c.blank()
    n = 15
    for i in range(n):
        a = -1.2 + 2.4 * i / (n - 1) + rng.normal(0, 0.06)
        L = h * rng.uniform(0.45, 0.6)
        x0 = w / 2 + math.sin(a) * w * 0.18
        pts = []
        for k in range(6):
            t = k / 5
            wave = 1.3 * math.sin(phase + i * 0.7 - t * 2.0) * t
            pts.append((x0 + math.sin(a) * L * t * 1.1 + wave, disc_y - math.cos(a) * L * t * 0.9))
        tentacles = np.maximum(tentacles, c.tapered(pts, 1.3, 1.0))
        tips = np.maximum(tips, c.circle(pts[-1][0], pts[-1][1], 0.75))
    c.paint(column, darker(body, 0.25))
    c.paint(tentacles, body)
    c.paint(tips, tip)
    m = np.maximum.reduce([column, tentacles, tips])
    c.emboss(m, 0.25, 0.25, 0.4)
    c.outline(m, OUTLINE, 0.35, 0.3)
    return c.image()


def seagrass(w, h, color, seed, frame, frames):
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    phase = 2 * math.pi * frame / frames
    m = c.blank()
    base = h - 0.5
    for i in range(5):
        x0 = 1 + i * (w - 2) / 4 + rng.normal(0, 0.3)
        top = rng.uniform(1, h * 0.35)
        pts = []
        for k in range(7):
            t = k / 6
            y = base - (base - top) * t
            pts.append((x0 + sway_offset(phase + i * 0.8, y, base, h, 2.2) + rng.normal(0, 0.05), y))
        blade = c.tapered(pts, 1.1, 0.5)
        m = np.maximum(m, blade)
        c.paint(blade, mix(color, (200, 220, 120), 0.1 * (i % 3)))
    c.emboss(m, 0.25, 0.2, 0.3)
    c.outline(m, OUTLINE, 0.3, 0.25)
    return c.image()


def seaweed(w, h, color, seed, frame, frames):
    # the bushy weed that takes over a reef once its coral has died
    c = Canvas(w, h)
    rng = np.random.default_rng(seed)
    phase = 2 * math.pi * frame / frames
    base = h - 0.5
    m = c.blank()
    for i in range(4):
        x0 = w / 2 + (i - 1.5) * 1.5
        top = rng.uniform(1.5, h * 0.3)
        lean = (i - 1.5) * 1.2
        pts = []
        for k in range(8):
            t = k / 7
            y = base - (base - top) * t
            pts.append((x0 + lean * t + sway_offset(phase + i, y, base, h, 1.8), y))
        stem = c.tapered(pts, 0.8, 0.5)
        m = np.maximum(m, stem)
        for k in range(2, 8):
            x, y = pts[k]
            m = np.maximum(m, c.ellipse(x + (1 if k % 2 else -1), y, 1.3, 0.8))
    c.paint(m, color)
    c.paint(m * (c.noise(seed, 0.6) > 0.6), lighter(color, 0.25), 0.7)
    c.emboss(m, 0.25, 0.3, 0.4)
    c.outline(m, OUTLINE, 0.3, 0.3)
    return c.image()


def leather(w, h, color, polyp, seed, frame, frames):
    # sarcophyton: a stalk and a ruffled cap, its polyps fluttering
    c = Canvas(w, h)
    phase = 2 * math.pi * frame / frames
    cap_y = h * 0.55
    stalk = c.tapered([(w / 2, h - 0.5), (w / 2, cap_y)], 5, 7)
    pts = []
    for i in range(17):
        x = 0.8 + i * (w - 1.6) / 16
        k = 1 - abs(i - 8) / 8
        pts.append((x, cap_y - 2.2 - 2.2 * k + 0.7 * math.sin(i * 1.3 + phase)))
    cap = c.poly(pts + [(w - 1.5, cap_y + 1.6), (w / 2, cap_y + 2.4), (1.5, cap_y + 1.6)])
    fur = np.clip(c.grow(cap, 0.7) * (c.noise(int(seed + frame), 0.35) > 0.5) * (c.Y < cap_y), 0, 1)
    m = np.maximum.reduce([stalk, cap, fur])
    c.paint(m, color)
    c.paint(fur * (1 - cap), polyp, 0.8)
    c.shade(stalk, -0.15)
    c.emboss(np.maximum(stalk, cap), 0.3, 0.3, 0.5)
    c.outline(m, OUTLINE, 0.35, 0.3)
    return c.image()


# what the reef is made of ---------------------------------------------------
# name: (function, size, arguments, how it takes heat). heat is None for things that
# don't bleach (sponges, rock, weed), else how hardy it is: 0 bleaches first

STILL = {
    "staghorn_brown": (staghorn, (30, 24), ((160, 115, 75), (150, 200, 255), 1), 0.0),
    "staghorn_purple": (staghorn, (28, 22), ((165, 95, 170), (255, 180, 230), 2), 0.0),
    "staghorn_green": (staghorn, (26, 20), ((100, 160, 95), (230, 240, 130), 3), 0.05),
    "table_green": (table, (40, 18), ((120, 140, 90), (150, 200, 120), 4), 0.05),
    "table_brown": (table, (34, 16), ((150, 120, 80), (200, 170, 120), 5), 0.05),
    "brain_green": (brain, (26, 16), ((120, 170, 90), (60, 95, 60), 6), 0.35),
    "brain_tan": (brain, (24, 15), ((200, 170, 110), (120, 90, 60), 7), 0.35),
    "brain_pink": (brain, (20, 13), ((210, 120, 140), (130, 60, 90), 8), 0.3),
    "boulder_purple": (boulder, (34, 20), ((140, 100, 150), (200, 160, 230), 9), 0.45),
    "boulder_brown": (boulder, (30, 18), ((150, 120, 85), (210, 190, 140), 10), 0.45),
    "boulder_blue": (boulder, (28, 17), ((90, 130, 170), (160, 210, 240), 11), 0.4),
    "plates_green": (plates, (28, 18), ((90, 140, 100), (190, 230, 150), 12), 0.15),
    "plates_brown": (plates, (26, 16), ((150, 110, 80), (230, 200, 150), 13), 0.15),
    "cauliflower_pink": (cauliflower, (18, 14), ((200, 130, 150), (250, 200, 210), 14), 0.1),
    "cauliflower_brown": (cauliflower, (16, 12), ((160, 125, 90), (220, 200, 160), 15), 0.1),
    "fingers_tan": (fingers, (24, 16), ((200, 175, 110), (240, 225, 170), 16), 0.25),
    "fingers_purple": (fingers, (20, 14), ((150, 110, 170), (210, 180, 230), 17), 0.25),
    "elkhorn": (elkhorn, (40, 26), ((195, 150, 80), (240, 220, 160), 18), 0.0),
    "pillar": (pillar, (16, 30), ((185, 165, 120), (230, 215, 175), 19), 0.2),
    "star_green": (boulder, (32, 18), ((110, 140, 90), (180, 210, 130), 20), 0.35),
    "tube_purple": (tube_sponge, (14, 24), ((150, 70, 175), 21), None),
    "tube_yellow": (tube_sponge, (12, 20), ((230, 195, 50), 22), None),
    "barrel": (barrel_sponge, (18, 20), ((160, 85, 60), 23), None),
    "clam_blue": (clam, (12, 7), ((40, 120, 235), 24), 0.2),
    "clam_green": (clam, (11, 6), ((60, 190, 140), 25), 0.2),
    "rock_grey": (rock, (30, 14), ((105, 100, 95), (110, 140, 70), 26), None),
    "rock_dark": (rock, (24, 12), ((70, 68, 66), (90, 120, 60), 27), None),
    "rubble": (rubble, (24, 6), (28,), None),
    "starfish_blue": (starfish, (6,), ((60, 110, 230),), None),
    "starfish_red": (starfish, (6,), ((220, 70, 50),), None),
    "urchin": (urchin, (8,), (), None),
}

SWAY = {
    "soft_pink": (soft_tree, (18, 24), ((240, 90, 150), 30), 0.2),
    "soft_purple": (soft_tree, (16, 22), ((170, 90, 230), 31), 0.2),
    "soft_orange": (soft_tree, (16, 20), ((255, 140, 60), 32), 0.2),
    "fan_red": (sea_fan, (30, 28), ((220, 80, 60), 33), None),
    "fan_purple": (sea_fan, (28, 28), ((160, 80, 190), 34), None),
    "rod_purple": (sea_rod, (16, 28), ((130, 80, 130), (200, 170, 210), 35), None),
    "rod_brown": (sea_rod, (14, 26), ((150, 110, 70), (220, 200, 150), 36), None),
    "anemone_green": (anemone, (22, 14), ((170, 200, 120), (190, 80, 200), 37), 0.15),
    "anemone_pink": (anemone, (20, 13), ((240, 170, 180), (130, 230, 120), 38), 0.15),
    "seagrass": (seagrass, (9, 18), ((80, 150, 70), 39), None),
    "seaweed": (seaweed, (12, 18), ((110, 105, 45), 40), None),
    "leather": (leather, (20, 14), ((190, 180, 130), (230, 225, 190), 41), 0.25),
}
SWAY_FRAMES = 8


def still(name):
    fn, size, args, _heat = STILL[name]
    return fn(*size, *args) if fn not in (starfish, urchin) else fn(size[0], *args)


def sway(name, frame):
    fn, size, args, _heat = SWAY[name]
    return fn(*size, *args, frame, SWAY_FRAMES)
