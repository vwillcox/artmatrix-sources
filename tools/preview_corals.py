"""Each coral healthy, pale, bleached and dead, side by side on reef water."""
import sys
from PIL import Image
from corals import STILL, SWAY, still, sway
from health import recolour

SCALE = int(sys.argv[2])
STATES = ((0, 0), (110, 0), (256, 0), (256, 256))
names = list(STILL) + list(SWAY)
items = []
for name in names:
    im = still(name) if name in STILL else sway(name, 0)
    heat = (STILL.get(name) or SWAY.get(name))[3]
    items.append([recolour(im, p, d) if heat is not None else (recolour(im, 0, d // 2) if d else im) for p, d in STATES])
cw = max(r[0].width for r in items) * 4 + 12
ch = max(r[0].height for r in items) + 3
cols = 3
rows = (len(items) + cols - 1) // cols
sheet = Image.new("RGBA", (cols * cw, rows * ch), (25, 105, 150, 255))
for i, r in enumerate(items):
    x0 = (i % cols) * cw + 1
    y0 = (i // cols) * ch + 1
    for j, im in enumerate(r):
        sheet.alpha_composite(im, (x0 + j * (cw - 4) // 4, y0 + ch - 3 - im.height))
sheet = sheet.resize((sheet.width * SCALE, sheet.height * SCALE), Image.NEAREST)
sheet.save(sys.argv[1])
print(sheet.size)
