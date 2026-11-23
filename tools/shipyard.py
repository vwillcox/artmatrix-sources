"""Designs Starlane's ships, station and odds and ends, and writes them to
starlane/hulls.py for the plugin.

Each design is a few convex parts (point clouds whose convex hull is the part) or, for
the station, faces made directly. Faces get colours from a rule per design (by which
way they face and where they are), and some faces glow: engines, windows, the docking
bay. Model space: nose towards -z, up is +y, right is +x.

    python3 tools/shipyard.py
"""

import itertools
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "starlane" / "hulls.py"
EPS = 1e-4


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def mirror(*points):
    out = []
    for x, y, z in points:
        out.append((x, y, z))
        if abs(x) > EPS:
            out.append((-x, y, z))
    return out


def box(x0, y0, z0, x1, y1, z1):
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def hull(points):
    """Faces of the convex hull of points, as outward polygons (lists of points)."""
    pts = list(dict.fromkeys((round(p[0], 4), round(p[1], 4), round(p[2], 4)) for p in points))
    centre = tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
    planes = {}
    for a, b, c in itertools.combinations(range(len(pts)), 3):
        n = cross(sub(pts[b], pts[a]), sub(pts[c], pts[a]))
        if dot(n, n) < 1e-8:
            continue
        n = norm(n)
        d = dot(n, pts[a])
        side = [dot(n, p) - d for p in pts]
        if all(s <= EPS * 10 for s in side):
            pass
        elif all(s >= -EPS * 10 for s in side):
            n, d = (-n[0], -n[1], -n[2]), -d
        else:
            continue
        key = (round(n[0], 3), round(n[1], 3), round(n[2], 3), round(d, 2))
        if key in planes:
            continue
        on = [p for p in pts if abs(dot(n, p) - d) < EPS * 50]
        # order the plane's points around their middle
        mid = tuple(sum(p[i] for p in on) / len(on) for i in range(3))
        u = norm(sub(on[0], mid)) if dot(sub(on[0], mid), sub(on[0], mid)) > 1e-9 else norm(sub(on[1], mid))
        v = cross(n, u)
        on.sort(key=lambda p: math.atan2(dot(sub(p, mid), v), dot(sub(p, mid), u)))
        # drop points that lie on an edge between two others
        poly = []
        for i, p in enumerate(on):
            prev, nxt = on[i - 1], on[(i + 1) % len(on)]
            if dot(cross(sub(p, prev), sub(nxt, p)), n) > 1e-6:
                poly.append(p)
        if len(poly) >= 3:
            planes[key] = (n, poly)
    faces = []
    for n, poly in planes.values():
        # outward check against the hull's middle
        if dot(n, sub(poly[0], centre)) < 0:
            poly = poly[::-1]
            n = (-n[0], -n[1], -n[2])
        faces.append((n, poly))
    return faces


class Design:
    def __init__(self, name):
        self.name = name
        self.faces = []  # (normal, polygon points, colour, glow)
        self.engines = []
        self.guns = []

    def part(self, points, paint):
        for n, poly in hull(points):
            mid = tuple(sum(p[i] for p in poly) / len(poly) for i in range(3))
            colour, glow = paint(n, mid)
            self.faces.append((n, poly, colour, glow))
        return self

    def face(self, poly, colour, glow=False):
        n = norm(cross(sub(poly[1], poly[0]), sub(poly[2], poly[0])))
        self.faces.append((n, poly, colour, glow))
        return self

    def build(self):
        verts, index = [], {}
        palette, faces = [], []
        for n, poly, colour, glow in self.faces:
            ids = []
            for p in poly:
                k = (round(p[0], 3), round(p[1], 3), round(p[2], 3))
                if k not in index:
                    index[k] = len(verts)
                    verts.append(k)
                ids.append(index[k])
            if colour not in palette:
                palette.append(colour)
            faces.append((palette.index(colour), 1 if glow else 0,
                          round(n[0], 3), round(n[1], 3), round(n[2], 3), tuple(ids)))
        radius = max(math.sqrt(dot(v, v)) for v in verts)
        length = max(v[2] for v in verts) - min(v[2] for v in verts)
        return {
            "v": tuple(c for v in verts for c in v),
            "f": tuple(faces),
            "p": tuple(palette),
            "r": round(radius, 2),
            "len": round(length, 2),
            "eng": tuple(self.engines),
            "gun": tuple(self.guns),
        }


