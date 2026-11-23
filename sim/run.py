"""Runs Starlane's game logic on the PC, with nothing drawn, to find bugs and see how a
commander's career goes: trips, fights, docking, money, deaths.

    python3 sim/run.py [skill] [personality] [trips] [seed]
"""

import math
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "starlane"
sys.path.insert(0, str(HERE))

import galaxy  # noqa: E402
import market  # noqa: E402
import ships  # noqa: E402
import hulls  # noqa: E402
import space  # noqa: E402
import career  # noqa: E402

skill = sys.argv[1] if len(sys.argv) > 1 else "capable"
personality = sys.argv[2] if len(sys.argv) > 2 else "trader"
trips = int(sys.argv[3]) if len(sys.argv) > 3 else 20
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
verbose = "-v" in sys.argv
random.seed(seed)

market.setup(galaxy)
career.setup(galaxy, market, ships)
space.S, space.H, space.G = ships, hulls, galaxy

c = career.Career("Sim", personality, skill)
space.CAREER = c
w = space.World()
pilot = space.Pilot(skill, personality)
w.enter(c.here(), pilot, arriving=False)

DT = 1 / 30
stats = {"trips": 0, "deaths": 0, "pods": 0, "bumps": 0, "encounters": {}, "flight_s": [],
         "docks_failed": 0, "kills": 0, "stuck": 0}
t0 = time.time()
sim_time = 0.0
for trip in range(trips):
    here = c.here()
    plan = c.visit(here, 1.0)
    dest = plan["dest"]
    if verbose:
        print("day %3d at %-12s cr %6d -> %-12s sold %s bought %s kit %s" % (
            c.day, here.name, c.credits, dest.name if dest else None,
            [(market.GOODS[g][0], n) for g, n, p, _ in plan["sold"]],
            [(market.GOODS[g][0], n) for g, n, p in plan["bought"]], plan["kit"]))
    w.launch(c)
    flight = 0.0
    trail = []
    fight = 0.0
    phase_seen = set()
    while True:
        w.step(DT)
        flight += DT
        sim_time += DT
        phase_seen.add(w.phase)
        if pilot.fighting is not None:
            fight += DT
        elif fight > 0:
            stats.setdefault("fights", []).append(fight)
            fight = 0.0
        if int(flight * 30) % 150 == 0:
            pp = w.player
            near = sorted(((math.sqrt(b.dist2(pp)), space.ROLE_NAMES[b.role]) for b in w.bodies if b is not pp))[:3]
            trail.append("%5.0fs %-8s r=%6.0f spd %5.0f locked %d msg %-14s mode %d fight %s near %s" % (
                flight, space.PHASE_NAMES[w.phase], math.sqrt(pp.x ** 2 + pp.y ** 2 + pp.z ** 2), pp.speed, w.locked,
                w.message, pilot.mode, getattr(pilot.fighting, "label", None), [(int(d), r) for d, r in near]))
            del trail[:-30]
        for e in w.events:
            if e[0] == "encounter":
                stats["encounters"][e[1]] = stats["encounters"].get(e[1], 0) + 1
            elif e[0] == "bump":
                stats["bumps"] += 1
                who = "station" if e[1] is None else space.ROLE_NAMES[e[1].role]
                stats.setdefault("bumped", {})
                stats["bumped"][(who, space.PHASE_NAMES[w.phase])] = stats["bumped"].get((who, space.PHASE_NAMES[w.phase]), 0) + 1
            elif e[0] == "killed" and e[2] is w.player:
                stats["kills"] += 1
            elif e[0] == "destroyed":
                who = "station/planet" if e[1] is None else space.ROLE_NAMES[e[1].role]
                stats.setdefault("killers", {})
                stats["killers"][who] = stats["killers"].get(who, 0) + 1
            elif e[0] == "escaped":
                stats["escaped"] = stats.get("escaped", 0) + 1
            if verbose and e[0] in ("encounter", "destroyed", "docked", "launched", "arrive", "running"):
                print("   %6.1fs %-9s %s" % (flight, space.PHASE_NAMES[w.phase], " ".join(str(getattr(x, "name", getattr(x, "label", x))) for x in e)))
        w.events = []
        if w.jump_ready:
            c.jumped(dest)
            w.enter(dest, pilot, arriving=True)
            w.player.hull = w.player.hull  # carried over
            continue
        if w.phase == space.DOCKED:
            c.hull_share = w.player.hull / w.player.hull_max
            break
        if w.phase == space.LOST:
            stats["deaths"] += 1
            if "pod" in c.equipment:
                stats["pods"] += 1
                c.lost_ship()
            else:
                c = c.retire()
                space.CAREER = c
            w.enter(c.here(), pilot, arriving=False)
            break
        if flight > 600:
            stats["stuck"] += 1
            if "-t" in sys.argv:
                print("\n".join(trail))
            print("STUCK in", space.PHASE_NAMES[w.phase], "at", round(math.sqrt(w.player.x ** 2 + w.player.y ** 2 + w.player.z ** 2)),
                  "locked", w.locked, "msg", w.message, "pilot mode", pilot.mode, "fighting", getattr(pilot.fighting, "label", None))
            for b in w.bodies:
                if b is not w.player:
                    print("     ", space.ROLE_NAMES[b.role], b.label, "d=%.0f" % math.sqrt(b.dist2(w.player)), "state", b.state,
                          "target", getattr(b.target, "label", None), "hostile", w.hostile(b, w.player), w.hostile(w.player, b), "hp %.0f+%.0f" % (b.shield, b.hull))
            w.enter(c.here(), pilot, arriving=False)
            break
    stats["trips"] += 1
    stats["flight_s"].append(flight)

fs = stats["flight_s"]
print("%s %s: %d trips, mean flight %.0f s (max %.0f), deaths %d (pods %d), stuck %d, bumps %d, kills %d" % (
    skill, personality, stats["trips"], sum(fs) / len(fs), max(fs), stats["deaths"], stats["pods"],
    stats["stuck"], stats["bumps"], stats["kills"]))
print("   commander %s gen %d: %d cr, worth %d, ship %s, kit %s, rank %s, legal %s, day %d" % (
    c.name, c.generation, c.credits, c.worth(), c.ship, c.equipment, c.rank(), career.LEGAL[c.legal], c.day))
print("   bumped", stats.get("bumped"), " player hits %d/%d, others %d/%d" % (w.hits[1], w.shots[1], w.hits[0], w.shots[0]))
print("   killed by", stats.get("killers"), " enemies escaped", stats.get("escaped", 0))
ff = sorted(stats.get("fights", [0]))
print("   fights %d: median %.0f s, 80%% under %.0f s, longest %.0f s" % (len(ff), ff[len(ff) // 2], ff[int(len(ff) * 0.8)], ff[-1]))
print("   encounters", stats["encounters"], "  %.1f s real for %.0f s game" % (time.time() - t0, sim_time))
