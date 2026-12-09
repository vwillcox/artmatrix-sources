"""The reef's fish and visitors, drawn facing right, one picture per swim frame.

Reef fish come from one recipe, fish(), shaped and coloured by a spec. The big
visitors (turtles, rays, sharks, mammals and the odd ones) each have their own.
Swimming is shown the way pixel art usually shows it from the side: the tail
narrows and widens as it sweeps toward and away from us.
"""

import math

import numpy as np

from canvas import Canvas, darker, lighter, mix

OUTLINE = (8, 18, 34)


def body_profile(u, peak, ped, snout):
    # half-height of the body, 0..1, at u from the tail's root (0) to the nose (1)
    if u < peak:
        return ped + (1 - ped) * math.sin(math.pi / 2 * u / peak) ** 1.1
    v = (u - peak) / (1 - peak)
    return max(0.0, 1 - v ** 2) ** snout


class Fish:
    """Where a fish's parts are, in sprite pixels, for one frame."""

    def __init__(self, spec, frame, frames):
        self.s = s = spec
        L = s["L"]
        self.L = L
        self.tl = s.get("tail", 0.22) * L           # tail length
        self.hh = s["H"] * L / 2                    # half the body's height
        top = s.get("dorsal_h", 0.25) * self.hh * 2 if s.get("dorsal") else 0
        bottom = s.get("anal_h", 0.18) * self.hh * 2 if s.get("anal") else 0
        top = max(top, s.get("tail_h", 0.9) * self.hh - self.hh)
        bottom = max(bottom, s.get("tail_h", 0.9) * self.hh - self.hh)
        top = max(top, s.get("extra_top", 0))
        bottom = max(bottom, s.get("extra_bottom", 0))
        self.w = int(math.ceil(L + 2))
        self.h = int(math.ceil(self.hh * 2 + top + bottom + 2))
        self.cy = 1 + top + self.hh
        phase = 2 * math.pi * frame / frames
        # tail sweep: the tail looks narrower as it turns toward or away from us
        self.sweep = 0.5 + 0.5 * abs(math.cos(phase))
        self.wobble = 0.25 * math.sin(phase) * s.get("wobble", 1)
        self.phase = phase
        self.xp = 1 + self.tl                       # where the tail joins the body
        self.xn = 1 + L                             # the nose
        self.c = Canvas(self.w, self.h)

    def x_at(self, u):
        return self.xp + (self.xn - self.xp) * u

    def half(self, u):
        s = self.s
        return self.hh * body_profile(u, s.get("peak", 0.55), s.get("ped", 0.3), s.get("snout", 0.6))

    def body_points(self, n=28):
        top, bottom = [], []
        belly = self.s.get("belly", 1.0)
        for i in range(n + 1):
            u = i / n
            x = self.x_at(u)
            h = self.half(u)
            # the tail end of the body leans with the wobble
            dy = self.wobble * (1 - u) ** 2
            top.append((x, self.cy - h + dy))
            bottom.append((x, self.cy + h * belly + dy))
        return top + bottom[::-1]

    def tail_points(self):
        s = self.s
        kind = s.get("tail_kind", "fork")
        xp, cy = self.xp + 0.3, self.cy + self.wobble
        ph = self.half(0) * 0.9
        th = s.get("tail_h", 0.9) * self.hh
        tl = self.tl * self.sweep
        if kind == "fork":
            return [(xp, cy - ph), (xp - tl, cy - th), (xp - tl * 0.55, cy), (xp - tl, cy + th), (xp, cy + ph)]
        if kind == "lyre":
            return [(xp, cy - ph), (xp - tl * 1.15, cy - th), (xp - tl * 0.7, cy - th * 0.55), (xp - tl * 0.5, cy),
                    (xp - tl * 0.7, cy + th * 0.55), (xp - tl * 1.15, cy + th), (xp, cy + ph)]
        if kind == "round":
            pts = [(xp, cy - ph)]
            for i in range(9):
                a = math.radians(-60 + 15 * i)
                pts.append((xp - tl * math.cos(a), cy + th * math.sin(a)))
            pts.append((xp, cy + ph))
            return pts
        if kind == "truncate":
            return [(xp, cy - ph), (xp - tl, cy - th), (xp - tl * 0.92, cy), (xp - tl, cy + th), (xp, cy + ph)]
        if kind == "shark":
            return [(xp, cy - ph), (xp - tl, cy - th * 1.2), (xp - tl * 0.55, cy - th * 0.1),
                    (xp - tl * 0.6, cy + th * 0.55), (xp, cy + ph)]
        if kind == "lunate":
            return [(xp, cy - ph), (xp - tl * 0.9, cy - th), (xp - tl * 0.45, cy - th * 0.1), (xp - tl * 0.45, cy + th * 0.1),
                    (xp - tl * 0.9, cy + th), (xp, cy + ph)]
        raise ValueError(kind)

    def fin_along(self, u0, u1, height, side, kind="soft"):
        # a fin on the back (side -1) or belly (side 1) from u0 to u1
        pts = []
        n = 12
        base = []
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            x = self.x_at(u)
            h = self.half(u) * (self.s.get("belly", 1.0) if side > 0 else 1)
            dy = self.wobble * (1 - u) ** 2
            base.append((x, self.cy + side * (h - 0.4) + dy))
        for i in range(n + 1):
            t = i / n
            x, y = base[n - i]
            tt = 1 - t  # 0 at the back end
            if kind == "soft":
                k = math.sin(math.pi * min(1, (1 - tt) * 1.1)) ** 0.7
                # soft fins sweep back
                pts.append((x - height * 0.5 * (1 - tt), y + side * height * k))
            elif kind == "tall":
                k = (1 - tt) ** 0.6 * (1 - 0.65 * (1 - tt) ** 4)
                pts.append((x - height * 0.45 * (1 - tt), y + side * height * k))
            elif kind == "spiky":
                k = 1 if i % 2 == 0 else 0.45
                pts.append((x - height * 0.3, y + side * height * k * math.sin(math.pi * min(1, t * 1.05)) ** 0.5))
            elif kind == "triangle":
                k = 1 - abs(t - 0.35) / 0.65 if t > 0.35 else t / 0.35
                pts.append((x - height * 0.5 * t, y + side * height * max(0, k)))
        return base + pts

    def streamer(self, u, length):
        # the long trailing filament of a moorish idol or bannerfish
        x0 = self.x_at(u)
        y0 = self.cy - self.half(u) + 0.2
        pts = []
        for i in range(10):
            t = i / 9
            pts.append((x0 - length * 0.8 * t ** 1.3, y0 - length * 0.55 * math.sin(t * 1.4) + 0.3 * math.sin(self.phase + t * 3)))
        return pts