def painter(main, under, glass=None, engine=None, accent=None, accent_if=None, glass_if=None):
    def paint(n, mid):
        if engine and n[2] > 0.85:
            return engine, True
        if glass and glass_if and glass_if(n, mid):
            return glass, False
        if accent and accent_if and accent_if(n, mid):
            return accent, False
        if n[1] < -0.35:
            return under, False
        return main, False
    return paint


designs = []

# Wren: the starter, a small friendly wedge with teal wings
d = Design("wren")
p = painter((222, 210, 178), (120, 115, 105), glass=(80, 200, 235), engine=(255, 150, 60),
            glass_if=lambda n, m: n[1] > 0.3 and m[2] < -2)
d.part(mirror((0, 0.5, -12), (4, 2, -4), (4, -1.5, -4), (5, 2.5, 6), (5, -2, 6), (0, 3.6, 1)), p)
wing = painter((60, 150, 160), (40, 80, 90), engine=(255, 150, 60))
d.part([(-4, 0.4, -2), (-4, -0.6, -2), (-12.5, -0.2, 5), (-12.5, -0.8, 6.5), (-4, 0.6, 7), (-4, -1, 7)], wing)
d.part([(4, 0.4, -2), (4, -0.6, -2), (12.5, -0.2, 5), (12.5, -0.8, 6.5), (4, 0.6, 7), (4, -1, 7)], wing)
d.engines = [(-2.5, 0.3, 6.2), (2.5, 0.3, 6.2)]
d.guns = [(0, 0, -12)]
designs.append(d)

# Heron: the trader's next step, a long white body over an ochre cargo pod
d = Design("heron")
p = painter((232, 232, 238), (140, 140, 150), glass=(90, 190, 240), engine=(90, 170, 255),
            glass_if=lambda n, m: n[1] > 0.3 and m[2] < -6)
d.part(mirror((0, 1, -17), (3, 3.2, -8), (3, -1, -8), (4, 3.6, 11), (4, -1, 11)), p)
d.part(box(-5.5, -1.2, -6, 5.5, -5.5, 10), painter((205, 150, 60), (120, 90, 40), engine=(90, 170, 255)))
d.part(mirror((0.5, 3.3, 3), (0.5, 3.4, 11), (0.5, 8, 10), (0.5, 8, 12)), painter((210, 80, 60), (210, 80, 60)))
d.part(mirror((4, 0.5, 0), (4, -0.5, 1), (11, 0, 8), (11, -0.5, 9), (4, 0.5, 9), (4, -0.5, 9)),
       painter((232, 232, 238), (150, 150, 160), engine=(90, 170, 255)))
d.engines = [(0, 1.3, 11.2), (-3, -3.3, 10.2), (3, -3.3, 10.2)]
d.guns = [(0, 1, -17)]
designs.append(d)

# Kestrel: a fighter, dark arrowhead with red wings and twin tails
d = Design("kestrel")
p = painter((88, 94, 112), (55, 58, 70), glass=(255, 190, 70), engine=(80, 230, 255),
            glass_if=lambda n, m: n[1] > 0.3 and m[2] < -3)
d.part(mirror((0, 0, -19), (2.5, 1.6, -6), (2.5, -1, -6), (3, 1.6, 8), (3, -1, 8)), p)
redwing = painter((200, 62, 50), (70, 40, 40), engine=(80, 230, 255))
for s in (-1, 1):
    d.part([(s * 3, 0.3, -5), (s * 3, -0.5, -5), (s * 13.5, 0, 7), (s * 13.5, -0.5, 8),
            (s * 3, 0.3, 8), (s * 3, -0.5, 8)], redwing)
    d.part([(s * 2.6, 1, 3), (s * 3.4, 1, 3), (s * 2.6, 1.2, 8), (s * 3.4, 1.2, 8),
            (s * 5.2, 6.5, 9.5), (s * 5.8, 6.5, 9.5), (s * 5.2, 6.5, 11), (s * 5.8, 6.5, 11)],
           painter((88, 94, 112), (60, 60, 70)))
d.engines = [(-1.5, 0.3, 8.2), (1.5, 0.3, 8.2)]
d.guns = [(-3.2, 0, -4), (3.2, 0, -4)]
designs.append(d)

# Dray: a slow hauler, a big olive box behind a cream cab
d = Design("dray")
d.part(box(-7.5, -5.5, -6, 7.5, 5.5, 18), painter((128, 140, 88), (80, 88, 60), engine=(255, 140, 40)))
d.part(mirror((4, 2, -15), (4, -3, -15), (6.5, 4.5, -5), (6.5, -4.5, -5)),
       painter((226, 214, 186), (130, 125, 110), glass=(90, 190, 235),
               glass_if=lambda n, m: n[2] < -0.2 and n[1] > 0.1))
