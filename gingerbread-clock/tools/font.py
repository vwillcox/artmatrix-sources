"""The piping font: each digit as the strokes a hand would pipe, in a 16 x 34 px box (the
line the nozzle follows; the icing is about 5 px wide around it). Each stroke is a chain
of lines, arcs and curves, walked at 1 px steps and rounded to whole pixels: one bead of
icing is stamped at each point, in order, so the board can pipe a digit bead by bead.

    python3 tools/font.py      rewrites the GLYPHS block in gingerbread_clock/__init__.py
                               and draws art3d/font.png to look at

Path steps: ("M", x, y) start; ("L", x, y) line to; ("A", cx, cy, rx, ry, a0, a1) arc
from angle a0 to a1 in degrees (0 right, 90 down), joined to the current point by a line;
("S", cx, cy, r, n, a0, a1) a squarish (superellipse) arc; ("C", x1, y1, x2, y2, x3, y3)
a cubic curve from the current point.
"""
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
W, H = 16, 34

FONT = {
    "0": [[("S", 8, 17, (8, 17), 2.6, -90, 278)]],
    "1": [[("M", 2.5, 7.5), ("L", 9, 0.5), ("L", 9, 34)], [("M", 3, 34), ("L", 15, 34)]],
    "2": [[("A", 8, 8.2, 7.6, 7.7, 190, 345), ("C", 15.5, 16, 7, 23, 0.5, 33.5), ("L", 16, 33.5)]],
    "3": [[("A", 7.6, 8, 7.2, 7.4, 200, 450), ("L", 5, 15.4), ("A", 7.8, 24.6, 8.2, 9, 270, 515)]],
    "4": [[("M", 11, 0.5), ("L", 0.5, 23), ("L", 16, 23)], [("M", 11, 0.5), ("L", 11, 34)]],
    "5": [[("M", 15, 0.5), ("L", 2.5, 0.5), ("L", 1.3, 14.2), ("A", 7.6, 23.5, 8.4, 9.6, 245, 505)]],
    "6": [[("M", 14.5, 2.5), ("C", 6, -1.5, 0, 8, 0.2, 23), ("A", 8, 24.8, 7.8, 9.2, 180, -150)]],
    "7": [[("M", 0, 0.5), ("L", 16, 0.5), ("C", 11, 9, 7, 20, 5.5, 34)]],
    "8": [[("A", 8, 8.3, 6.8, 7.8, -90, 270)], [("A", 8, 25, 8, 8.8, -90, 270)]],
    "-": [[("M", 2, 17), ("L", 14, 17)]],
    ":": [[("A", 0, 11, 1.1, 1.1, 0, 360)], [("A", 0, 24, 1.1, 1.1, 0, 360)]],
}


def turn9():
    # 9 is 6 turned round, piped from the bowl down to the tail
    return [list(reversed([(W - x, H - y) for x, y in s])) for s in walk("6")]


def dense(path):
    pts = []
    for step in path:
        k = step[0]
        if k == "M":
            pts.append((step[1], step[2]))
        elif k == "L":
            p0 = pts[-1]
            n = max(2, int(math.dist(p0, step[1:]) * 4))
            pts += [(p0[0] + (step[1] - p0[0]) * i / n, p0[1] + (step[2] - p0[1]) * i / n) for i in range(1, n + 1)]
        elif k == "A":
            _, cx, cy, rx, ry, a0, a1 = step
            n = max(8, int(abs(a1 - a0) / 360 * 2 * math.pi * max(rx, ry) * 4))
            for i in range(n + 1):
                a = math.radians(a0 + (a1 - a0) * i / n)
                pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        elif k == "S":
            _, cx, cy, (rx, ry), e, a0, a1 = step
            n = int(abs(a1 - a0) * 2)
            for i in range(n + 1):
                a = math.radians(a0 + (a1 - a0) * i / n)
                c, s = math.cos(a), math.sin(a)
                pts.append((cx + rx * math.copysign(abs(c) ** (2 / e), c), cy + ry * math.copysign(abs(s) ** (2 / e), s)))
        elif k == "C":
            p0 = pts[-1]
            x1, y1, x2, y2, x3, y3 = step[1:]
            for i in range(1, 121):
                t = i / 120
                u = 1 - t
                pts.append((u ** 3 * p0[0] + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3,
                            u ** 3 * p0[1] + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3))
    return pts


def resample(pts, step=1.0):
    out = [pts[0]]
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        while acc + d >= step:
            t = (step - acc) / d
            a = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            out.append(a)
            d = math.dist(a, b)
            acc = 0.0
        acc += d
    out.append(pts[-1])
    stamps = []
    for x, y in out:
        p = (min(W + 1, max(-1, round(x))), min(H, max(0, round(y))))
        if not stamps or stamps[-1] != p:
            stamps.append(p)
    return stamps


def walk(ch):
    return [resample(dense(path)) for path in FONT[ch]]


GLYPHS = {ch: walk(ch) for ch in FONT}
GLYPHS["9"] = turn9()


def literal():
    # each stroke as bytes of x + 1, y pairs (x may be -1)
    lines = ["GLYPHS = {"]
    for ch in "0123456789-:":
        strokes = ", ".join(repr(bytes(v for x, y in s for v in (x + 1, y))) for s in GLYPHS[ch])
        lines.append("    %r: (%s,)," % (ch, strokes))
    lines.append("}")
    return "\n".join(lines)


src_path = os.path.join(ROOT, "gingerbread_clock", "__init__.py")
src = open(src_path).read()
new = re.sub(r"(# --- glyphs: made by tools/font\.py ---\n).*?(\n# --- end of glyphs ---)",
             lambda m: m.group(1) + literal() + m.group(2), src, flags=re.S)
if new != src:
    open(src_path, "w").write(new)
print("stamps per glyph:", {ch: sum(len(s) for s in GLYPHS[ch]) for ch in "0123456789-:"})

try:
    from PIL import Image, ImageDraw

    S = 6
    img = Image.new("RGB", ((W + 8) * 12 * S, (H + 8) * S), (150, 90, 45))
    d = ImageDraw.Draw(img)
    for i, ch in enumerate("0123456789-:"):
        ox = (i * (W + 8) + 4) * S
        for s in GLYPHS[ch]:
            for (x, y) in s:
                cx, cy = ox + x * S + S // 2, 4 * S + y * S + S // 2
                d.ellipse((cx - 2.3 * S, cy - 2.3 * S, cx + 2.3 * S, cy + 2.3 * S), fill=(245, 240, 230))
            x, y = s[0]
            d.ellipse((ox + x * S, 4 * S + y * S, ox + x * S + S, 4 * S + y * S + S), fill=(220, 30, 30))
    img.save(os.path.join(ROOT, "art3d", "font.png"))
except ImportError:
    pass
