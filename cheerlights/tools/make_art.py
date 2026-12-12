"""Draws the backdrops for CheerLights Scenes on this computer and writes them into the
plugin folder: <scene>.bin (palette, indexes, light plane; see common.py) for each
scene, and artdata.py with where the lights, baubles and presents go.

    uv run --with pillow python tools/make_art.py [--png previews/art]

Each backdrop is drawn twice at 4x and shrunk, for smooth edges: once as its picture and
once as its light plane, white where the CheerLights colour shows through (windows, the
star, snow catching the light). Stars are put in afterwards, a pixel each.

The tree is the exception: it is built and rendered in 3D by tools/tree3d.py in Blender,
into art3d/tree, and this puts those renders together. Run that first if they change:

    blender -b -P tools/tree3d.py -- art3d/tree
"""
import argparse
import math
import os
import random
import struct

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "cheerlights")
S = 4  # drawn at 4x
N = 128 * S


def canvas():
    return Image.new("RGB", (N, N)), Image.new("L", (N, N), 0)


def shrink(img):
    return img.resize((128, 128), Image.BOX)


def gradient(img, y0, y1, c0, c1):
    d = ImageDraw.Draw(img)
    for y in range(y0 * S, y1 * S):
        t = (y - y0 * S) / max(1, (y1 - y0) * S - 1)
        d.line([(0, y), (N, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c0, c1)))


def P(pts):
    return [(x * S, y * S) for x, y in pts]


def stars(pic, rng, count, ymax, avoid=None):
    px = pic.load()
    for _ in range(count):
        x, y = rng.randrange(128), rng.randrange(ymax)
        if avoid and avoid(x, y):
            continue
        v = rng.choice((70, 90, 110, 140, 190))
        base = px[x, y]
        px[x, y] = tuple(min(255, c + v) for c in base)