for x, y in ((-4, -3), (4, -3), (-4, 3), (4, 3)):
    d.part(box(x - 2, y - 1.8, 14, x + 2, y + 1.8, 21), painter((90, 95, 70), (70, 74, 56), engine=(255, 140, 40)))
d.engines = [(-4, -3, 21.2), (4, -3, 21.2), (-4, 3, 21.2), (4, 3, 21.2)]
d.guns = [(0, 0, -15)]
designs.append(d)

# Shrike: a pirate raider with forward-swept claws
d = Design("shrike")
p = painter((110, 28, 40), (60, 20, 24), glass=(255, 80, 60), engine=(255, 60, 40),
            glass_if=lambda n, m: n[1] > 0.3 and m[2] < 1)
d.part(mirror((0, 0.5, -10), (2, 2.2, -2), (2, -1.5, -2), (3.2, 1.6, 10), (3.2, -1.6, 10)), p)
claw = painter((175, 48, 44), (80, 26, 30))
for s in (-1, 1):
    d.part([(s * 3, 0.4, 2), (s * 3, -0.6, 2), (s * 3, 0.4, 9), (s * 3, -0.6, 9),
            (s * 12, 0, -11), (s * 11.4, -0.3, -10)], claw)
d.engines = [(0, 0, 10.2)]
d.guns = [(-11.5, 0, -10.5), (11.5, 0, -10.5)]
designs.append(d)

# Gadfly: a small mustard pirate fighter
d = Design("gadfly")
p = painter((196, 164, 52), (60, 52, 30), glass=(30, 30, 30), engine=(255, 230, 90),
            glass_if=lambda n, m: n[1] > 0.4 and m[2] < -2)
d.part(mirror((0, 0, -9), (5, 0, 0), (0, 3, -1), (0, -2.5, 0), (2, 1.5, 6), (2, -1.2, 6)), p)
d.part(mirror((5, 0.3, -1), (5, -0.3, -1), (8, 0, 4), (4.5, 0.3, 5), (4.5, -0.3, 5)),
       painter((50, 46, 36), (40, 36, 30)))
d.engines = [(0, 0.2, 6.2)]
d.guns = [(0, 0, -9)]
designs.append(d)

# Lancer: police, a white needle with blue outrigger pods and beacons
d = Design("lancer")
p = painter((236, 240, 250), (150, 156, 170), glass=(60, 120, 255), engine=(120, 200, 255),
            glass_if=lambda n, m: n[1] > 0.3 and m[2] < -6)
d.part(mirror((0, 0, -21), (2, 2, -6), (2, -2, -6), (2, 2, 12), (2, -2, 12)), p)
pod = painter((40, 92, 222), (24, 50, 120), engine=(120, 200, 255))
for s in (-1, 1):
    d.part([(s * 7, 1.4, -6), (s * 9, 1.4, -6), (s * 7, -1.4, -6), (s * 9, -1.4, -6),
            (s * 6.5, 1.8, 10), (s * 9.5, 1.8, 10), (s * 6.5, -1.8, 10), (s * 9.5, -1.8, 10),
            (s * 8, 0, -10)], pod)
    d.part(box(s * 2, -0.4, 0, s * 7, 0.4, 5), painter((200, 205, 220), (120, 126, 140)))
    d.part(box(s * 7.6, -0.6, -10.6, s * 8.4, 0.6, -9.4), lambda n, m, s=s: ((255, 40, 40) if s < 0 else (40, 120, 255), True))
d.engines = [(0, 0, 12.2), (-8, 0, 10.2), (8, 0, 10.2)]
d.guns = [(0, 0, -21)]
designs.append(d)

# Bulwark: a big freighter, a grey spine carrying rust-coloured containers
d = Design("bulwark")
d.part(box(-3, -3, -38, 3, 3, 44), painter((120, 124, 132), (80, 84, 92)))
d.part(mirror((6, 4.5, -48), (6, -4, -48), (7, 5, -36), (7, -4.5, -36)),
       painter((200, 200, 205), (110, 110, 118), glass=(255, 220, 120),
               glass_if=lambda n, m: n[2] < -0.5))
