"""Forces the loss of the commander's ship in a fight, with a pirate going after the pod,
and saves the sequence to previews/lost_*.png and lost_sheet.png. A seed decides whether
the pod gets away.

    uv run --with pillow --with numpy python tools/lost.py [seed] [every]
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
every = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
random.seed(seed)
save = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/lost.json")
save.unlink(missing_ok=True)
plugin = __import__(str(ROOT / "starlane"))
plugin.SAVE = str(save)
drawing = [False]
wire = None


def gate(fn):
    def wrapped(*a):
        return fn(*a) if drawing[0] else 0
    return wrapped


def tick():
    global wire
    mock.clock["ms"] += 33
    if plugin.parts.get("wire") is not None and wire is None:
        wire = plugin.parts["wire"]
        for name in ("draw", "dots", "fade", "line", "ring"):
            setattr(wire, name, gate(getattr(wire, name)))
    plugin.update()


# on to the trip in
for _ in range(20000):
    tick()
    g = plugin.game
    if g is not None and g.mode == "flight" and g.w.phase == plugin.parts["space"].TRAVEL:
        break
SP = plugin.parts["space"]
w = g.w
p = w.player
pirate = w.spawn("gadfly", SP.PIRATE, p.x - p.fx * 260 + p.rx * 40, p.y - p.fy * 260, p.z - p.fz * 260, skill="capable")
pirate.face(p.fx, p.fy, p.fz)
pirate.target = p
w.destroy(p, pirate)
pod = w.player_pod
w.pod_hunter = pirate
pirate.target = pod
pirate.patience = random.uniform(3.0, 11.0)
out = ROOT / "previews"
for old in out.glob("lost_[0-9]*.png"):
    old.unlink()
shots = []
t = 0.0
next_shot = 0.0
outcome = None
while t < 26:
    keep = t >= next_shot
    drawing[0] = keep
    tick()
    t += 0.033
    if g.mode == "docked" and outcome is None:
        outcome = "memorial" if g.item == 4 else "pod away"
    if keep:
        label = g.mode if g.mode != "docked" else ("trade", "hangar", "chart", "tube", "memorial")[g.item]
        if g.mode == "lost":
            label += "_" + ("cockpit", "chase", "flyby", "enemy", "station", "rear", "wide", "ahead", "pod")[g.shot]
        if g.mode == "lost" and pod is not None:
            print("%5.1fs %-14s pod hull %5.1f alive %d | hunter gap %5.0f state %d target pod %d speed %4.0f" % (
                t, label, pod.hull, pod.alive, pod.dist2(pirate) ** 0.5, pirate.state, pirate.target is pod, pirate.speed))
        path = out / ("lost_%03d_%s.png" % (len(shots), label))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
    if g.mode == "docked" and g.item not in (4,) and outcome == "pod away" and len(shots) > 3:
        break
    if outcome == "memorial" and g.item != 4:
        break
print("outcome:", outcome, " frames:", len(shots))
from PIL import Image  # noqa: E402
ims = [Image.open(q) for q in shots]
cols = 8
rows = (len(ims) + cols - 1) // cols
w0, h0 = ims[0].size
sheet = Image.new("RGB", (cols * (w0 // 2 + 4), rows * (h0 // 2 + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((w0 // 2, h0 // 2)), ((i % cols) * (w0 // 2 + 4), (i // cols) * (h0 // 2 + 4)))
sheet.save(out / "lost_sheet.png")
print("sheet", out / "lost_sheet.png")
