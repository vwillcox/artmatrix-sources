"""Forces the last life to be lost and saves the death, the tube collapsing and the
scoreboard to previews/end_*.png and end_sheet.png. PC only.

    uv run --with pillow --with numpy python tools/ending.py [why] [every]
    why: crawler, pellet, charger or warp
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

why = sys.argv[1] if len(sys.argv) > 1 else "crawler"
every = float(sys.argv[2]) if len(sys.argv) > 2 else 0.3
random.seed(5)
plugin = __import__(str(ROOT / "vortex"))
plugin.SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/vortex_end.json"
G = None


def tick():
    mock.clock["ms"] += 33
    plugin.update()


while plugin.game is None:
    tick()
G = plugin.parts["game"]
g = plugin.game
g.start_level(9)
g.set_state(G.PLAY)
for _ in range(int(6 / 0.033)):
    tick()
plugin.history[:] = [6, 11, 9, 14, 8, 17, 12]
g.lives = 1
if why == "crawler":
    c = G.Thing(G.CRAWLER, g.lane_of(g.pos + 1), 0.0)
    c.timer = 0.0
    g.things.append(c)
    plugin.pilot.trigger = 0.0  # let it through
    g.fired = 9.0
elif why == "warp":
    g.threads[g.ship_lane()] = 0.4
    g.things = []
    g.queue = []
    g.pellets = []
else:
    g.die(why)
out = ROOT / "previews"
for old in out.glob("end_[0-9]*.png"):
    old.unlink()
shots = []
t = 0.0
next_shot = 0.0
while t < 16:
    tick()
    if why == "crawler":
        g.fired = 9.0
    t += 0.033
    if t >= next_shot:
        label = "ladder" if plugin.ladder_t >= 0 else G.STATE_NAMES[g.state]
        path = out / ("end_%03d_%s.png" % (len(shots), label))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
    if plugin.game is not g:
        break
print("frames", len(shots), "history", plugin.history)
from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in shots]
cols = 8
rows = (len(ims) + cols - 1) // cols
w, h = ims[0].size
sheet = Image.new("RGB", (cols * (w // 2 + 4), rows * (h // 2 + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((w // 2, h // 2)), ((i % cols) * (w // 2 + 4), (i // cols) * (h // 2 + 4)))
sheet.save(out / "end_sheet.png")
print("sheet", out / "end_sheet.png")