cols = ((176, 84, 50), (60, 110, 150), (190, 160, 60), (90, 140, 80))
for i, z in enumerate((-28, -10, 8, 26)):
    for s in (-1, 1):
        c = cols[(i + (s > 0)) % 4]
        d.part(box(s * 3.2, -6, z, s * 12, 6, z + 15), painter(c, tuple(v // 2 for v in c)))
d.part(box(-9, -7, 44, 9, 7, 54), painter((100, 104, 112), (70, 72, 80), engine=(255, 160, 70)))
d.engines = [(-5, -3, 54.3), (5, -3, 54.3), (-5, 3, 54.3), (5, 3, 54.3)]
d.guns = [(0, 0, -48)]
designs.append(d)

# Hollower: the aliens' craft, a violet crystal with spines and glowing seams
d = Design("hollower")
core = [(0, 0, -17), (0, 0, 14), (6, 0, 0), (-6, 0, 0), (0, 6, 0), (0, -6, 0), (3, 3, 6), (-3, -3, 6)]
d.part(core, lambda n, m: ((255, 90, 230), True) if n[2] > 0.6 else ((150, 64, 205), False))
for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    base = [(ax * 4 + ay * 1.2, ay * 4 + ax * 1.2, -2), (ax * 4 - ay * 1.2, ay * 4 - ax * 1.2, -2),
            (ax * 4, ay * 4, 4), (ax * 15, ay * 15, 7)]
    d.part(base, lambda n, m: ((120, 50, 170), False) if n[2] < 0.3 else ((230, 120, 255), True))
d.engines = [(0, 0, 14.2)]
d.guns = [(0, 0, -17)]
designs.append(d)

# escape pod
d = Design("pod")
ring = [(math.cos(a) * 2.2, math.sin(a) * 2.2, z) for a in [i * math.pi / 3 for i in range(6)] for z in (-2, 3)]
d.part(ring + [(0, 0, -4)], painter((255, 150, 40), (170, 90, 30), engine=(255, 230, 150)))
d.engines = [(0, 0, 3.2)]
designs.append(d)

# cargo canister: a grey drum with a yellow band
d = Design("canister")
for z0, z1, c in ((-3, -1, (150, 154, 160)), (-1, 1, (230, 190, 40)), (1, 3, (150, 154, 160))):
    ring = [(math.cos(a) * 2, math.sin(a) * 2, z) for a in [i * math.pi / 3 for i in range(6)] for z in (z0, z1)]
    d.part(ring, lambda n, m, c=c: (c, False))
designs.append(d)

# missile
d = Design("missile")
d.part(mirror((0, 0, -6), (0.7, 0.7, -3), (0.7, -0.7, -3), (0.7, 0.7, 4), (0.7, -0.7, 4)),
       painter((220, 220, 220), (160, 160, 160), engine=(255, 120, 40)))
d.part(mirror((0.3, 0, 1.5), (2.5, 0, 4), (0.3, 0, 4), (0.3, 0.2, 2)), painter((200, 40, 40), (200, 40, 40)))
d.engines = [(0, 0, 4.2)]
designs.append(d)

# rocks: jittered icosahedra, radius about 1, scaled when placed
phi = (1 + 5 ** 0.5) / 2
ico = [(0, s1, s2 * phi) for s1 in (-1, 1) for s2 in (-1, 1)] + \
      [(s1, s2 * phi, 0) for s1 in (-1, 1) for s2 in (-1, 1)] + \
      [(s2 * phi, 0, s1) for s1 in (-1, 1) for s2 in (-1, 1)]
import random
for k, base in enumerate(((128, 112, 96), (110, 104, 100), (140, 100, 72))):
    rnd = random.Random(40 + k)
    pts = []
    for x, y, z in ico:
        f = (0.75 + rnd.random() * 0.5) / math.sqrt(1 + phi * phi)
        pts.append((x * f, y * f * (0.8 + 0.3 * k / 2), z * f))
    d = Design("rock%d" % k)

    def rockpaint(n, m, base=base, rnd=rnd):
        shade = 0.8 + 0.4 * rnd.random()
        return tuple(min(255, int(c * shade)) for c in base), False
    d.part(pts, rockpaint)
    designs.append(d)

# debris shard
d = Design("shard")
d.part([(0, 0, -1.5), (1, 0, 0.8), (-0.6, 0.8, 0.6), (-0.4, -0.9, 0.5)], lambda n, m: ((170, 170, 175), False))
designs.append(d)

# the station: a spinning wheel. a hub along the axis (z) with the docking bay in its
# front cap (facing -z), four spokes and a ring of lit windows. it turns about z
st = Design("station")
SEG, R, T = 14, 112.0, 9.0
hub_r, hub_front, hub_back = 24.0, -34.0, 30.0
for i in range(SEG):
    a0, a1 = 2 * math.pi * i / SEG, 2 * math.pi * (i + 1) / SEG
    c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)

    def at(r, z, c, s):
        return (r * c, r * s, z)
    ro, ri = R + T, R - T
    shade = (226, 228, 232) if i % 2 else (176, 180, 190)
    # outer, inner, front and back faces of the ring's square tube
    st.face([at(ro, -T, c0, s0), at(ro, -T, c1, s1), at(ro, T, c1, s1), at(ro, T, c0, s0)][::-1], shade)
    st.face([at(ri, -T, c0, s0), at(ri, T, c0, s0), at(ri, T, c1, s1), at(ri, -T, c1, s1)][::-1], (130, 134, 146))
    st.face([at(ri, -T, c0, s0), at(ri, -T, c1, s1), at(ro, -T, c1, s1), at(ro, -T, c0, s0)][::-1], shade)
    st.face([at(ri, T, c0, s0), at(ro, T, c0, s0), at(ro, T, c1, s1), at(ri, T, c1, s1)][::-1], (150, 154, 166))
    if i % 2 == 0:
        # a strip of lit windows just proud of the front face
        w0, w1 = 0.25, 0.75
        ca, sa = math.cos(a0 + (a1 - a0) * w0), math.sin(a0 + (a1 - a0) * w0)
        cb, sb = math.cos(a0 + (a1 - a0) * w1), math.sin(a0 + (a1 - a0) * w1)
        st.face([at(R - 3, -T - 0.3, ca, sa), at(R - 3, -T - 0.3, cb, sb),
                 at(R + 3, -T - 0.3, cb, sb), at(R + 3, -T - 0.3, ca, sa)][::-1], (255, 214, 120), True)
# hub: a hexagonal prism
for i in range(6):
    a0, a1 = 2 * math.pi * i / 6 + math.pi / 6, 2 * math.pi * (i + 1) / 6 + math.pi / 6
    p00 = (hub_r * math.cos(a0), hub_r * math.sin(a0), hub_front)
    p01 = (hub_r * math.cos(a1), hub_r * math.sin(a1), hub_front)
    p10 = (hub_r * math.cos(a0), hub_r * math.sin(a0), hub_back)
    p11 = (hub_r * math.cos(a1), hub_r * math.sin(a1), hub_back)
    st.face([p00, p10, p11, p01][::-1], (200, 204, 214) if i % 2 else (168, 172, 184))
front = [(hub_r * math.cos(2 * math.pi * i / 6 + math.pi / 6), hub_r * math.sin(2 * math.pi * i / 6 + math.pi / 6), hub_front) for i in range(6)]
back = [(x, y, hub_back) for x, y, _ in front]
st.face(front[::-1], (110, 114, 126))
st.face(back, (110, 114, 126))
# the bay: a glowing slot in the front cap, wider than tall
bw, bh = 15.0, 6.0
st.face([(-bw, -bh, hub_front - 0.4), (-bw, bh, hub_front - 0.4), (bw, bh, hub_front - 0.4), (bw, -bh, hub_front - 0.4)][::-1], (120, 255, 200), True)
st.face([(-bw - 2, bh + 1, hub_front - 0.2), (-bw - 2, bh + 2.5, hub_front - 0.2), (bw + 2, bh + 2.5, hub_front - 0.2), (bw + 2, bh + 1, hub_front - 0.2)][::-1], (255, 90, 60), True)
# spokes: four boxes from the hub to the ring
for ang in (0, 90, 180, 270):
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    w = 5.0
    corners = []
    for r in (hub_r - 2, R - T + 1):
        for off in (-w, w):
            for z in (-w, w):
                corners.append((r * c - off * s, r * s + off * c, z))
    for n, poly in hull(corners):
        st.faces.append((n, poly, (190, 194, 204), False))
designs.append(st)


def main():
    lines = ['# made by tools/shipyard.py: ship, station and object designs. Do not edit.',
             '# each: v = vertex coordinates (x, y, z ...), f = faces (colour, glow, nx, ny, nz,',
             '# vertex indices), p = colours, r = radius, len = length, eng = engine points,',
             '# gun = gun points. Nose towards -z, up +y.', '', 'HULLS = {']
    for d in designs:
        built = d.build()
        lines.append('    %r: %r,' % (d.name, built))
        tris = sum(len(f[5]) - 2 for f in built["f"])
        print("%-10s %3d verts %3d faces %3d tris radius %.1f" % (d.name, len(built["v"]) // 3, len(built["f"]), tris, built["r"]))
    lines.append('}')
    OUT.write_text("\n".join(lines) + "\n")
    print("wrote", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
