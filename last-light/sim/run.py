"""Plays many games of Last Light with no drawing and reports, for each pilot skill, the
waves reached, what put the lights out, how the flares were spent and how long the
games and the waves took. Plain Python: the pilot's viper sum runs as ordinary code.

    python3 sim/run.py [skill|all] [games] [seed] [-v]
"""
import builtins
import random
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# the board's compiler knows @micropython.viper without an import: here it does nothing
mp = types.ModuleType("micropython")
mp.viper = lambda f: f
mp.native = lambda f: f
builtins.micropython = mp
builtins.ptr32 = builtins.ptr8 = builtins.ptr16 = "ptr"
sys.path.insert(0, str(ROOT / "last_light"))
import town  # noqa: E402
import vec  # noqa: E402
import game as G  # noqa: E402
import pilot as P  # noqa: E402

G.setup(town)
P.setup(G, town, vec)
which = sys.argv[1] if len(sys.argv) > 1 else "all"
games = int(sys.argv[2]) if len(sys.argv) > 2 else 20
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
verbose = "-v" in sys.argv
DT = 1 / 30
LIMIT = 4 * 3600  # game seconds before a game is called a stall
skills = list(P.SKILLS) if which == "all" else [which]

for skill in skills:
    random.seed(seed)
    waves = []
    times = []
    lost = [0] * 6
    doused = 0
    used = 0
    kills = 0
    wasted = 0
    chains = []
    stalls = 0
    long_waves = 0
    cpu = 0.0
    wave_secs = []
    for n in range(games):
        g = G.Game()
        p = P.Pilot(skill)
        t = 0.0
        c0 = time.process_time()
        wave_start = 0.0
        last_wave = g.wave
        while g.state != G.OVER and t < LIMIT:
            p.update(g, DT)
            g.step(DT)
            if g.events:
                g.events = []
            t += DT
            if g.wave != last_wave:
                wave_secs.append(t - wave_start)
                if t - wave_start > 90:
                    long_waves += 1
                wave_start = t
                last_wave = g.wave
        cpu += time.process_time() - c0
        if t >= LIMIT:
            stalls += 1
        waves.append(g.wave)
        times.append(t)
        for k in range(6):
            lost[k] += g.lost_to[k]
        doused += g.doused
        used += g.flares_used
        kills += g.kills
        wasted += g.wasted
        chains.append(g.chains)
        if verbose:
            print("  game %2d: wave %2d, %4.0f s, kills %d, flares %d, chain %d, lost to %s" % (
                n, g.wave, t, g.kills, g.flares_used, g.chains,
                {G.KIND_NAMES[k]: v for k, v in enumerate(g.lost_to) if v}))
    ws = sorted(waves)
    ts = sorted(times)
    print("%-8s %d games: wave median %d (%d..%d), mean %.1f | game %.0f s median | kills/flare %.2f | "
          "wasted %d%% | longest chain %d | lights lost to %s, lighthouses doused %.1f a game | wave %.0f s mean | "
          "stalls %d, long waves %d | cpu %.2f s a game" % (
              skill, games, ws[len(ws) // 2], ws[0], ws[-1], sum(ws) / len(ws), ts[len(ts) // 2],
              kills / max(1, used), 100 * wasted // max(1, used), max(chains),
              {G.KIND_NAMES[k]: v for k, v in enumerate(lost) if v}, doused / games,
              sum(wave_secs) / max(1, len(wave_secs)), stalls, long_waves, cpu / games))
