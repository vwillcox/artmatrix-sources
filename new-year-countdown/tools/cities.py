"""Makes new_year_countdown/cities.bin: the night skylines, drawn here from simple shapes.

    uv run --with pillow python tools/cities.py [SHEET.png]

The file: one byte, how many; for each a 16-byte name (space padded) and its length (4 bytes,
little end first); then each city, zlib-packed: palette (256 framebuffer words), indexes and
sky mask (255 where fireworks show), 33792 bytes unpacked. Units are board pixels, drawn at 8x.
"""
import math
import random
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
K = 8
FAR, NEAR = (15, 14, 28), (8, 8, 16)
STONE, PALE, DIM = (92, 72, 42), (128, 116, 92), (48, 40, 32)
STEEL, GLASS, WARM = (44, 56, 80), (34, 48, 76), (190, 150, 70)
RED, GREEN = (130, 34, 26), (34, 84, 62)
BASE = 107  # where the landmarks stand


class City:
    def __init__(self, name):
        self.rng = random.Random(name)
        self.pic = Image.new("RGB", (128 * K, 128 * K))
        self.mask = Image.new("L", (128 * K, 128 * K), 255)
        self.d, self.m = ImageDraw.Draw(self.pic), ImageDraw.Draw(self.mask)
        for y in range(128 * K):
            t = y / (128 * K)
            self.d.line([(0, y), (128 * K, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip((2, 3, 12), (20, 16, 40))))
        self.lit = []

    def _p(self, pts):
        return [(x * K, y * K) for x, y in pts]

    def poly(self, pts, c):
        self.d.polygon(self._p(pts), fill=c)
        self.m.polygon(self._p(pts), fill=0)

    def rect(self, x, y, w, h, c):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], c)

    def line(self, pts, c, w=1.0):
        for d, f in ((self.d, c), (self.m, 0)):
            d.line(self._p(pts), fill=f, width=max(1, int(w * K)), joint="curve")

    def oval(self, cx, cy, rx, ry, c):
        self.poly([(cx + rx * math.cos(a * math.pi / 40), cy + ry * math.sin(a * math.pi / 40)) for a in range(80)], c)

    def dome(self, cx, y, rx, ry, c):
        self.poly([(cx + rx * math.cos(a * math.pi / 40), y - ry * math.sin(a * math.pi / 40)) for a in range(41)], c)

    def arch(self, cx, y, rx, ry, c, w=1.0):
        self.line([(cx + rx * math.cos(a * math.pi / 40), y - ry * math.sin(a * math.pi / 40)) for a in range(41)], c, w)

    def spire(self, cx, y, w, h, c):
        self.poly([(cx - w / 2, y), (cx, y - h), (cx + w / 2, y)], c)

    def far(self, low=6, high=20):
        x = -2
        while x < 130:
            w = self.rng.randrange(6, 13)
            self.rect(x, BASE - self.rng.randrange(low, high), w, 40, FAR)
            x += w

    def windows(self, x, y, w, h, c=(120, 96, 46), p=0.4, dx=2, dy=3):
        for yy in range(int(y), int(y + h), dy):
            for xx in range(int(x), int(x + w), dx):
                if self.rng.random() < p:
                    self.lit.append((xx, yy, c))

    def dot(self, x, y, c):
        self.lit.append((int(x), int(y), c))

    def finish(self):
        # the near row, behind the rockets
        x = -2
        while x < 130:
            w, h = self.rng.randrange(7, 15), self.rng.randrange(19, 26)
            self.rect(x, 128 - h, w, h, NEAR)
            self.windows(x + 2, 130 - h, w - 3, h - 4, p=0.18, dx=3)
            x += w
        pic, mask = (i.resize((128, 128), Image.BOX) for i in (self.pic, self.mask))
        px = pic.load()
        for x, y, c in self.lit:
            if 0 <= x < 128 and 0 <= y < 128:
                px[x, y] = c
        rng = random.Random(3)
        for _ in range(55):
            x, y = rng.randrange(128), rng.randrange(90)
            v = rng.choice((70, 90, 120, 200))
            if mask.getpixel((x, y)) > 250:
                px[x, y] = (v, v, min(255, v + 15))
        return pic, mask


def london(c):
    c.far()
    c.rect(0, 96, 34, 12, STONE)  # Westminster
    for x in range(1, 34, 4):
        c.spire(x, 96, 2, 4, STONE)
    c.rect(13, 64, 8, 44, STONE)  # Big Ben
    c.rect(12, 63, 10, 10, (120, 96, 52))
    c.spire(17, 63, 10, 13, DIM)
    c.oval(17, 68, 3.6, 3.6, (255, 236, 170))
    c.windows(35, 98, 8, 8)
    for a in range(16):  # the Eye
        t = a * math.pi / 8
        c.line([(51, 83), (51 + 19 * math.cos(t), 83 + 19 * math.sin(t))], (34, 36, 58), 0.35)
    c.line([(43, 107), (51, 83), (59, 107)], PALE, 1.2)
    c.line([(51 + 19 * math.cos(a * math.pi / 40), 83 + 19 * math.sin(a * math.pi / 40)) for a in range(81)], (150, 40, 110), 1.4)
    c.rect(72, 95, 22, 12, STONE)  # St Paul's
    c.rect(77, 88, 12, 8, PALE)
    c.dome(83, 88, 6.5, 9, (96, 104, 110))
    c.rect(82, 74, 2, 6, PALE)
    c.spire(83, 75, 1.6, 5, WARM)
    c.spire(73, 95, 3, 9, PALE)
    c.spire(93, 95, 3, 9, PALE)
    c.poly([(96, 107), (95, 90), (97, 79), (100.5, 72), (104, 79), (106, 90), (105, 107)], (36, 74, 78))  # the Gherkin
    for y in range(80, 106, 5):
        c.line([(96, y + 5), (105, y)], (20, 34, 48), 0.6)
    c.poly([(108, 107), (116, 50), (117, 53), (118, 49), (126, 107)], STEEL)  # the Shard
    c.windows(114, 66, 7, 40, (150, 170, 200), 0.3)
    c.dot(116, 51, (255, 255, 255))


def edinburgh(c):
    c.poly([(60, 107), (80, 92), (100, 78), (108, 80), (118, 92), (130, 98), (130, 107)], (18, 18, 28))  # Arthur's Seat
    c.poly([(-2, 107), (-2, 88), (8, 82), (36, 81), (44, 90), (50, 107)], (30, 27, 28))  # the rock
    c.rect(4, 74, 33, 10, STONE)  # the castle
    c.rect(8, 67, 9, 10, STONE)
    c.rect(22, 63, 11, 14, PALE)
    for x in range(4, 37, 3):
        c.rect(x, 72.5, 1.6, 2, STONE)
    for x in (22, 25.5, 29, 31.5):
        c.rect(x, 61.5, 1.5, 2, PALE)
    c.line([(27, 62), (27, 54)], PALE, 0.7)
    c.rect(27.5, 54, 6, 3.4, (30, 60, 160))
    c.windows(7, 77, 28, 6, WARM, 0.35, 3)
    c.far(4, 10)
    c.spire(64, 107, 17, 26, DIM)  # Scott Monument
    c.spire(64, 100, 9, 41, STONE)
    for x in (57, 71):
        c.rect(x - 1, 92, 2, 15, STONE)
        c.spire(x, 92, 3, 8, STONE)
    c.rect(82, 84, 22, 23, STONE)  # the Balmoral
    c.windows(83, 87, 20, 18, WARM, 0.45)
    c.rect(89, 68, 8, 18, PALE)
    c.oval(93, 73, 2.8, 2.8, (255, 236, 170))
    c.dome(93, 68, 4.5, 6, DIM)
    c.spire(93, 63, 2, 6, PALE)
    c.rect(109, 90, 19, 2, PALE)  # the National Monument
    for x in range(110, 128, 3):
        c.rect(x, 91, 1.4, 14, PALE)


