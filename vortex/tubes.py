# the tubes: one per level, sixteen in a loop that repeats faster. each is the rim's
# outline (in -1..1, y down), how many lanes each edge holds, whether it closes on itself,
# where the far end vanishes to, how small the far end is, and its colours
import math

# colours: (tube, lit lane)
BLUE = ((50, 90, 255), (255, 230, 60))
RED = ((255, 50, 60), (90, 220, 255))
GOLD = ((255, 200, 40), (90, 120, 255))
CYAN = ((40, 220, 255), (255, 80, 200))
GREEN = ((60, 255, 110), (255, 120, 40))
VIOLET = ((180, 70, 255), (120, 255, 120))
WHITE = ((200, 210, 255), (255, 60, 60))
ORANGE = ((255, 120, 30), (60, 230, 255))


def curve(fn, n, closed=True):
    # n lanes along a curve given as fn(t) for t in 0..1
    pts = [fn(i / n) for i in range(n + (0 if closed else 1))]
    return pts, [1] * (n if closed else n), closed


def poly(corners, per_edge, closed=True):
    # corners joined by straight edges, each split into per_edge lanes (an int, or one per edge)
    pts = []
    edges = len(corners) if closed else len(corners) - 1
    for e in range(edges):
        x0, y0 = corners[e]
        x1, y1 = corners[(e + 1) % len(corners)]
        k = per_edge if isinstance(per_edge, int) else per_edge[e]
        for j in range(k):
            t = j / k
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    if not closed:
        pts.append(corners[-1])
    return pts


def circle(t):
    a = t * 2 * math.pi - math.pi / 2
    return math.cos(a) * 0.95, math.sin(a) * 0.95


def peanut(t):
    # a long oval pinched in the middle
    a = t * 2 * math.pi
    return math.cos(a) * 0.97, math.sin(a) * 0.97 * (0.42 + 0.55 * math.cos(a) ** 2)


def clover(t):
    a = t * 2 * math.pi
    r = 0.62 + 0.36 * math.cos(4 * a)
    return math.cos(a) * r, math.sin(a) * r


def heart(t):
    a = t * 2 * math.pi
    x = 16 * math.sin(a) ** 3
    y = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
    return x / 17.0, y / 17.0 - 0.1


def spiral(t):
    a = -math.pi / 2 + t * 2.6 * math.pi
    r = 0.35 + 0.62 * t
    return math.cos(a) * r, math.sin(a) * r


def star(points, outer, inner):
    out = []
    for i in range(points * 2):
        a = -math.pi / 2 + i * math.pi / points
        r = outer if i % 2 == 0 else inner
        out.append((math.cos(a) * r, math.sin(a) * r))
    return out


def build():
    # (rim points, closed, vanishing point, far size, colours)
    T = []
    T.append((curve(circle, 16)[0], True, (0.0, 0.0), 0.26, BLUE))
    T.append((poly([(-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85)], 4), True, (0.0, 0.0), 0.23, RED))
    a, b = 0.3, 0.95
    cross = [(-a, -b), (a, -b), (a, -a), (b, -a), (b, a), (a, a), (a, b), (-a, b), (-a, a), (-b, a), (-b, -a),
             (-a, -a)]
    T.append((poly(cross, 1), True, (0.0, 0.0), 0.27, GOLD))
    T.append((poly([(-1.0, 0.62), (1.0, 0.62)], 14, closed=False), False, (0.0, -0.55), 0.19, CYAN))
    T.append((poly([(0.0, -0.95), (0.9, 0.7), (-0.9, 0.7)], 5), True, (0.0, 0.1), 0.25, GREEN))
    T.append((star(8, 0.98, 0.55), True, (0.0, 0.0), 0.25, VIOLET))
    T.append((poly([(-1.0, -0.45), (0.0, 0.72), (1.0, -0.45)], 7, closed=False), False, (0.0, -0.2), 0.21, WHITE))
    T.append((curve(peanut, 16)[0], True, (0.0, 0.0), 0.26, ORANGE))
    T.append((curve(clover, 16)[0], True, (0.0, 0.0), 0.28, BLUE))
    T.append((poly([(-1.0, -0.3), (-0.5, 0.62), (0.0, -0.1), (0.5, 0.62), (1.0, -0.3)], 4, closed=False), False,
              (0.0, -0.45), 0.19, RED))
    oct_ = [(math.cos(-math.pi / 2 + i * math.pi / 4 + math.pi / 8) * 0.97,
             math.sin(-math.pi / 2 + i * math.pi / 4 + math.pi / 8) * 0.97) for i in range(8)]
    T.append((poly(oct_, 2), True, (0.0, 0.0), 0.25, GOLD))
    steps = [(-1.0, 0.65), (-0.5, 0.65), (-0.5, 0.2), (0.0, 0.2), (0.0, -0.25), (0.5, -0.25), (0.5, -0.7), (1.0, -0.7)]
    T.append((poly(steps, (2, 1, 2, 1, 2, 1, 2), closed=False), False, (-0.25, -0.1), 0.19, CYAN))
    T.append((curve(heart, 16)[0], True, (0.0, 0.0), 0.26, GREEN))
    u = [(-0.8, -0.75)] + [(math.cos(math.pi - k * math.pi / 8) * 0.8, 0.05 + math.sin(math.pi - k * math.pi / 8) * 0.7)
                           for k in range(9)] + [(0.8, -0.75)]
    T.append((poly(u, (2, 1, 1, 1, 1, 1, 1, 1, 1, 2), closed=False), False, (0.0, -0.1), 0.23, VIOLET))
    T.append((poly([(0.0, -0.98), (0.98, 0.0), (0.0, 0.98), (-0.98, 0.0)], 4), True, (0.0, 0.0), 0.23, WHITE))
    T.append((curve(spiral, 15, closed=False)[0], False, (0.0, 0.0), 0.26, ORANGE))
    return T


TUBES = build()
