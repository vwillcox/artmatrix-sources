"""Forces Skyguard's big moments and saves them as frames and a contact sheet in
previews/<scene>_*.png and <scene>_sheet.png. PC only.

    uv run --with pillow --with numpy python tools/scenes.py crack|over|busy [every] [key=value ...]

crack: every pod is lost, the planet cracks and falls away, then open space and, three
       waves on, a new planet rising
over:  the last ship is lost, the game ends and the scoreboard of recent games shows
busy:  a late wave (14) with the expert, for a crowded screen
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

scene = sys.argv[1] if len(sys.argv) > 1 else "crack"
every = float(sys.argv[2]) if len(sys.argv) > 2 and "=" not in sys.argv[2] else 0.4
opts = dict(a.split("=") for a in sys.argv[2:] if "=" in a)
mock.SETTINGS.update(opts)
random.seed(7)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/skyguard/scenes.json")
save.parent.mkdir(parents=True, exist_ok=True)
save.unlink(missing_ok=True)
plugin = __import__(str(ROOT / "skyguard"))
plugin.SAVE = str(save)


def tick():
    mock.clock["ms"] += 33
    plugin.update()


while plugin.game is None:
    tick()
G = plugin.parts["game"]
g = plugin.game
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob(scene + "_[0-9]*.png"):
    old.unlink()
shots = []


def run(seconds, every, until=None):
    t = 0.0
    next_shot = 0.0
    while t < seconds:
        tick()
        t += 0.033
        if t >= next_shot:
            gg = plugin.game
            label = "ladder" if plugin.ladder_t >= 0 else "W%02d_%s" % (gg.wave, G.STATE_NAMES[gg.state])
            path = out / ("%s_%03d_%s.png" % (scene, len(shots), label))
            mock.save(str(path))
            shots.append(path)
            next_shot += every
        if until is not None and until():
            return


if scene == "crack":
    for _ in range(int(3 / 0.033)):
        tick()
    # the raiders win: every pod but one gone, and the last one carried off
    for p in g.pods[1:]:
        p.state = G.GONE
    run(1.0, 1.0)
    p = g.pods[0]
    p.state = G.GONE
    g.lost += 1
    g.check_pods()
    run(5.5, every)
    # three waves of open space, cleared at once, then the new planet
    for _ in range(G.SPACE_WAVES):
        run(3.0, 1.5)
        g.plan = []
        for f in g.foes:
            f.alive = False
        run(G.CLEAR_TIME + 0.5, 1.5)
    run(G.RISE_TIME + 3.0, every)
elif scene == "over":
    plugin.history[:] = [6, 14, 9, 22, 11, 17, 27, 13]
    for _ in range(int(4 / 0.033)):
        tick()
    g.lives = 1
    g.die("bolt")
    run(16, every, until=lambda: plugin.game is not g)
elif scene == "busy":
    plugin.pilot = plugin.parts["pilot"].Pilot("expert")
    g.start_wave(14)
    g.set_state(G.PLAY)
    run(24, every * 2)
print(scene, "frames", len(shots))
from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in shots]
cols = 6
rows = (len(ims) + cols - 1) // cols
w, h = ims[0].size
sheet = Image.new("RGB", (cols * (w // 2 + 4), rows * (h // 2 + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((w // 2, h // 2)), ((i % cols) * (w // 2 + 4), (i // cols) * (h // 2 + 4)))
sheet.save(out / (scene + "_sheet.png"))
print("sheet", out / (scene + "_sheet.png"))
