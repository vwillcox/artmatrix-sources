"""Plays Skyguard on this computer through its update(), as the board would, saving a
frame every few seconds to previews/<name>_*.png and a contact sheet <name>_sheet.png.

    uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [wave=N] [name=play] [key=value ...]

key=value pairs are settings (skill=expert, look=ice, trails=off, speed=fast).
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
start = int(opts.pop("wave", 0))
name = opts.pop("name", "play")
mock.SETTINGS.update(opts)
random.seed(seed)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/skyguard/games.json")
save.parent.mkdir(parents=True, exist_ok=True)
save.unlink(missing_ok=True)
plugin = __import__(str(ROOT / "skyguard"))
plugin.SAVE = str(save)
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob(name + "_[0-9]*.png"):
    old.unlink()
shots = []
frame_ms = 33
next_shot = 0.0
started = False
for i in range(int(seconds * 1000 / frame_ms)):
    mock.clock["ms"] += frame_ms
    t = i * frame_ms / 1000
    plugin.update()
    g = plugin.game
    if g is not None and start and not started:
        g.start_wave(start)
        started = True
    if t >= next_shot:
        if g is None:
            label = "loading"
        elif plugin.ladder_t >= 0:
            label = "ladder"
        else:
            label = "W%02d_%s" % (g.wave, plugin.parts["game"].STATE_NAMES[g.state])
        path = out / ("%s_%03d_%s.png" % (name, len(shots), label))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
print("played %.0f s, %d frames" % (seconds, len(shots)))
if plugin.game is not None:
    g = plugin.game
    print("wave", g.wave, "lives", g.lives, "kills", g.kills, "pods", g.pods_left(), "history", plugin.history)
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