def glasgow(c):
    c.far()
    c.rect(2, 92, 26, 15, STONE)  # the University
    c.windows(3, 95, 24, 10, WARM, 0.35)
    c.rect(11, 71, 8, 24, STONE)
    c.spire(15, 71, 7, 19, PALE)
    for x in (11, 19):
        c.spire(x, 72, 2, 7, STONE)
    for x in (3, 27):
        c.spire(x, 92, 3, 7, STONE)
    for x in (34, 43):  # the Finnieston Crane
        c.line([(x, 107), (x, 66)], STEEL, 1.1)
    for y in range(68, 106, 8):
        c.line([(34, y), (43, y + 8)], STEEL, 0.6)
        c.line([(43, y), (34, y + 8)], STEEL, 0.6)
    c.rect(25, 61, 45, 3.5, (96, 108, 130))
    c.poly([(34, 61), (38, 55), (45, 55), (50, 61)], STEEL)
    c.rect(26, 63, 7, 5, STEEL)
    c.line([(64, 64), (64, 76)], STEEL, 0.6)
    for x in range(26, 70, 6):
        c.dot(x, 61, (255, 90, 60))
    for i, (x, r) in enumerate(((58, 8), (65, 11), (73, 13), (81, 11), (88, 8))):  # the Armadillo
        c.dome(x, 107, r, r * 1.6, ((70, 78, 100), (112, 122, 146))[i & 1])
    c.dome(110, 107, 19, 20, (110, 50, 130))  # the Hydro
    for i in range(-2, 3):
        c.line([(110 + i * 8, 107), (110 + i * 4.5, 88 + abs(i) * 1.2)], (54, 26, 70), 0.7)
    c.line([(98, 107), (98, 56)], PALE, 1.2)  # the Science Centre tower
    c.oval(98, 61, 2, 3, PALE)
    c.dot(98, 55, (255, 60, 40))


def cardiff(c):
    c.far()
    c.rect(5, 72, 9, 35, STONE)  # the castle's clock tower
    c.rect(4, 74, 11, 8, PALE)
    c.oval(9.5, 78, 2.8, 2.8, (255, 236, 170))
    c.spire(9.5, 72, 11, 15, (54, 60, 80))
    c.rect(14, 96, 18, 11, STONE)
    for x in range(14, 32, 3):
        c.rect(x, 94.5, 1.6, 2, STONE)
    c.rect(38, 88, 46, 19, STEEL)  # the Millennium Stadium
    c.poly([(36, 90), (44, 83), (78, 83), (86, 90)], PALE)
    for x, s in ((41, -1), (52, -1), (70, 1), (81, 1)):
        c.line([(x, 90), (x + s * 5, 60)], PALE, 1.1)
        c.line([(x + s * 5, 60), (x - s * 11, 84)], (70, 76, 96), 0.4)
        c.dot(x + s * 5, 60, (255, 60, 40))
    c.windows(40, 92, 42, 12, (190, 50, 40), 0.5)
    c.rect(90, 86, 13, 21, RED)  # the Pierhead
    c.rect(93, 74, 6, 13, RED)
    c.oval(96, 78, 2, 2, (255, 236, 170))
    c.spire(96, 74, 7, 6, RED)
    c.windows(91, 90, 11, 14, WARM, 0.4)
    c.poly([(105, 107), (105, 92), (111, 84), (123, 83), (130, 88), (130, 107)], (124, 84, 38))  # the Millennium Centre
    c.windows(109, 91, 18, 3, (255, 220, 140), 0.8)
    c.windows(110, 96, 16, 3, (255, 220, 140), 0.7)


def belfast(c):
    c.poly([(-2, 98), (20, 88), (40, 80), (54, 82), (76, 92), (130, 98), (130, 107), (-2, 107)], (18, 18, 28))  # Cave Hill
    c.far(4, 12)
    yellow = (190, 140, 24)
    for x, w, top in ((3, 32, 72), (24, 40, 60)):  # Samson and Goliath
        c.rect(x, top, w, 5, yellow)
        c.poly([(x + 2, top), (x + 6, top), (x + 7, 107), (x + 1, 107)], yellow)
        c.line([(x + w - 5, top + 4), (x + w - 9, 107)], yellow, 1.3)
        c.line([(x + w - 5, top + 4), (x + w - 1, 107)], yellow, 1.3)
        c.dot(x + 1, top - 1, (255, 60, 40))
        c.dot(x + w - 1, top - 1, (255, 60, 40))
    c.d.text((52 * K, 60.2 * K), "H&W", fill=(20, 16, 10), font_size=4.6 * K)
    for i, pts in enumerate((((68, 107), (64, 78), (78, 86), (80, 107)), ((78, 107), (78, 86), (85, 74), (88, 107)),
                             ((87, 107), (85, 74), (97, 85), (96, 107)))):  # Titanic Belfast
        c.poly(pts, ((120, 134, 156), (70, 82, 108), (150, 164, 182))[i])
    c.rect(100, 93, 28, 14, PALE)  # City Hall
    c.windows(102, 97, 24, 8, WARM, 0.5)
    c.rect(110, 84, 8, 10, PALE)
    c.dome(114, 84, 5, 9, GREEN)
    c.spire(114, 76, 2, 6, PALE)
    for x in (102, 126):
        c.rect(x - 1.5, 87, 3, 7, PALE)
        c.dome(x, 87, 2.2, 4, GREEN)


def dublin(c):
    c.far(5, 14)
    for x in (5, 14):  # the Poolbeg chimneys
        c.poly([(x, 107), (x + 1, 62), (x + 4, 62), (x + 5, 107)], (150, 130, 120))
        for y in (64, 70, 76):
            c.rect(x + 0.6, y, 3.8, 2.8, (160, 34, 26))
        c.dot(x + 2, 61, (255, 60, 40))
    c.rect(24, 92, 34, 15, PALE)  # the Custom House
    c.windows(26, 96, 30, 9, WARM, 0.45, 3)
    c.poly([(36, 92), (41, 88), (46, 92)], PALE)
    c.rect(37.5, 80, 7, 10, PALE)
    c.dome(41, 80, 4.2, 8, GREEN)
    c.spire(41, 73, 1.6, 6, PALE)
    c.poly([(63.8, 107), (64.8, 46), (65.2, 46), (66.2, 107)], (170, 180, 200))  # the Spire
    c.dot(64, 46, (255, 255, 255))
    pts = [(82, 105), (87, 92), (96, 79), (108, 69), (112, 67)]  # the Samuel Beckett Bridge, a harp
    c.line(pts, (200, 206, 216), 1.8)
    for i in range(11):
        t = i / 10
        j = min(3, int(t * 4))
        u = t * 4 - j
        ax = pts[j][0] + (pts[j + 1][0] - pts[j][0]) * u
        ay = pts[j][1] + (pts[j + 1][1] - pts[j][1]) * u
        c.line([(ax, ay), (90 + i * 3.6, 104)], (70, 84, 110), 0.4)
    c.line([(112, 67), (126, 104)], (110, 120, 140), 0.8)
    c.rect(72, 103.5, 58, 2, (170, 176, 190))


def paris(c):
    c.far(5, 13)
    gold = (196, 140, 48)
    for s in (-1, 1):  # the Eiffel Tower
        c.poly([(38 + s * 15, 107), (38 + s * 10, 107), (38 + s * 4, 88), (38 + s * 1, 66), (38, 48), (38 + s * 1.2, 48), (38 + s * 3.2, 70), (38 + s * 7, 90)], gold)
    c.rect(29, 91, 18, 2.4, gold)
    c.rect(33, 77, 10, 2, gold)
    c.arch(38, 107, 9, 11, gold, 1)
    c.line([(38, 50), (38, 42)], gold, 0.9)
    for y in range(52, 90, 5):
        c.dot(38 + c.rng.randrange(-2, 3), y, (255, 240, 190))
    c.rect(2, 88, 17, 19, STONE)  # the Arc de Triomphe
    c.rect(1, 87, 19, 3, PALE)
    c.rect(7.5, 97, 6, 10, NEAR)
    c.dome(10.5, 97.5, 3, 4, NEAR)
    c.poly([(68, 107), (84, 90), (112, 90), (128, 107)], (20, 20, 30))  # Montmartre and Sacre-Coeur
    c.rect(86, 82, 24, 10, PALE)
    for x, r, h in ((98, 6, 14), (88, 3, 7), (108, 3, 7)):
        c.rect(x - r, 80, 2 * r, 4, PALE)
        c.dome(x, 80, r, h, (164, 156, 138))
        c.spire(x, 81 - h, 1.6, 4, PALE)
    c.windows(72, 100, 52, 7, p=0.2)


def new_york(c):
    c.far(12, 30)
    for x, w, h in ((24, 9, 28), (47, 9, 33), (68, 8, 30), (89, 10, 36), (118, 11, 30)):
        c.rect(x, 107 - h, w, h, (22, 24, 42))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.45)
    c.rect(5, 97, 9, 10, STONE)  # Liberty
    green = (70, 140, 116)
    c.poly([(6.5, 97), (8, 80), (11, 80), (12.5, 97)], green)
    c.oval(9.5, 78, 1.7, 2.1, green)
    c.spire(9.5, 77, 5, 3, green)
    c.line([(11, 82), (13.5, 71)], green, 1.3)
    c.dot(13, 69, (255, 210, 90))
    c.dot(13, 70, (255, 160, 50))
    c.rect(33, 82, 13, 25, (40, 40, 58))  # the Empire State
    c.rect(35, 68, 9, 20, (48, 48, 68))
    c.rect(37, 62, 5, 8, (150, 60, 150))
    c.spire(39.5, 62, 2.4, 14, (170, 150, 190))
    c.windows(34, 71, 11, 34, p=0.5)
    c.rect(57, 76, 9, 31, STEEL)  # the Chrysler
    for i in range(4):
        c.dome(61.5, 77 - i * 3, 4.6 - i, 5, ((190, 196, 210), (90, 100, 124))[i & 1])
    c.spire(61.5, 66, 2, 13, (200, 206, 220))
    c.windows(58, 80, 7, 26, p=0.5)
    c.poly([(75, 107), (77, 60), (85, 60), (87, 107)], GLASS)  # One World Trade Center
    c.poly([(77, 60), (81, 107), (85, 60)], (54, 74, 108))
    c.line([(81, 60), (81, 44)], PALE, 0.8)
    c.dot(81, 44, (255, 60, 40))
    c.rect(102, 80, 5, 27, STONE)  # Brooklyn Bridge
    c.line([(90, 103), (104, 82), (128, 103)], (120, 110, 90), 0.6)
    c.rect(90, 102, 40, 1.6, STONE)


