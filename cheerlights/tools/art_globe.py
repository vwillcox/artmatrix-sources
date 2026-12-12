"""The snow globe's board files from tools/globe3d.py's renders in art3d/globe:

    uv run -q --with pillow python tools/art_globe.py [--png previews/art]

cheerlights/globe.bin      the backdrop: the render over the room's far wall, and its light
                           plane: the village's lights plus a string of fairy lights behind,
                           out of focus, all in the CheerLights colour
cheerlights/globe_data.bin where snow can be, a byte a pixel: 0 outside the globe's water,
                           1 in it but behind the village, 2 open water
cheerlights/globeart.py    per column and row: the top of the water, where snow lands
"""
import argparse
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import art3d

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
args = ap.parse_args()

base = art3d.load("globe", "base", "RGBA")
light = art3d.load("globe", "light", "RGBA")
ids = art3d.load("globe", "id", "RGBA")
shell = art3d.load("globe", "shell", "RGBA")
info = art3d.info("globe", "globe")
R = base.width
k = R // 128
rng = random.Random(11)

# the far wall: dark, a little lighter low down where the table's edge is
wall = Image.new("RGB", (R, R))
d = ImageDraw.Draw(wall)
for y in range(R):
    t = y / R
    d.line([(0, y), (R, y)], fill=(int(7 + 10 * t), int(8 + 10 * t), int(16 + 14 * t)))
pic = art3d.shrink(art3d.over(wall, base))

# fairy lights strung behind, far out of focus: soft discs with a brighter rim, as a lens
# draws them, on a gentle sag across the wall
bokeh = Image.new("L", (R, R), 0)
for string, (y0, sag, n) in enumerate(((16, 10, 11), (40, 8, 9))):
    for i in range(n):
        u = (i + 0.5 + rng.uniform(-0.25, 0.25)) / n
        x = u * 128
        y = y0 + sag * 4 * u * (1 - u) + rng.uniform(-2, 2)
        r = rng.uniform(3.5, 6.5) * (0.85 if string else 1.0)
        v = rng.uniform(0.45, 0.9) * (0.7 if string else 1.0)
        disc = Image.new("L", (R, R), 0)
        dd = ImageDraw.Draw(disc)
        dd.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=int(150 * v))
        dd.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], outline=int(255 * v), width=max(1, k))
        bokeh = ImageChops.add(bokeh, disc.filter(ImageFilter.GaussianBlur(k * 0.7)))
# hidden by whatever the render put in front, and seen dimmer through the glass
alpha = base.getchannel("A")
bokeh = ImageChops.multiply(bokeh, ImageChops.invert(alpha))
lit = Image.new("RGB", (R, R))
lit.paste(light.convert("RGB"), mask=light.getchannel("A"))
plane = art3d.linear(lit.convert("L"), 2.2)
glow = art3d.shrink(bokeh).point(lambda v: int(v * 0.8))
plane = ImageChops.add(plane, glow)
art3d.backdrop("globe", pic, plane, args.png)

# where snow can be: the globe's water (green in shell.png) is 2, or 1 where the village
# is in front of it in id.png (red)
sp, ip = shell.load(), ids.load()
mask = bytearray(16384)
for y in range(128):
    for x in range(128):
        water = busy = 0
        for yy in range(y * k, y * k + k):
            for xx in range(x * k, x * k + k):
                q = sp[xx, yy]
                if q[3] > 128 and q[1] > 200 and q[0] < 60:
                    water += 1
                    c = ip[xx, yy]
                    if c[3] > 128 and c[0] > 200 and c[2] < 60:
                        busy += 1
        if water * 2 > k * k:
            mask[y * 128 + x] = 1 if busy * 3 > k * k else 2

top = bytearray(128)  # the first row of water in each column (255: none)
land = bytearray(128)  # where snow lands: the top of the village or the ground
low = bytearray(128)  # the last row of water
for x in range(128):
    col = [mask[y * 128 + x] for y in range(128)]
    rows = [y for y in range(128) if col[y]]
    if not rows:
        top[x] = land[x] = low[x] = 255
        continue
    top[x], low[x] = rows[0], rows[-1]
    busy = [y for y in rows if col[y] == 1]
    land[x] = busy[0] if busy else rows[-1]
left = bytearray(128)
right = bytearray(128)
for y in range(128):
    cols = [x for x in range(128) if mask[y * 128 + x]]
    left[y], right[y] = (cols[0], cols[-1]) if cols else (255, 0)

art3d.write_bin("globe", mask)
art3d.write_data("globe", """
the snow globe: per column, its water's first row (TOP), where falling snow lands on the
village or the ground (LAND) and its last row (LOW); per row, the water's first and last
column (LEFT, RIGHT); 255 where there is none. The globe's centre and radius on screen.""",
                 TOP=bytes(top), LAND=bytes(land), LOW=bytes(low), LEFT=bytes(left), RIGHT=bytes(right),
                 CENTRE=(round(info["centre"][0]), round(info["centre"][1])), RADIUS=round(info["radius"]))
print("globe: water", sum(1 for v in mask if v), "open", sum(1 for v in mask if v == 2))
