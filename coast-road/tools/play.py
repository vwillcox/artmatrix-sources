"""Plays Coast Road on this computer through its update(), as the board would, saving a
frame every few seconds to previews/<name>_*.png and a contact sheet.

    uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [name=play] [stage=N] [phase=0.5] [key=value ...]
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 30
every = float(sys.argv[2]) if len(sys.argv) > 2 else 2
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
opts = dict(a.split("=") for a in sys.argv[4:] if "=" in a)
name = opts.pop("name", "play")
phase = opts.pop("phase", None)
skip = float(opts.pop("skip", 0))
end = float(opts.pop("end", 0))
thumb = float(opts.pop("thumb", 0))
mock.SETTINGS.update(opts)
random.seed(seed)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/coast_games.json")
save.unlink(missing_ok=True)
plugin = __import__(str(ROOT / "coast_road"))
plugin.SAVE = str(save)
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob(name + "_*.png"):
    old.unlink()
shots = []
frame_ms = 33
next_shot = skip
draw_ms = []
for i in range(int(seconds * 1000 / frame_ms)):
    mock.clock["ms"] += frame_ms
    t = i * frame_ms / 1000
    g = plugin.game
    if g is not None and phase is not None:
        g.phase = float(phase)
    if end and t >= end and g is not None and g.state == 1 and g.time > 0.5:
        g.time = 0.5
    if t < skip and plugin.art is not None:
        # run the game without drawing to get somewhere quickly
        for _ in range(1):
            plugin.pilot.update(g, 0.033)
            g.step(0.033)
            plugin.art.events(g)
            g.events = []
        continue
    t0 = time.perf_counter()
    plugin.update()
    draw_ms.append((time.perf_counter() - t0) * 1000)
    g = plugin.game
    if thumb and abs(t - thumb) < 0.017:
        mock.save(str(ROOT / "coast_road" / "thumbnail.png"), scale=1)
    if t >= next_shot:
        if g is None:
            label = "loading"
        elif plugin.ladder_t >= 0:
            label = "ladder"
        else:
            label = "s%02d_%s" % (g.stage, plugin.parts["game"].STATE_NAMES[g.state])
        path = out / ("%s_%03d_%s.png" % (name, len(shots), label))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
print("played %.0f s, %d shots, PC frame mean %.1f ms worst %.1f ms" % (
    seconds, len(shots), sum(draw_ms[5:]) / max(1, len(draw_ms) - 5), max(draw_ms[5:] or [0])))
if plugin.game is not None:
    g = plugin.game
    print("stage", g.stage, "time %.1f" % g.time, "hits", g.hits, "history", plugin.history)
from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in shots]
cols = 6
rows = (len(ims) + cols - 1) // cols
w, h = ims[0].size
sheet = Image.new("RGB", (cols * (w // 2 + 4), rows * (h // 2 + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((w // 2, h // 2)), ((i % cols) * (w // 2 + 4), (i // cols) * (h // 2 + 4)))
sheet.save(out / (name + "_sheet.png"))
print("sheet", out / (name + "_sheet.png"))