def san_francisco(c):
    c.poly([(-2, 107), (-2, 92), (14, 88), (30, 97), (48, 107)], (16, 18, 26))
    c.far(4, 10)
    orange = (190, 62, 30)
    c.rect(-2, 98, 88, 2, orange)  # the Golden Gate
    for x in (20, 62):
        for o in (-2.4, 1):
            c.rect(x + o, 57, 1.5, 50, orange)
        for y in (58, 67, 76, 86):
            c.rect(x - 2.4, y, 4.9, 1.6, orange)
        c.dot(x, 56, (255, 60, 40))
    for a, b in ((-22, 20), (20, 62), (62, 104)):
        n = 24
        curve = [(a + (b - a) * i / n, 58 + 38 * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
        c.line([p for p in curve if p[0] < 86], orange, 0.8)
        for x, y in curve[2:-1:2]:
            if x < 86:
                c.line([(x, y), (x, 98)], (100, 36, 22), 0.3)
    for x, w, h in ((86, 8, 22), (104, 9, 30), (119, 9, 24)):
        c.rect(x, 107 - h, w, h, (24, 26, 44))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.45)
    c.poly([(93, 107), (99, 55), (105, 107)], PALE)  # the Transamerica Pyramid
    c.windows(97, 78, 5, 28, (40, 36, 40), 0.5)
    c.rect(113, 66, 7, 41, GLASS)
    c.dome(116.5, 66, 3.5, 7, GLASS)
    c.windows(114, 68, 5, 38, p=0.5)


def rio(c):
    hill = (20, 26, 30)
    c.poly([(-2, 107), (-2, 98), (10, 90), (20, 76), (26, 71), (31, 71), (38, 80), (50, 94), (62, 107)], hill)
    c.rect(27, 67, 3, 5, PALE)  # Christ the Redeemer
    c.poly([(27.2, 68), (27.6, 57), (29.4, 57), (29.8, 68)], (220, 220, 210))
    c.rect(21.5, 57.6, 14, 1.8, (220, 220, 210))
    c.oval(28.5, 55.4, 1.2, 1.5, (220, 220, 210))
    c.poly([(64, 107), (68, 97), (78, 94), (86, 97), (90, 107)], hill)  # Urca and the Sugarloaf
    pts = [(86, 107), (90, 86), (95, 72), (101, 66), (107, 67), (113, 76), (118, 92), (122, 107)]
    c.poly(pts, (30, 36, 42))
    c.line([(78, 94), (101, 66)], (110, 110, 110), 0.4)
    c.oval(89, 81.5, 1.6, 1.1, (255, 220, 140))
    c.windows(99, 66, 8, 2, WARM, 0.8)
    c.windows(0, 101, 128, 6, (190, 150, 80), 0.35)
    c.far(2, 6)


def cairo(c):
    sand = (134, 102, 54)
    for x, w, h in ((24, 44, 32), (58, 50, 38), (88, 26, 18)):  # the pyramids
        c.poly([(x - w / 2, 107), (x, 107 - h), (x + w * 0.16, 107)], sand)
        c.poly([(x, 107 - h), (x + w * 0.16, 107), (x + w / 2, 107)], (70, 54, 34))
    c.far(2, 7)
    for x, top in ((106, 66), (124, 72)):  # a mosque
        c.rect(x - 1.5, top, 3, 40, PALE)
        c.rect(x - 2.4, top + 8, 4.8, 1.5, WARM)
        c.rect(x - 2.4, top + 20, 4.8, 1.5, WARM)
        c.spire(x, top, 3.4, 9, PALE)
    c.rect(107, 94, 17, 13, STONE)
    c.dome(115, 94, 7, 10, PALE)
    c.spire(115, 85, 1.4, 5, WARM)


def dubai(c):
    c.far(8, 24)
    for i, (w, top) in enumerate(((13, 88), (10, 76), (7.5, 65), (5, 55), (3, 47))):  # the Burj Khalifa
        c.rect(62 - w / 2, top, w, 107 - top, ((60, 72, 98), (84, 98, 126))[i & 1])
    c.spire(62, 47, 1.8, 13, (190, 200, 220))
    c.windows(57, 62, 11, 44, (220, 220, 230), 0.35)
    c.poly([(16, 107), (16, 62), (22, 70), (28, 82), (32, 96), (33, 107)], (120, 150, 190))  # the Burj Al Arab
    c.line([(16, 107), (16, 54)], PALE, 1.2)
    for y in range(74, 106, 6):
        c.line([(16, y), (16 + (y - 60) * 0.36, y)], (50, 70, 110), 0.6)
    c.rect(12, 66, 5, 1.4, PALE)
    for x, w, h in ((38, 8, 30), (74, 8, 36), (84, 7, 26)):
        c.rect(x, 107 - h, w, h, (26, 30, 50))
        c.spire(x + w / 2, 107 - h, w, 7, (26, 30, 50))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.45)
    gold = (190, 146, 50)  # the Frame
    c.rect(99, 72, 4, 35, gold)
    c.rect(118, 72, 4, 35, gold)
    c.rect(99, 70, 23, 4, gold)


def agra(c):
    white, shade = (176, 166, 156), (110, 104, 112)
    c.rect(14, 101, 100, 6, shade)  # the Taj Mahal
    c.rect(38, 80, 52, 21, white)
    c.rect(56, 76, 16, 25, white)
    for x, w, h in ((64, 9, 15), (46, 5, 7), (82, 5, 7)):
        c.rect(x - w / 2, 101 - h, w, h, (62, 56, 74))
        c.dome(x, 101 - h, w / 2, w * 0.6, (62, 56, 74))
    for x in (46, 82):
        c.rect(x - 2.5, 85, 5, 4, (90, 84, 96))
        c.rect(x - 4, 75, 8, 5, white)
        c.dome(x, 75, 4.4, 6, white)
        c.spire(x, 70, 1.2, 4, WARM)
    c.rect(56, 70, 16, 7, shade)
    c.oval(64, 63, 10, 10, white)
    c.spire(64, 57, 9, 11, white)
    c.line([(64, 47), (64, 41)], WARM, 0.8)
    for x in (20, 30, 98, 108):
        top = 62 if x in (20, 108) else 68
        c.poly([(x - 2, 101), (x - 1.4, top), (x + 1.4, top), (x + 2, 101)], white)
        for y in (top + 1, top + 12, top + 23):
            c.rect(x - 2.4, y, 4.8, 1, shade)
        c.dome(x, top, 2.2, 4, white)
    for x in range(2, 128, 9):
        if not 12 < x < 116:
            c.dome(x, 107, 5, 9, (14, 24, 22))


def shanghai(c):
    c.far(8, 22)
    pink = (190, 50, 110)  # the Oriental Pearl
    for a, b in ((-9, -1), (9, 1), (0, 0)):
        c.line([(30 + a, 107), (30 + b, 88)], STEEL, 1.4)
    c.rect(28, 64, 4, 30, STEEL)
    c.oval(30, 89, 8, 8, pink)
    c.oval(30, 67, 5.5, 5.5, pink)
    c.oval(30, 56, 2.2, 2.2, pink)
    c.line([(30, 56), (30, 42)], PALE, 1)
    c.windows(24, 87, 13, 4, (255, 170, 210), 0.6)
    for x, w, h in ((48, 9, 28), (60, 8, 34), (120, 9, 30)):
        c.rect(x, 107 - h, w, h, (24, 28, 48))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.45)
    for i, w in enumerate((12, 10, 8, 5)):  # Jin Mao
        c.rect(77 - w / 2, 92 - i * 9, w, 107 - 92 + i * 9, (120, 96, 56))
    c.spire(77, 65, 4, 11, WARM)
    c.poly([(86, 107), (87.5, 56), (97.5, 56), (99, 107)], (50, 76, 120))  # the bottle opener
    c.poly([(89.5, 58), (95.5, 58), (94.8, 64), (90.2, 64)], (4, 5, 16))
    c.windows(88, 67, 9, 38, (170, 190, 230), 0.35)
    c.poly([(102, 107), (104, 76), (107, 50), (112, 46), (114, 76), (117, 107)], (72, 100, 128))  # Shanghai Tower
    c.line([(104, 107), (113, 80), (107, 52)], (130, 160, 190), 0.8)