def fish(spec, frame, frames=4):
    f = Fish(spec, frame, frames)
    c = f.c
    s = spec
    base = s["color"]
    fin_color = s.get("fin", darker(base, 0.15))
    body = c.poly(f.body_points())
    tail = c.poly(f.tail_points())
    fins = c.blank()
    if s.get("dorsal"):
        u0, u1 = s["dorsal"]
        fins = np.maximum(fins, c.poly(f.fin_along(u0, u1, s.get("dorsal_h", 0.25) * f.hh * 2, -1, s.get("dorsal_kind", "soft"))))
    if s.get("anal"):
        u0, u1 = s["anal"]
        fins = np.maximum(fins, c.poly(f.fin_along(u0, u1, s.get("anal_h", 0.18) * f.hh * 2, 1, s.get("anal_kind", "soft"))))
    all_fins = np.maximum(fins, tail)
    whole = np.maximum(body, all_fins)

    # fins first, a little see-through, then the body over them
    c.paint(all_fins, fin_color, s.get("fin_opacity", 0.9))
    c.paint(body, base)

    # countershading: darker back, paler belly
    back = s.get("back")
    if back:
        c.paint(body * (1 - c.vgrad(f.cy - f.hh, f.cy + f.hh * 0.2)), back, 0.85)
    belly = s.get("belly_color")
    if belly:
        c.paint(body * c.vgrad(f.cy, f.cy + f.hh), belly, 0.8)

    # markings, each a function of the fish that paints onto it
    for mark in s.get("marks", ()):
        mark(f, c, body, all_fins, whole)

    # pectoral fin, fluttering
    if s.get("pectoral", True):
        px = f.x_at(0.68)
        flap = 0.6 + 0.4 * math.cos(f.phase * 2)
        pec = c.poly([(px, f.cy + f.hh * 0.05), (px - f.hh * 0.9 * flap, f.cy + f.hh * 0.35),
                      (px - f.hh * 0.7 * flap, f.cy + f.hh * 0.6)])
        c.paint(pec * body, s.get("pec_color", lighter(base, 0.25)), 0.6)

    c.emboss(body, s.get("light", 0.25), s.get("dark", 0.3), 0.5)
    # the eye
    ex = f.x_at(s.get("eye_u", 0.86))
    ey = f.cy - f.hh * s.get("eye_up", 0.2)
    er = max(0.45, s.get("eye", 0.05) * f.L)
    if s.get("eye_ring"):
        c.paint(c.circle(ex, ey, er + 0.35), s["eye_ring"])
    c.paint(c.circle(ex, ey, er), (10, 10, 16))
    if f.L >= 14:
        c.paint(c.circle(ex + er * 0.3, ey - er * 0.3, er * 0.35), (255, 255, 255), 0.8)
    c.outline(whole, s.get("outline", OUTLINE), s.get("outline_w", 0.5), s.get("outline_o", 0.55))
    return c.image()


# markings ------------------------------------------------------------------

def bars(positions, width, color, fins_too=False, edge=None, opacity=1.0):
    # vertical bands at u positions along the body
    def mark(f, c, body, fins, whole):
        target = whole if fins_too else body
        for u in positions:
            x = f.x_at(u)
            band = c.poly([(x - width / 2, 0), (x + width / 2, 0), (x + width / 2 - 0.3, f.h), (x - width / 2 - 0.3, f.h)])
            if edge:
                c.paint(c.grow(band, 0.35) * target, edge, opacity)
            c.paint(band * target, color, opacity)
    return mark


def stripes(rows, width, color, u0=0.0, u1=1.0, opacity=1.0):
    # bands along the body at rows (-1 top .. 1 bottom of the body)
    def mark(f, c, body, fins, whole):
        for r in rows:
            pts_t, pts_b = [], []
            for i in range(13):
                u = u0 + (u1 - u0) * i / 12
                x = f.x_at(u)
                y = f.cy + r * f.half(u) + f.wobble * (1 - u) ** 2
                pts_t.append((x, y - width / 2))
                pts_b.append((x, y + width / 2))
            c.paint(c.poly(pts_t + pts_b[::-1]) * body, color, opacity)
    return mark


def tail_color(color, opacity=1.0):
    def mark(f, c, body, fins, whole):
        tail = c.poly(f.tail_points())
        c.paint(tail * (1 - body), color, opacity)
    return mark


def fin_edge(color, width=0.5, opacity=1.0):
    # a coloured rim round the fins and tail
    def mark(f, c, body, fins, whole):
        rim = np.clip(fins - c.shift(fins, 0, 0) * 0, 0, 1)
        inner = np.clip(c.grow(body, 0.1), 0, 1)
        edge = np.clip(fins - (1 - c.grow(1 - fins, width)), 0, 1)
        c.paint(edge * (1 - inner) * rim, color, opacity)
    return mark


def fins_color(color, opacity=1.0):
    def mark(f, c, body, fins, whole):
        c.paint(fins * (1 - body), color, opacity)
    return mark


def mask_band(u0, u1, color, rows=(-1.2, 1.2), opacity=1.0):
    # a patch of body from u0 to u1 between rows
    def mark(f, c, body, fins, whole):
        pts_t, pts_b = [], []
        for i in range(9):
            u = u0 + (u1 - u0) * i / 8
            x = f.x_at(u)
            pts_t.append((x, f.cy + rows[0] * f.hh))
            pts_b.append((x, f.cy + rows[1] * f.hh))
        c.paint(c.poly(pts_t + pts_b[::-1]) * body, color, opacity)
    return mark


def spots(n, r, color, seed, u0=0.1, u1=0.9, opacity=1.0, on_fins=False):
    def mark(f, c, body, fins, whole):
        rng = np.random.default_rng(seed)
        target = whole if on_fins else body
        for _ in range(n):
            u = rng.uniform(u0, u1)
            x = f.x_at(u)
            y = f.cy + rng.uniform(-0.85, 0.85) * f.half(u)
            c.paint(c.circle(x, y, r) * target, color, opacity)
    return mark


def blotch(u, row, rx, ry, color, opacity=1.0):
    def mark(f, c, body, fins, whole):
        c.paint(c.ellipse(f.x_at(u), f.cy + row * f.hh, rx, ry) * body, color, opacity)
    return mark


def streamer(u, length, color, width=0.6):
    def mark(f, c, body, fins, whole):
        line = c.tapered(f.streamer(u, length), width * 1.6, width * 0.6)
        c.paint(line, color)
        whole[:] = np.maximum(whole, line)
    return mark