def save(name, pic, light, args):
    pal_img = pic.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = pal_img.getpalette()[:768]
    pal += [0] * (768 - len(pal))
    words = b"".join(struct.pack("<I", pal[i * 3] | pal[i * 3 + 1] << 8 | pal[i * 3 + 2] << 16 | 0xFF000000) for i in range(256))
    data = words + pal_img.tobytes() + light.tobytes()
    assert len(data) == 1024 + 16384 * 2
    with open(os.path.join(OUT, name + ".bin"), "wb") as f:
        f.write(data)
    if args.png:
        os.makedirs(args.png, exist_ok=True)
        pal_img.convert("RGB").save(os.path.join(args.png, name + ".png"))
        light.save(os.path.join(args.png, name + "_light.png"))
        # the backdrop in red, as the board composes it
        lit = Image.new("RGB", (128, 128))
        a, b, L = pal_img.convert("RGB").load(), lit.load(), light.load()
        for y in range(128):
            for x in range(128):
                r, g, bb = a[x, y]
                b[x, y] = (min(255, r + L[x, y] * 255 // 256), g, bb)
        lit.save(os.path.join(args.png, name + "_red.png"))


# --- snow: a village on a winter night ----------------------------------------------------

def house(d, dl, x, base, w, h, roof, rng, windows=2):
    # walls, a snowy pitched roof, lit windows and a door; x is the left edge, base the ground
    top = base - h
    d.rectangle(P([(x, top), (x + w, base)]), fill=(30, 26, 38))
    over = 2
    peak = top - roof
    d.polygon(P([(x - over, top + 1), (x + w / 2, peak), (x + w + over, top + 1)]), fill=(24, 22, 32))
    # snow lies thick on the roof
    d.polygon(P([(x - over - 0.5, top + 1), (x + w / 2, peak - 1.5), (x + w + over + 0.5, top + 1),
                 (x + w + over - 1, top + 2.5), (x + w / 2, peak + 1.5), (x - over + 1, top + 2.5)]), fill=(78, 84, 110))
    dl.polygon(P([(x - over - 0.5, top + 1), (x + w / 2, peak - 1.5), (x + w + over + 0.5, top + 1),
                  (x + w + over - 1, top + 2.5), (x + w / 2, peak + 1.5), (x - over + 1, top + 2.5)]), fill=70)
    # a chimney with a cap of snow
    cx = x + w * 0.72
    d.rectangle(P([(cx, peak + roof * 0.25), (cx + 3, top - roof * 0.2)]), fill=(26, 22, 30))
    d.rectangle(P([(cx - 0.5, peak + roof * 0.25 - 1), (cx + 3.5, peak + roof * 0.25)]), fill=(80, 86, 112))
    # windows glow in the colour, and light the wall around them
    ww, wh = 4, 5
    gap = (w - windows * ww) / (windows + 1)
    for i in range(windows):
        wx = x + gap + i * (ww + gap)
        wy = top + 3
        dl.ellipse(P([(wx - 4, wy - 4), (wx + ww + 4, wy + wh + 4)]), fill=36)
        d.rectangle(P([(wx, wy), (wx + ww, wy + wh)]), fill=(14, 10, 14))
        dl.rectangle(P([(wx, wy), (wx + ww, wy + wh)]), fill=235)
        # glazing bars
        d.line(P([(wx + ww / 2, wy), (wx + ww / 2, wy + wh)]), fill=(20, 16, 22), width=2)
        dl.line(P([(wx + ww / 2, wy), (wx + ww / 2, wy + wh)]), fill=90, width=2)
        # snow on the sill
        d.rectangle(P([(wx - 0.5, wy + wh), (wx + ww + 0.5, wy + wh + 1)]), fill=(84, 90, 116))
    # the door
    dx = x + w / 2 - 2
    if windows == 1:
        dx = x + w - 6
    d.rectangle(P([(dx, base - 7), (dx + 4, base)]), fill=(20, 14, 16))
    dl.rectangle(P([(dx + 1, base - 6), (dx + 3, base - 1)]), fill=60)


def pine(d, dl, x, base, h, w):
    # three tiers, snow along each tier's edge
    d.rectangle(P([(x - 1, base - 3), (x + 1, base)]), fill=(22, 16, 14))
    for i in range(3):
        t0 = base - 2 - i * h / 3.4
        t1 = t0 - h / 2.1
        hw = w / 2 * (1 - i * 0.22)
        d.polygon(P([(x - hw, t0), (x, t1), (x + hw, t0)]), fill=(12, 30, 28))
        d.polygon(P([(x - hw, t0), (x - hw * 0.4, t0 - 1.4), (x + hw * 0.4, t0 - 1.4), (x + hw, t0), (x, t0 - 0.6)]), fill=(70, 78, 102))
        dl.polygon(P([(x - hw, t0), (x - hw * 0.4, t0 - 1.4), (x + hw * 0.4, t0 - 1.4), (x + hw, t0), (x, t0 - 0.6)]), fill=60)
        d.line(P([(x, t1), (x - hw * 0.5, t1 + h / 4)]), fill=(64, 72, 96), width=3)


def snow_scene(args):
    rng = random.Random(7)
    pic, light = canvas()
    d, dl = ImageDraw.Draw(pic), ImageDraw.Draw(light)
    gradient(pic, 0, 128, (3, 5, 18), (26, 32, 64))
    # a pale moon with a soft halo
    halo = Image.new("L", (N, N), 0)
    ImageDraw.Draw(halo).ellipse(P([(86, 6), (118, 38)]), fill=40)
    halo = halo.filter(ImageFilter.GaussianBlur(10 * S))
    pic.paste((90, 96, 130), (0, 0), halo)
    moon = Image.new("L", (N, N), 0)
    md = ImageDraw.Draw(moon)
    md.ellipse(P([(97, 17), (107, 27)]), fill=255)
    md.ellipse(P([(100, 15), (110, 25)]), fill=0)
    pic.paste((196, 200, 214), (0, 0), moon)
    # far hills under snow
    pts = [(0, 128), (0, 86)]
    for x in range(0, 129, 4):
        pts.append((x, 84 + 4 * math.sin(x / 15.0) + 2 * math.sin(x / 6.3 + 1)))
    pts.append((128, 128))
    d.polygon(P(pts), fill=(44, 52, 82))
    dl.polygon(P(pts), fill=14)
    pts = [(0, 128), (0, 96)]
    for x in range(0, 129, 4):
        pts.append((x, 94 + 3 * math.sin(x / 22.0 + 2) + 1.5 * math.sin(x / 7.0)))
    pts.append((128, 128))
    d.polygon(P(pts), fill=(56, 64, 94))
    dl.polygon(P(pts), fill=24)
    # the village
    pine(d, dl, 9, 99, 22, 14)
    house(d, dl, 18, 100, 22, 15, 9, rng, 2)
    pine(d, dl, 47, 97, 16, 10)
    house(d, dl, 54, 99, 16, 12, 8, rng, 1)
    house(d, dl, 75, 101, 26, 17, 10, rng, 2)
    pine(d, dl, 108, 100, 26, 16)
    pine(d, dl, 120, 98, 18, 11)
    # the snowfield in front, catching the colour
    pts = [(0, 128), (0, 101)]
    for x in range(0, 129, 4):
        pts.append((x, 101 + 1.2 * math.sin(x / 9.0)))
    pts.append((128, 128))
    d.polygon(P(pts), fill=(66, 74, 104))
    dl.polygon(P(pts), fill=40)
    pic, light = shrink(pic), shrink(light)
    # the field brightens towards the front
    px, L = pic.load(), light.load()
    for y in range(102, 128):
        for x in range(128):
            r, g, b = px[x, y]
            k = (y - 102) * 0.6
            px[x, y] = (int(r + k), int(g + k), int(b + k * 1.2))
            L[x, y] = min(255, L[x, y] + (y - 102) // 2)
    stars(pic, rng, 60, 82, avoid=lambda x, y: 92 <= x <= 112 and 12 <= y <= 32)
    save("snow", pic, light, args)


# --- lights: strings of bulbs across a garden at night ------------------------------------

STRINGS = (14, 40, 66, 92)  # where each string hangs from its hooks
SAG = 9
HOOKS = (-2, 64, 130)
BULB_STEP = 9


def wire_y(x, y0):
    # a swag between hooks: a shallow catenary, close enough to a parabola at this sag
    for a, b in zip(HOOKS, HOOKS[1:]):
        if a <= x <= b:
            t = (x - a) / (b - a)
            return y0 + SAG * 4 * t * (1 - t)
    return y0


def bulb_sprite():
    # the glass of one bulb, 5 x 7: (cover, shade) pairs, a teardrop with a hot middle
    w, h = 5, 7
    big = Image.new("L", (w * 8, h * 8), 0)
    d = ImageDraw.Draw(big)
    d.ellipse([(0, 8), (w * 8 - 1, h * 8 - 1)], fill=255)
    d.polygon([(4, 24), (20, 0), (w * 8 - 5, 24)], fill=255)
    d.rectangle([(10, 0), (w * 8 - 11, 20)], fill=255)
    cover = big.resize((w, h), Image.BOX)
    out = bytearray()
    for y in range(h):
        for x in range(w):
            a = cover.getpixel((x, y))
            dx, dy = (x - 2) / 2.5, (y - 4.2) / 3.0
            r = math.sqrt(dx * dx + dy * dy)
            shade = int(250 - 120 * min(1, r))  # hot middle, the edge of the glass deeper
            if x == 1 and y in (3, 4):
                shade = 255  # a glint
            out += bytes((a, max(0, min(255, shade))))
    return w, h, bytes(out)


def lights_scene(args):
    rng = random.Random(11)
    pic, light = canvas()
    d = ImageDraw.Draw(pic)
    gradient(pic, 0, 128, (4, 5, 16), (18, 16, 38))
    # trees far off, then a hedge and a fence along the bottom
    for i in range(9):
        x = rng.uniform(-6, 134)
        h = rng.uniform(14, 26)
        w = rng.uniform(16, 26)
        d.ellipse(P([(x - w / 2, 112 - h), (x + w / 2, 112 + h / 2)]), fill=(10, 12, 22))
    d.rectangle(P([(0, 112), (128, 128)]), fill=(8, 10, 16))
    for x in range(-2, 130, 7):
        d.polygon(P([(x, 128), (x, 109), (x + 2.5, 106.5), (x + 5, 109), (x + 5, 128)]), fill=(20, 20, 30))
    d.rectangle(P([(0, 112), (128, 113.5)]), fill=(16, 16, 24))
    d.rectangle(P([(0, 121), (128, 122.5)]), fill=(16, 16, 24))
    # the wires, and a dark socket under every bulb
    bulbs = []
    for si, y0 in enumerate(STRINGS):
        pts = [(x / 2, wire_y(x / 2, y0)) for x in range(-4, 262)]
        d.line(P(pts), fill=(46, 46, 56), width=S)
        for k, x in enumerate(range(3 + (si % 2) * 4, 128, BULB_STEP)):
            y = wire_y(x, y0)
            bulbs.append((x, int(round(y)) + 2, si))
            d.rectangle(P([(x - 1.2, y), (x + 1.2, y + 2.6)]), fill=(18, 34, 22))
    pic, light = shrink(pic), shrink(light)
    stars(pic, rng, 40, 100)
    save("lights", pic, light, args)
    return bulbs


# --- fire: logs along the bottom -----------------------------------------------------------

LOGS_H = 18


def logs_sprite():
    # three logs in a heap, as (cover, shade) pairs: bark in streaks, cut ends paler, the
    # top edges catching the flames
    W, H, k = 128, LOGS_H, 8
    cover = Image.new("L", (W * k, H * k), 0)
    shade = Image.new("L", (W * k, H * k), 0)
    dc, ds = ImageDraw.Draw(cover), ImageDraw.Draw(shade)
    rng = random.Random(5)
    logs = (((8, 15), (78, 7), 5.5), ((50, 6), (122, 14), 5.5), ((24, 16), (104, 16), 6.0))
    for (x0, y0), (x1, y1), r in logs:
        ang = math.atan2(y1 - y0, x1 - x0)
        nx, ny = -math.sin(ang), math.cos(ang)
        quad = [(x0 + nx * r, y0 + ny * r), (x1 + nx * r, y1 + ny * r), (x1 - nx * r, y1 - ny * r), (x0 - nx * r, y0 - ny * r)]
        dc.polygon([(x * k, y * k) for x, y in quad], fill=255)
        ds.polygon([(x * k, y * k) for x, y in quad], fill=90)
        # bark streaks along the log
        for _ in range(26):
            t0 = rng.random()
            off = rng.uniform(-r * 0.8, r * 0.8)
            ln = rng.uniform(0.08, 0.25)
            ax, ay = x0 + (x1 - x0) * t0 + nx * off, y0 + (y1 - y0) * t0 + ny * off
            bx, by = ax + (x1 - x0) * ln, ay + (y1 - y0) * ln
            ds.line([(ax * k, ay * k), (bx * k, by * k)], fill=rng.choice((50, 64, 120, 140)), width=k)
        # the lit top edge
        ds.line([((x0 + nx * -r * 0.85) * k, (y0 + ny * -r * 0.85) * k), ((x1 + nx * -r * 0.85) * k, (y1 + ny * -r * 0.85) * k)], fill=185, width=k)
        # the cut end
        dc.ellipse([((x1 - r * 0.6) * k, (y1 - r) * k), ((x1 + r * 0.6) * k, (y1 + r) * k)], fill=255)
        ds.ellipse([((x1 - r * 0.6) * k, (y1 - r) * k), ((x1 + r * 0.6) * k, (y1 + r) * k)], fill=150)
        ds.ellipse([((x1 - r * 0.25) * k, (y1 - r * 0.45) * k), ((x1 + r * 0.25) * k, (y1 + r * 0.45) * k)], fill=120)
    cover = cover.resize((W, H), Image.BOX)
    shade = shade.resize((W, H), Image.BOX)
    out = bytearray()
    for y in range(H):
        for x in range(W):
            a = cover.getpixel((x, y))
            sh = shade.getpixel((x, y))
            out += bytes((a, min(255, sh * 255 // max(1, a)) if a else 0))
    return bytes(out)


# --- fireworks: a city skyline under the night sky -----------------------------------------

def fireworks_scene(args):
    rng = random.Random(3)
    pic, light = canvas()
    d, dl = ImageDraw.Draw(pic), ImageDraw.Draw(light)
    gradient(pic, 0, 128, (2, 3, 12), (20, 16, 40))
    dl.rectangle([(0, 0), (N, N)], fill=255)  # the sky: where sparks show
    x = -2
    tops = []
    while x < 130:
        w = rng.randrange(7, 15)
        h = rng.randrange(14, 40)
        if rng.random() < 0.15:
            h += 10
        top = 128 - h
        tops.append((x, w, top))
        x += w + rng.choice((0, 0, 1))
    # a farther row, paler, then the near one
    for x, w, top in tops:
        t2 = top - rng.randrange(4, 12)
        d.rectangle(P([(x + w * 0.3, t2), (x + w * 1.1, 128)]), fill=(14, 13, 26))
        dl.rectangle(P([(x + w * 0.3, t2), (x + w * 1.1, 128)]), fill=0)
    for x, w, top in tops:
        d.rectangle(P([(x, top), (x + w, 128)]), fill=(8, 8, 16))
        dl.rectangle(P([(x, top), (x + w, 128)]), fill=0)
        if rng.random() < 0.3:
            ax = x + w / 2
            d.line(P([(ax, top), (ax, top - rng.randrange(3, 8))]), fill=(30, 28, 40), width=2)
            dl.line(P([(ax, top), (ax, top - 8)]), fill=0, width=3)
    pic, light = shrink(pic), shrink(light)
    px = pic.load()
    # lit windows, here and there
    for x, w, top in tops:
        for wy in range(int(top) + 3, 126, 3):
            for wx in range(int(x) + 2, int(x + w) - 1, 3):
                if 0 <= wx < 128 and rng.random() < 0.22:
                    px[wx, wy] = rng.choice(((120, 96, 46), (90, 74, 40), (70, 80, 96), (130, 110, 60)))
    stars(pic, rng, 50, 90, avoid=lambda x, y: light.getpixel((x, y)) < 250)
    save("fireworks", pic, light, args)


# --- tree: the Christmas tree, rendered in 3D by tools/tree3d.py ------------------------------

ART3D = os.path.join(HERE, "..", "art3d", "tree")


def tree_scene(args):
    # the renders over a night sky with a far line of trees on the horizon. The light render
    # becomes the light plane: the fairy lights' glow on the needles and the snow, which the
    # board then shows in the CheerLights colour. Baubles and presents become sprites of
    # cover and shade, for the board to colour.
    import json
    rng = random.Random(21)
    info = json.load(open(os.path.join(ART3D, "tree3d.json")))
    base = Image.open(os.path.join(ART3D, "base.png")).convert("RGBA")
    glow = Image.open(os.path.join(ART3D, "light.png")).convert("L")
    ids = Image.open(os.path.join(ART3D, "id.png")).convert("RGB")
    R = base.width
    k = R // 128
    hz = info["horizon"]
    sky = Image.new("RGB", (R, R))
    d = ImageDraw.Draw(sky)
    for y in range(R):
        t = min(1.0, y / (hz * k))
        d.line([(0, y), (R, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip((3, 4, 16), (26, 30, 62))))
    # far pines along the horizon, dark against the sky's glow
    x = -2.0
    while x < 130:
        h = rng.uniform(2.5, 7.5)
        w = h * rng.uniform(0.45, 0.6)
        d.polygon([((x - w) * k, (hz + 1) * k), (x * k, (hz - h) * k), ((x + w) * k, (hz + 1) * k)], fill=(9, 12, 26))
        x += rng.uniform(1.5, 4.5)
    sky = sky.convert("RGBA")
    sky.alpha_composite(base)
    pic = sky.convert("RGB").resize((128, 128), Image.BOX)
    alpha = base.getchannel("A").resize((128, 128), Image.BOX)
    stars(pic, rng, 60, int(hz) - 8, avoid=lambda x, y: alpha.getpixel((x, y)) > 0)
    # back to linear light, which keeps the glow close round each bulb: the render, stored
    # as sRGB, looks bright all over where 130 lights add up
    light = glow.resize((128, 128), Image.BOX)
    light = light.point(lambda v: min(255, int(255 * 2.0 * (v / 255.0) ** 2.2)))
    save("tree", pic, light, args)

    # sprites: which 512 px belong to each object, how much of each screen pixel that covers,
    # and how bright it is there (moonlight plus the lights' glow, as if they were white)
    ip, bp, gp = ids.load(), base.load(), glow.load()

    def sprite(c):
        cells = {}
        for y in range(R):
            for x in range(R):
                q = ip[x, y]
                if abs(q[0] - c[0]) <= 3 and abs(q[1] - c[1]) <= 3 and abs(q[2] - c[2]) <= 3:
                    r, g, b, _a = bp[x, y]
                    lum = (0.3 * r + 0.59 * g + 0.11 * b) / 255 + 0.55 * gp[x, y] / 255
                    cell = cells.setdefault((x // k, y // k), [0, 0.0])
                    cell[0] += 1
                    cell[1] += lum
        if not cells:
            return None
        lums = sorted(v[1] / v[0] for v in cells.values())
        ref = max(0.05, lums[len(lums) * 7 // 10])  # most of it shows its full colour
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

    baubles = [s for s in (sprite(b["id"]) for b in info["baubles"]) if s]
    presents = [s for s in (sprite(p["id"]) for p in info["presents"]) if s]
    # fairy lights that show past the branches, from the top of the garland down: x and y in
    # 1/16 px and how bright (0..256), dimmer the more is hidden and the further back
    zs = [L["depth"] for L in info["lights"]]
    z0, z1 = min(zs), max(zs)
    lights = []
    for L in info["lights"]:
        if L["seen"] < 0.12:
            continue
        back = (L["depth"] - z0) / max(1e-6, z1 - z0)
        b = (0.3 + 0.7 * L["seen"]) * (1.0 - 0.35 * back)
        lights.append((int(L["x"] * 16), int(L["y"] * 16), int(256 * b)))
    star = (int(round(info["star"][0])), int(round(info["star"][1])))
    return lights, baubles, presents, star


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default=None, help="also save previews of each backdrop here")
    args = ap.parse_args()
    snow_scene(args)
    bulbs = lights_scene(args)
    bw, bh, bulb = bulb_sprite()
    fireworks_scene(args)
    tree_lights, baubles, presents, star = tree_scene(args)
    logs = logs_sprite()
    with open(os.path.join(OUT, "artdata.py"), "w") as f:
        f.write("# Made by tools/make_art.py: where things go in each backdrop. Don't edit.\n\n")
        f.write("# lights: each bulb's x, the top of its glass, and its string\n")
        f.write("BULBS = %r\n" % (tuple(bulbs),))
        f.write("BULB_W = %d\nBULB_H = %d\n" % (bw, bh))
        f.write("BULB = %r\n" % (bulb,))
        f.write("\n# tree, from tools/tree3d.py: the fairy lights that show (x, y in 1/16 px, brightness\n")
        f.write("# 0..256), from the top of the garland down; baubles and presents as sprites\n")
        f.write("# (x, y, w, h, cover and shade pairs); the star\n")
        f.write("TREE_LIGHTS = %r\n" % (tuple(tree_lights),))
        f.write("BAUBLE_ART = %r\n" % (tuple(baubles),))
        f.write("PRESENT_ART = %r\n" % (tuple(presents),))
        f.write("STAR = %r\n" % (star,))
        f.write("\n# fire: the logs along the bottom, 128 wide, as (cover, shade) pairs\n")
        f.write("LOGS_H = %d\n" % LOGS_H)
        f.write("LOGS = %r\n" % (logs,))
    print("bulbs", len(bulbs), "tree lights", len(tree_lights), "baubles", len(baubles))


if __name__ == "__main__":
    main()
