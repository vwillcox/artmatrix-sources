"""Plays Ridgeline on this computer through its update(), as the board would, saving a
frame every few seconds to previews/<name>_*.png and a contact sheet.

    uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [battle=N]
        [name=play] [key=value ...]   (settings: skill, palette, glow, pace)
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 30
every = float(sys.argv[2]) if len(sys.argv) > 2 else 2
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
opts = dict(a.split("=") for a in sys.argv[4:] if "=" in a)
start = int(opts.pop("battle", 0))
name = opts.pop("name", "play")
skip = float(opts.pop("skip", 0))
mock.SETTINGS.update(opts)
random.seed(seed)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/ridgeline_games.json")
save.unlink(missing_ok=True)
plugin = __import__(str(ROOT / "ridgeline"))
plugin.SAVE = str(save)
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob(name + "_*.png"):
    old.unlink()
shots = []
frame_ms = 33
next_shot = skip
started = False
for i in range(int(seconds * 1000 / frame_ms)):
    mock.clock["ms"] += frame_ms
    t = i * frame_ms / 1000
    plugin.update()
    g = plugin.game
    if g is not None and start and not started:
        g.start_battle(start)
        started = True
    if t >= next_shot:
        if g is None:
            label = "loading"
        elif plugin.ladder_t >= 0:
            label = "ladder"
        else:
            label = "B%02d_%s" % (g.battle, plugin.parts["game"].STATE_NAMES[g.state])
        path = out / ("%s_%03d_%s.png" % (name, len(shots), label))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
print("played %.0f s, %d frames" % (seconds, len(shots)))
if plugin.game is not None:
    g = plugin.game
    print("battle", g.battle, "pips", g.pips, "kills", g.kills, "history", plugin.history)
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