def eye_bar(color, u=0.86, width=1.4):
    def mark(f, c, body, fins, whole):
        x = f.x_at(u)
        band = c.poly([(x - width / 2 - 0.4, 0), (x + width / 2 - 0.4, 0), (x + width / 2 + 0.4, f.h), (x - width / 2 + 0.4, f.h)])
        c.paint(band * body, color)
    return mark


def spines(u0, u1, n, length, color, side=-1):
    # the separate rays of a lionfish's fins
    def mark(f, c, body, fins, whole):
        for i in range(n):
            u = u0 + (u1 - u0) * i / max(1, n - 1)
            x = f.x_at(u)
            y = f.cy + side * f.half(u) * 0.8
            tip = (x - length * 0.45, y + side * length * (0.8 + 0.25 * math.sin(i * 1.7)))
            line = c.tapered([(x, y), tip], 0.7, 0.25)
            c.paint(line, color, 0.95)
            whole[:] = np.maximum(whole, line)
    return mark


def fans(color, stripe):
    # a lionfish's big striped pectoral fans
    def mark(f, c, body, fins, whole):
        x0, y0 = f.x_at(0.62), f.cy + f.hh * 0.2
        for i in range(6):
            a = math.radians(150 + i * 14 + 6 * math.sin(f.phase))
            L = f.L * (0.45 + 0.05 * (i % 2))
            tip = (x0 + L * math.cos(a), y0 + L * math.sin(a) * 0.9 + f.hh * 0.6)
            line = c.tapered([(x0, y0), tip], 0.9, 0.35)
            c.paint(line, color if i % 2 else stripe, 0.85)
            whole[:] = np.maximum(whole, line)
    return mark


def lips(color):
    def mark(f, c, body, fins, whole):
        c.paint(c.ellipse(f.xn - 0.6, f.cy + f.hh * 0.15, 1.0, 0.7), color)
    return mark


def hump(color, size=0.35):
    # the humphead wrasse's forehead
    def mark(f, c, body, fins, whole):
        m = c.ellipse(f.x_at(0.86), f.cy - f.hh * 0.75, f.L * 0.09, f.hh * size)
        c.paint(m, color)
        body[:] = np.maximum(body, m)
        whole[:] = np.maximum(whole, m)
    return mark


def scribble(color, seed, n=7, opacity=0.9):
    # wavy face lines, as on a humphead wrasse or a parrotfish
    def mark(f, c, body, fins, whole):
        rng = np.random.default_rng(seed)
        for _ in range(n):
            u = rng.uniform(0.55, 0.95)
            x, y = f.x_at(u), f.cy + rng.uniform(-0.7, 0.6) * f.hh
            pts = [(x + i * 0.6, y + 0.4 * math.sin(i * 1.3 + u * 9)) for i in range(4)]
            c.paint(c.line(pts, 0.35) * body, color, opacity)
    return mark


# reef fish ------------------------------------------------------------------
# L is the length in pixels, H the body's height as a share of it

