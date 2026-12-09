"""Runs Last Light through update() for a long time with drawing switched off, for each
pilot skill, to find crashes and anything that grows without limit. PC only.

    uv run --with pillow --with numpy python tools/soak.py [minutes each] [seed]

A crash inside update() is caught by the plugin's own crash net, so this also checks the
error log it writes. Each skill runs with different settings (pace, glow, sky). At the
end it prints, for each, the games played, the waves reached, and the largest size seen
of every list or table that could grow.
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

# real pictures (the viper helpers need pixel buffers) that skip the drawing itself
for name in ("clear", "rectangle", "put", "line", "circle", "blit"):
    setattr(mock.Picture, name, lambda self, *a: None)
builtins.screen = mock.Picture(128, 128)
builtins.image = mock.Picture

minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 30
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
SCRATCH = Path("/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad")
SAVE = SCRATCH / "last_light_soak.json"
ERRORS = SCRATCH / "last_light_soak_errors.txt"
RUNS = (
    ("beginner", {"pace": "fierce", "glow": "on", "sky": "mixed"}),
    ("average", {"pace": "normal", "glow": "off", "sky": "dusk"}),
    ("skilled", {"pace": "calm", "glow": "on", "sky": "aurora"}),
    ("expert", {"pace": "fierce", "glow": "on", "sky": "night"}),
)
STUB = ("line", "streak", "ring", "glow", "fade", "pixels", "stars", "sky", "rect", "reflect",
        "ripple", "tower", "dots")
failures = 0


def emptied(fb, p, ps, *a):
    ps[0] = 0  # particles: as if they all burned out


for skill, settings in RUNS:
    random.seed(seed)
    for k in [k for k in sys.modules if k.startswith(str(ROOT))]:
        del sys.modules[k]
    mock.SETTINGS.clear()
    mock.SETTINGS.update(dict(settings, skill=skill))
    SAVE.unlink(missing_ok=True)
    ERRORS.unlink(missing_ok=True)
    plugin = __import__(str(ROOT / "last_light"))
    plugin.SAVE = str(SAVE)
    plugin.error_log = lambda: str(ERRORS)
    stubbed = False
    t0 = time.time()
    states = {}
    most = {}
    games = 0
    i = 0

    def note(key, n):
        if n > most.get(key, 0):
            most[key] = n

    try:
        for i in range(int(minutes * 60 * 30)):
            mock.clock["ms"] += 33
            if i % 9000 == 4500:
                mock.clock["ms"] += 60000  # off screen for a minute now and then
            if not stubbed and plugin.parts.get("vec") is not None:
                v = plugin.parts["vec"]
                for name in STUB:
                    setattr(v, name, lambda *a: None)
                v.sparks = emptied
                v.smoke = emptied
                stubbed = True
            plugin.update()
            g = plugin.game
            if g is None:
                continue
            key = "ladder" if plugin.ladder_t >= 0 else plugin.parts["game"].STATE_NAMES[g.state]
            states[key] = states.get(key, 0) + 1
            note("threats", len(g.threats))
            note("flares", len(g.flares))
            note("blooms", len(g.blooms))
            note("events", len(g.events))
            note("queue", len(g.queue))
            a = plugin.art
            if a is not None:
                note("inks", len(a.inks))
                note("tally windows", len(a.tally_windows))
            note("history", len(plugin.history))
            note("crashes", len(plugin.crashes))
    except Exception:
        failures += 1
        print("FAILED %s at frame %d" % (skill, i))
        traceback.print_exc()
        continue
    crashed = (ERRORS.exists() and ERRORS.read_text().strip()) or plugin.crashes
    if crashed:
        failures += 1
        print("CRASHES caught by the plugin's net for %s:" % skill)
        print(ERRORS.read_text()[-3000:] if ERRORS.exists() else plugin.crashes)
    total = max(1, sum(states.values()))
    print("%-8s %-30s %4.0f s: games %d, waves %s | most %s | %s" % (
        skill, " ".join("%s=%s" % kv for kv in settings.items()), time.time() - t0, len(plugin.history),
        plugin.history[-10:], ", ".join("%s %d" % kv for kv in most.items()),
        " ".join("%s %d%%" % (k, 100 * n // total) for k, n in states.items())))
print("failures:", failures)
