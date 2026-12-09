"""Puts PNGs side by side in rows of five, labelled, for looking over captures."""
import sys
from PIL import Image, ImageDraw

out = sys.argv[1]
paths = sys.argv[2:]
size = 256
cols = 5
rows = (len(paths) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (size + 8), rows * (size + 22)), (40, 40, 40))
draw = ImageDraw.Draw(sheet)
for i, p in enumerate(paths):
    im = Image.open(p).convert("RGB").resize((size, size), Image.NEAREST)
    x = (i % cols) * (size + 8)
    y = (i // cols) * (size + 22)
    sheet.paste(im, (x, y + 18))
    draw.text((x + 2, y + 3), p.split("/")[-1], fill=(220, 220, 220))
sheet.save(out)
print(out)