ORANGE = (255, 110, 16)
FISH = {
    # indo-pacific
    "clownfish": dict(L=9, H=0.44, peak=0.5, tail=0.2, tail_kind="round", tail_h=0.9, dorsal=(0.15, 0.75), dorsal_h=0.22,
                      anal=(0.15, 0.45), color=(255, 120, 10), fin=(255, 125, 10), snout=0.5, outline_o=0.45,
                      marks=[bars([0.3, 0.84], 0.9, (255, 255, 255)), fin_edge((25, 12, 8), 0.35)]),
    "chromis": dict(L=5, H=0.42, tail=0.26, tail_kind="fork", dorsal=(0.2, 0.7), dorsal_h=0.15, color=(90, 215, 205),
                    back=(60, 150, 200), fin=(110, 220, 220), outline_o=0.4),
    "anthias": dict(L=6, H=0.38, tail=0.3, tail_kind="lyre", tail_h=1.0, dorsal=(0.15, 0.8), dorsal_h=0.2,
                    color=(255, 128, 70), back=(255, 95, 120), fin=(255, 150, 60), outline_o=0.4,
                    marks=[stripes([0.0], 0.5, (255, 220, 120), 0.55, 0.95, 0.7)]),
    "regal_tang": dict(L=10, H=0.52, peak=0.55, tail=0.2, tail_kind="lunate", dorsal=(0.1, 0.85), dorsal_h=0.15,
                       anal=(0.1, 0.6), anal_h=0.12, color=(30, 85, 235), fin=(25, 40, 120),
                       marks=[stripes([-0.35], 1.0, (10, 15, 40), 0.15, 0.85), blotch(0.35, 0.05, 1.8, 0.9, (10, 15, 40)),
                              tail_color((255, 215, 20))]),
    "moorish_idol": dict(L=10, H=0.85, peak=0.5, tail=0.18, tail_kind="lunate", tail_h=0.55, dorsal=(0.3, 0.8), dorsal_h=0.25,
                         dorsal_kind="tall", anal=(0.25, 0.6), anal_h=0.25, anal_kind="tall", snout=1.5,
                         color=(250, 248, 235), fin=(250, 245, 230), extra_top=6,
                         marks=[bars([0.68], 2.2, (15, 15, 20), fins_too=True), bars([0.22], 1.6, (15, 15, 20), fins_too=True),
                                mask_band(0.02, 0.28, (255, 215, 30), (-1.0, 1.0), 0.8), streamer(0.62, 9, (245, 240, 225)),
                                tail_color((20, 20, 25))]),
    "butterflyfish": dict(L=8, H=0.72, peak=0.5, tail=0.17, tail_kind="truncate", tail_h=0.5, dorsal=(0.15, 0.8), dorsal_h=0.18,
                          anal=(0.1, 0.55), anal_h=0.15, snout=1.3, color=(255, 220, 30), fin=(255, 200, 20),
                          marks=[eye_bar((25, 20, 25), 0.84, 1.2), fin_edge((30, 25, 30), 0.35)]),
    "parrotfish": dict(L=15, H=0.38, peak=0.45, tail=0.2, tail_kind="lunate", tail_h=0.85, dorsal=(0.1, 0.8), dorsal_h=0.12,
                       anal=(0.1, 0.4), anal_h=0.1, color=(40, 200, 165), back=(30, 140, 180), fin=(240, 120, 170),
                       belly_color=(120, 230, 190), snout=0.45,
                       marks=[scribble((255, 140, 190), 3, 6), tail_color((240, 110, 170)), fin_edge((40, 120, 230), 0.4)]),
    "emperor_angel": dict(L=11, H=0.6, peak=0.5, tail=0.17, tail_kind="round", tail_h=0.55, dorsal=(0.1, 0.85), dorsal_h=0.18,
                          anal=(0.1, 0.55), anal_h=0.15, color=(40, 70, 200), fin=(40, 60, 180),
                          marks=[stripes([-0.6, -0.3, 0.0, 0.3, 0.6], 0.55, (255, 215, 60), 0.05, 0.72),
                                 mask_band(0.72, 0.85, (20, 25, 50)), tail_color((255, 200, 40))]),
    "lionfish": dict(L=11, H=0.36, peak=0.6, tail=0.2, tail_kind="round", tail_h=0.8, color=(205, 70, 50),
                     fin=(230, 150, 130), pectoral=False, extra_top=4, extra_bottom=4,
                     marks=[bars([0.1, 0.26, 0.42, 0.58, 0.74, 0.9], 0.8, (255, 240, 230)),
                            spines(0.2, 0.7, 6, 5, (240, 200, 190)), fans((220, 80, 60), (255, 225, 215))]),
    "humphead_wrasse": dict(L=24, H=0.42, peak=0.5, tail=0.16, tail_kind="round", tail_h=0.8, dorsal=(0.1, 0.75), dorsal_h=0.1,
                            anal=(0.1, 0.4), anal_h=0.1, color=(40, 145, 150), back=(30, 100, 130), fin=(40, 120, 140),
                            belly_color=(90, 170, 170), snout=0.4, eye=0.025,
                            marks=[hump((45, 140, 150)), scribble((120, 200, 210), 5, 10), lips((60, 160, 170))]),
    "coral_trout": dict(L=16, H=0.34, peak=0.45, tail=0.17, tail_kind="truncate", tail_h=0.7, dorsal=(0.15, 0.85), dorsal_h=0.1,
                        anal=(0.1, 0.35), anal_h=0.1, color=(225, 60, 55), back=(170, 40, 50), fin=(200, 50, 50),
                        snout=0.7, marks=[spots(26, 0.35, (90, 200, 255), 7, on_fins=True)]),
    "yellow_tang": dict(L=9, H=0.72, peak=0.5, tail=0.16, tail_kind="truncate", tail_h=0.5, dorsal=(0.1, 0.85), dorsal_h=0.2,
                        anal=(0.1, 0.6), anal_h=0.18, snout=1.4, color=(255, 225, 20), fin=(255, 210, 10),
                        marks=[blotch(0.2, 0.0, 0.5, 0.4, (255, 255, 230))]),
    "humuhumu": dict(L=10, H=0.5, peak=0.4, tail=0.15, tail_kind="round", tail_h=0.6, dorsal=(0.1, 0.4), dorsal_h=0.18,
                     anal=(0.1, 0.4), anal_h=0.18, snout=1.0, color=(220, 205, 170), back=(150, 120, 90),
                     marks=[stripes([0.15], 1.2, (25, 25, 30), 0.3, 0.8), bars([0.88], 0.5, (40, 120, 255)),
                            stripes([-0.55], 0.4, (60, 140, 255), 0.7, 0.98), mask_band(0.0, 0.25, (30, 30, 35), (-0.2, 0.8)),
                            stripes([0.6], 0.4, (255, 140, 30), 0.65, 0.98)]),
    "bannerfish": dict(L=10, H=0.8, peak=0.5, tail=0.17, tail_kind="truncate", tail_h=0.55, dorsal=(0.3, 0.8), dorsal_h=0.22,
                       dorsal_kind="tall", anal=(0.2, 0.6), anal_h=0.22, anal_kind="tall", snout=1.4, extra_top=6,
                       color=(250, 250, 245), fin=(255, 220, 20),
                       marks=[bars([0.7], 1.8, (20, 20, 25)), bars([0.35], 1.8, (20, 20, 25)), streamer(0.62, 8, (250, 250, 245))]),
    "king_angel": dict(L=11, H=0.62, peak=0.5, tail=0.17, tail_kind="truncate", tail_h=0.6, dorsal=(0.1, 0.85), dorsal_h=0.18,
                       anal=(0.1, 0.55), anal_h=0.15, color=(25, 45, 110), fin=(30, 40, 90),
                       marks=[bars([0.62], 0.9, (250, 250, 250)), spots(10, 0.3, (255, 200, 30), 11, 0.6, 1.0),
                              tail_color((255, 200, 40))]),
    "yellowtail_surgeon": dict(L=9, H=0.52, peak=0.5, tail=0.18, tail_kind="lunate", dorsal=(0.1, 0.85), dorsal_h=0.15,
                               anal=(0.1, 0.6), anal_h=0.12, color=(60, 65, 75), back=(40, 45, 55), fin=(45, 50, 60),
                               marks=[tail_color((255, 210, 30)), spots(3, 0.35, (20, 20, 25), 3, 0.1, 0.2)]),
    "damselfish": dict(L=6, H=0.5, tail=0.22, tail_kind="fork", dorsal=(0.1, 0.8), dorsal_h=0.18, color=(80, 85, 95),
                       back=(60, 60, 70), fin=(70, 75, 85), marks=[spots(2, 0.3, (60, 160, 255), 9, 0.4, 0.8)], outline_o=0.4),
    # caribbean
    "blue_tang": dict(L=10, H=0.6, peak=0.5, tail=0.17, tail_kind="lunate", dorsal=(0.1, 0.85), dorsal_h=0.15,
                      anal=(0.1, 0.6), anal_h=0.12, color=(40, 80, 220), back=(30, 50, 170), fin=(30, 60, 190),
                      marks=[fin_edge((90, 180, 255), 0.4), stripes([-0.5, 0.0, 0.45], 0.3, (60, 110, 240), 0.1, 0.8, 0.6)]),
    "queen_angel": dict(L=11, H=0.62, peak=0.5, tail=0.17, tail_kind="round", tail_h=0.55, dorsal=(0.1, 0.85), dorsal_h=0.2,
                        anal=(0.1, 0.55), anal_h=0.18, color=(60, 150, 205), back=(40, 110, 180), fin=(255, 210, 30),
                        belly_color=(230, 210, 60),
                        marks=[blotch(0.82, -0.6, 1.0, 0.8, (25, 40, 120)), tail_color((255, 220, 30)),
                               fin_edge((40, 120, 255), 0.35)]),
    "sergeant_major": dict(L=8, H=0.55, tail=0.2, tail_kind="fork", dorsal=(0.15, 0.8), dorsal_h=0.16, anal=(0.1, 0.45),
                           color=(235, 240, 215), back=(250, 235, 70), fin=(215, 220, 205), outline_o=0.35,
                           marks=[bars([0.2, 0.42, 0.64], 0.5, (25, 30, 35))]),
    "french_grunt": dict(L=9, H=0.4, tail=0.2, tail_kind="fork", dorsal=(0.15, 0.8), dorsal_h=0.15, anal=(0.1, 0.4),
                         color=(255, 215, 30), fin=(255, 205, 30),
                         marks=[stripes([-0.45, 0.1], 0.3, (80, 140, 235), 0.1, 0.9, 0.8)]),
    "stoplight_parrot": dict(L=14, H=0.38, peak=0.45, tail=0.2, tail_kind="lunate", tail_h=0.85, dorsal=(0.1, 0.8), dorsal_h=0.12,
                             anal=(0.1, 0.4), anal_h=0.1, color=(40, 180, 110), back=(30, 130, 100), fin=(230, 200, 40),
                             snout=0.45, marks=[blotch(0.62, -0.55, 0.8, 0.6, (255, 215, 40)), scribble((255, 120, 60), 8, 4),
                                                tail_color((255, 180, 40))]),
    "yellowtail_snapper": dict(L=12, H=0.32, tail=0.24, tail_kind="fork", tail_h=1.0, dorsal=(0.15, 0.75), dorsal_h=0.15,
                               anal=(0.1, 0.35), color=(190, 200, 215), back=(120, 140, 175), fin=(255, 220, 60),
                               marks=[stripes([0.0], 0.8, (255, 215, 40), 0.0, 0.95), tail_color((255, 215, 40))]),
    "french_angel": dict(L=11, H=0.66, peak=0.5, tail=0.17, tail_kind="round", tail_h=0.55, dorsal=(0.2, 0.85), dorsal_h=0.2,
                         anal=(0.15, 0.55), anal_h=0.18, color=(25, 25, 30), fin=(30, 30, 35),
                         marks=[spots(22, 0.35, (230, 200, 60), 13, 0.05, 0.85), streamer(0.55, 5, (240, 210, 60), 0.4),
                                blotch(0.95, 0.0, 0.4, 0.6, (240, 210, 60))]),
    "barracuda": dict(L=26, H=0.13, peak=0.4, tail=0.15, tail_kind="fork", tail_h=1.6, dorsal=(0.12, 0.3), dorsal_h=0.6,
                      color=(185, 200, 210), back=(110, 130, 150), fin=(140, 155, 170), snout=0.9, eye=0.02, ped=0.45,
                      marks=[bars([0.2, 0.3, 0.4, 0.5, 0.6], 0.8, (90, 105, 125), opacity=0.6)]),
    "silverside": dict(L=4, H=0.28, tail=0.3, tail_kind="fork", color=(210, 225, 240), back=(120, 150, 180), pectoral=False,
                       outline_o=0.3),
}


