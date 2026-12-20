"""Turns the Blender renders in art3d/out (tools/scene3d.py) into the plugin's one art file,
gingerbread_clock/art.bin, and a preview sheet art3d/sheet.png:

    python3 tools/pack.py

art.bin holds three parts, one after another, found from a small header:
    b"GBC1", then three (offset, length) pairs as little-endian uint32: the background
    (128x128 JPEG, for screen.load_into), the sprite sheet (palette PNG with alpha, for image.load) and
    the sheet's map (JSON: name -> [x, y, w, h, anchor x, anchor y]).
Sprites are scaled down with premultiplied alpha, so their edges don't pick up a dark fringe.
"""
import io
import json
import os
import struct

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SRC = os.path.join(ROOT, "art3d", "out")
anchors = json.load(open(os.path.join(SRC, "anchors.json")))


def shrink(img, factor):
    # premultiplied box filter
    img = img.convert("RGBA")
    pre = Image.alpha_composite(Image.new("RGBA", img.size, (0, 0, 0, 0)), img)
    r, g, b, a = pre.split()
    a_ = a.point(lambda v: v)
    rgb = Image.merge("RGB", (r, g, b))
    black = Image.new("RGB", img.size)
    rgb_pre = Image.composite(rgb, black, a_)
    w, h = img.size[0] // factor, img.size[1] // factor
    small_rgb = rgb_pre.reduce(factor)
    small_a = a.reduce(factor)
    out = Image.new("RGBA", (w, h))
    px_rgb, px_a = small_rgb.load(), small_a.load()
    px = out.load()
    for y in range(h):
        for x in range(w):
            al = px_a[x, y]
            if al == 0:
                px[x, y] = (0, 0, 0, 0)
            else:
                c = px_rgb[x, y]
                px[x, y] = tuple(min(255, v * 255 // al) for v in c) + (al,)
    return out


def crop(img, keep=6, box=None):
    # trims clear margins; returns the picture and where its corner was
    if box is None:
        box = img.getchannel("A").point(lambda v: 255 if v > keep else 0).getbbox()
    return img.crop(box), box[:2]


sprites = {}  # name -> (image, anchor x, anchor y)

bead = shrink(Image.open(os.path.join(SRC, "bead.png")), 12)
# the beads overlap a pixel apart, so their shadows pile up: the shadow (the dark, clear
# part) is kept faint
bp = bead.load()
for y in range(bead.size[1]):
    for x in range(bead.size[0]):
        r, g, b_, a = bp[x, y]
        if a and g < 110:
            bp[x, y] = (r, g, b_, int(a * (0.25 + 0.75 * g / 110) * 0.45))
sprites["bead"] = (bead, 3, 3)

bag = shrink(Image.open(os.path.join(SRC, "bag.png")), 8)
bag, (ox, oy) = crop(bag)
tx, ty = anchors["bag_tip"]
sprites["bag"] = (bag, round(tx - ox), round(ty - oy))

knife = shrink(Image.open(os.path.join(SRC, "knife.png")), 6)
knife, (ox, oy) = crop(knife)
kx, ky = anchors["knife_end"]
sprites["knife"] = (knife, round(kx - ox), round(ky - oy))

# frames 0-2 run (1 is also the fourth step), the last one cheers: man3 is the render man4
men = [shrink(Image.open(os.path.join(SRC, "man%d.png" % k)), 8) for k in (0, 1, 2, 4)]
box = None
for m in men:
    b = m.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox()
    box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
for k, m in enumerate(men):  # noqa: B007
    c, (ox, oy) = crop(m, box=box)
    # anchor: the middle of the picture's bottom edge in the render (world 0, -18)
    sprites["man%d" % k] = (c, 16 - ox, 36 - oy)

# sprinkles: little shaded rods, six colours, four ways round, 3x3 each
COLS = [(255, 70, 120), (255, 215, 40), (60, 140, 255), (70, 215, 90), (255, 130, 30), (245, 245, 245)]
WAYS = [((0, 1), (1, 1), (2, 1)), ((1, 0), (1, 1), (1, 2)), ((0, 0), (1, 1), (2, 2)), ((2, 0), (1, 1), (0, 2))]
for ci, (r, g, b) in enumerate(COLS):
    for wi, cells in enumerate(WAYS):
        s = Image.new("RGBA", (3, 3), (0, 0, 0, 0))
        for n, (x, y) in enumerate(cells):
            k = (1.0, 0.85, 0.6)[n]
            s.putpixel((x, y), (int(r * k), int(g * k), int(b * k), 255 if n == 1 else 235))
        sprites["s%d%d" % (ci, wi)] = (s, 1, 1)

# shelf packing, tallest first
order = sorted(sprites, key=lambda n: -sprites[n][0].size[1])
W = 128
x = y = shelf = 0
spots = {}
for name in order:
    img = sprites[name][0]
    w, h = img.size
    if x + w > W:
        x, y, shelf = 0, y + shelf + 1, 0
    spots[name] = (x, y)
    x += w + 1
    shelf = max(shelf, h)
H = y + shelf
sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
atlas = {}
for name, (img, ax, ay) in sprites.items():
    sx, sy = spots[name]
    sheet.paste(img, (sx, sy))
    atlas[name] = [sx, sy, img.size[0], img.size[1], ax, ay]

png = io.BytesIO()
# 128 colours with their alpha: a palette PNG, a quarter the size of RGBA
sheet.quantize(128, method=Image.Quantize.FASTOCTREE).save(png, "PNG", optimize=True)
png = png.getvalue()

bg = Image.open(os.path.join(SRC, "bg.png")).convert("RGB").resize((128, 128), Image.LANCZOS)
bg.save(os.path.join(ROOT, "art3d", "bg128.png"))
jpg = io.BytesIO()
bg.save(jpg, "JPEG", quality=85, subsampling=0, optimize=True)
jpg = jpg.getvalue()

meta = json.dumps(atlas, separators=(",", ":")).encode()
head = 4 + 3 * 8
parts = [jpg, png, meta]
out = bytearray(b"GBC1")
at = head
for p in parts:
    out += struct.pack("<II", at, len(p))
    at += len(p)
for p in parts:
    out += p
open(os.path.join(ROOT, "gingerbread_clock", "art.bin"), "wb").write(out)
print("art.bin %d bytes: jpeg %d, png %d (%dx%d), map %d" % (len(out), len(jpg), len(png), W, H, len(meta)))
print({k: v for k, v in atlas.items() if not k.startswith("s")})

# preview: the sheet 4x on biscuit brown
prev = Image.new("RGBA", (W * 4, H * 4), (150, 90, 45, 255))
prev.alpha_composite(Image.open(io.BytesIO(png)).convert("RGBA").resize((W * 4, H * 4), Image.NEAREST))
prev.convert("RGB").save(os.path.join(ROOT, "art3d", "sheet.png"))
