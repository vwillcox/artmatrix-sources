"""Plays many games of Delve with no drawing and reports how far each pilot gets: caves
cleared, deaths by cause, stalls (the pilot blowing itself up because it was stuck) and
how long each cave takes.

    python3 sim/run.py [skill|all] [games] [seed] [-v] [-j jobs] [size]
"""
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402,F401  (the board's builtins: viper, ptr32 ...)

sys.path.insert(0, str(ROOT / "delve"))
import cave as C  # noqa: E402
import pilot as P  # noqa: E402
import game as G  # noqa: E402

G.setup(C, P)
MAX_CAVES = 40
TICK_S = G.TICK / 1000


def play(args):
    skill, seed, size, verbose = args
    g = G.Game(skill, size, seed)
    ticks = 0
    log = []
    t0 = time.perf_counter()
    while not g.done and g.level <= MAX_CAVES and ticks < 200000:
        g.tick()
        ticks += 1
        for e in g.fx:
            if e[0] == "died" and verbose:
                log.append("   cave %d: %s after %d ticks (%d/%d gems)" % (
                    g.level, g.s.cause, g.t, g.s.got, g.quota))
        g.fx = []
    return {"caves": g.cleared, "deaths": g.deaths, "cave_ticks": g.cave_ticks, "ticks": ticks,
            "tricks": g.tricks, "gems": g.gems, "log": log, "cpu": time.perf_counter() - t0}


def report(skill, games, seed, size, verbose, jobs):
    with Pool(jobs) as pool:
        res = pool.map(play, [(skill, seed * 1000 + k, size, verbose) for k in range(games)])
    caves = sorted(r["caves"] for r in res)
    deaths = {}
    for r in res:
        for k, v in r["deaths"].items():
            deaths[k] = deaths.get(k, 0) + v
    ct = sorted(t for r in res for t in r["cave_ticks"])
    med = ct[len(ct) // 2] * TICK_S if ct else 0
    game_s = sorted(r["ticks"] * TICK_S for r in res)
    if verbose:
        for r in res:
            print("\n".join(r["log"]))
    print("%-8s %d games: caves cleared median %d (%d..%d), mean %.1f; cave %.0f s median (%.0f..%.0f); "
          "game %.0f s median; deaths %s; stalls %d; boulder drops %.1f a game; cpu %.1f s a game" % (
              skill, games, caves[len(caves) // 2], caves[0], caves[-1], sum(caves) / games, med,
              ct[0] * TICK_S if ct else 0, ct[-1] * TICK_S if ct else 0, game_s[len(game_s) // 2],
              dict(sorted(deaths.items(), key=lambda kv: -kv[1])), deaths.get("stuck", 0),
              sum(r["tricks"] for r in res) / games, sum(r["cpu"] for r in res) / games))


if __name__ == "__main__":
    argv = [a for a in sys.argv[1:]]
    verbose = "-v" in argv
    jobs = os.cpu_count()
    if "-j" in argv:
        jobs = int(argv[argv.index("-j") + 1])
        del argv[argv.index("-j"):argv.index("-j") + 2]
    argv = [a for a in argv if a != "-v"]
    skill = argv[0] if argv else "average"
    games = int(argv[1]) if len(argv) > 1 else 12
    seed = int(argv[2]) if len(argv) > 2 else 1
    size = argv[3] if len(argv) > 3 else "normal"
    for sk in (P.SKILLS if skill == "all" else (skill,)):
        report(sk, games, seed, size, verbose, jobs)