# the big visitors -----------------------------------------------------------

def shark(spec, frame, frames=6):
    # torpedo body, a tall first dorsal, a heterocercal tail. optional hammer or spots
    s = dict(tail=0.24, tail_kind="shark", tail_h=1.5, peak=0.42, ped=0.25, snout=s_snout(spec), dorsal=None, anal=None,
             pectoral=False, light=0.15, dark=0.2, eye=0.018, outline_o=0.5)
    s.update(spec)
    f = Fish(s, frame, frames)
    c = f.c
    body = c.poly(f.body_points())
    tail = c.poly(f.tail_points())
    # the dorsal fin, swept back
    x0 = f.x_at(s.get("dorsal_u", 0.42))
    top = f.cy - f.half(s.get("dorsal_u", 0.42))
    dh = s.get("dorsal_px", f.hh * 1.3)
    dorsal = c.poly([(x0 + dh * 0.5, top + 0.6), (x0 - dh * 0.15, top - dh), (x0 - dh * 0.6, top - dh * 0.9), (x0 - dh * 0.4, top + 0.6)])
    # pectoral, swept down and back
    px = f.x_at(0.62)
    pbot = f.cy + f.half(0.62) * 0.6
    pec = c.poly([(px + 1, pbot - 0.5), (px - dh * 0.3, pbot + dh * 0.9), (px - dh * 0.8, pbot + dh * 0.75), (px - 1, pbot - 0.3)])
    # second dorsal and anal, small
    x2 = f.x_at(0.1)
    d2 = c.poly([(x2 + 1.2, f.cy - f.half(0.1) + 0.3), (x2 - 0.6, f.cy - f.half(0.1) - dh * 0.35), (x2 - 0.8, f.cy - f.half(0.1) + 0.3)])
    fins = np.maximum.reduce([tail, dorsal, pec, d2])
    whole = np.maximum(body, fins)
    c.paint(whole, s["color"])
    c.paint(whole * (1 - c.vgrad(f.cy - f.hh * 1.5, f.cy + f.hh * 0.1)), s.get("back", darker(s["color"], 0.2)), 0.8)
    c.paint(body * c.vgrad(f.cy + f.hh * 0.05, f.cy + f.hh * 0.6), s.get("belly_color", (235, 238, 240)), 0.9)
    if s.get("tips"):
        # black tips on the fins
        for fin, (tx, ty) in ((dorsal, (x0 - dh * 0.4, top - dh)), (tail, (f.xp - f.tl * f.sweep, f.cy - f.hh * 1.5)),
                              (pec, (px - dh * 0.6, pbot + dh * 0.85))):
            c.paint(fin * c.circle(tx, ty, dh * 0.45), s["tips"])
    if s.get("spots"):
        rng = np.random.default_rng(4)
        for _ in range(s["spots"]):
            u = rng.uniform(0.05, 0.95)
            x = f.x_at(u)
            y = f.cy + rng.uniform(-0.95, 0.5) * f.half(u)
            c.paint(c.circle(x, y, 0.45) * body, (235, 240, 245), 0.9)
        for u in (0.25, 0.45, 0.65):
            x = f.x_at(u)
            c.paint(c.poly([(x - 0.3, 0), (x + 0.3, 0), (x + 0.3, f.h), (x - 0.3, f.h)]) * body *
                    (1 - c.vgrad(f.cy - f.hh, f.cy + f.hh * 0.3)), (220, 230, 240), 0.5)
    if s.get("hammer"):
        hx = f.xn - 1.2
        ham = c.poly([(hx - 0.6, f.cy - f.hh * 1.7), (hx + 1.2, f.cy - f.hh * 1.6), (hx + 1.4, f.cy + f.hh * 0.9), (hx - 0.4, f.cy + f.hh * 0.8)])
        c.paint(ham, s["color"])
        c.paint(c.circle(hx + 0.4, f.cy - f.hh * 1.45, 0.5), (15, 15, 20))
        whole = np.maximum(whole, ham)
    if s.get("wide_mouth"):
        c.paint(c.poly([(f.xn - 0.2, f.cy + f.hh * 0.2), (f.xn - 3.5, f.cy + f.hh * 0.35), (f.xn - 0.3, f.cy + f.hh * 0.45)]), (30, 40, 55), 0.9)
    c.emboss(body, 0.18, 0.22, 0.5)
    if not s.get("hammer"):
        ex = f.x_at(0.9)
        ey = f.cy - f.hh * 0.1
        c.paint(c.circle(ex, ey, 0.5), (12, 12, 16))
    gill = f.x_at(0.74)
    for i in range(3):
        c.paint(c.line([(gill - i * 0.7, f.cy - f.hh * 0.4), (gill - i * 0.7 - 0.3, f.cy + f.hh * 0.3)], 0.25) * body, darker(s["color"], 0.35), 0.5)
    c.outline(whole, OUTLINE, 0.5, 0.5)
    return c.image()


