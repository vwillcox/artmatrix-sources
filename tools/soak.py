"""Runs Skyguard through update() for a long time with the drawing kernels switched off
(the sparks still run, as they hold their own list), for each pilot skill, to find
crashes and anything that grows without limit. PC only.

    uv run --with pillow --with numpy python tools/soak.py [minutes of game time each] [seed]
"""
import builtins
import random
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

for name in ("clear", "rectangle", "put", "line", "circle", "blit"):
    setattr(mock.Picture, name, lambda self, *a: None)
builtins.screen = mock.Picture(128, 128)
builtins.image = mock.Picture

minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 60
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/skyguard/soak.json"
Path(SAVE).parent.mkdir(parents=True, exist_ok=True)
STUB = ("backdrop", "spires", "moon", "ellipse", "blit", "gather", "lance", "flame", "minimap", "line", "ring", "bar")
failures = 0
total = 0.0
for skill in ("beginner", "average", "skilled", "expert"):
    random.seed(seed)
    for k in [k for k in sys.modules if k.startswith(str(ROOT))]:
        del sys.modules[k]
    mock.SETTINGS.clear()
    mock.SETTINGS.update({"skill": skill, "speed": "fast", "trails": "on", "look": "varied"})
    Path(SAVE).unlink(missing_ok=True)
    plugin = __import__(str(ROOT / "skyguard"))
    plugin.SAVE = SAVE
    stubbed = False
    t0 = time.time()
    states = {}
    most = {}
    frames = int(minutes * 60 * 30)
    try:
        for i in range(frames):
            mock.clock["ms"] += 33
            if i % 9000 == 4500:
                mock.clock["ms"] += 60000  # off screen for a minute now and then
            if not stubbed and plugin.parts.get("vec") is not None:
                v = plugin.parts["vec"]
                for name in STUB:
                    setattr(v, name, lambda *a: None)
                stubbed = True
            plugin.update()
            g = plugin.game
            if g is None:
                continue
            key = "ladder" if plugin.ladder_t >= 0 else plugin.parts["game"].STATE_NAMES[g.state]
            states[key] = states.get(key, 0) + 1
            a = plugin.art
            for label, n in (("foes", len(g.foes)), ("bolts", len(g.bolts)), ("mines", len(g.mines)),
                             ("lances", len(g.lances)), ("pods", len(g.pods)), ("events", len(g.events)),
                             ("sparks", a.sparks[0]), ("inks", len(a.inks)), ("cracks", len(a.cracks)),
                             ("plan", len(g.plan)), ("history", len(plugin.history)),
                             ("threats", len(plugin.pilot.threats))):
                if n > most.get(label, 0):
                    most[label] = n
    except Exception:
        failures += 1
        print("FAILED %s at frame %d" % (skill, i))
        traceback.print_exc()
        continue
    total += minutes
    n = max(1, sum(states.values()))
    print("%-8s %4.0f s for %.0f min: games %d, waves %s | most %s | %s" % (
        skill, time.time() - t0, minutes, len(plugin.history), plugin.history[-8:],
        " ".join("%s %d" % kv for kv in most.items()),
        " ".join("%s %d%%" % (k, 100 * v // n) for k, v in states.items())))
print("game time %.1f hours, failures: %d" % (total / 60, failures))
