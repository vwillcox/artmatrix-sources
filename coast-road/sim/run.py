"""Plays many games of Coast Road with no drawing and reports how far each driver gets:
stages reached, how long a game lasts, bumps into traffic, time spent off the road,
average speed, and the CPU time the game and driver take a game.

    python3 sim/run.py [skill|all] [games] [seed] [traffic=normal] [scenery=mixed] [-v]
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "coast_road"))
import atlas  # noqa: E402
import track as T  # noqa: E402
import game as G  # noqa: E402
import pilot as P  # noqa: E402

T.setup(atlas)
G.setup(T, atlas)
P.setup(G, T)
args = [a for a in sys.argv[1:] if "=" not in a and a != "-v"]
opts = dict(a.split("=") for a in sys.argv[1:] if "=" in a)
which = args[0] if args else "all"
games = int(args[1]) if len(args) > 1 else 20
seed = int(args[2]) if len(args) > 2 else 1
verbose = "-v" in sys.argv
DT = 1 / 30
skills = ("beginner", "average", "skilled", "expert") if which == "all" else (which,)
for skill in skills:
    rng = random.Random(seed)
    stages, lengths, hits, rough, speeds, cpu, stalls = [], [], [], [], [], [], 0
    for n in range(games):
        g = G.Game(opts.get("scenery", "mixed"), opts.get("traffic", "normal"), rng)
        p = P.Pilot(skill, rng)
        t = 0.0
        t0 = time.process_time()
        slow_t = 0.0
        stalled = False
        while not (g.state == G.OVER and g.state_t > 1.0) and t < 3 * 3600:
            p.update(g, DT)
            g.step(DT)
            if g.state == G.RACE and g.v < 3:
                slow_t += DT
                if slow_t > 5 and not stalled:
                    stalled = True
            else:
                slow_t = 0.0
            if verbose:
                for e in g.events:
                    if e[0] in ("hit", "gate"):
                        print("   %6.1f s stage %d: %s" % (t, g.stage, e))
            g.events = []
            t += DT
        cpu.append(time.process_time() - t0)
        if stalled:
            stalls += 1
        stages.append(g.stage)
        lengths.append(g.played)
        hits.append(g.hits)
        rough.append(g.rough_t)
        speeds.append((g.z - T.START_AT) / max(1.0, g.played))
    srt = sorted(stages)
    print("%-8s %d games: stages median %d (%d..%d), game %.0f s median, bumps %.1f a game, off road %.1f s, "
          "speed %.1f, stalls %d, cpu %.2f s a game (%.2f ms a step)" % (
              skill, games, srt[len(srt) // 2], srt[0], srt[-1], sorted(lengths)[len(lengths) // 2],
              sum(hits) / games, sum(rough) / games, sum(speeds) / games, stalls, sum(cpu) / games,
              1000 * sum(cpu) / max(1.0, sum(lengths) * 30)))
