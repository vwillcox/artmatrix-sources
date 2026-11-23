"""Turns cap/out/<prefix>*.raw frames (RGBA 128x128 from the board) into PNGs and a
contact sheet, each pixel drawn as a 3x3 block so it looks like the LED panel.

    uv run --with pillow python tools/sheet.py PREFIX [COLUMNS]
"""

import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
prefix = sys.argv[1]
columns = int(sys.argv[2]) if len(sys.argv) > 2 else 4
SCALE = 3
GAP = 6

frames = sorted((HERE / "cap" / "out").glob(prefix + "*.raw"), key=lambda p: p.stat().st_mtime)
pics = []
for raw in frames:
    img = Image.frombytes("RGBA", (128, 128), raw.read_bytes()).convert("RGB")
    img.save(raw.with_suffix(".png"))
    pics.append(img.resize((128 * SCALE, 128 * SCALE), Image.NEAREST))
rows = (len(pics) + columns - 1) // columns
sheet = Image.new("RGB", (columns * (128 * SCALE + GAP) + GAP, rows * (128 * SCALE + GAP) + GAP), (30, 30, 34))
for i, pic in enumerate(pics):
    sheet.paste(pic, (GAP + (i % columns) * (128 * SCALE + GAP), GAP + (i // columns) * (128 * SCALE + GAP)))
out = HERE / "previews" / (prefix.rstrip("_") + "_sheet.png")
out.parent.mkdir(exist_ok=True)
sheet.save(out)
print("wrote", out, "from", len(pics), "frames")
