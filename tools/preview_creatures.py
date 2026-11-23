"""A contact sheet of every creature's frames on reef-blue water, scaled up."""
import sys
from PIL import Image
from creatures import FISH, BIG, fish

SCALE = 4
rows = []
for name, spec in FISH.items():
    rows.append((name, [fish(spec, i, 4) for i in range(4)]))
for name, (fn, spec, n) in BIG.items():
    rows.append((name, [fn(spec, i, n) for i in range(n)]))
width = max(sum(im.width + 2 for im in frames) for _, frames in rows) + 2
height = sum(max(im.height for im in frames) + 2 for _, frames in rows) + 2
sheet = Image.new("RGBA", (width, height), (20, 90, 140, 255))
y = 2
for name, frames in rows:
    x = 2
    for im in frames:
        sheet.alpha_composite(im, (x, y))
        x += im.width + 2
    y += max(im.height for im in frames) + 2
sheet = sheet.resize((width * SCALE, height * SCALE), Image.NEAREST)
sheet.save(sys.argv[1])
print(sheet.size)
