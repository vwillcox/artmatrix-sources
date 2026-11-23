"""Plays the whole plugin on this computer through its update(), as the board would,
saving a frame every few seconds to previews/play_*.png and a contact sheet.

    uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [key=value ...]
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 60
every = float(sys.argv[2]) if len(sys.argv) > 2 else 3
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
for kv in [a for a in sys.argv[4:] if "=" in a]:
    k, v = kv.split("=")
    mock.SETTINGS[k] = v
random.seed(seed)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/career.json")
if save.exists():
    save.unlink()
plugin = __import__(str(ROOT / "starlane"))
plugin.SAVE = str(save)

# draw only the frames that are kept: the Python stand-ins for the viper code are slow
wire = None
drawing = [True]


def gate(fn):
    def wrapped(*a):
        return fn(*a) if drawing[0] else 0
    return wrapped


out = ROOT / "previews"
for old in out.glob("play_*.png"):
    old.unlink()
shots = []
frame_ms = 33
t = 0
next_shot = 0.0
frames = int(seconds * 1000 / frame_ms)
for i in range(frames):
    mock.clock["ms"] += frame_ms
    t = i * frame_ms / 1000
    keep = t >= next_shot
    if plugin.parts.get("wire") is not None and wire is None:
        wire = plugin.parts["wire"]
        for name in ("draw", "dots", "fade"):
            setattr(wire, name, gate(getattr(wire, name)))
    drawing[0] = keep
    plugin.update()
    if keep:
        g = plugin.game
        label = g.mode if g else "loading"
        if g and g.mode == "flight":
            label = "%s_%s" % (plugin.parts["space"].PHASE_NAMES[g.w.phase], ("cockpit", "chase", "flyby", "enemy", "station", "rear", "wide", "ahead")[g.shot])
        elif g and g.mode == "docked":
            label = ("trade", "hangar", "chart", "tube")[g.item]
        if g and g.mode == "flight" and "-log" in sys.argv:
            w = g.w
            pl = w.player
            near = sorted((int(b.dist2(pl) ** 0.5), plugin.parts["space"].ROLE_NAMES[b.role]) for b in w.bodies if b is not pl)[:3]
            print("%5.1fs %-22s r=%6.0f spd %5.0f locked %d msg %-14s fight %s sched %s near %s" % (
                t, label, (pl.x ** 2 + pl.y ** 2 + pl.z ** 2) ** 0.5, pl.speed, w.locked, w.message,
                getattr(g.pilot.fighting, "label", None), [int(a) for a, b in w.schedule], near))
        path = out / ("play_%03d_%s.png" % (len(shots), label))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
print("played %.0f s, %d frames saved" % (seconds, len(shots)))
c = plugin.game.career
print("commander", c.name, "credits", c.credits, "day", c.day, "ship", c.ship, "kills", c.kills)
from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in shots]
cols = 6
rows = (len(ims) + cols - 1) // cols
W = ims[0].width
sheet = Image.new("RGB", (cols * (W + 4) + 4, rows * (W + 4) + 4), (40, 40, 40))
for i, im in enumerate(ims):
    sheet.paste(im, (4 + (i % cols) * (W + 4), 4 + (i // cols) * (W + 4)))
sheet.save(out / "play_sheet.png")
print("sheet", out / "play_sheet.png")