def tokyo(c):
    c.poly([(-2, 107), (12, 96), (32, 76), (37, 71), (45, 71), (50, 76), (70, 96), (84, 107)], (26, 28, 50))  # Fuji
    c.poly([(30, 78), (37, 71), (45, 71), (52, 78), (47, 77), (44, 81), (40, 77), (36, 81)], (130, 136, 160))
    c.far(5, 16)
    red = (210, 70, 26)  # Tokyo Tower
    for s in (-1, 1):
        c.poly([(66 + s * 12, 107), (66 + s * 8, 107), (66 + s * 2.5, 84), (66, 60), (66 + s * 1.4, 60), (66 + s * 5, 86)], red)
    c.rect(61, 85, 10, 3.4, PALE)
    c.rect(64, 69, 4, 2.4, PALE)
    c.line([(66, 62), (66, 47)], red, 1)
    c.line([(58, 99), (74, 99)], red, 1)
    c.line([(60, 106), (71, 90)], red, 0.6)
    c.line([(72, 106), (61, 90)], red, 0.6)
    c.poly([(101, 107), (105, 64), (109, 64), (113, 107)], (86, 110, 160))  # the Skytree
    c.rect(103, 66, 8, 4, (170, 190, 230))
    c.rect(104.5, 58, 5, 2.6, (170, 190, 230))
    c.line([(107, 64), (107, 40)], PALE, 1.1)
    for x, w, h in ((82, 9, 26), (91, 8, 34), (116, 11, 29)):
        c.rect(x, 107 - h, w, h, (24, 26, 46))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.5)


def sydney(c):
    c.far(4, 12)
    for x, w, h in ((96, 7, 26), (103, 8, 34), (112, 7, 30), (119, 10, 24)):
        c.rect(x, 107 - h, w, h, (24, 26, 46))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.45)
    c.line([(100, 107), (100, 60)], WARM, 1.2)  # Sydney Tower
    c.rect(96.5, 60, 7, 4, WARM)
    c.spire(100, 60, 1.4, 11, PALE)
    steel = (110, 122, 146)  # the Harbour Bridge
    c.arch(32, 98, 28, 32, steel, 1.5)
    c.arch(32, 98, 28, 25, steel, 1.2)
    for i in range(-6, 7):
        x = i * 4
        q = math.sqrt(1 - (x / 28) ** 2)
        c.line([(32 + x, 98 - 32 * q), (32 + x, 96)], (70, 78, 98), 0.5)
    c.rect(-2, 95, 70, 2.4, steel)
    for x in (1, 58):
        c.rect(x, 82, 5, 25, STONE)
    for x, w, h, k in ((66, 9, 14, 0), (72, 12, 22, 1), (79, 11, 17, 0), (86, 8, 11, 1)):  # the Opera House
        c.poly([(x, 104), (x + w * 0.1, 104 - h * 0.5), (x + w * 0.45, 104 - h), (x + w * 0.85, 104 - h * 0.45), (x + w, 104)],
               ((160, 160, 170), (210, 208, 204))[k])
    c.rect(63, 103, 34, 4, DIM)


def blocks(c, *bs):
    # plain lit towers: x, width, height
    for x, w, h in bs:
        c.rect(x, 107 - h, w, h, (24, 27, 46))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.45)


def chicago(c):
    c.far(12, 28)
    blocks(c, (2, 9, 30), (40, 9, 32), (62, 8, 36), (118, 11, 28))
    for x, w, top in ((14, 20, 78), (14, 14, 68), (20, 14, 62), (20, 8, 52)):  # Willis Tower
        c.rect(x, top, w, 107 - top, (40, 44, 62))
    c.windows(15, 64, 18, 42, p=0.4)
    for x in (22, 26):
        c.line([(x, 52), (x, 41)], PALE, 0.8)
        c.dot(x, 41, (255, 60, 40))
    c.poly([(76, 107), (79, 58), (90, 58), (93, 107)], (46, 46, 62))  # the Hancock
    for y in range(58, 100, 12):
        c.line([(79.5, y), (91, y + 12)], (110, 104, 110), 0.5)
        c.line([(89.5, y), (78, y + 12)], (110, 104, 110), 0.5)
    c.rect(79, 57, 11, 1.6, (220, 220, 230))
    for x in (82, 87):
        c.line([(x, 57), (x, 45)], PALE, 0.7)
    c.oval(107, 92, 12, 12, (24, 30, 50))  # Navy Pier's wheel
    for a in range(8):
        t = a * math.pi / 4
        c.line([(107, 92), (107 + 12 * math.cos(t), 92 + 12 * math.sin(t))], (90, 100, 150), 0.4)
    c.arch(107, 92, 12, 12, (90, 130, 220), 1)
    c.arch(107, 92, 12, -12, (90, 130, 220), 1)
    c.line([(100, 107), (107, 92), (114, 107)], PALE, 0.9)


def seattle(c):
    c.poly([(60, 107), (78, 88), (94, 72), (101, 70), (108, 74), (118, 86), (130, 94), (130, 107)], (70, 76, 104))  # Rainier
    c.poly([(86, 80), (94, 72), (101, 70), (108, 74), (113, 80), (106, 78), (101, 84), (95, 78)], (150, 154, 178))
    c.far(5, 14)
    c.line([(23, 107), (28, 82), (28.6, 62)], PALE, 1.3)  # the Space Needle
    c.line([(35, 107), (30, 82), (29.4, 62)], PALE, 1.3)
    c.rect(28, 64, 2, 43, PALE)
    c.rect(25, 86, 8, 1.6, PALE)
    c.oval(29, 62, 11, 2.2, (210, 204, 190))
    c.poly([(21, 61), (26, 57), (32, 57), (37, 61)], (190, 110, 50))
    c.line([(29, 57), (29, 45)], PALE, 0.8)
    c.dot(29, 45, (255, 60, 40))
    c.windows(20, 62, 18, 1, (255, 230, 150), 0.8)
    blocks(c, (48, 9, 30), (59, 8, 24), (80, 9, 32), (91, 8, 22))
    c.rect(68, 58, 10, 49, (28, 32, 52))
    c.windows(69, 60, 8, 46, p=0.5)
    c.arch(114, 102, 11, 15, (70, 170, 120), 1.2)  # the Great Wheel
    c.arch(114, 102, 11, -6, (70, 170, 120), 1.2)


def las_vegas(c):
    c.poly([(-2, 107), (20, 92), (44, 98), (76, 90), (104, 96), (130, 90), (130, 107)], (22, 18, 30))
    c.poly([(1, 107), (15, 84), (29, 107)], (28, 32, 50))  # the Luxor and its beam
    c.poly([(14.4, 84), (13.6, 40), (16.4, 40), (15.6, 84)], (150, 160, 200))
    c.line([(1, 107), (15, 84), (29, 107)], (110, 120, 160), 0.7)
    gold = (196, 140, 48)
    for s in (-1, 1):  # the half-size Eiffel Tower
        c.poly([(48 + s * 9, 107), (48 + s * 5.5, 107), (48 + s * 1.6, 88), (48, 68), (48 + s * 1, 68), (48 + s * 4, 92)], gold)
    c.rect(43, 94, 10, 1.7, gold)
    c.rect(45.4, 84, 5.2, 1.4, gold)
    c.line([(48, 69), (48, 63)], gold, 0.8)
    for x, col in ((62, (150, 40, 110)), (76, (170, 110, 40))):  # hotels
        c.rect(x, 82, 12, 25, (40, 34, 56))
        c.rect(x, 80, 12, 2.4, col)
        c.windows(x + 1, 84, 10, 22, (220, 170, 80), 0.6)
    for x in (94, 98):  # the Strat
        c.line([(x + (x - 96) * 1.4, 107), (96 + (x - 96) * 0.4, 72), (96 + (x - 96) * 0.4, 58)], PALE, 1.3)
    c.rect(95, 60, 2, 40, PALE)
    c.poly([(90, 58), (92, 54), (100, 54), (102, 58), (99, 62), (93, 62)], (190, 60, 130))
    c.line([(96, 54), (96, 42)], PALE, 0.9)
    c.dot(96, 42, (255, 60, 40))
    c.oval(117, 98, 10, 10, (150, 60, 190))  # the Sphere
    c.windows(109, 91, 17, 14, (230, 130, 240), 0.35)


