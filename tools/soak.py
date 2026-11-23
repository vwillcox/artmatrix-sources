"""Runs Foundry through update() for a long time with the drawing switched off, for each
pilot skill, to find crashes and anything that grows without limit. PC only.

    uv run --with pillow --with numpy python tools/soak.py [minutes each] [seed]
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
mock.RENDER3D = False

minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 30
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
OUT = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad")
SAVE = str(OUT / "foundry_soak.json")
ERRORS = OUT / "errors.txt"
failures = 0
for skill in ("beginner", "average", "skilled", "expert"):
    random.seed(seed)
    for k in [k for k in sys.modules if k.startswith(str(ROOT))]:
        del sys.modules[k]
    mock.SETTINGS.clear()
    mock.SETTINGS.update({"skill": skill, "pace": "fast", "glow": "normal",
                          "order": "shuffle" if skill in ("average", "expert") else "order"})
    Path(SAVE).unlink(missing_ok=True)
    ERRORS.unlink(missing_ok=True)
    plugin = __import__(str(ROOT / "foundry"))
    plugin.SAVE = SAVE
    stubbed = False
    t0 = time.time()
    states = {}
    most = {"shots": 0, "booms": 0, "sparks": 0, "events": 0, "path": 0}
    try:
        for i in range(int(minutes * 60 * 30)):
            mock.clock["ms"] += 33
            if i % 9000 == 4500:
                mock.clock["ms"] += 60000  # off screen for a minute now and then
            if not stubbed and plugin.parts.get("vec") is not None:
                v = plugin.parts["vec"]
                for name in ("rect", "sprite", "line", "add_line", "glow", "edge", "dim", "tint"):
                    setattr(v, name, lambda *a: None)
                stubbed = True
            plugin.update()
            g = plugin.game
            if g is not None:
                key = "ladder" if plugin.ladder_t >= 0 else plugin.parts["game"].STATE_NAMES[g.state]
                states[key] = states.get(key, 0) + 1
                most["shots"] = max(most["shots"], len(g.shots))
                most["booms"] = max(most["booms"], len(g.booms))
                most["events"] = max(most["events"], len(g.events))
                if plugin.art is not None:
                    most["sparks"] = max(most["sparks"], plugin.art.sparks[0])
                if plugin.pilot is not None and getattr(plugin.pilot, "path", None) is not None:
                    most["path"] = max(most["path"], len(plugin.pilot.path))
    except Exception:
        failures += 1
        print("FAILED %s at frame %d" % (skill, i))
        traceback.print_exc()
        continue
    total = max(1, sum(states.values()))
    crashed = ERRORS.read_text().count("--- crash") if ERRORS.exists() else 0
    if crashed:
        failures += 1
        print(ERRORS.read_text()[-1500:])
    print("%-8s %4.0f s: games %d %s | caught crashes %d | most %s | %s" % (
        skill, time.time() - t0, len(plugin.history), plugin.history[-8:], crashed, most,
        " ".join("%s %d%%" % (k, 100 * n // total) for k, n in states.items())))
print("failures:", failures)
