"""Runs Ridgeline through its frame loop for hours of game time with the drawing kernels
switched off, for every pilot skill and sky, to find crashes and anything that grows
without limit. The crash net is bypassed, so any exception stops the run. PC only.

    uv run --with pillow --with numpy python tools/soak.py [hours each] [seed]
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

# real pictures (the kernels need pixel buffers) that skip the drawing itself
for name in ("clear", "rectangle", "put", "line", "circle", "blit"):
    setattr(mock.Picture, name, lambda self, *a: None)
builtins.screen = mock.Picture(128, 128)
builtins.image = mock.Picture

hours = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/ridgeline_soak.json"
KERNELS = ("world", "segs", "circles", "ground", "sky", "aurora", "rain", "line", "lines", "ring", "rect",
           "sprite", "fade", "fill", "mask", "copy", "blips")
failures = 0
runs = (("beginner", "shifting"), ("average", "storm"), ("skilled", "ice"), ("expert", "shifting"))
for skill, palette in runs:
    random.seed(seed)
    for k in [k for k in sys.modules if k.startswith(str(ROOT))]:
        del sys.modules[k]
    mock.SETTINGS.clear()
    mock.SETTINGS.update({"skill": skill, "palette": palette, "pace": "fast", "glow": "on"})
    Path(SAVE).unlink(missing_ok=True)
    plugin = __import__(str(ROOT / "ridgeline"))
    plugin.SAVE = SAVE
    stubbed = False
    t0 = time.time()
    states = {}
    most = {}
    frames = int(hours * 3600 * 30 / 1.25)  # pace "fast" runs 1.25x
    i = 0
    try:
        for i in range(frames):
            mock.clock["ms"] += 33
            if i % 9000 == 4500:
                mock.clock["ms"] += 60000  # off screen for a minute now and then
            if not stubbed and plugin.parts.get("vec") is not None:
                v = plugin.parts["vec"]
                for name in KERNELS:
                    setattr(v, name, lambda *a: 0)
                v.motes = lambda fb, ps, *a: ps.__setitem__(0, max(0, ps[0] - 20))  # sparks die off
                stubbed = True
            plugin.run()
            g = plugin.game
            if g is None:
                continue
            key = "ladder" if plugin.ladder_t >= 0 else plugin.parts["game"].STATE_NAMES[g.state]
            states[key] = states.get(key, 0) + 1
            if i % 30 == 0:
                a = plugin.art
                p = plugin.pilot
                for label, n in (("shots", len(g.shots)), ("foes", len(g.foes)), ("obstacles", len(g.obstacles)),
                                 ("events", len(g.events)), ("debris", len(a.debris)), ("blasts", len(a.blasts)),
                                 ("beams", len(a.beams)), ("blinks", len(a.blink_list)), ("inks", len(a.inks)),
                                 ("cracks", len(a.cracks)), ("sparks due", len(a.motes_due)), ("motes", a.motes[0]), ("known", len(p.known)),
                                 ("skies", len(a.skies)), ("history", len(plugin.history))):
                    if n > most.get(label, -1):
                        most[label] = n
    except Exception:
        failures += 1
        print("FAILED %s/%s at frame %d" % (skill, palette, i))
        traceback.print_exc()
        continue
    total = max(1, sum(states.values()))
    games = plugin.history
    print("%-8s %-8s %4.0f s for %.1f h of play: %d games, battles %s | %s" % (
        skill, palette, time.time() - t0, hours, len(games), [b for b, k in games[-8:]],
        " ".join("%s %d%%" % (k, 100 * n // total) for k, n in states.items())))
    print("         most at once: %s" % " ".join("%s %d" % kv for kv in most.items()))
print("failures:", failures)