def washington(c):
    c.far(2, 7)
    c.poly([(26, 107), (27.2, 48), (29, 44), (30.8, 48), (32, 107)], (180, 172, 156))  # the Monument
    c.dot(28, 48, (255, 60, 40))
    c.rect(56, 94, 66, 13, PALE)  # the Capitol
    c.windows(58, 97, 62, 9, WARM, 0.4, 3)
    c.rect(77, 88, 24, 8, (160, 150, 130))
    c.rect(80, 78, 18, 11, PALE)
    for x in range(81, 98, 3):
        c.rect(x, 79, 1, 9, DIM)
    c.dome(89, 78, 8.4, 13, (176, 168, 150))
    c.rect(87.4, 61, 3.2, 5, PALE)
    c.spire(89, 61, 2, 5, (190, 190, 180))
    c.rect(-2, 97, 22, 10, PALE)  # the Lincoln Memorial
    for x in range(-1, 20, 3):
        c.rect(x, 99, 1.4, 8, (60, 50, 36))


def denver(c):
    for pts, col in ((((-2, 107), (-2, 82), (12, 70), (22, 78), (36, 62), (50, 76), (62, 68), (76, 80), (92, 66), (108, 80), (118, 74), (130, 84), (130, 107)), (30, 34, 58)),):
        c.poly(pts, col)
    for x, y in ((12, 70), (36, 62), (62, 68), (92, 66), (118, 74)):
        c.poly([(x - 5, y + 5), (x, y), (x + 5, y + 5), (x + 2, y + 4), (x, y + 7), (x - 2, y + 4)], (140, 146, 170))
    c.far(4, 12)
    blocks(c, (28, 9, 26), (50, 8, 30), (94, 10, 28), (108, 8, 20))
    c.rect(62, 72, 12, 35, STEEL)  # the Cash Register building
    c.dome(68, 72, 6, 7, STEEL)
    c.windows(63, 73, 10, 33, p=0.5)
    c.rect(79, 66, 10, 41, (40, 44, 66))
    c.windows(80, 68, 8, 38, p=0.5)
    c.rect(3, 94, 20, 13, PALE)  # the State Capitol
    c.rect(9, 87, 8, 8, PALE)
    c.dome(13, 87, 4.4, 8, (210, 160, 50))
    c.spire(13, 80, 1.4, 5, WARM)


def honolulu(c):
    c.poly([(50, 107), (62, 94), (72, 82), (78, 80), (88, 84), (100, 79), (112, 76), (120, 84), (130, 98), (130, 107)], (34, 44, 42))  # Diamond Head
    for x in (66, 74, 84, 92, 104, 114):
        c.line([(x, 103), (x + (3 if x < 90 else -3), 86)], (24, 32, 32), 0.8)
    blocks(c, (36, 7, 26), (44, 8, 32), (54, 7, 22), (63, 8, 18), (73, 7, 14))
    c.rect(24, 92, 11, 15, (150, 70, 90))  # the pink hotel
    c.windows(25, 94, 9, 12, p=0.5)
    for x, h, lean in ((10, 42, 4), (20, 32, -3), (120, 36, -5)):  # palms
        c.line([(x, 107), (x + lean * 0.3, 107 - h * 0.5), (x + lean, 107 - h)], (84, 64, 44), 1.3)
        for a in (-160, -125, -90, -55, -20, 10, 170):
            t = math.radians(a)
            c.line([(x + lean, 107 - h), (x + lean + 5 * math.cos(t), 107 - h + 4 * math.sin(t)),
                    (x + lean + 9 * math.cos(t), 107 - h + 5 * math.sin(t) + 4)], (44, 104, 60), 1.1)


def toronto(c):
    c.far(8, 22)
    blocks(c, (2, 9, 26), (14, 8, 34), (24, 9, 28), (76, 9, 36), (88, 8, 30), (99, 10, 38), (112, 8, 26), (121, 8, 32))
    c.poly([(50, 107), (52.6, 66), (55.4, 66), (58, 107)], PALE)  # the CN Tower
    c.oval(54, 65, 6, 2.6, (190, 50, 50))
    c.rect(49, 62, 10, 2, (210, 200, 190))
    c.rect(53, 54, 2, 9, PALE)
    c.oval(54, 54, 2.2, 1.3, PALE)
    c.line([(54, 54), (54, 40)], PALE, 0.9)
    c.dot(54, 40, (255, 60, 40))
    c.dome(38, 107, 14, 15, (120, 128, 146))  # the dome
    for x in (-7, 0, 7):
        c.line([(38 + x * 1.5, 107), (38 + x, 93 + abs(x) * 0.3)], (60, 66, 84), 0.6)


def vancouver(c):
    c.poly([(-2, 107), (-2, 84), (14, 76), (28, 66), (34, 72), (42, 66), (56, 80), (74, 74), (92, 82), (112, 72), (130, 82), (130, 107)], (26, 32, 48))  # the North Shore
    for x, y in ((28, 66), (42, 66), (112, 72)):
        c.poly([(x - 5, y + 5), (x, y), (x + 5, y + 5), (x + 1, y + 4), (x - 2, y + 6)], (130, 138, 160))
    c.far(3, 9)
    blocks(c, (70, 7, 32), (79, 8, 26), (89, 7, 36), (98, 8, 28), (118, 9, 24))
    c.rect(109, 78, 5, 29, PALE)  # Harbour Centre
    c.oval(111.5, 76, 7, 2.4, WARM)
    c.line([(111.5, 74), (111.5, 62)], PALE, 0.8)
    for i in range(5):  # Canada Place's sails
        x = 70 + i * 9
        c.poly([(x, 107), (x + 4.5, 92), (x + 9, 107)], ((180, 184, 200), (130, 136, 160))[i & 1])
    green = (70, 140, 110)
    c.rect(-2, 100, 66, 1.6, green)  # Lions Gate Bridge
    for x in (14, 48):
        for o in (-2, 1):
            c.rect(x + o, 72, 1.2, 35, green)
        for y in (73, 83, 92):
            c.rect(x - 2, y, 4, 1.2, green)
    for a, b in ((-20, 14), (14, 48), (48, 82)):
        pts = [(a + (b - a) * i / 16, 73 + 25 * (1 - (i / 8 - 1) ** 2)) for i in range(17)]
        pts = [p for p in pts if p[0] < 66]
        c.line(pts, green, 0.7)
        for x, y in pts[1:-1:2]:
            c.dot(x, y, (230, 240, 200))


def montreal(c):
    c.poly([(-2, 107), (10, 94), (30, 82), (50, 80), (72, 90), (92, 107)], (22, 28, 32))  # Mount Royal
    c.line([(40, 81), (40, 70)], (220, 216, 200), 1)  # the cross
    c.line([(36.8, 73.5), (43.2, 73.5)], (220, 216, 200), 1)
    c.far(4, 12)
    c.rect(2, 82, 6, 25, STONE)  # Notre-Dame
    c.rect(18, 82, 6, 25, STONE)
    c.rect(7, 90, 12, 17, STONE)
    for x in (5, 21):
        for o in (-2.6, 2.6):
            c.spire(x + o, 82, 1.6, 4, PALE)
    c.dome(13, 104, 3, 8, (50, 80, 150))
    blocks(c, (48, 9, 30), (60, 9, 38), (72, 8, 27))
    c.poly([(84, 107), (100, 100), (113, 72), (118, 58), (121, 60), (118, 78), (116, 107)], (170, 176, 190))  # the Olympic Stadium's tower
    c.dome(98, 107, 19, 11, (130, 136, 154))
    for x in (90, 96, 102, 108):
        c.line([(118, 60), (x, 99)], (100, 106, 124), 0.35)
    c.windows(84, 102, 28, 3, WARM, 0.6)


def mexico_city(c):
    c.poly([(60, 107), (78, 92), (94, 74), (100, 72), (106, 75), (118, 90), (130, 98), (130, 107)], (34, 34, 54))  # Popocatepetl
    c.poly([(90, 79), (94, 74), (100, 72), (106, 75), (109, 79), (103, 78), (99, 82), (95, 78)], (140, 142, 160))
    c.far(4, 14)
    c.rect(30, 94, 9, 13, STONE)  # the Angel of Independence
    c.rect(33, 64, 3, 31, PALE)
    c.rect(32, 63, 5, 2, WARM)
    c.spire(34.5, 63, 3, 8, (230, 180, 60))
    c.poly([(30, 53), (34.5, 58), (39, 53), (35.5, 60), (33.5, 60)], (230, 180, 60))
    c.rect(50, 76, 10, 31, (40, 46, 68))  # Torre Latinoamericana
    c.rect(52, 66, 6, 11, (50, 58, 84))
    c.line([(55, 66), (55, 50)], PALE, 1)
    c.windows(51, 78, 8, 28, p=0.5)
    c.rect(2, 94, 24, 13, PALE)  # Bellas Artes
    c.dome(14, 94, 7, 9, (190, 110, 40))
    c.dome(5, 94, 3, 4, (190, 110, 40))
    c.dome(23, 94, 3, 4, (190, 110, 40))
    c.windows(4, 97, 20, 9, WARM, 0.4, 3)
    c.rect(72, 92, 44, 15, STONE)  # the Cathedral
    c.windows(80, 96, 28, 9, WARM, 0.4, 3)
    for x in (74, 108):
        c.rect(x, 80, 7, 14, STONE)
        c.dome(x + 3.5, 80, 3.4, 6, PALE)
    c.dome(94, 92, 5, 8, (170, 130, 70))


