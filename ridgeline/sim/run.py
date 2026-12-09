"""Plays many games of Ridgeline with no drawing and reports how far each pilot gets,
what hits it, how well it shoots, and whether battles stall.

    python3 sim/run.py [skill|all] [games] [seed] [-v]
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ridgeline"))
import game as G  # noqa: E402
import pilot as P  # noqa: E402

P.setup(G)
args = [a for a in sys.argv[1:] if not a.startswith("-")]
which = args[0] if args else "all"
games = int(args[1]) if len(args) > 1 else 20
seed = int(args[2]) if len(args) > 2 else 1
verbose = "-v" in sys.argv
DT = 1 / 30
LIMIT = 4 * 3600  # game seconds before a game is called off


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0


def play(skill):
    random.seed(seed)
    battles, kills, times, cpu = [], [], [], []
    hurt = {}
    stalls = 0
    long_battle = 0
    fired = hits = 0
    kinds = [0, 0, 0, 0]
    for n in range(games):
        g = G.Game()
        p = P.Pilot(skill)
        t = 0.0
        last_kill = 0.0
        stalled = False
        c0 = time.process_time()
        while g.state != G.OVER and t < LIMIT:
            p.update(g, DT)
            g.step(DT)
            for e in g.events:
                if e[0] == "hurt":
                    hurt[e[1]] = hurt.get(e[1], 0) + 1
                    if verbose:
                        print("   battle %d: hit by %s at %.0f s (%d pips left)" % (g.battle, e[1], t, g.pips))
                elif e[0] == "kill":
                    last_kill = t
                elif e[0] == "battle":
                    last_kill = t
            g.events = []
            if g.state == G.FIGHT and t - last_kill > 90 and not stalled:
                stalled = True
                stalls += 1
                if verbose:
                    print("   battle %d: STALL at %.0f s, foes %s" % (
                        g.battle, t, [(G.KIND_NAMES[f.kind], int(f.x), int(f.z)) for f in g.foes]))
            if g.state == G.FIGHT and g.battle_t > 240 and g.battle_t - DT <= 240:
                long_battle += 1
            t += DT
        cpu.append(time.process_time() - c0)
        battles.append(g.battle)
        kills.append(g.kills)
        times.append(t)
        fired += g.fired
        hits += g.hits
        for k in range(4):
            kinds[k] += g.kills_by[k]
        if verbose:
            print("  game %d: battle %d, %d kills, %.0f s, %s" % (n + 1, g.battle, g.kills, t, g.cause))
    game_minutes = sum(times) / 60
    print("%-8s %d games: battle median %d (%d..%d), kills median %d (%d..%d), game %.0f s median (%.0f..%.0f)" % (
        skill, games, median(battles), min(battles), max(battles), median(kills), min(kills), max(kills),
        median(times), min(times), max(times)))
    print("         hit by %s | aim %d%% of %d rounds | kills %s | stalls %d, battles over 4 min %d | "
          "PC cpu %.2f s per game minute" % (
              dict(sorted(hurt.items(), key=lambda kv: -kv[1])), 100 * hits // max(1, fired), fired,
              dict(zip(G.KIND_NAMES, kinds)), stalls, long_battle, sum(cpu) / max(1e-9, game_minutes)))


for skill in (("beginner", "average", "skilled", "expert") if which == "all" else (which,)):
    play(skill)
