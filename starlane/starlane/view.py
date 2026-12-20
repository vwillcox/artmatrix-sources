# draws a World: stars, dust, sun, planet, station, ships, lasers, sparks, and the
# cockpit's instruments. everything is green phosphor lines and dots, no words. the
# director picks the camera; this only draws what a camera sees
import math
import random
import time
from array import array

wire = None
H = None  # hulls.py
SP = None  # space.py
S = None  # ships.py
G = None  # galaxy.py


def setup(wire_module, hulls, space, ships, galaxy):
    global wire, H, SP, S, G
    wire, H, SP, S, G = wire_module, hulls, space, ships, galaxy
    colour_tables()


GREEN = (90, 255, 130)
DIM = (24, 120, 56)
FAINT = (10, 52, 26)
WHITE = (215, 255, 225)
AMBER = (255, 176, 48)
RED = (255, 64, 44)
CYAN = (90, 235, 215)
PHOSPHOR = (GREEN, DIM, FAINT, WHITE)  # kept, so the CheerLights colour can come off again
TINT = None  # the CheerLights colour the phosphor is painted in, or None for green
VIEW_H = 104  # the window above the instruments
RX, RY, RAD = 64, VIEW_H + 12, 10  # the radar
PX = 88  # where the right-hand instruments start
DUST = 600.0  # the cube of dust that repeats through space
FOCAL = 91.4


def rgb(c, k=1.0):
    return color.rgb(int(c[0] * k), int(c[1] * k), int(c[2] * k))


def paint(colour, *others):
    # the phosphor in another colour (None: green again), here and in the other modules
    # that keep their own copies of it. the views' caches must be cleared after
    global GREEN, DIM, FAINT, WHITE, TINT
    TINT = colour
    TINTED.clear()
    green, dim, faint, white = (tinted(c) for c in PHOSPHOR)
    if colour is not None:
        white = wire.tint(PHOSPHOR[3], colour)  # full strength, even in white
    GREEN, DIM, FAINT, WHITE = green, dim, faint, white
    for m in others:
        m.GREEN, m.DIM, m.FAINT, m.WHITE = green, dim, faint, white
        if hasattr(m, "SAFE"):
            m.DANGER = tuple(tinted(c) for c in m.SAFE) + m.DANGER[2:]
    colour_tables()


TINTED = {}


def tinted(c):
    # a phosphor colour in the CheerLights colour, if there is one. in white everything
    # but WHITE is dimmed a little, to keep the highlights apart
    if TINT is None:
        return c
    t = TINTED.get(c)
    if t is None:
        t = TINTED[c] = wire.tint(c, TINT, 0.8 if min(TINT) > 180 else 1.0)
    return t


def phosphor(r, g, b):
    # an ink in the phosphor's colour, for the stars and dust
    return wire.ink(*tinted((r, g, b)))


def unit(x, y, z):
    n = math.sqrt(x * x + y * y + z * z)
    if n < 1e-9:
        return 0.0, 0.0, 1.0
    return x / n, y / n, z / n


def cross(ax, ay, az, bx, by, bz):
    return ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx


class Camera:
    def __init__(self):
        self.x = self.y = self.z = 0.0
        self.r = (1.0, 0.0, 0.0)
        self.u = (0.0, 1.0, 0.0)
        self.f = (0.0, 0.0, -1.0)
        self.focal = FOCAL
        self.cockpit = False
        self.dust = True

    def look(self, ex, ey, ez, tx, ty, tz, ux=0.0, uy=1.0, uz=0.0):
        self.x, self.y, self.z = ex, ey, ez
        fx, fy, fz = unit(tx - ex, ty - ey, tz - ez)
        rx, ry, rz = cross(fx, fy, fz, ux, uy, uz)
        if rx * rx + ry * ry + rz * rz < 1e-6:
            rx, ry, rz = cross(fx, fy, fz, 1.0, 0.0, 0.0)
        rx, ry, rz = unit(rx, ry, rz)
        self.f = (fx, fy, fz)
        self.r = (rx, ry, rz)
        self.u = cross(rx, ry, rz, fx, fy, fz)

    def ride(self, b, back=0.0, up=0.0, ahead=0.0):
        # sit on a ship's axes: in its cockpit, or a little behind and above
        self.x = b.x - b.fx * back + b.ux * up + b.fx * ahead
        self.y = b.y - b.fy * back + b.uy * up + b.fy * ahead
        self.z = b.z - b.fz * back + b.uz * up + b.fz * ahead
        self.r = (b.rx, b.ry, b.rz)
        self.u = (b.ux, b.uy, b.uz)
        self.f = (b.fx, b.fy, b.fz)