def s_snout(spec):
    return spec.get("snout", 0.75)


def turtle(spec, frame, frames=8):
    # side view: domed shell, head forward, a long front flipper sweeping
    L = spec["L"]
    w, h = L + 2, int(L * 0.62) + 2
    c = Canvas(w, h)
    cx, cy = 1 + L * 0.45, h * 0.48
    rx, ry = L * 0.3, L * 0.17
    shell_c, scute, skin = spec["shell"], spec["scute"], spec["skin"]
    phase = 2 * math.pi * frame / frames
    # rear flipper
    rf = c.tapered([(cx - rx * 0.8, cy + ry * 0.4), (cx - rx * 1.3, cy + ry * (0.9 + 0.3 * math.sin(phase + 1)))], 2.2, 1.0)
    # head and neck
    hx = cx + rx + L * 0.1
    head = np.maximum(c.ellipse(hx, cy - ry * 0.1, L * 0.11, L * 0.075), c.tapered([(cx + rx * 0.7, cy + ry * 0.1), (hx, cy - ry * 0.05)], L * 0.11, L * 0.1))
    # front flipper: sweeps from up-forward to down-back
    a = math.radians(-35 + 70 * (0.5 - 0.5 * math.cos(phase)))
    root = (cx + rx * 0.35, cy + ry * 0.35)
    fl = L * 0.42 * (0.85 + 0.15 * abs(math.cos(phase)))
    tip = (root[0] - fl * math.cos(a) * 0.55, root[1] + fl * math.sin(a) + fl * 0.35)
    mid = ((root[0] + tip[0]) / 2 + 0.6, (root[1] + tip[1]) / 2 - 0.3)
    flipper = c.tapered([root, mid, tip], L * 0.11, L * 0.03)
    shell = c.ellipse(cx, cy, rx, ry)
    plastron = c.ellipse(cx, cy + ry * 0.55, rx * 0.92, ry * 0.45)
    c.paint(rf, skin)
    c.paint(head, skin)
    c.paint(np.clip(plastron - shell, 0, 1), spec.get("belly", (235, 220, 170)))
    c.paint(shell, shell_c)
    # scutes: a few plates outlined darker
    for i in range(4):
        x = cx - rx * 0.75 + i * rx * 0.5
        c.paint(c.ellipse(x, cy - ry * 0.1, rx * 0.26, ry * 0.55) * shell, scute, 0.55)
    c.paint(c.ellipse(cx, cy - ry * 0.75, rx * 0.8, ry * 0.25) * shell, lighter(shell_c, 0.25), 0.6)
    c.emboss(shell, 0.3, 0.35, 0.5)
    # skin pattern on the head and flipper
    c.paint(flipper, skin)
    c.paint(flipper * c.noise(3, 0.7), darker(skin, 0.3), 0.5)
    c.paint(head * c.noise(5, 0.7), darker(skin, 0.3), 0.4)
    c.emboss(np.maximum(flipper, head), 0.25, 0.3, 0.4)
    c.paint(c.circle(hx + L * 0.04, cy - ry * 0.25, 0.5), (12, 12, 16))
    c.outline(np.maximum.reduce([shell, head, flipper, rf, plastron]), OUTLINE, 0.5, 0.5)
    return c.image()


def ray(spec, frame, frames=8):
    # a manta or eagle ray seen from a little above as it swims past: a diamond
    # whose wings rock up and down as they beat. B is the body's length, SPAN
    # the wings tip to tip
    B, SPAN = spec["B"], spec["SPAN"]
    tail_px = spec.get("tail_px", 0)
    w = int(B + tail_px + 3)
    h = int(SPAN * 1.05) + 3
    c = Canvas(w, h)
    theta = math.radians(5 + 30 * math.sin(2 * math.pi * frame / frames))
    elev = math.radians(55)
    half = SPAN / 2
    nose = w - 1.5
    root = nose - B          # where the body meets the tail
    cy = h / 2

    def tip(near):
        # where a wing tip lands on screen
        side = 1 if near else -1
        y = -half * math.sin(theta) * math.cos(elev) + side * half * math.cos(theta) * math.sin(elev)
        return nose - B * 0.62, cy + y

    far_tip, near_tip = tip(False), tip(True)
    front = (nose - B * 0.12, cy)
    shoulder_f = (nose - B * 0.3, cy - 1)
    shoulder_n = (nose - B * 0.3, cy + 1)
    back = (root + B * 0.08, cy)

    def wing(t, shoulder):
        # leading edge bows forward, trailing edge sweeps back to the body
        lead = ((shoulder[0] + t[0]) / 2 + B * 0.1, (shoulder[1] + t[1]) / 2)
        trail = ((t[0] + back[0]) / 2 + B * 0.02, (t[1] + back[1]) / 2 + (t[1] - cy) * 0.05)
        return c.poly([front, shoulder, lead, t, (t[0] - B * 0.08, t[1]), trail, back])

    far = wing(far_tip, shoulder_f)
    near = wing(near_tip, shoulder_n)
    body = c.ellipse(nose - B * 0.45, cy, B * 0.45, max(1.4, B * 0.11))
    top_c, belly_c = spec["top"], spec["belly"]
    tail = c.blank()
    if tail_px:
        tail = c.tapered([(root + 1, cy), (root - tail_px * 0.5, cy + 0.5 * math.sin(theta * 3)), (root - tail_px, cy)], 0.9, 0.3)
    head = c.blank()
    if spec.get("horns"):
        head = np.maximum(c.tapered([(nose - 1.5, cy - 1.2), (nose + 0.3, cy - 2.4)], 1.1, 0.7),
                          c.tapered([(nose - 1.5, cy + 1.2), (nose + 0.3, cy + 2.4)], 1.1, 0.7))
    if spec.get("snout"):
        head = c.ellipse(nose - 1.0, cy, 1.6, 1.1)
    whole = np.maximum.reduce([far, near, body, tail, head])
    c.paint(tail, darker(top_c, 0.1))
    # the far wing lies a little lower than us, so it shows its top; lit, the near wing shaded
    c.paint(far, lighter(top_c, 0.06))
    c.paint(near, darker(top_c, 0.08))
    c.paint(body, top_c)
    c.paint(head, top_c)
    # the wing edges catch the light from above
    c.emboss(np.maximum(far, near), 0.25, 0.2, 0.5)
    c.emboss(body, 0.3, 0.2, 0.4)
    if spec.get("shoulders"):
        # a reef manta's pale shoulder patches
        for t in (far_tip, near_tip):
            sx, sy = nose - B * 0.36, cy + (t[1] - cy) * 0.3
            c.paint(c.ellipse(sx, sy, B * 0.09, abs(t[1] - cy) * 0.12 + 0.5) * np.maximum(far, near), belly_c, 0.6)
    if spec.get("spots"):
        rng = np.random.default_rng(2)
        wings = np.maximum(far, near)
        for _ in range(spec["spots"]):
            x = rng.uniform(root + 1, nose - 1)
            y = rng.uniform(cy - half, cy + half)
            c.paint(c.circle(x, y, 0.45) * wings, (240, 245, 250), 0.9)
    c.paint(c.circle(nose - 1.6, cy - 1.5, 0.45), (10, 10, 14))
    c.outline(whole, OUTLINE, 0.5, 0.5)
    return c.image()


