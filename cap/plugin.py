# Runs Delve on the board from this computer (over mpremote mount) for SECONDS, timing
# every frame and the parts of it (the cave's tick, the pilot's thinking, the drawing),
# printing a summary every 5 seconds with the free memory, and saving screenshots to
# cap/out (dl_00 .. dl_05) every few seconds. The game record and any error log are sent
# here too; the only thing the board may get is an empty /sd/delve folder, made when the
# plugin is imported (if there's an SD card).
#
#   TIME=75 cap/run.sh plugin.py      (cave 1)
#   TIME=75 cap/run.sh busy.py        (the same from cave 18: more creatures, moss)
import gc
import time

SECONDS = globals().get("SECONDS", 60)
LEVEL = globals().get("LEVEL", 1)
SHOTS = (6, 14, 24, 34, 44, 54)  # seconds in

plugin = __import__("/remote/delve")
plugin.SAVE = "/remote/cap/out/games.json"
timed = {"tick": [0, 0, 0], "decide": [0, 0, 0], "draw": [0, 0, 0]}  # calls, total us, worst us


def timer(name, fn):
    rec = timed[name]

    def run(*a):
        t0 = time.ticks_us()
        out = fn(*a)
        took = time.ticks_diff(time.ticks_us(), t0)
        rec[0] += 1
        rec[1] += took
        if took > rec[2]:
            rec[2] = took
        return out
    return run


start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
worst_moment = 0  # the worst frame outside play: openings, exits, deaths, cave changes
worst_moment_all = 0
shot = 0
wrapped = False


def save(n):
    with open("/remote/cap/out/dl_%02d.raw" % n, "wb") as fh:
        fh.write(memoryview(screen))


while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.art is None:
        print("load step %d took %d ms, free %d kB" % (plugin.loading, took, gc.mem_free() // 1024))
        continue
    if not wrapped:
        G = plugin.parts["game"]
        G.Game.tick = timer("tick", G.Game.tick)
        G.Game.decide = timer("decide", G.Game.decide)
        A = plugin.parts["art"]
        A.Art.draw = timer("draw", A.Art.draw)
        if LEVEL > 1:  # start further in: that cave is made instead (a step a frame if still loading)
            plugin.game.level = LEVEL
            plugin.game.fx = []
            plugin.game.prepare(LEVEL, 0)
            if plugin.game.s is not None:
                plugin.game.start()
        wrapped = True
        print("loaded in %d ms, free %d kB" % (elapsed, gc.mem_free() // 1024))
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if plugin.game.s is None or plugin.game.state != 1 or plugin.ladder_t >= 0:
        worst_moment = max(worst_moment, took)
        worst_moment_all = max(worst_moment_all, took)
    if shot < len(SHOTS) and elapsed > SHOTS[shot] * 1000:
        save(shot)
        shot += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        g = plugin.game
        parts = ", ".join("%s mean %.1f worst %.1f ms" % (k, v[1] / max(1, v[0]) / 1000, v[2] / 1000)
                          for k, v in timed.items())
        print("%5.1fs cave %d state %d gems %d/%d lives %d | frame mean %d ms, worst %d ms, worst outside play %d ms | %s | free %d kB" % (
            elapsed / 1000, g.level, getattr(g, "state", -1), g.s.got if getattr(g, "s", None) else 0, g.quota if getattr(g, "s", None) else 0, g.lives,
            total // max(1, frames), worst, worst_moment, parts, gc.mem_free() // 1024))
        frames = 0
        total = 0
        worst = 0
        worst_moment = 0
        for v in timed.values():
            v[0] = v[1] = v[2] = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
g = plugin.game
print("cave %d, cleared %d, deaths %s, worst frame outside play over the run %d ms" % (
    g.level, g.cleared, g.deaths, worst_moment_all))
print("CAPTURE DONE")
