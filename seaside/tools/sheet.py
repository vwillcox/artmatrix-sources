"""Puts frames side by side in a contact sheet.

    uv run --with pillow python tools/sheet.py OUT.png COLUMNS SCALE frame.png...
"""
import sys

from PIL import Image

out, cols, scale = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
files = sys.argv[4:]
gap = 4
rows = (len(files) + cols - 1) // cols
cell = 128 * scale
sheet = Image.new("RGB", (cols * (cell + gap) + gap, rows * (cell + gap) + gap), (24, 24, 24))
for k, f in enumerate(files):
    im = Image.open(f).convert("RGB").resize((cell, cell), Image.NEAREST)
    sheet.paste(im, (gap + (k % cols) * (cell + gap), gap + (k // cols) * (cell + gap)))
sheet.save(out)
print(out, sheet.size)
