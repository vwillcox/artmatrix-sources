"""Runs the whole plugin through update() for hours of game time with drawing switched off,
for each skill and way of life, to find crashes and things that grow without limit.

    python3 tools/soak.py [minutes of game time each] [seed]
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


# real pictures (the viper code needs their pixel buffers) that skip the actual drawing
for name in ("clear", "rectangle", "put", "line", "circle", "blit"):
    setattr(mock.Picture, name, lambda self, *a: None)
builtins.screen = mock.Picture(128, 128)
builtins.image = mock.Picture
minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 60
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/soak.json"
failures = 0
totals = {"insured": 0, "retired": 0, "jumps": 0}
SKILL_LIST = [a.split("=")[1] for a in sys.argv if a.startswith("skill=")] or ("rookie", "capable", "veteran", "ace")
WAY_LIST = [a.split("=")[1] for a in sys.argv if a.startswith("way=")] or ("trader", "hunter", "miner", "pirate", "explorer")
for skill in SKILL_LIST:
    for way in WAY_LIST:
        random.seed(seed)
        for k in [k for k in sys.modules if k.startswith(str(ROOT))]:
            del sys.modules[k]
        mock.SETTINGS.clear()
        mock.SETTINGS.update({"skill": skill, "personality": way, "pace": "fast", "glow": "on"})
        Path(SAVE).unlink(missing_ok=True)
        plugin = __import__(str(ROOT / "starlane"))
        plugin.SAVE = SAVE
        wire_done = False
        deaths = []
        hooked = False
        t0 = time.time()
        frames = int(minutes * 60 * 30)
        modes = {}
        try:
            for i in range(frames):
                mock.clock["ms"] += 33
                if i % 9000 == 4500:
                    mock.clock["ms"] += 60000  # off screen for a minute now and then
                if not wire_done and plugin.parts.get("wire") is not None:
                    w = plugin.parts["wire"]
                    for name in ("draw", "line", "ring", "dots", "fade"):
                        setattr(w, name, lambda *a: 0)
                    wire_done = True
                if not hooked and plugin.parts.get("space") is not None:
                    SP = plugin.parts["space"]
                    original = SP.World.event

                    def event(self, kind, *a, _o=original, _sp=SP):
                        if kind in ("pod chased", "pod lost"):
                            deaths.append("[%s]" % kind)
                        if kind == "destroyed":
                            by = a[0] if a else None
                            who = _sp.ROLE_NAMES[by.role] if by is not None else "crash"
                            pod = "pod" in _sp.CAREER.equipment
                            deaths.append("%s%s@%s" % (who, "" if pod else "!", _sp.PHASE_NAMES[self.phase]))
                        return _o(self, kind, *a)
                    SP.World.event = event
                    CA = plugin.parts["career"]
                    lo, ro = CA.Career.lost_ship, CA.Career.retire

                    def lost_ship(self, _o=lo):
                        deaths.append("[insured d%d]" % self.day)
                        return _o(self)

                    def retire(self, _o=ro):
                        deaths.append("[RETIRED d%d %s]" % (self.day, ",".join(self.equipment)))
                        return _o(self)
                    CA.Career.lost_ship, CA.Career.retire = lost_ship, retire
                    hooked = True
                plugin.update()
                g = plugin.game
                if g is not None:
                    modes[g.mode] = modes.get(g.mode, 0) + 1
        except Exception:
            failures += 1
            print("FAILED %s %s at frame %d" % (skill, way, i))
            traceback.print_exc()
            continue
        g = plugin.game
        c = g.career
        v = g.v
        print("%-8s %-8s %5.0f s: day %3d jumps %3d gen %d %-7s cr %6d kills %3d deaths %d | bodies %d sparks %d "
              "inks %d pens %d glyphs %d models %d | %s" % (
                  skill, way, time.time() - t0, c.day, c.jumps, c.generation, c.ship, c.credits, c.kills, c.deaths,
                  len(g.w.bodies), len(g.w.sparks), len(v.inks), len(v.pens), len(g.s.glyph_cache), len(v.models),
                  " ".join("%s %d%%" % (m, 100 * n // max(1, sum(modes.values()))) for m, n in modes.items())))
        totals["insured"] += sum(1 for d in deaths if d.startswith("[insured"))
        totals["retired"] += sum(1 for d in deaths if d.startswith("[RETIRED"))
        totals["chased"] = totals.get("chased", 0) + deaths.count("[pod chased]")
        totals["jumps"] += c.jumps + sum(int(f[3]) for f in c.fame) if False else 0
        if deaths:
            print("  -> deaths (! = no pod):", " ".join(deaths))
print("failures:", failures, " ships lost with a pod:", totals["insured"], " careers ended:", totals["retired"], " pods chased:", totals.get("chased", 0))
