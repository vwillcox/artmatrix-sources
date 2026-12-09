"""Plays many games of Skyguard with no drawing and reports, for a pilot skill, how far
each game gets, what kills the ship, what happens to the pods, stalls and CPU time.

    python3 sim/run.py [skill|all] [games] [seed] [-v]
"""
import builtins
import random
import sys
import time
import types
from pathlib import Path

# the board's viper compiler, as plain Python (planet.carve runs as ordinary code)
mp = types.ModuleType("micropython")
mp.viper = lambda f: f
mp.native = lambda f: f
mp.const = lambda v: v
sys.modules["micropython"] = mp
builtins.micropython = mp
builtins.ptr8 = builtins.ptr16 = builtins.ptr32 = "ptr"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skyguard"))
import planet  # noqa: E402
import game as G  # noqa: E402
import pilot as P  # noqa: E402

G.setup(planet)
P.setup(G)
args = [a for a in sys.argv[1:] if not a.startswith("-")]
which = args[0] if args else "all"
games = int(args[1]) if len(args) > 1 else 20
seed = int(args[2]) if len(args) > 2 else 1
verbose = "-v" in sys.argv
DT = 1 / 30
STALL = 240.0  # a wave this long (s) counts as stalled
LIMIT = 2 * 3600  # a game this long is stopped


def play(skill):
    random.seed(seed)
    waves = []
    causes = {}
    times = []
    cpu = []
    stalls = 0
    shocks = 0
    warps = 0
    saved = lost = cracks = planets = 0
    biggest = [0, 0, 0, 0]
    for n in range(games):
        t0 = time.process_time()
        g = G.Game()
        p = P.Pilot(skill)
        t = 0.0
        wave_start = 0.0
        stalled = False
        while g.state != G.OVER and t < LIMIT:
            p.update(g, DT)
            g.step(DT)
            for e in g.events:
                k = e[0]
                if k == "dead":
                    causes[e[1]] = causes.get(e[1], 0) + 1
                    if verbose:
                        print("   wave %d: %s at %.0f s" % (g.wave, e[1], t))
                elif k == "shock":
                    shocks += 1
                elif k == "warp_out":
                    warps += 1
                elif k == "wave":
                    wave_start = t
                    stalled = False
                elif k == "shatter":
                    cracks += 1
                elif k == "landed":
                    planets += 1
            g.events = []
            if not stalled and g.state == G.PLAY and t - wave_start > STALL:
                stalled = True
                stalls += 1
                if verbose:
                    print("   stall: wave %d, foes %s, plan %d" % (
                        g.wave, [G.KIND_NAMES[f.kind] + "/%d" % f.state for f in g.foes], len(g.plan)))
            biggest[0] = max(biggest[0], len(g.foes))
            biggest[1] = max(biggest[1], len(g.bolts))
            biggest[2] = max(biggest[2], len(g.mines))
            biggest[3] = max(biggest[3], len(g.pods))
            t += DT
        waves.append(g.wave)
        times.append(t)
        cpu.append(time.process_time() - t0)
        saved += g.saved
        lost += g.lost
        if verbose:
            print("  game %d: wave %d, %.0f s, saved %d, lost %d" % (n + 1, g.wave, t, g.saved, g.lost))
    waves.sort()
    times.sort()
    print("%-8s %d games: wave median %d (%d..%d), game median %.0f s, cpu %.2f s/game (%.0f us/step)" % (
        skill, games, waves[len(waves) // 2], waves[0], waves[-1], times[len(times) // 2],
        sum(cpu) / games, 1e6 * sum(cpu) / max(1.0, sum(times) * 30)))
    print("         deaths %s" % dict(sorted(causes.items(), key=lambda kv: -kv[1])))
    print("         a game: pods saved %.1f, lost %.1f, planets cracked %.1f, new planets %.1f, "
          "shockwaves %.1f, warps %.1f; stalls %d; most foes %d, bolts %d, mines %d, pods %d" % (
              saved / games, lost / games, cracks / games, planets / games, shocks / games, warps / games,
              stalls, *biggest))


for skill in (P.SKILLS if which == "all" else [which]):
    play(skill)
