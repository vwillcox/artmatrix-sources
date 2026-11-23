"""Builds Ridgeline's wireframe models and writes them, packed into whole numbers, to
ridgeline/shapes.py, so the board does no geometry work when the game loads.

    python3 tools/forge.py

Model space: x right, y up, z forward (the nose), in game units (about a metre). Every
solid part is convex, so each face's normal can be pointed away from the part's middle.
Packed layout of one model (offsets from its start):
    0 nv, 1 nf, 2 ne, 3 radius x16, 4 flags (1: draw hidden edges faintly),
    5 vertex offset, 6 normal offset, 7 plane offset, 8 edge offset,
    then vertices (x, y, z x16), normals (x256), plane distances, edges (a, b, f1, f2).
An edge whose faces are -1 is a bare wire, always drawn bright; -2, always dim.
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCALE = 16
NORMAL = 256


class Model:
    def __init__(self, name, xray=False):
        self.name = name
        self.v = []
        self.faces = []  # (normal, a vertex index)
        self.edges = []  # (a, b, f1, f2)
        self.xray = xray

    def point(self, p):
        for i, q in enumerate(self.v):
            if abs(q[0] - p[0]) < 1e-6 and abs(q[1] - p[1]) < 1e-6 and abs(q[2] - p[2]) < 1e-6:
                return i
        self.v.append(tuple(float(c) for c in p))
        return len(self.v) - 1

    def solid(self, loops):
        # a convex part: faces as loops of points
        ids = [[self.point(p) for p in loop] for loop in loops]
        pts = [self.v[i] for loop in ids for i in loop]
        mid = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
        first = len(self.faces)
        edge_faces = {}
        for loop in ids:
            # Newell's normal, turned to face out of the part
            nx = ny = nz = 0.0
            for k in range(len(loop)):
                a, b = self.v[loop[k]], self.v[loop[(k + 1) % len(loop)]]
                nx += (a[1] - b[1]) * (a[2] + b[2])
                ny += (a[2] - b[2]) * (a[0] + b[0])
                nz += (a[0] - b[0]) * (a[1] + b[1])
            n = math.sqrt(nx * nx + ny * ny + nz * nz)
            nx, ny, nz = nx / n, ny / n, nz / n
            c = [sum(self.v[i][k] for i in loop) / len(loop) for k in range(3)]
            if nx * (c[0] - mid[0]) + ny * (c[1] - mid[1]) + nz * (c[2] - mid[2]) < 0:
                nx, ny, nz = -nx, -ny, -nz
            fi = len(self.faces)
            self.faces.append(((nx, ny, nz), loop[0]))
            for k in range(len(loop)):
                a, b = loop[k], loop[(k + 1) % len(loop)]
                key = (min(a, b), max(a, b))
                edge_faces.setdefault(key, []).append(fi)
        for (a, b), fs in edge_faces.items():
            self.edges.append((a, b, fs[0], fs[1] if len(fs) > 1 else fs[0]))
        return first

    def loft(self, bottom, top):
        # a convex part between two rings with the same number of points
        n = len(bottom)
        loops = [list(reversed(bottom)), list(top)]
        for k in range(n):
            j = (k + 1) % n
            loops.append([bottom[k], bottom[j], top[j], top[k]])
        return self.solid(loops)

    def cone(self, ring, tip):
        n = len(ring)
        loops = [list(reversed(ring))]
        for k in range(n):
            loops.append([ring[k], ring[(k + 1) % n], tip])
        return self.solid(loops)

    def bicone(self, ring, top, bottom):
        n = len(ring)
        loops = []
        for k in range(n):
            j = (k + 1) % n
            loops.append([ring[k], ring[j], top])
            loops.append([ring[j], ring[k], bottom])
        return self.solid(loops)

    def wire(self, *pts, dim=False):
        ids = [self.point(p) for p in pts]
        f = -2 if dim else -1
        for k in range(len(ids) - 1):
            self.edges.append((ids[k], ids[k + 1], f, f))

    def radius(self):
        return max(math.sqrt(x * x + y * y + z * z) for x, y, z in self.v)

    def pack(self):
        nv, nf, ne = len(self.v), len(self.faces), len(self.edges)
        ov = 9
        on = ov + nv * 3
        od = on + nf * 3
        oe = od + nf
        out = [nv, nf, ne, int(math.ceil(self.radius() * SCALE)), 1 if self.xray else 0, ov, on, od, oe]
        vs = []
        for x, y, z in self.v:
            vs.extend((int(round(x * SCALE)), int(round(y * SCALE)), int(round(z * SCALE))))
        out.extend(vs)
        ns = []
        for (nx, ny, nz), at in self.faces:
            ns.append((int(round(nx * NORMAL)), int(round(ny * NORMAL)), int(round(nz * NORMAL)), at))
        for a, b, c, at in ns:
            out.extend((a, b, c))
        for a, b, c, at in ns:
            out.append(a * vs[at * 3] + b * vs[at * 3 + 1] + c * vs[at * 3 + 2])
        for a, b, f1, f2 in self.edges:
            out.extend((a, b, f1, f2))
        assert len(out) == oe + ne * 4
        return out


def ring(n, rx, rz, y, turn=0.0, dx=0.0, dz=0.0):
    out = []
    for k in range(n):
        a = turn + 2 * math.pi * k / n
        out.append((dx + rx * math.sin(a), y, dz + rz * math.cos(a)))
    return out


def at_y(pts, y):
    return [(x, y, z) for x, z in pts]


# ------------------------------------------------------------------ the enemies
def heavy_hull(m):
    # a wide six-sided hull on two track pods
    low = [(-1.25, -2.0), (-1.35, 1.2), (-0.7, 2.25), (0.7, 2.25), (1.35, 1.2), (1.25, -2.0)]
    high = [(-0.95, -1.7), (-1.0, 0.95), (-0.5, 1.75), (0.5, 1.75), (1.0, 0.95), (0.95, -1.7)]
    m.loft(at_y(low, 0.45), at_y(high, 1.05))
    for side in (-1, 1):
        x0, x1 = side * 0.95, side * 1.55
        a, b = min(x0, x1), max(x0, x1)
        bottom = [(a, 0.0, -2.1), (a, 0.0, 1.9), (b, 0.0, 1.9), (b, 0.0, -2.1)]
        top = [(a, 0.5, -2.3), (a, 0.5, 2.25), (b, 0.5, 2.25), (b, 0.5, -2.3)]
        m.loft(bottom, top)


def heavy_turret(m, y=1.05):
    low = [(-0.75, -0.95), (-0.8, 0.2), (-0.4, 0.7), (0.4, 0.7), (0.8, 0.2), (0.75, -0.95)]
    high = [(-0.5, -0.75), (-0.55, 0.1), (-0.28, 0.42), (0.28, 0.42), (0.55, 0.1), (0.5, -0.75)]
    m.loft(at_y(low, y), at_y(high, y + 0.55))
    for x in (-0.17, 0.17):
        m.wire((x, y + 0.3, 0.6), (x, y + 0.3, 2.9))
    m.wire((-0.35, y + 0.55, -0.55), (-0.38, y + 1.35, -0.65), dim=True)
    m.wire((-0.6, y + 1.2, -0.63), (-0.16, y + 1.2, -0.63), dim=True)


def heavy():
    m = Model("heavy")
    heavy_hull(m)
    heavy_turret(m)
    return m


def hull():
    m = Model("hull")
    heavy_hull(m)
    m.wire((0.0, 1.05, 0.2), (0.3, 1.5, -0.4), (-0.2, 1.3, -1.0), dim=True)  # a torn plate
    return m


def turret():
    m = Model("turret")
    heavy_turret(m, -0.25)
    return m


def skimmer():
    m = Model("skimmer")
    nose, lr, rr = (0.0, 0.35, 2.5), (-1.6, 0.3, -1.3), (1.6, 0.3, -1.3)
    top, keel = (0.0, 0.95, -0.7), (0.0, -0.05, -0.6)
    m.solid([[nose, lr, top], [nose, top, rr], [lr, rr, top],
             [nose, keel, lr], [nose, rr, keel], [lr, keel, rr]])
    for x in (-1.25, 1.25):
        m.wire((x, 0.32, -1.1), (x * 1.08, 1.05, -1.65), (x * 0.95, 0.4, -1.5))
    m.wire((-0.5, 0.1, 0.9), (-0.6, -0.25, 0.4), dim=True)
    m.wire((0.5, 0.1, 0.9), (0.6, -0.25, 0.4), dim=True)
    return m


def walker():
    m = Model("walker")
    y = 2.0
    eq = ring(4, 0.85, 0.85, y, turn=math.pi / 4)
    m.bicone(eq, (0.0, y + 0.75, 0.1), (0.0, y - 0.6, 0.0))
    for k in range(4):
        a = 2 * math.pi * k / 4
        s, c = math.sin(a), math.cos(a)
        hip = (0.85 * s, y, 0.85 * c)
        knee = (1.75 * s, y + 0.65, 1.75 * c)
        foot = (2.15 * s, 0.0, 2.15 * c)
        m.wire(hip, knee, foot)
        m.wire((foot[0] - 0.3 * c, 0.0, foot[2] + 0.3 * s), (foot[0] + 0.3 * c, 0.0, foot[2] - 0.3 * s), dim=True)
    for x in (-0.12, 0.12):
        m.wire((x, y + 0.6, 0.0), (x, y + 1.35, 0.55))
    return m


def drone():
    m = Model("drone")
    m.bicone(ring(4, 0.6, 0.6, 0.0), (0.0, 0.55, 0.0), (0.0, -0.55, 0.0))
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        s, c = math.sin(a), math.cos(a)
        tip = (1.3 * s, 0.15, 1.3 * c)
        m.wire((0.45 * s, 0.1, 0.45 * c), tip)
        m.wire((tip[0] - 0.35 * c, 0.2, tip[2] + 0.35 * s), (tip[0] + 0.35 * c, 0.2, tip[2] - 0.35 * s))
    return m


# --------------------------------------------------------------- the obstacles
def crystal():
    m = Model("crystal", xray=True)
    m.bicone(ring(6, 1.1, 1.1, 1.3, turn=0.3), (0.25, 5.6, 0.1), (0.0, 0.0, 0.0))
    # a smaller crystal leaning off the first
    r = [(1.2 + x * 0.9, y, 0.7 + z * 0.9) for x, y, z in ring(5, 0.55, 0.55, 0.7, turn=0.5)]
    m.bicone(r, (2.4, 3.3, 1.4), (1.1, 0.0, 0.6))
    return m


def pylon():
    m = Model("pylon")
    base, top = 1.35, 0.55
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    heights = (7.2, 7.2, 5.3, 6.4)  # two legs snapped off
    legs = []
    for (sx, sz), h in zip(corners, heights):
        f = h / 7.2
        x = sx * (base + (top - base) * f)
        z = sz * (base + (top - base) * f)
        legs.append(((sx * base, 0.0, sz * base), (x, h, z)))
        m.wire((sx * base, 0.0, sz * base), (x, h, z))

    def at(k, y):
        (x0, y0, z0), (x1, y1, z1) = legs[k]
        f = y / 7.2
        return (corners[k][0] * (base + (top - base) * f), y, corners[k][1] * (base + (top - base) * f))

    for y in (2.3, 4.6):
        pts = [at(k, y) for k in range(4)]
        for k in range(4):
            m.wire(pts[k], pts[(k + 1) % 4])
    # cross braces on two faces, dim
    for a, b in ((0, 1), (1, 2), (3, 0)):
        m.wire(at(a, 0.0), at(b, 2.3), dim=True)
        m.wire(at(b, 0.0), at(a, 2.3), dim=True)
    m.wire(at(0, 2.3), at(1, 4.6), dim=True)
    m.wire(at(1, 2.3), at(0, 4.6), dim=True)
    # the crossarm, hanging at an angle
    m.wire((-2.2, 6.4, 0.0), (0.0, 7.2, 0.0), (2.0, 7.0, 0.0))
    m.wire((-2.2, 6.4, 0.0), (-2.3, 5.6, 0.1), dim=True)
    return m


def wreck():
    m = Model("wreck")
    low = [(-1.6, -2.4), (-1.7, 1.6), (-0.9, 2.6), (1.1, 2.4), (1.8, 1.4), (1.5, -2.2)]
    high = [(-1.1, -1.9), (-1.2, 1.0), (-0.6, 1.9), (0.7, 1.7), (1.2, 0.9), (1.0, -1.6)]
    m.loft(at_y(low, 0.0), at_y(high, 1.1))
    m.wire((0.3, 1.1, 0.4), (1.1, 0.5, 3.6), (1.25, 0.0, 4.1))  # a fallen barrel
    m.wire((-0.6, 1.1, -0.8), (-0.2, 2.0, -1.3), (0.4, 1.6, -1.9), dim=True)
    return m


def block():
    m = Model("block")
    m.loft(ring(5, 2.2, 2.0, 0.0, turn=0.2), ring(5, 1.55, 1.35, 2.6, turn=0.55, dx=0.25, dz=-0.2))
    return m


# ----------------------------------------------------------- shots and debris
def shell():
    m = Model("shell")
    m.bicone(ring(4, 0.28, 0.28, 0.0, turn=math.pi / 4), (0.0, 0.0, 0.55), (0.0, 0.0, -0.4))
    return m


def mortar():
    m = Model("mortar")
    m.bicone(ring(4, 0.35, 0.35, 0.0), (0.0, 0.4, 0.0), (0.0, -0.4, 0.0))
    return m


def plate():
    m = Model("plate")
    tri = [(-0.7, -0.5), (0.8, -0.3), (0.0, 0.7)]
    m.loft(at_y(tri, -0.08), at_y(tri, 0.08))
    return m


def shard():
    m = Model("shard")
    a, b, c, d = (0.0, 0.6, 0.0), (-0.5, -0.3, 0.4), (0.55, -0.3, 0.3), (0.0, -0.3, -0.6)
    m.solid([[a, b, c], [a, c, d], [a, d, b], [b, d, c]])
    return m


MODELS = (heavy, hull, turret, skimmer, walker, drone, crystal, pylon, wreck, block, shell, mortar, plate, shard)


def rim_table(n=128):
    # where each bearing meets the visor's edge, a little outside it (0: straight up, then
    # clockwise): the sensor's dots sit there. the window is an octagon about (63.5, 56.5)
    out = []
    A, B, D = 62.0, 52.0, 99.5  # |x| <= A, |y| <= B, |x| + |y| <= D (from the middle)
    for k in range(n):
        a = 2 * math.pi * k / n
        dx, dy = math.sin(a), -math.cos(a)
        t = min(A / max(1e-6, abs(dx)), B / max(1e-6, abs(dy)), D / (abs(dx) + abs(dy)))
        out.append((int(round(63.5 + dx * t)), int(round(56.5 + dy * t))))
    return out


def main():
    data = []
    names = []
    lines = ["# Ridgeline's wireframe models, packed into whole numbers. Generated by tools/forge.py:",
             "# edit that, not this. see forge.py for the layout", ""]
    for make in MODELS:
        m = make()
        names.append((m.name.upper(), len(data), len(m.v), len(m.faces), len(m.edges), m.radius()))
        data.extend(m.pack())
    for name, off, nv, nf, ne, r in names:
        lines.append("%s = %d  # %d vertices, %d faces, %d edges, radius %.1f" % (name, off, nv, nf, ne, r))
    lines.append("")
    lines.append("DATA = (")
    for i in range(0, len(data), 16):
        lines.append("    " + ", ".join(str(v) for v in data[i:i + 16]) + ",")
    lines.append(")")
    lines.append("")
    rim = rim_table()
    lines.append("# the visor's edge for each of 128 bearings: x, y")
    lines.append("RIM = (")
    for i in range(0, len(rim), 8):
        lines.append("    " + " ".join("%d, %d," % p for p in rim[i:i + 8]))
    lines.append(")")
    (ROOT / "ridgeline" / "shapes.py").write_text("\n".join(lines) + "\n")
    for name, off, nv, nf, ne, r in names:
        print("%-8s at %5d: %2d vertices, %2d faces, %2d edges, radius %.1f" % (name, off, nv, nf, ne, r))
    print("%d numbers" % len(data))


if __name__ == "__main__":
    main()
