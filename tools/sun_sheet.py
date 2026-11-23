"""Puts the screenshots from cap/sun.py (cap/out/sun_*.raw) side by side, in the day's
order and named, in cap/out/sun_sheet.png.

    uv run --with pillow python tools/sun_sheet.py [scale]
"""
import os
import sys

from PIL import Image, ImageDraw

NAMES = ("noon", "golden", "sunset", "twilight", "midnight", "dawn", "sunrise", "moonset")
scale = int(sys.argv[1]) if len(sys.argv) > 1 else 2
cols, gap, label = 4, 4, 14
cell = 128 * scale
shots = [n for n in NAMES if os.path.exists("cap/out/sun_%s.raw" % n)]
if not shots:
    sys.exit("no cap/out/sun_*.raw yet: run cap/run.sh sun.py first")
rows = (len(shots) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (cell + gap) + gap, rows * (cell + gap + label) + gap), (24, 24, 24))
draw = ImageDraw.Draw(sheet)
for k, name in enumerate(shots):
    raw = open("cap/out/sun_%s.raw" % name, "rb").read()
    im = Image.frombytes("RGBA", (128, 128), raw).convert("RGB").resize((cell, cell), Image.NEAREST)
    x = gap + (k % cols) * (cell + gap)
    y = gap + (k // cols) * (cell + gap + label)
    sheet.paste(im, (x, y))
    draw.text((x, y + cell + 2), name, fill=(200, 200, 200))
sheet.save("cap/out/sun_sheet.png")
print("cap/out/sun_sheet.png", sheet.size, "from", len(shots), "screenshots")