def melbourne(c):
    c.far(8, 20)
    blocks(c, (52, 9, 30), (64, 8, 36), (88, 9, 32), (112, 8, 24))
    c.rect(75, 48, 9, 59, (34, 46, 76))  # Eureka Tower
    c.rect(75, 48, 9, 8, (210, 160, 50))
    c.windows(76, 58, 7, 48, p=0.5)
    c.rect(99, 60, 9, 47, STEEL)
    c.spire(103.5, 60, 3, 14, PALE)
    c.windows(100, 62, 7, 44, p=0.5)
    c.poly([(8, 107), (18, 84), (20, 46), (21, 46), (23, 84), (33, 107), (27, 107), (20.5, 88), (14, 107)], (190, 180, 210))  # the Arts Centre spire
    for y in range(88, 104, 5):
        c.line([(20.5 - (y - 82) * 0.42, y), (20.5 + (y - 82) * 0.42, y)], (120, 90, 160), 0.6)
    c.rect(34, 95, 18, 12, (176, 128, 50))  # Flinders Street Station
    c.windows(35, 98, 16, 8, (255, 220, 130), 0.5)
    c.dome(43, 95, 5, 8, GREEN)
    c.spire(43, 88, 1.4, 4, PALE)
    c.rect(118, 90, 12, 17, STONE)
    c.spire(124, 90, 9, 22, STONE)  # St Paul's


def brisbane(c):
    c.far(8, 20)
    blocks(c, (2, 8, 28), (12, 9, 36), (23, 8, 30))
    c.rect(33, 54, 9, 53, (34, 46, 76))
    c.windows(34, 56, 7, 50, p=0.5)
    c.rect(44, 95, 16, 12, STONE)  # City Hall
    c.rect(49, 76, 6, 20, STONE)
    c.oval(52, 82, 2.2, 2.2, (255, 236, 170))
    c.spire(52, 76, 6, 8, GREEN)
    steel = (120, 130, 154)  # the Story Bridge
    top = [(60, 96), (72, 86), (82, 68), (92, 82), (100, 86), (108, 82), (118, 68), (128, 86), (132, 90)]
    c.line(top, steel, 1.4)
    c.rect(58, 96, 74, 2.2, steel)
    for i in range(60, 130, 5):
        for (ax, ay), (bx, by) in zip(top, top[1:]):
            if ax <= i <= bx:
                y = ay + (by - ay) * (i - ax) / (bx - ax)
                c.line([(i, y), (i, 97)], (84, 92, 116), 0.6)
                c.line([(i, 97), (i + 5, y)], (64, 72, 94), 0.4)
                c.dot(i, y, (240, 120, 200))
    for x in (82, 118):
        c.rect(x - 1.5, 68, 3, 39, steel)


def barcelona(c):
    c.poly([(70, 107), (90, 92), (110, 86), (130, 90), (130, 107)], (20, 22, 32))  # Montjuic
    c.far(4, 13)
    sand = (150, 112, 62)
    for x, w, top in ((26, 6, 66), (33, 6.4, 57), (47, 6.4, 57), (54, 6, 66)):  # the Sagrada Familia
        c.poly([(x - w / 2, 107), (x - w * 0.42, top + 18), (x - 0.7, top), (x + 0.7, top), (x + w * 0.42, top + 18), (x + w / 2, 107)], sand)
        for y in range(top + 10, 96, 6):
            c.dot(x, y, (40, 28, 18))
        c.oval(x, top - 0.6, 1.3, 1.5, (230, 190, 90))
    c.poly([(37, 107), (38, 62), (39.4, 48), (40.6, 48), (42, 62), (43, 107)], (176, 136, 80))
    c.line([(40, 48), (40, 42)], (240, 230, 200), 0.8)
    c.line([(38, 44), (42, 44)], (240, 230, 200), 0.8)
    c.poly([(24, 107), (24, 96), (40, 86), (56, 96), (56, 107)], (124, 92, 50))
    c.windows(28, 97, 25, 9, WARM, 0.4, 3)
    c.poly([(75, 107), (74.6, 80), (76, 70), (80, 63), (84, 70), (85.4, 80), (85, 107)], (50, 60, 130))  # Torre Glories
    for y in range(68, 106, 3):
        for x in range(75, 86, 2):
            if abs(x - 80) < 5 - max(0, 74 - y) * 0.6:
                c.dot(x, y, c.rng.choice(((190, 50, 70), (60, 80, 200), (150, 50, 160), (50, 60, 130))))
    for x in (97, 107):  # the twin towers by the beach
        c.rect(x, 72, 7, 35, (30, 34, 56))
        c.windows(x + 1, 74, 5, 32, p=0.5)
    c.line([(2, 107), (8, 78), (14, 107)], STEEL, 1)  # the cable car's tower
    c.rect(5, 76, 6, 3, PALE)


def madrid(c):
    c.far(5, 14)
    for x, top, col in ((96, 56, (50, 60, 86)), (104, 50, (62, 76, 104)), (112, 54, (46, 56, 90)), (120, 58, (56, 66, 90))):  # the four towers
        c.rect(x, top, 6, 107 - top, col)
        c.windows(x + 1, top + 2, 4, 104 - top, p=0.45)
    c.poly([(74, 107), (77.5, 78), (83, 78), (79.5, 107)], (80, 70, 90))  # the Gate of Europe, leaning
    c.poly([(94, 107), (90.5, 78), (85, 78), (88.5, 107)], (80, 70, 90))
    c.rect(4, 91, 26, 16, PALE)  # the Puerta de Alcala
    c.rect(12, 86, 10, 6, PALE)
    c.poly([(12, 86), (17, 82), (22, 86)], PALE)
    for x in (8, 13.6, 20.4, 26):
        c.rect(x - 1.8, 99, 3.6, 8, NEAR)
        c.dome(x, 99.2, 1.8, 2.6, NEAR)
    c.rect(36, 86, 34, 21, (150, 132, 100))  # the Cibeles Palace
    c.windows(38, 90, 30, 16, WARM, 0.45)
    c.rect(48, 68, 10, 20, (160, 142, 110))
    c.oval(53, 75, 2.4, 2.4, (255, 236, 170))
    c.spire(53, 68, 4, 9, PALE)
    for x in (38, 48, 58, 68):
        c.spire(x, 86 if x in (38, 68) else 69, 2.6, 9, PALE)


def lisbon(c):
    c.poly([(-2, 107), (-2, 98), (10, 86), (42, 85), (56, 98), (64, 107)], (26, 24, 28))  # the castle's hill
    c.rect(12, 78, 28, 8, STONE)
    for x in (12, 23, 34):
        c.rect(x, 73, 6, 12, STONE)
    for x in range(12, 40, 3):
        c.rect(x, 76.8 if x % 11 > 5 else 71.8, 1.5, 2, STONE)
    for x in range(0, 60, 4):
        c.rect(x, 98 - c.rng.randrange(6), 4, 14, (54, 40, 40))
    c.windows(0, 97, 60, 10, WARM, 0.3, 3)
    red = (180, 50, 34)  # the 25 April Bridge
    c.rect(50, 98, 80, 1.8, red)
    for x in (68, 106):
        for o in (-2, 1):
            c.rect(x + o, 62, 1.3, 45, red)
        for y in (62, 72, 82, 91):
            c.rect(x - 2, y, 4.2, 1.2, red)
    for a, b in ((30, 68), (68, 106), (106, 144)):
        pts = [(a + (b - a) * i / 20, 63 + 33 * (1 - (i / 10 - 1) ** 2)) for i in range(21)]
        pts = [p for p in pts if 50 < p[0] < 130]
        c.line(pts, red, 0.8)
        for x, y in pts[::3]:
            c.line([(x, y), (x, 98)], (90, 30, 24), 0.35)
    c.rect(117, 90, 4, 17, PALE)  # Cristo Rei
    c.rect(118, 82, 2, 9, (220, 216, 206))
    c.rect(114.6, 83, 9, 1.4, (220, 216, 206))


