"""Plays Foundry on this computer through its update(), as the board would, saving a
frame every few seconds to previews/play_*.png and a contact sheet, and printing an
estimate of the board's cost for the 3D part of each saved frame.

    uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [stage=N] [key=value ...]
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
start = int(opts.pop("stage", 0))
name = opts.pop("name", "play")
mock.SETTINGS.update(opts)
random.seed(seed)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/foundry_games.json")
save.unlink(missing_ok=True)
plugin = __import__(str(ROOT / "foundry"))
plugin.SAVE = str(save)
out = ROOT / "previews"
for old in out.glob(name + "_*.png"):
    old.unlink()
shots = []
frame_ms = 33
next_shot = 0.0
started = False
costs = []
mock.RENDER3D = False
for i in range(int(seconds * 1000 / frame_ms)):
    mock.clock["ms"] += frame_ms
    t = i * frame_ms / 1000
    g = plugin.game
    if g is not None and start and not started:
        g.stage = start
        g.load_stage()
        started = True
    shoot = t >= next_shot and plugin.view is not None and plugin.view.meshes is not None
    mock.RENDER3D = shoot
    mock.reset_stats()
    plugin.update()
    g = plugin.game
    if shoot:
        G = plugin.parts["game"]
        if plugin.ladder_t >= 0:
            label = "ladder"
        else:
            label = "S%02d_%s" % (g.stage + 1, G.STATE_NAMES[g.state])
        path = out / ("%s_%03d_%s.png" % (name, len(shots), label))
        mock.save(str(path))
        shots.append(path)
        est = mock.estimate_ms()
        costs.append(est)
        print("%5.1fs %-12s cells %2d cards %2d calls %3d tris %4d/%4d px %5d/%5d -> 3D ~%.1f ms" % (
            t, label, plugin.view.drawn, getattr(plugin.view, "cards_used", 0), mock.STATS["calls"],
            mock.STATS["tris_drawn"], mock.STATS["tris_in"], mock.STATS["px_written"], mock.STATS["px_tested"], est))
        next_shot += every
print("played %.0f s, %d frames" % (seconds, len(shots)))
if costs:
    print("3D estimate: mean %.1f ms, worst %.1f ms" % (sum(costs) / len(costs), max(costs)))
if plugin.game is not None:
    g = plugin.game
    print("stage", g.stage, "lives", g.lives, "hp", g.hp, "kills", g.kills, "history", plugin.history)
from PIL import Image  # noqa: E402
if shots:
    ims = [Image.open(p) for p in shots]
    cols = 6
    rows = (len(ims) + cols - 1) // cols
    w, h = ims[0].size
    sheet = Image.new("RGB", (cols * (w // 2 + 4), rows * (h // 2 + 4)), (30, 30, 30))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((w // 2, h // 2)), ((i % cols) * (w // 2 + 4), (i // cols) * (h // 2 + 4)))
    sheet.save(out / (name + "_sheet.png"))
    print("sheet", out / (name + "_sheet.png"))