class View:
    def __init__(self):
        self.models = {}
        self.globe = None
        self.globe_key = None
        self.hangar_cam = Camera()
        self.sweep = 0.0
        self.t = 0.0
        self.marks = None  # a dict to time each part of draw() into
        self.mark_t = 0
        self.repaint()

    def repaint(self):
        # (re)make everything that holds a phosphor colour
        r = G.Rand(7)
        n = 110
        stars = []
        for _ in range(n):
            x, y, z = unit(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))
            b = r.randrange(70, 230)
            stars.append((x, y, z, phosphor(b // 2, b, (b * 3) // 4)))
        self.stars = wire.points(stars)
        self.dust = wire.points([(r.uniform(0, DUST), r.uniform(0, DUST), r.uniform(0, DUST),
                                  phosphor(60, 170, 90)) for _ in range(26)], DUST)
        self.panel_bg = None
        self.pens = {}
        self.inks = {}

    def mark(self, label):
        if self.marks is not None:
            now = time.ticks_us()
            self.marks[label] = self.marks.get(label, 0) + time.ticks_diff(now, self.mark_t)
            self.mark_t = now

    def ink(self, c, k=1.0):
        k = int(k * 10 + 0.5) / 10
        key = (c, k)
        v = self.inks.get(key)
        if v is None:
            v = wire.ink(int(c[0] * k), int(c[1] * k), int(c[2] * k))
            self.inks[key] = v
        return v

    def model(self, kind):
        g = self.models.get(kind)
        if g is None:
            g = wire.pack(H.HULLS[kind])
            self.models[kind] = g
        return g

    # ------------------------------------------------------------------ planet
    def build_globe(self, system):
        # a wire globe for this world: grid lines and land outlines, chosen by the
        # world's type. each edge carries its own pretend face (pointing out from the
        # middle of the edge) so the far side and the night side sort themselves out
        R = 100.0
        r = G.Rand(system.key * 7 + 3)
        world = system.world
        coords, faces, edges = [], [], []

        def point(x, y, z):
            coords.extend((x * R, y * R, z * R))
            return len(coords) // 3 - 1

        def link(a, b):
            ax, ay, az = coords[a * 3:a * 3 + 3]
            bx, by, bz = coords[b * 3:b * 3 + 3]
            nx, ny, nz = unit(ax + bx, ay + by, az + bz)
            faces.append((nx, ny, nz, a))
            edges.append((a, b, len(faces) - 1, len(faces) - 1))

        def ring(lat, n=24):
            c, s = math.cos(lat), math.sin(lat)
            first = prev = None
            for k in range(n):
                a = 2 * math.pi * k / n
                i = point(c * math.cos(a), s, c * math.sin(a))
                if prev is not None:
                    link(prev, i)
                else:
                    first = i
                prev = i
            link(prev, first)

        def meridian(lon, n=12):
            prev = None
            for k in range(n + 1):
                lat = -math.pi / 2 + math.pi * k / n
                c = math.cos(lat)
                i = point(c * math.cos(lon), math.sin(lat), c * math.sin(lon))
                if prev is not None:
                    link(prev, i)
                prev = i

        def blob(cx, cy, cz, size, n=14, rough=0.35):
            # a closed outline on the sphere around (cx, cy, cz)
            t1 = unit(*cross(cx, cy, cz, 0.0, 1.0, 0.0)) if abs(cy) < 0.95 else (1.0, 0.0, 0.0)
            t2 = cross(cx, cy, cz, *t1)
            wob = [r.uniform(-rough, rough) for _ in range(5)]
            first = prev = None
            for k in range(n):
                a = 2 * math.pi * k / n
                rho = size * (1 + wob[0] * math.sin(a + wob[1] * 6) + wob[2] * math.sin(2 * a + wob[3] * 6) * 0.6)
                ca, sa = math.cos(a), math.sin(a)
                sr, cr = math.sin(rho), math.cos(rho)
                x = cx * cr + (t1[0] * ca + t2[0] * sa) * sr
                y = cy * cr + (t1[1] * ca + t2[1] * sa) * sr
                z = cz * cr + (t1[2] * ca + t2[2] * sa) * sr
                x, y, z = unit(x, y, z)
                i = point(x, y, z)
                if prev is not None:
                    link(prev, i)
                else:
                    first = i
                prev = i
            link(prev, first)

        def anywhere(band=1.0):
            return unit(r.uniform(-1, 1), r.uniform(-band, band), r.uniform(-1, 1))

        if world == 8:  # gas giant: bands only
            for k in range(9):
                ring(-1.2 + 2.4 * k / 8 + r.uniform(-0.08, 0.08), 28)
            blob(*anywhere(0.3), size=0.22, n=12, rough=0.15)  # a storm
        else:
            ring(0.0)
            for lat in (-1.05, -0.52, 0.52, 1.05):
                ring(lat, 20)
            for k in range(6):
                meridian(math.pi * k / 6 + 0.0)
            land = {0: (4, 0.42), 1: (6, 0.16), 2: (2, 0.6), 3: (0, 0), 4: (5, 0.38), 5: (8, 0.14),
                    6: (0, 0), 7: (3, 0.3)}[world]
            for _ in range(land[0]):
                blob(*anywhere(0.8), size=land[1] * r.uniform(0.7, 1.3))
            if world == 3:  # ice: caps
                blob(0.0, 1.0, 0.0, 0.5, 18, 0.2)
                blob(0.0, -1.0, 0.0, 0.45, 18, 0.2)
            if world == 6:  # barren: craters
                for _ in range(9):
                    blob(*anywhere(), size=r.uniform(0.07, 0.2), n=8, rough=0.05)
        self.globe = wire.pack_raw(coords, faces, edges)
        self.globe_key = system.key
        self.globe_r = R

    def planet_axes(self, w):
        t = w.planet_tilt
        ux, uy, uz = math.sin(t), math.cos(t), 0.0
        e1 = unit(*cross(ux, uy, uz, 0.0, 0.0, 1.0))
        e2 = cross(ux, uy, uz, *e1)
        a = w.planet_angle
        c, s = math.cos(a), math.sin(a)
        rx, ry, rz = e1[0] * c + e2[0] * s, e1[1] * c + e2[1] * s, e1[2] * c + e2[2] * s
        fx, fy, fz = cross(ux, uy, uz, rx, ry, rz)
        return (rx, ry, rz), (ux, uy, uz), (fx, fy, fz)

    # ------------------------------------------------------------------ helpers
    def project(self, cam, x, y, z, cx, cy):
        dx, dy, dz = x - cam.x, y - cam.y, z - cam.z
        r, u, f = cam.r, cam.u, cam.f
        depth = dx * f[0] + dy * f[1] + dz * f[2]
        if depth < 1.0:
            return None
        k = cam.focal / depth
        return (cx + (dx * r[0] + dy * r[1] + dz * r[2]) * k,
                cy - (dx * u[0] + dy * u[1] + dz * u[2]) * k, depth)

    def segment(self, fb, cam, a, b, ink, cx, cy):
        # a 3D line, cut at the near plane
        ax, ay, az = a
        bx, by, bz = b
        f = cam.f
        da = (ax - cam.x) * f[0] + (ay - cam.y) * f[1] + (az - cam.z) * f[2]
        db = (bx - cam.x) * f[0] + (by - cam.y) * f[1] + (bz - cam.z) * f[2]
        near = 2.0
        if da < near and db < near:
            return
        if da < near:
            k = (near - da) / (db - da)
            ax, ay, az, da = ax + (bx - ax) * k, ay + (by - ay) * k, az + (bz - az) * k, near
        elif db < near:
            k = (near - db) / (da - db)
            bx, by, bz, db = bx + (ax - bx) * k, by + (ay - by) * k, bz + (az - bz) * k, near
        p = self.project(cam, ax, ay, az, cx, cy)
        q = self.project(cam, bx, by, bz, cx, cy)
        if p and q:
            wire.line(fb, wire.params, int(p[0]), int(p[1]), int(q[0]), int(q[1]), ink)

    # ------------------------------------------------------------------ the scene
    def draw(self, fb, w, cam, height=128, dt=0.033, hud=False, pilot=None, glow=False, shake=0.0):
        self.t += dt
        if self.marks is not None:
            self.mark_t = time.ticks_us()
        Wd = 128
        cx, cy = Wd // 2, height // 2
        if shake > 0:
            cx += random.randint(-2, 2) * shake
            cy += random.randint(-2, 2) * shake
        wire.frame(Wd, height, cam.focal)
        wire.params[20] = int(cx)
        wire.params[21] = int(cy)
        screen.pen = color.black
        if glow:
            wire.fade(fb, Wd * height, 150)
        else:
            screen.rectangle(0, 0, Wd, height)
        r, u, f = cam.r, cam.u, cam.f
        # the planet's disc on screen hides stars behind it
        px, py, pz = w.planet
        pp = self.project(cam, px, py, pz, cx, cy)
        disc = None
        if pp is not None:
            d = math.sqrt((px - cam.x) ** 2 + (py - cam.y) ** 2 + (pz - cam.z) ** 2)
            if d > w.planet_r * 1.01:
                rad = cam.focal * w.planet_r / math.sqrt(d * d - w.planet_r * w.planet_r)
                disc = (pp[0], pp[1], rad)
        self.mark("clear")
        # stars, skipping any behind the planet
        p = wire.params
        if disc:
            p[26], p[27], p[28] = int(disc[0]), int(disc[1]), int(disc[2] * disc[2])
        else:
            p[28] = 0
        wire.aim(r, u, f)
        wire.dots(fb, self.stars, p, 0)
        k = cam.focal
        self.mark("stars")
        # the sun: a bright disc with a halo
        sx, sy, sz = w.sun
        depth = sx * f[0] + sy * f[1] + sz * f[2]
        if depth > 0.1:
            X = cx + (sx * r[0] + sy * r[1] + sz * r[2]) * k / depth
            Y = cy - (sx * u[0] + sy * u[1] + sz * u[2]) * k / depth
            if -20 < X < Wd + 20 and -20 < Y < height + 20:
                if not (disc and (X - disc[0]) ** 2 + (Y - disc[1]) ** 2 < disc[2] * disc[2]):
                    star = SUN_COLOURS[w.system.star] if w.system else (255, 240, 170)
                    screen.pen = color.rgb(star[0] // 6, star[1] // 6, star[2] // 6)
                    screen.circle(int(X), int(Y), 9)
                    screen.pen = color.rgb(star[0] // 3, star[1] // 3, star[2] // 3)
                    screen.circle(int(X), int(Y), 6)
                    screen.pen = color.rgb(*star)
                    screen.circle(int(X), int(Y), 4)
        self.mark("sun")
        # the planet: black disc, outline, then the globe's lines
        if disc is not None:
            wire.colours(self.ink(GREEN), self.ink(FAINT, 1.6))
            if disc[2] < 1.5:
                screen.pen = self.pen(DIM)
                screen.put(int(disc[0]), int(disc[1]))
            else:
                screen.pen = color.black
                if disc[2] < 400:
                    screen.circle(int(disc[0]), int(disc[1]), int(disc[2]))
                if w.system is not None and self.globe_key != w.system.key:
                    self.build_globe(w.system)
                if self.globe is not None and disc[2] > 3:
                    pr, pu, pf = self.planet_axes(w)
                    wire.place(w.planet, pr, pu, pf, (cam.x, cam.y, cam.z), r, u, f, w.sun, near=2.0,
                               scale=w.planet_r / self.globe_r)
                    wire.draw(fb, self.globe, wire.params, wire.work)
                if disc[2] < 400:
                    wire.ring(fb, wire.params, int(disc[0]), int(disc[1]), int(disc[2]), self.ink(DIM))
        self.mark("planet")
        # dust streaming past: shows speed
        self.draw_dust(fb, cam, w, cx, cy, height)
        self.mark("dust")
        # objects, far to near
        eye = (cam.x, cam.y, cam.z)
        order = []
        sr, su, sf = w.station_axes()
        d = -(cam.x * f[0] + cam.y * f[1] + cam.z * f[2])
        order.append((d, None))
        for b in w.bodies:
            if not b.alive or (cam.cockpit and b is w.player):
                continue
            if b.role == SP.PLAYER and w.phase == SP.DOCKED:
                continue
            d = (b.x - cam.x) * f[0] + (b.y - cam.y) * f[1] + (b.z - cam.z) * f[2]
            if d < -b.radius * 1.5:
                continue
            order.append((d, b))
        order.sort(key=lambda o: -o[0])
        bright, dim = self.ink(GREEN), self.ink(DIM)
        for d, b in order:
            if b is None:
                if d > 30000:
                    continue
                if d > 9000:
                    p = self.project(cam, 0.0, 0.0, 0.0, cx, cy)
                    if p:
                        screen.pen = self.pen(GREEN)
                        screen.put(int(p[0]), int(p[1]))
                    continue
                wire.colours(bright, dim)
                wire.place((0.0, 0.0, 0.0), sr, su, sf, eye, r, u, f, w.sun, near=2.0)
                wire.draw(fb, self.model("station"), wire.params, wire.work)
                continue
            far = 2600 if b.role != SP.ROCK else 6000
            if d > far:
                p = self.project(cam, b.x, b.y, b.z, cx, cy)
                if p and 0 <= p[0] < Wd and 0 <= p[1] < height:
                    screen.pen = self.pen(DOT_COLOURS.get(b.role, DIM))
                    screen.put(int(p[0]), int(p[1]))
                continue
            if b.role in (SP.MISSILE, SP.SHARD, SP.POD):
                wire.colours(self.ink(WHITE), dim)
            elif b.role in (SP.ROCK, SP.CAN):
                wire.colours(self.ink(GREEN, 0.8), self.ink(DIM, 0.8))
            else:
                wire.colours(bright, dim)
            wire.place((b.x, b.y, b.z), (b.rx, b.ry, b.rz), (b.ux, b.uy, b.uz), (b.fx, b.fy, b.fz),
                       eye, r, u, f, w.sun, near=2.0, scale=b.scale)
            wire.draw(fb, self.model(b.kind), wire.params, wire.work)
        self.mark("objects")
        # lasers
        for beam in w.beams:
            c = beam[7]
            ink = self.ink((min(255, c[0] // 2 + 120), min(255, c[1] // 2 + 120), min(255, c[2] // 2 + 100)))
            if cam.cockpit and abs(beam[0] - w.player.x - w.player.fx * w.player.radius * 0.6) < 0.5:
                # our own: from under the window to where it lands
                q = self.project(cam, beam[3], beam[4], beam[5], cx, cy)
                if q:
                    wire.line(fb, wire.params, 18, height - 1, int(q[0]), int(q[1]), ink)
                    wire.line(fb, wire.params, 109, height - 1, int(q[0]), int(q[1]), ink)
                continue
            self.segment(fb, cam, beam[0:3], beam[3:6], ink, cx, cy)
        # sparks and flares
        for s in w.sparks:
            p = self.project(cam, s[0], s[1], s[2], cx, cy)
            if p is None or not (0 <= p[0] < Wd and 0 <= p[1] < height):
                continue
            life = s[6]
            if s[7] == 2:
                screen.pen = self.pen(WHITE, min(1.0, 0.4 + life))
            elif s[7] == 1:
                screen.pen = self.pen(AMBER, min(1.0, life * 3))
            else:
                screen.pen = self.pen(GREEN if life > 0.5 else DIM, min(1.0, 0.35 + life))
            screen.put(int(p[0]), int(p[1]))
            if p[2] < 120 and life > 0.4:
                screen.put(int(p[0]) + 1, int(p[1]))
        for ring in w.rings:
            p = self.project(cam, ring[0], ring[1], ring[2], cx, cy)
            if p is None:
                continue
            rad = int(cam.focal * ring[4] * (1.0 - ring[3]) / p[2] * 3) + 1
            if rad < 200:
                wire.ring(fb, wire.params, int(p[0]), int(p[1]), rad, self.ink(WHITE, max(0.2, ring[3])))
        self.mark("fx")
        if hud:
            self.cockpit(fb, w, cam, pilot, height, cx, cy)
            self.mark("hud")
        if w.flash > 0:
            screen.pen = color.rgb(255, 255, 255, int(200 * w.flash))
            screen.rectangle(0, 0, Wd, height)
        if w.hurt > 0:
            screen.pen = color.rgb(255, 50, 30, int(500 * w.hurt))
            screen.rectangle(0, 0, Wd, 2)
            screen.rectangle(0, height - 2, Wd, 2)
            screen.rectangle(0, 0, 2, height)
            screen.rectangle(Wd - 2, 0, 2, height)

    def draw_dust(self, fb, cam, w, cx, cy, height):
        # specks drifting past the camera: they show speed. they fill a cube of space
        # that repeats, so there is always dust about wherever the camera goes
        p = w.player
        if not cam.dust or p is None or w.phase == SP.DOCKED or p.speed < 15:
            return
        d = self.dust
        cell = int(DUST * wire.SCALE)
        q = wire.params
        q[29], q[30], q[31] = int(cam.x * 16) % cell, int(cam.y * 16) % cell, int(cam.z * 16) % cell
        k = min(p.speed * 0.045, 70.0) * 16
        vx, vy, vz = p.fx * k, p.fy * k, p.fz * k
        r, u, f = cam.r, cam.u, cam.f
        d[3] = int(vx * r[0] + vy * r[1] + vz * r[2])
        d[4] = int(vx * u[0] + vy * u[1] + vz * u[2])
        d[5] = int(-(vx * f[0] + vy * f[1] + vz * f[2]))
        wire.aim(r, u, f)
        wire.dots(fb, d, q, 0)

    # ------------------------------------------------------------------ cockpit
    def cockpit(self, fb, w, cam, pilot, height, cx, cy):
        p = w.player
        # sights
        screen.pen = self.pen(GREEN, 0.7)
        c, m = int(cx), int(cy)
        screen.rectangle(c - 6, m, 4, 1)
        screen.rectangle(c + 3, m, 4, 1)
        screen.rectangle(c, m - 6, 1, 4)
        screen.rectangle(c, m + 3, 1, 4)
        # brackets on whatever we're fighting
        t = pilot.fighting if pilot else None
        if t is not None and t.alive:
            q = self.project(cam, t.x, t.y, t.z, cx, cy)
            if q:
                s = max(4, int(cam.focal * t.radius / q[2]) + 2)
                x, y = int(q[0]), int(q[1])
                screen.pen = self.pen(AMBER)
                for ax, ay in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    screen.rectangle(x + ax * s - (2 if ax > 0 else 0), y + ay * s, 3, 1)
                    screen.rectangle(x + ax * s, y + ay * s - (2 if ay > 0 else 0), 1, 3)
        self.panel(w, pilot)

    def pen(self, c, k=1.0):
        k = int(k * 10 + 0.5) / 10  # a handful of shades, so the cache stays small
        key = (c, k)
        v = self.pens.get(key)
        if v is None:
            v = color.rgb(int(c[0] * k), int(c[1] * k), int(c[2] * k))
            self.pens[key] = v
        return v

    def panel_background(self):
        # the parts of the instruments that never change, drawn once
        img = image(128, 128 - VIEW_H)
        img.pen = color.black
        img.clear()
        img.pen = self.pen(DIM)
        img.rectangle(0, 0, 128, 1)
        img.pen = self.pen(FAINT)
        for i in range(4):
            img.rectangle(3, 4 + i * 5, 36, 3)
        img.circle(RX, RY - VIEW_H, RAD + 1)
        for i in range(4):
            img.rectangle(PX + i * 4, 4, 2, 5)
        for i in range(16):
            img.rectangle(PX + (i % 8) * 4, 12 + (i // 8) * 4, 3, 3)
        for i in range(3):
            img.rectangle(PX + 34, 4 + i * 6, 4, 4)
        img.pen = color.black
        img.circle(RX, RY - VIEW_H, RAD)
        wire.frame(128, 128 - VIEW_H)
        wire.ring(img, wire.params, RX, RY - VIEW_H, RAD + 1, self.ink(DIM))
        wire.ring(img, wire.params, RX, RY - VIEW_H, RAD // 2, self.ink(FAINT, 1.5))
        return img

    def panel(self, w, pilot):
        p = w.player
        top = VIEW_H
        if self.panel_bg is None:
            self.panel_bg = self.panel_background()
        screen.blit(self.panel_bg, 0, top)
        pen = self.pen
        # four bars: shields, hull, fuel, speed
        car = SP.CAREER
        shield = p.shield / p.shield_max if p.shield_max else 0
        hull = max(0.0, p.hull / p.hull_max)
        fuel = (car.fuel / car.jump_range()) if car else 1.0
        speed = min(1.0, p.speed / max(1.0, p.max_speed))
        if w.cruising or p.speed > p.max_speed * 1.1:
            speed = 1.0
        bars = ((shield, CYAN), (hull, GREEN if hull > 0.5 else AMBER if hull > 0.25 else RED),
                (fuel, (200, 230, 90)), (speed, WHITE if not w.cruising else AMBER))
        i = 0
        for v, col in bars:
            n = int(36 * max(0.0, min(1.0, v)))
            if n:
                screen.pen = pen(col)
                screen.rectangle(3, top + 4 + i * 5, n, 3)
            i += 1
        # sweep radar: plan view, nose up, 2500 units to the rim
        rx, ry, rad = RX, RY, RAD
        wire.frame(128, 128)
        self.sweep = (self.sweep + 0.12) % 6.2832
        wire.line(screen, wire.params, rx, ry, int(rx + math.sin(self.sweep) * rad),
                  int(ry - math.cos(self.sweep) * rad), self.ink(GREEN, 0.5))
        scale = rad / 2500.0
        blink = int(self.t * 4) & 1
        px, py, pz = p.x, p.y, p.z
        prx, pry, prz, pfx, pfy, pfz = p.rx, p.ry, p.rz, p.fx, p.fy, p.fz
        for b in w.bodies:
            if b is p or not b.alive or b.role == SP.SHARD:
                continue
            dx, dy, dz = b.x - px, b.y - py, b.z - pz
            lx = dx * prx + dy * pry + dz * prz
            lz = dx * pfx + dy * pfy + dz * pfz
            if lx * lx + lz * lz > 6250000.0:
                continue
            above = dx * p.ux + dy * p.uy + dz * p.uz >= 0
            x, y = int(rx + lx * scale), int(ry - lz * scale)
            if b.role in RADAR_HOSTILE and (w.hostile(b, p) or w.hostile(p, b)):
                col = RED if blink else AMBER
            else:
                col = RADAR_COLOURS.get(b.role, GREEN)
            screen.pen = pen(col, 1.0 if above else 0.45)
            screen.put(x, y)
            if b.role in FLYER_DOTS:
                screen.put(x, y + (-1 if above else 1))
        # the station: a bright mark on the radar, or on its rim when out of range
        lx = -px * prx - py * pry - pz * prz
        lz = -px * pfx - py * pfy - pz * pfz
        n = math.sqrt(lx * lx + lz * lz) + 1e-6
        if n * scale < rad - 1:
            x, y = int(rx + lx * scale), int(ry - lz * scale)
        else:
            x, y = int(rx + lx / n * (rad + 1)), int(ry - lz / n * (rad + 1))
        screen.pen = pen(WHITE)
        screen.rectangle(x - 1, y - 1, 3, 3)
        screen.pen = color.black
        screen.put(x, y)
        # right side: missiles, decoys, hold, lamps
        x0 = PX
        if p.missiles:
            screen.pen = pen(WHITE)
            for i in range(min(4, p.missiles)):
                screen.rectangle(x0 + i * 4, top + 4, 2, 5)
        if p.decoys:
            screen.pen = pen(CYAN)
            for i in range(min(3, p.decoys)):
                screen.rectangle(x0 + 18 + i * 4, top + 6, 2, 2)
        if car:
            full = int(round(16 * car.used() / max(1, car.capacity())))
            if full:
                screen.pen = pen(GREEN)
                for i in range(full):
                    screen.rectangle(x0 + (i % 8) * 4, top + 12 + (i // 8) * 4, 3, 3)
        # lamps: alert, cruise, law
        if pilot is not None and pilot.fighting is not None and int(self.t * 3) & 1:
            screen.pen = pen(RED)
            screen.rectangle(x0 + 34, top + 4, 4, 4)
        if w.cruising or w.locked:
            screen.pen = pen(CYAN if w.cruising else AMBER)
            screen.rectangle(x0 + 34, top + 10, 4, 4)
        screen.pen = pen((GREEN, AMBER, RED)[car.legal] if car else GREEN)
        screen.rectangle(x0 + 34, top + 16, 4, 4)

    # ------------------------------------------------------------------ hyperspace
    def hyperspace(self, fb, t, colour_shift=0.0):
        # rings rushing outwards, faster as the jump peaks
        screen.pen = color.black
        screen.clear()
        wire.frame(128, 128)
        speed = 1.0 + 3.0 * math.sin(min(1.0, t / 2.6) * math.pi)
        for k in range(14):
            phase = (t * speed * 0.9 + k / 14.0) % 1.0
            rad = int(2 + phase * phase * 95)
            wob = math.sin(t * 3 + k) * 3 * phase
            shade = 0.25 + 0.75 * phase
            col = (int(60 + 40 * math.sin(k + colour_shift)), 255, int(130 + 60 * math.sin(k * 0.7)))
            wire.ring(fb, wire.params, int(64 + wob), int(64 - wob * 0.6), rad,
                      self.ink(tinted(col), round(shade, 1)))


SUN_COLOURS = ((255, 250, 225), (255, 236, 160), (255, 196, 120), (255, 150, 100), (200, 225, 255))
DOT_COLOURS = {}
RADAR_COLOURS = {}
RADAR_HOSTILE = ()
FLYER_DOTS = ()


def colour_tables():
    global RADAR_HOSTILE, FLYER_DOTS
    RADAR_HOSTILE = (SP.PIRATE, SP.POLICE, SP.TRADER, SP.HUNTER, SP.ALIEN)
    FLYER_DOTS = (SP.PIRATE, SP.POLICE, SP.TRADER, SP.HUNTER, SP.ALIEN, SP.POD)
    DOT_COLOURS.update({SP.PIRATE: AMBER, SP.POLICE: CYAN, SP.TRADER: GREEN, SP.HUNTER: AMBER,
                        SP.ALIEN: (220, 120, 255), SP.ROCK: DIM, SP.CAN: DIM, SP.MISSILE: WHITE})
    RADAR_COLOURS.update({SP.POLICE: CYAN, SP.TRADER: GREEN, SP.ROCK: DIM, SP.CAN: (200, 230, 90),
                          SP.MISSILE: WHITE, SP.POD: WHITE, SP.ALIEN: (220, 120, 255)})
