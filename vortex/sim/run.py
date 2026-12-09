"""Plays many games of Vortex with no drawing and reports how far each pilot gets and
what kills them.

    python3 sim/run.py [skill] [games] [seed] [-v]
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vortex"))
import tubes  # noqa: E402
import game as G  # noqa: E402
import pilot as P  # noqa: E402

G.setup(tubes)
P.setup(G)
skill = sys.argv[1] if len(sys.argv) > 1 else "average"
games = int(sys.argv[2]) if len(sys.argv) > 2 else 20
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
verbose = "-v" in sys.argv
random.seed(seed)
DT = 1 / 30
levels = []
causes = {}
times = []
flashes = 0
for n in range(games):
    g = G.Game()
    p = P.Pilot(skill)
    t = 0.0
    while g.state != G.OVER and t < 3 * 3600:
        p.update(g, DT)
        g.step(DT)
        for e in g.events:
            if e[0] == "dead":
                causes[e[1]] = causes.get(e[1], 0) + 1
                if verbose:
                    print("   level %d: %s at %.0f s" % (g.level, e[1], t))
            elif e[0] == "flash":
                flashes += 1
        g.events = []
        t += DT
    levels.append(g.level)
    times.append(t)
levels.sort()
print("%s: %d games, level reached median %d (%d..%d), game %.0f s median, deaths %s, flashes %.1f a game" % (
    skill, games, levels[len(levels) // 2], levels[0], levels[-1], sorted(times)[len(times) // 2], causes,
    flashes / games))
