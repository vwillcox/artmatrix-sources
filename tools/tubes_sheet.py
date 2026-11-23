"""One frame from each of the sixteen tubes, mid-play, to previews/tubes_sheet.png."""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

random.seed(3)
plugin = __import__(str(ROOT / "vortex"))
plugin.SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/vt.json"
while plugin.game is None:
    mock.clock["ms"] += 33
    plugin.update()
out = ROOT / "previews"
paths = []
for lv in range(1, 17):
    g = plugin.game
    g.start_level(lv)
    g.state = plugin.parts["game"].PLAY
    g.cam = 0.0
    g.lives = 3
    for i in range(int(7.0 / 0.033)):
        mock.clock["ms"] += 33
        plugin.update()
        if plugin.game is not g or g.state != plugin.parts["game"].PLAY:
            break
    path = out / ("tube_%02d.png" % lv)
    mock.save(str(path))
    paths.append(path)
from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in paths]
w, h = ims[0].size
sheet = Image.new("RGB", (4 * (w // 2 + 4), 4 * (h // 2 + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((w // 2, h // 2)), ((i % 4) * (w // 2 + 4), (i // 4) * (h // 2 + 4)))
sheet.save(out / "tubes_sheet.png")
for p in paths:
    p.unlink()
print("sheet", out / "tubes_sheet.png")