def berlin(c):
    c.far(5, 14)
    c.poly([(74, 107), (75.4, 70), (77.6, 70), (79, 107)], PALE)  # the TV Tower
    c.oval(76.5, 67, 5.6, 5.6, (150, 158, 176))
    c.windows(72, 67, 9, 1, (255, 230, 150), 0.9)
    c.line([(76.5, 62), (76.5, 42)], (220, 200, 200), 1)
    for y in (46, 52):
        c.dot(76, y, (255, 60, 40))
    c.rect(4, 87, 46, 6, (176, 146, 86))  # the Brandenburg Gate
    c.rect(14, 83, 26, 5, (176, 146, 86))
    for x in (5, 13, 21, 30, 38, 46):
        c.rect(x, 92, 3, 15, (176, 146, 86))
    c.poly([(22, 83), (23, 78), (27, 76), (31, 78), (32, 83)], GREEN)
    c.line([(27, 78), (27, 72)], GREEN, 1)
    c.rect(90, 92, 36, 15, STONE)  # the Reichstag
    for x in (90, 121):
        c.rect(x, 86, 5, 8, STONE)
    c.poly([(101, 92), (108, 87), (115, 92)], PALE)
    c.dome(108, 88, 7, 11, (90, 130, 160))
    for x in (-4, 0, 4):
        c.line([(108 + x, 88), (108 + x * 0.4, 77.5)], (170, 200, 220), 0.4)
    c.windows(92, 96, 32, 9, WARM, 0.45, 3)


def amsterdam(c):
    c.far(3, 9)
    c.rect(56, 82, 9, 25, (130, 70, 50))  # the Westerkerk
    c.rect(57.5, 72, 6, 11, PALE)
    c.oval(60.5, 77, 2.2, 2.2, (255, 236, 170))
    c.rect(58.6, 65, 3.8, 8, PALE)
    c.dome(60.5, 65, 2.4, 4, (60, 90, 190))
    c.spire(60.5, 62, 1.2, 7, WARM)
    cols = ((112, 50, 40), (62, 70, 62), (134, 88, 54), (74, 48, 62), (120, 60, 44), (56, 62, 84))
    for i, (x, w, h) in enumerate(((2, 9, 24), (11, 8, 28), (19, 9, 23), (28, 8, 29), (36, 9, 25), (45, 8, 27),
                                   (67, 9, 26), (76, 8, 23), (84, 8, 28))):  # canal houses
        col, top = cols[i % 6], 107 - h
        c.rect(x, top, w, h, col)
        if i % 3 == 0:
            for s in range(3):
                c.rect(x + 1.4 * (s + 0.6), top - 2 * (s + 1), w - 2.8 * (s + 0.6), 2.4, col)
        elif i % 3 == 1:
            c.dome(x + w / 2, top, w * 0.42, 5, col)
            c.spire(x + w / 2, top - 4, 2, 2.4, PALE)
        else:
            c.spire(x + w / 2, top, w, 6, col)
        for yy in range(int(top) + 3, 105, 5):
            for xx in (x + 2, x + w - 3):
                for k in (0, 1):
                    c.dot(xx, yy + k, (230, 180, 90) if c.rng.random() < 0.65 else (24, 22, 26))
    c.poly([(105, 107), (107.5, 80), (114.5, 80), (117, 107)], (90, 66, 46))  # a windmill
    c.dome(111, 80, 4.4, 5, (70, 50, 38))
    c.rect(102, 93, 18, 1.4, PALE)
    for a in (35, 125, 215, 305):
        t = math.radians(a)
        c.line([(111, 77), (111 + 20 * math.cos(t), 77 + 20 * math.sin(t))], (190, 176, 150), 0.8)
        u = t + 0.13
        c.line([(111 + 6 * math.cos(u), 77 + 6 * math.sin(u)), (111 + 19 * math.cos(u), 77 + 19 * math.sin(u))], (130, 116, 96), 1.6)


def rome(c):
    c.far(3, 10)
    stone = (170, 122, 66)
    c.poly([(4, 107), (4, 74), (30, 72), (44, 80), (48, 88), (58, 90), (58, 107)], stone)  # the Colosseum
    for y, h in ((78, 5), (87, 6), (97, 7)):
        for x in range(7, 56, 5):
            if y > 80 or x < 40:
                if y > 86 or x < 46:
                    c.rect(x, y + 1.5, 2.6, h - 1.5, (40, 26, 16))
                    c.dome(x + 1.3, y + 1.6, 1.3, 1.6, (40, 26, 16))
    c.rect(72, 92, 46, 15, PALE)  # St Peter's
    c.windows(74, 96, 42, 9, WARM, 0.45, 3)
    c.poly([(86, 92), (95, 88), (104, 92)], PALE)
    c.rect(85, 78, 20, 12, PALE)
    for x in range(86, 105, 3):
        c.rect(x, 80, 1, 8, DIM)
    c.dome(95, 78, 10, 15, (120, 134, 146))
    for x in (-5, 0, 5):
        c.line([(95 + x, 78), (95 + x * 0.3, 63.5)], (180, 186, 190), 0.4)
    c.rect(93.4, 59, 3.2, 5, PALE)
    c.spire(95, 59, 2, 6, WARM)
    for x in (77, 113):
        c.dome(x, 92, 3.6, 6, (120, 134, 146))
    for x in (64, 124):  # umbrella pines
        c.line([(x, 107), (x, 88)], (70, 50, 36), 1)
        c.oval(x, 87, 5.6, 2.8, (28, 56, 36))


def athens(c):
    c.poly([(50, 107), (66, 88), (76, 78), (84, 88), (96, 100), (130, 107)], (18, 20, 28))  # Lycabettus
    c.rect(74, 75, 4, 4, PALE)
    c.poly([(-2, 107), (2, 92), (6, 88), (58, 87), (66, 94), (72, 107)], (74, 56, 38))  # the Acropolis
    marble = (200, 168, 110)
    c.rect(10, 84, 42, 3.4, marble)  # the Parthenon
    for x in range(11, 51, 4):
        c.rect(x, 71, 2, 14, marble)
    c.rect(10, 67.6, 42, 3.6, marble)
    c.poly([(9, 68), (31, 60), (53, 68)], marble)
    c.poly([(15, 67), (31, 61.5), (47, 67)], (120, 92, 56))
    c.far(2, 7)
    for x in (92, 97, 102, 107, 112):  # the Temple of Zeus
        c.rect(x, 82, 2.4, 25, marble)
        c.rect(x - 0.6, 81, 3.6, 1.6, marble)
    c.rect(91, 78.6, 25, 2.6, marble)
    c.rect(122, 86, 2.4, 21, marble)


def istanbul(c):
    c.far(3, 8)
    grey, pale = (112, 112, 128), (150, 146, 150)
    for x, top in ((10, 62), (22, 56), (66, 56), (78, 62)):  # the Blue Mosque's minarets
        c.rect(x - 1.2, top, 2.4, 107 - top, pale)
        for y in (top + 8, top + 18):
            c.rect(x - 2.2, y, 4.4, 1.3, WARM)
        c.spire(x, top, 2.8, 9, STEEL)
    c.rect(18, 94, 52, 13, grey)
    c.windows(20, 97, 48, 9, WARM, 0.45, 3)
    for x, y, r in ((44, 82, 11), (30, 92, 7), (58, 92, 7), (22, 96, 4), (66, 96, 4), (44, 95, 9)):
        c.dome(x, y, r, r * 0.8, (grey, pale)[y > 90])
    c.rect(33, 82, 22, 12, grey)
    c.windows(34, 83, 20, 2, (255, 220, 140), 0.7)
    c.spire(44, 74, 1, 5, WARM)
    c.rect(90, 76, 9, 31, STONE)  # the Galata Tower
    c.rect(89, 80, 11, 1.6, PALE)
    c.spire(94.5, 76, 11, 14, STEEL)
    c.windows(91, 83, 7, 22, WARM, 0.35, 3)
    for x in (108, 146):  # the Bosphorus Bridge
        c.rect(x - 1, 66, 2.2, 41, (150, 60, 90))
    pts = [(108 + i * 2, 67 + 29 * (1 - (i * 2 / 19 - 1) ** 2)) for i in range(12)]
    c.line(pts, (190, 60, 110), 0.8)
    c.line([(108, 67), (100, 98)], (190, 60, 110), 0.7)
    c.rect(100, 97.5, 30, 1.6, (150, 60, 90))


