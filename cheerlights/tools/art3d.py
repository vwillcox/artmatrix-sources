"""What the 3D scenes' art steps share (tools/art_<scene>.py): turning Blender renders from
art3d/<scene> (made by tools/<scene>3d.py, see kit3d.py) into the board's files.

    backdrop(name, pic, light, png)    cheerlights/<name>.bin: palette, indexes, light plane
    linear(img, gain)                  a light render as a light plane (see below)
    sprite(ids, colour, ...)           one object's (cover, shade) sprite from the id pass
    write_data(name, doc, **values)    cheerlights/<name>art.py: small constants
    write_bin(name, *buffers)          cheerlights/<name>_data.bin: big tables, one after another

Light planes: the renders are stored as sRGB, which makes a dim glow look bright all over.
linear() turns them back into linear light, so a lamp's glow stays close round the lamp,
as it does for real. The board adds light x colour to the picture.
"""
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_art  # noqa: E402

OUT = make_art.OUT
ART3D = os.path.join(HERE, "..", "art3d")


def path(scene, name):
    return os.path.join(ART3D, scene, name)


def load(scene, name, mode=None):
    im = Image.open(path(scene, name + ".png"))
    return im.convert(mode) if mode else im


def info(scene, name):
    with open(path(scene, name + ".json")) as f:
        return json.load(f)


def over(back, front):
    # front (RGBA, any size) over back (RGB or RGBA of the same size), as RGB
    out = back.convert("RGBA")
    out.alpha_composite(front.convert("RGBA"))
    return out.convert("RGB")


def shrink(img):
    # to 128 x 128, averaging (renders are 2 or 4x)
    return img.resize((128, 128), Image.BOX)


def linear(img, gain=2.0):
    # a light render (L, any size) as a 128 x 128 light plane in linear light
    return shrink(img.convert("L")).point(lambda v: min(255, int(255 * gain * (v / 255.0) ** 2.2)))


def backdrop(name, pic, light, png=None):
    # pic RGB and light L, both 128 x 128
    class A:
        pass

    a = A()
    a.png = png
    make_art.save(name, pic, light, a)


def sprite(ids, colour, base=None, glow=None, tol=3, glow_weight=0.55):
    # the pixels of ids (an id render, any size k x 128) that are colour, as a sprite for
    # kern.paint: (x, y, w, h, bytes) with two bytes a board pixel, cover 0..255 and shade
    # (0..191 the colour darkened, 192..255 lifted to white). Shade comes from base (the
    # picture's brightness there) plus glow (the light render's) and is scaled so most of
    # it shows the full colour. None if the object doesn't show.
    R = ids.width
    k = R // 128
    ip = ids.convert("RGB").load()
    bp = base.convert("RGB").load() if base else None
    gp = glow.convert("L").load() if glow else None
    cells = {}
    for y in range(R):
        for x in range(R):
            q = ip[x, y]
            if abs(q[0] - colour[0]) <= tol and abs(q[1] - colour[1]) <= tol and abs(q[2] - colour[2]) <= tol:
                lum = 1.0
                if bp:
                    r, g, b = bp[x, y]
                    lum = (0.3 * r + 0.59 * g + 0.11 * b) / 255
                if gp:
                    lum += glow_weight * gp[x, y] / 255
                cell = cells.setdefault((x // k, y // k), [0, 0.0])
                cell[0] += 1
                cell[1] += lum
    if not cells:
        return None
    lums = sorted(v[1] / v[0] for v in cells.values())
    ref = max(0.05, lums[len(lums) * 7 // 10])
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    x0, y0 = min(xs), min(ys)
    w, h = max(xs) - x0 + 1, max(ys) - y0 + 1
    out = bytearray(w * h * 2)
    for (cx, cy), (n, total) in cells.items():
        i = ((cy - y0) * w + (cx - x0)) * 2
        out[i] = min(255, n * 255 // (k * k))
        v = total / n / ref
        out[i + 1] = int(191 * v) if v < 1.0 else min(255, 192 + int((v - 1.0) * 160))
    return (x0, y0, w, h, bytes(out))


def write_data(name, doc, **values):
    # cheerlights/<name>art.py; values are ints, tuples, bytes
    with open(os.path.join(OUT, name + "art.py"), "w") as f:
        f.write("# Made by tools/art_%s.py from the renders of tools/%s3d.py. Don't edit.\n" % (name, name))
        for line in doc.strip().splitlines():
            f.write("# " + line + "\n")
        f.write("\n")
        for k, v in values.items():
            f.write("%s = %r\n" % (k, v))


def write_bin(name, *buffers):
    with open(os.path.join(OUT, name + "_data.bin"), "wb") as f:
        for b in buffers:
            f.write(bytes(b))
    return sum(len(b) for b in buffers)
