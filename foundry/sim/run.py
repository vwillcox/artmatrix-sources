"""Plays many games of Foundry with no drawing and reports how far each pilot gets, what
scraps the robot, how long levels take, and how often the pilot gets lost or stuck.

    uv run --with numpy --with pillow python sim/run.py [skill] [games] [seed] [-v] [order=shuffle]
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402,F401  (micropython.viper for vec.py)

sys.path.insert(0, str(ROOT / "foundry"))
import cells  # noqa: E402
import vec  # noqa: E402
import level  # noqa: E402
import game as G  # noqa: E402
import pilot as P  # noqa: E402

level.setup(cells)
G.setup(vec, cells)
P.setup(G, vec, cells, level)
PATHS = sorted((ROOT / "foundry" / "data").glob("lv*.bin"))
CACHE = {}


def loader(n):
    if n not in CACHE:
        CACHE[n] = level.Level(str(PATHS[n]))
    return CACHE[n]


def play(skill, seed, verbose=False, limit=2 * 3600, shuffle=False):
    random.seed(seed)
    order = list(range(len(PATHS)))
    if shuffle:
        random.shuffle(order)
    g = G.Game(loader, len(PATHS), order)
    p = P.Pilot(skill)
    dt = 1 / 30
    t = 0.0
    deaths = {}
    level_times = []
    level_start = 0.0
    cpu = time.process_time()
    while g.state != G.OVER and t < limit:
        p.update(g, dt)
        g.step(dt)
        for e in g.events:
            if e[0] == "dead":
                deaths[e[1]] = deaths.get(e[1], 0) + 1
                if verbose:
                    print("   %s L%d: scrapped by %s at %.0f s (level time %.0f s)" % (
                        skill, g.stage + 1, e[1], t, g.level_t))
            elif e[0] == "exit":
                level_times.append(t - level_start)
                if verbose:
                    print("   %s L%d cleared in %.0f s, hp %d, charge %d, kills %d" % (
                        skill, g.stage + 1, t - level_start, g.hp, g.charge, g.kills))
            elif e[0] in ("level", "retry"):
                level_start = t
        g.events = []
        t += dt
    return dict(stage=g.stage, deaths=deaths, time=t, level_times=level_times, kills=g.kills,
                shots=g.shots_fired, hits=g.hits, cpu=time.process_time() - cpu, pstats=dict(p.stats))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-") and "=" not in a]
    opts = dict(a.split("=") for a in sys.argv[1:] if "=" in a)
    skills = [args[0]] if args and args[0] != "all" else list(P.SKILLS)
    games = int(args[1]) if len(args) > 1 else 10
    seed = int(args[2]) if len(args) > 2 else 1
    verbose = "-v" in sys.argv
    for skill in skills:
        rs = [play(skill, seed + k, verbose, shuffle=opts.get("order") == "shuffle") for k in range(games)]
        stages = sorted(r["stage"] for r in rs)
        deaths = {}
        for r in rs:
            for k, v in r["deaths"].items():
                deaths[k] = deaths.get(k, 0) + v
        lts = [x for r in rs for x in r["level_times"]]
        shots = sum(r["shots"] for r in rs)
        hits = sum(r["hits"] for r in rs)
        ps = {}
        for r in rs:
            for k, v in r["pstats"].items():
                ps[k] = ps.get(k, 0) + v
        print("%-8s %d games: levels cleared median %d (%d..%d), game %.0f s median, level %.0f s median, "
              "accuracy %d%%, kills %.0f a game, deaths %s, pilot %s, cpu %.1f s a game" % (
                  skill, games, stages[len(stages) // 2], stages[0], stages[-1],
                  sorted(r["time"] for r in rs)[len(rs) // 2], sorted(lts)[len(lts) // 2] if lts else 0,
                  100 * hits // max(1, shots), sum(r["kills"] for r in rs) / games, deaths,
                  {k: round(v / games, 1) for k, v in ps.items()}, sum(r["cpu"] for r in rs) / games))


if __name__ == "__main__":
    main()