def moscow(c):
    c.far(5, 14)
    for x, w, h in ((110, 7, 44), (118, 9, 36)):  # Moscow City
        c.rect(x, 107 - h, w, h, (44, 58, 90))
        c.windows(x + 1, 109 - h, w - 2, h - 2, p=0.5)
    red = (124, 44, 32)
    c.rect(-2, 94, 62, 13, red)  # the Kremlin
    for x in range(-2, 60, 3):
        c.rect(x, 92, 1.7, 2.4, red)
    c.rect(16, 76, 10, 31, red)  # the Spasskaya Tower
    c.oval(21, 81, 3, 3, (255, 236, 170))
    c.rect(18, 68, 6, 9, red)
    c.spire(21, 68, 6, 14, GREEN)
    c.dot(21, 53, (255, 50, 40))
    c.dot(20, 54, (255, 50, 40))
    c.dot(22, 54, (255, 50, 40))
    c.dot(21, 54, (255, 50, 40))
    c.rect(44, 84, 7, 23, red)
    c.spire(47.5, 84, 7, 13, GREEN)

    def onion(x, y, r, col, col2):
        c.poly([(x - r * 0.6, y), (x - r, y - r * 0.7), (x - r * 0.8, y - r * 1.3), (x, y - r * 2.5),
                (x + r * 0.8, y - r * 1.3), (x + r, y - r * 0.7), (x + r * 0.6, y)], col)
        c.line([(x - r * 0.4, y - 0.4), (x - r * 0.2, y - r * 1.7)], col2, 0.8)
        c.line([(x + r * 0.45, y - 0.4), (x + r * 0.2, y - r * 1.7)], col2, 0.8)
        c.line([(x, y - r * 2.4), (x, y - r * 2.4 - 3)], (240, 200, 90), 0.6)

    brick = (150, 66, 46)
    c.rect(66, 96, 38, 11, brick)  # St Basil's
    for x, top, r, a, b in ((70, 86, 4, (50, 120, 70), (220, 180, 60)), (100, 86, 4, (60, 90, 190), (220, 220, 230)),
                            (77, 79, 4.4, (190, 50, 50), (230, 230, 220)), (93, 79, 4.4, (40, 130, 110), (230, 190, 60))):
        c.rect(x - r * 0.62, top, r * 1.24, 107 - top, brick)
        c.rect(x - r * 0.62, top + 3, r * 1.24, 1, PALE)
        onion(x, top, r, a, b)
    c.poly([(79.6, 98), (84, 66), (86, 66), (90.4, 98)], (170, 84, 58))
    onion(85, 66, 2.6, (220, 170, 60), (250, 220, 120))


def cape_town(c):
    rock = (46, 44, 60)
    c.poly([(-2, 107), (-2, 98), (6, 84), (12, 74), (15, 82), (20, 88), (26, 72), (28, 66), (92, 65), (95, 72), (100, 84),
            (108, 78), (113, 82), (122, 94), (130, 98), (130, 107)], rock)  # Devil's Peak, Table Mountain, Lion's Head
    c.poly([(28, 66), (92, 65), (94, 69.5), (80, 68.5), (70, 71), (58, 69), (46, 71.5), (34, 69), (27, 70.5)], (120, 124, 146))  # its cloth of cloud
    for x in range(32, 92, 7):
        c.line([(x, 73), (x + c.rng.randrange(-2, 3), 90)], (34, 32, 46), 1)
    c.far(3, 10)
    blocks(c, (36, 7, 22), (45, 8, 28), (55, 7, 24), (64, 8, 20))
    c.oval(105, 103, 19, 6, (170, 176, 196))  # the stadium
    c.rect(86, 103, 38, 4, (120, 126, 150))
    c.windows(88, 102, 34, 4, (220, 226, 240), 0.4)
    c.rect(12, 93, 5, 14, (150, 60, 44))  # the Clock Tower
    c.spire(14.5, 93, 6, 6, (150, 60, 44))
    c.dot(14, 96, (255, 236, 170))


def singapore(c):
    c.far(8, 20)
    blocks(c, (2, 8, 36), (11, 8, 44), (20, 8, 32), (29, 7, 40))
    for x in (48, 64, 80):  # Marina Bay Sands
        c.poly([(x, 107), (x + 2.6, 68), (x + 8.4, 68), (x + 11, 107)], (70, 82, 110))
        c.poly([(x + 3.6, 107), (x + 5.5, 82), (x + 7.4, 107)], (20, 22, 38))
        c.windows(x + 2, 70, 7, 36, (220, 190, 120), 0.4)
    c.poly([(43, 65), (47, 68.6), (92, 68.6), (100, 64), (92, 63.4), (47, 63.4)], (176, 180, 200))
    c.windows(47, 64, 46, 1, (150, 220, 140), 0.6)
    for a in range(-4, 5):  # the ArtScience lotus
        t = math.radians(90 + a * 19)
        c.poly([(103, 107), (103 + 11 * math.cos(t) - 1.8, 107 - 13 * math.sin(t)), (103 + 13 * math.cos(t) + 1.2, 107 - 15 * math.sin(t))],
               ((190, 180, 200), (140, 130, 160))[a & 1])
    for x, top in ((117, 78), (125, 84)):  # supertrees
        c.poly([(x - 1.6, 107), (x - 1, top), (x + 1, top), (x + 1.6, 107)], (150, 60, 170))
        for a in range(-3, 4):
            c.line([(x, top + 5), (x + a * 2.2, top - 3)], (190, 80, 210), 0.6)
        c.line([(x - 7, top - 3), (x + 7, top - 3)], (230, 120, 240), 0.8)


def auckland(c):
    c.poly([(64, 107), (84, 97), (98, 91), (103, 92), (108, 90), (120, 97), (130, 101), (130, 107)], (24, 32, 34))  # Rangitoto
    c.far(5, 16)
    blocks(c, (2, 9, 28), (14, 8, 22), (24, 8, 32), (52, 9, 34), (63, 8, 26))
    c.poly([(40, 107), (41.4, 68), (44.6, 68), (46, 107)], PALE)  # the Sky Tower
    for s in (-1, 1):
        c.line([(43 + s * 6, 107), (43 + s * 1.6, 92)], PALE, 1)
    c.poly([(38, 63), (40, 60), (46, 60), (48, 63), (46, 68), (40, 68)], (60, 120, 200))
    c.rect(37.6, 62.4, 10.8, 1.5, (220, 226, 240))
    c.rect(42, 52, 2, 9, PALE)
    c.line([(43, 52), (43, 40)], PALE, 0.8)
    c.dot(43, 40, (255, 60, 40))
    steel = (124, 134, 158)  # the Harbour Bridge
    c.line([(72, 103), (84, 98), (100, 95), (116, 98), (130, 103)], steel, 1.5)
    c.arch(100, 97, 17, 14, steel, 1.2)
    for i in range(-3, 4):
        x = i * 4.6
        c.line([(100 + x, 97 - 14 * math.sqrt(1 - (x / 17) ** 2)), (100 + x, 97)], (84, 92, 116), 0.5)
    for x, h in ((76, 13), (124, 11)):  # sails
        c.poly([(x, 106), (x, 106 - h), (x + 6, 106)], (200, 204, 214))
        c.poly([(x - 1, 105), (x - 1, 108 - h), (x - 4, 105)], (150, 156, 176))


def city(c):
    c.far(18, 34)
    x = -2
    while x < 130:
        w, h = c.rng.randrange(7, 14), c.rng.randrange(8, 32)
        c.rect(x, 107 - h, w, h, NEAR)
        c.windows(x + 2, 110 - h, w - 3, h - 2, p=0.22, dx=3)
        x += w


CITIES = [city, london, edinburgh, glasgow, cardiff, belfast, dublin, new_york, washington, chicago, denver,
          las_vegas, san_francisco, seattle, honolulu, toronto, montreal, vancouver, sydney, melbourne, brisbane,
          auckland, barcelona, madrid, lisbon, paris, amsterdam, berlin, rome, athens, istanbul, moscow, cairo,
          cape_town, dubai, agra, singapore, shanghai, tokyo, mexico_city, rio]
packs, pics = [], []
for draw in CITIES:
    c = City(draw.__name__)
    draw(c)
    pic, mask = c.finish()
    q = pic.quantize(256, dither=Image.Dither.NONE)
    pal = q.getpalette()
    pal += [0] * (768 - len(pal))
    raw = b"".join(struct.pack("<BBBB", *pal[i * 3:i * 3 + 3], 255) for i in range(256)) + q.tobytes() + mask.tobytes()
    assert len(raw) == 33792
    packs.append((draw.__name__, zlib.compress(raw, 9)))
    pics.append(q.convert("RGB"))
out = bytes([len(packs)]) + b"".join(n.ljust(16).encode() + struct.pack("<I", len(z)) for n, z in packs)
out += b"".join(z for _n, z in packs)
(HERE / "new_year_countdown" / "cities.bin").write_bytes(out)
print("cities.bin: %d cities, %d bytes" % (len(packs), len(out)))
if len(sys.argv) > 1:
    sheet = Image.new("RGB", (6 * 132, -(-len(pics) // 6) * 84))
    for i, p in enumerate(pics):
        sheet.paste(p.crop((0, 40, 128, 120)), (i % 6 * 132, i // 6 * 84))
    sheet.resize((sheet.width * 2, sheet.height * 2), 0).save(sys.argv[1])