def mammal(spec, frame, frames=8):
    # manatee, dugong, seal, sea lion and dolphin: a smooth body, flippers and a
    # tail that beats up and down
    L = spec["L"]
    kind = spec["kind"]
    w, h = L + 2, int(L * spec.get("H", 0.42)) + 4
    c = Canvas(w, h)
    phase = 2 * math.pi * frame / frames
    beat = math.sin(phase)
    cy = h * 0.5
    x0, x1 = 1 + L * 0.16, 1 + L       # body from tail root to nose
    hh = L * spec.get("thick", 0.14)
    pts_t, pts_b = [], []
    for i in range(31):
        u = i / 30
        x = x0 + (x1 - x0) * u
        prof = body_profile(u, spec.get("peak", 0.5), 0.25, spec.get("snout", 0.5))
        dy = beat * hh * 0.5 * (1 - u) ** 2.5
        pts_t.append((x, cy - hh * prof + dy))
        pts_b.append((x, cy + hh * prof * 0.95 + dy))
    body = c.poly(pts_t + pts_b[::-1])
    tx, ty = x0 + 0.5, cy + beat * hh * 0.5
    if kind == "manatee":
        tail = c.ellipse(tx - L * 0.07, ty, L * 0.09, L * 0.07 * (0.6 + 0.4 * abs(math.cos(phase))))
    elif kind in ("dugong", "dolphin"):
        sp = L * 0.12
        tail = c.poly([(tx + 1, ty - 0.8), (tx - L * 0.08, ty - sp * 0.9), (tx - L * 0.04, ty), (tx - L * 0.08, ty + sp * 0.9), (tx + 1, ty + 0.8)])
    else:
        # seals: hind flippers trailing
        tail = c.poly([(tx + 1.5, ty - 1), (tx - L * 0.1, ty - L * 0.06 + beat), (tx - L * 0.06, ty + beat * 0.5), (tx - L * 0.1, ty + L * 0.06 + beat), (tx + 1.5, ty + 1)])
    fx = x0 + (x1 - x0) * spec.get("flipper_u", 0.72)
    swing = math.sin(phase + 1.2)
    flipper = c.tapered([(fx, cy + hh * 0.4), (fx - L * 0.08, cy + hh * (1.3 + 0.3 * swing))], L * 0.05, L * 0.025)
    fins = np.maximum(tail, flipper)
    if kind == "dolphin":
        dx = x0 + (x1 - x0) * 0.45
        fins = np.maximum(fins, c.poly([(dx + 2, cy - hh * 0.9), (dx - 1, cy - hh * 2.1), (dx - 2, cy - hh * 0.8)]))
    whole = np.maximum(body, fins)
    col = spec["color"]
    c.paint(whole, col)
    c.paint(body * c.vgrad(cy, cy + hh), spec.get("belly", lighter(col, 0.3)), 0.8)
    if kind in ("manatee", "dugong"):
        c.paint(body * c.noise(9, 0.8), darker(col, 0.15), 0.35)
    if kind == "dolphin":
        # the beak
        beak = c.tapered([(x1 - 1.5, cy + hh * 0.1), (x1 + 1.2, cy + hh * 0.2)], 1.3, 0.9)
        c.paint(beak, col)
        whole = np.maximum(whole, beak)
    if kind in ("seal", "sea_lion"):
        c.paint(c.line([(x1 - 0.5, cy - hh * 0.05), (x1 + 0.5, cy - hh * 0.3)], 0.3), (30, 25, 20), 0.6)
    c.emboss(body, 0.25, 0.3, 0.5)
    c.paint(c.circle(x1 - L * 0.06, cy - hh * 0.3, 0.5), (12, 12, 16))
    c.outline(whole, OUTLINE, 0.5, 0.5)
    return c.image()


def mola(spec, frame, frames=8):
    # the ocean sunfish: a tall disc with a fin above and below, flapping in turn
    L = spec["L"]
    w, h = L + 2, int(L * 1.6) + 2
    c = Canvas(w, h)
    phase = 2 * math.pi * frame / frames
    cx, cy = 1 + L * 0.5, h / 2
    rx, ry = L * 0.48, L * 0.42
    body = c.ellipse(cx + 0.5, cy, rx, ry)
    flap = math.sin(phase)
    dor = c.poly([(cx - rx * 0.4, cy - ry * 0.7), (cx - rx * 0.35 - flap * 2, cy - ry * 1.75), (cx - rx * 0.05 - flap * 2, cy - ry * 1.7), (cx + rx * 0.05, cy - ry * 0.7)])
    ana = c.poly([(cx - rx * 0.4, cy + ry * 0.7), (cx - rx * 0.35 + flap * 2, cy + ry * 1.75), (cx - rx * 0.05 + flap * 2, cy + ry * 1.7), (cx + rx * 0.05, cy + ry * 0.7)])
    clav = c.ellipse(cx - rx * 0.9, cy, rx * 0.2, ry * 0.85)
    whole = np.maximum.reduce([body, dor, ana, clav])
    c.paint(whole, spec["color"])
    c.paint(body * c.noise(4, 1.2), lighter(spec["color"], 0.2), 0.35)
    c.paint(body * c.vgrad(cy, cy + ry), (225, 230, 235), 0.6)
    c.emboss(body, 0.25, 0.3, 0.6)
    c.paint(c.circle(cx + rx * 0.6, cy - ry * 0.2, 0.6), (12, 12, 16))
    c.paint(c.ellipse(cx + rx * 0.92, cy + ry * 0.05, 0.6, 0.5), (60, 60, 70))
    c.outline(whole, OUTLINE, 0.5, 0.5)
    return c.image()


