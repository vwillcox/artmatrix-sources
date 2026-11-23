"""Runs Delve through update() for hours of play on this computer with the drawing
switched off, looking for crashes, and checks the cave each tick: one digger (while it's
alive), every creature on its own tile, nothing out of range. Reports games, caves,
deaths by cause and stalls. Crashes are not caught: the first one stops the run. PC only.

    uv run --with pillow --with numpy python tools/soak.py [hours] [seed] [key=value ...]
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

args = [a for a in sys.argv[1:] if "=" not in a]
for a in sys.argv[1:]:
    if "=" in a:
        k, v = a.split("=", 1)
        mock.SETTINGS[k] = v
hours = float(args[0]) if args else 3
random.seed(int(args[1]) if len(args) > 1 else 1)

plugin = __import__(str(ROOT / "delve"))
plugin.SAVE = str(ROOT / "previews" / "soak_games.json")  # not beside the plugin
plugin.update = plugin.run  # no crash net: a crash should stop the soak
stubbed = False
frames = int(hours * 3600 * 30)
games = 0
caves = []
deaths = {}
checks = 0
bad = 0
most = {"sparks": 0, "booms": 0, "mons": 0}
last_game = None
t0 = time.perf_counter()


def check(g):
    global bad
    s = g.s
    C = plugin.parts["cave"]
    n = s.W * s.H
    diggers = sum(1 for i in range(n) if s.g[i] == C.DIGGER)
    want = 1 if s.alive and g.state in (1, 0) else None
    problems = []
    if want is not None and diggers != want:
        problems.append("diggers %d" % diggers)
    if s.alive and s.g[s.py * s.W + s.px] != C.DIGGER and g.state in (0, 1):
        problems.append("digger not at %d,%d" % (s.px, s.py))
    for m in s.mons:
        if s.g[m[2] * s.W + m[1]] != m[0]:
            problems.append("creature %s lost at %d,%d" % (m[0], m[1], m[2]))
    if any(t >= C.KINDS for t in s.g):
        problems.append("tile out of range")
    for x in range(s.W):
        if s.g[x] not in (C.STEEL,) or s.g[(s.H - 1) * s.W + x] != C.STEEL:
            problems.append("edge broken")
            break
    if problems:
        bad += 1
        if bad <= 5:
            print("BAD cave %d state %d: %s" % (g.level, g.state, ", ".join(problems)))


try:
    for i in range(frames):
        mock.clock["ms"] += 33 if i % 7 else 34
        if i % 54000 == 27000:
            mock.clock["ms"] += 45000  # off screen for a while now and then
        if not stubbed and plugin.parts.get("vec") is not None:
            v = plugin.parts["vec"]
            for name in ("rect", "cave", "sprite", "lsprite", "pixels", "iris", "fade", "glow"):
                setattr(v, name, lambda *a: None)
            stubbed = True
        g0 = plugin.game
        plugin.update()
        g = plugin.game
        if g is None or g.s is None:  # loading, or its first cave still being made
            continue
        if g is not last_game:
            if last_game is not None:
                games += 1
                caves.append(last_game.cleared)
                for k, n in last_game.deaths.items():
                    deaths[k] = deaths.get(k, 0) + n
            last_game = g
        if i % 4 == 0:
            check(g)
            checks += 1
        a = plugin.art
        most["sparks"] = max(most["sparks"], a.ps[0])
        most["booms"] = max(most["booms"], len(g.s.boom))
        most["mons"] = max(most["mons"], len(g.s.mons))
except Exception:
    print("FAILED at frame", i, "(%.2f hours)" % (i / 30 / 3600))
    traceback.print_exc()
g = plugin.game
for k, n in g.deaths.items():
    deaths[k] = deaths.get(k, 0) + n
print("%.1f hours of play: %d games over (caves cleared %s), this game at cave %d | deaths %s, stalls %d | "
      "checks %d, bad %d | most %s | %.0f s on this computer" % (
          hours, games, caves, g.level, deaths, deaths.get("stuck", 0), checks, bad, most,
          time.perf_counter() - t0))