def iguana(spec, frame, frames=8):
    # a marine iguana swimming: legs tucked, the tail doing the work
    L = spec["L"]
    w, h = L + 2, 9
    c = Canvas(w, h)
    phase = 2 * math.pi * frame / frames
    cy = h / 2
    pts = []
    for i in range(16):
        t = i / 15
        x = 1 + L * t
        y = cy + (1 - t) ** 1.5 * 1.6 * math.sin(phase - t * 5)
        pts.append((x, y))
    body = c.tapered(pts, 0.6, 3.2)
    head = c.ellipse(1 + L - 1.3, cy - 0.2, 1.8, 1.2)
    spines_m = c.blank()
    for i in range(6, 15):
        x, y = pts[i]
        spines_m = np.maximum(spines_m, c.tapered([(x, y - 1), (x - 0.4, y - 2.0)], 0.4, 0.15))
    legs = np.maximum(c.tapered([(L * 0.75, cy + 0.6), (L * 0.68, cy + 2.2)], 0.7, 0.4), c.tapered([(L * 0.5, cy + 0.6), (L * 0.42, cy + 2.0)], 0.7, 0.4))
    whole = np.maximum.reduce([body, head, spines_m, legs])
    c.paint(whole, spec["color"])
    c.paint(whole * c.noise(6, 0.6), (120, 110, 100), 0.4)
    c.emboss(np.maximum(body, head), 0.3, 0.3, 0.4)
    c.paint(c.circle(1 + L - 1.0, cy - 0.6, 0.4), (200, 60, 40))
    c.outline(whole, OUTLINE, 0.5, 0.5)
    return c.image()


def jelly(spec, frame, frames=8):
    # a jellyfish, its bell pulsing and tentacles trailing. drawn facing up
    w, h = spec["W"] + 2, spec["W"] + 8
    c = Canvas(w, h)
    phase = 2 * math.pi * frame / frames
    squeeze = 0.5 + 0.5 * math.sin(phase)
    cx = w / 2
    bw = spec["W"] / 2 * (0.85 + 0.15 * squeeze)
    bh = spec["W"] * 0.42 * (1.15 - 0.15 * squeeze)
    top = 1.5
    bell = c.ellipse(cx, top + bh, bw, bh) * (c.Y < top + bh + 0.6)
    tent = c.blank()
    for i in range(5):
        x = cx - bw * 0.7 + i * bw * 0.35
        pts = [(x + 0.6 * math.sin(phase + i + k * 0.9) * k / 4, top + bh + k * 1.4) for k in range(5)]
        tent = np.maximum(tent, c.line(pts, 0.35))
    col = spec["color"]
    c.paint(tent, lighter(col, 0.3), 0.6)
    c.paint(bell, col, 0.75)
    c.paint(bell * (1 - c.vgrad(top, top + bh * 1.2)), lighter(col, 0.6), 0.5)
    c.paint(c.ellipse(cx, top + bh * 0.95, bw * 0.45, bh * 0.25) * bell, darker(col, 0.15), 0.5)
    return c.image()


BIG = {
    "green_turtle": (turtle, dict(L=26, shell=(110, 95, 55), scute=(70, 60, 35), skin=(120, 120, 85), belly=(225, 210, 150)), 8),
    "hawksbill": (turtle, dict(L=24, shell=(150, 95, 40), scute=(90, 50, 25), skin=(140, 125, 90), belly=(240, 220, 160)), 8),
    "manta": (ray, dict(B=20, SPAN=38, top=(34, 40, 54), belly=(225, 230, 235), horns=True, shoulders=True), 8),
    "eagle_ray": (ray, dict(B=13, SPAN=24, top=(40, 46, 62), belly=(240, 242, 245), spots=22, snout=True, tail_px=18), 8),
    "blacktip": (shark, dict(L=34, H=0.17, color=(150, 160, 170), back=(110, 120, 135), tips=(20, 20, 25)), 6),
    "grey_reef_shark": (shark, dict(L=38, H=0.17, color=(120, 130, 145), back=(85, 95, 110)), 6),
    "nurse_shark": (shark, dict(L=32, H=0.15, color=(170, 145, 100), back=(140, 115, 80), belly_color=(200, 180, 140),
                                tail_h=0.9, snout=0.35, dorsal_u=0.3, dorsal_px=3.5), 6),
    "hammerhead": (shark, dict(L=36, H=0.15, color=(135, 145, 160), back=(100, 110, 125), hammer=True), 6),
    "whale_shark": (shark, dict(L=64, H=0.2, color=(70, 85, 110), back=(50, 62, 85), belly_color=(210, 215, 225), spots=70,
                                snout=0.3, wide_mouth=True, dorsal_px=6), 6),
    "manatee": (mammal, dict(L=36, kind="manatee", color=(125, 125, 120), thick=0.17, snout=0.45, peak=0.55), 8),
    "dugong": (mammal, dict(L=34, kind="dugong", color=(150, 135, 125), thick=0.14, snout=0.5), 8),
    "monk_seal": (mammal, dict(L=28, kind="seal", color=(120, 125, 130), thick=0.15, snout=0.8, peak=0.55), 8),
    "sea_lion": (mammal, dict(L=28, kind="sea_lion", color=(120, 90, 60), thick=0.14, snout=0.9, peak=0.6), 8),
    "dolphin": (mammal, dict(L=34, kind="dolphin", color=(110, 125, 140), belly=(220, 225, 230), thick=0.11, snout=0.8,
                             peak=0.45), 8),
    "mola": (mola, dict(L=18, color=(150, 160, 170)), 8),
    "marine_iguana": (iguana, dict(L=22, color=(55, 55, 52)), 8),
    "jellyfish": (jelly, dict(W=8, color=(240, 180, 90)), 8),
}
