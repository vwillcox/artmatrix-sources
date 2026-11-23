# Times Skyguard on a busy late wave on the board: the expert pilot from wave 14, for 25
# seconds, from this computer (over mpremote mount), with the time each part of a frame
# takes. Saves one screenshot to cap/out/busy_00.raw. Nothing is written to the board.
#
#   TIME=75 cap/run.sh busy.py
import time
import gc

SECONDS = 25
WAVE = 14

plugin = __import__("/remote/skyguard")
plugin.SAVE = "/remote/cap/out/games.json"
plugin.skill = "expert"
while plugin.game is None or plugin.art is None:
    plugin.update()
plugin.pilot = plugin.parts["pilot"].Pilot("expert")
plugin.game.start_wave(WAVE)

spent = {}


def timed(owner, name, label):
    fn = getattr(owner, name)

    def wrapped(*a):
        t0 = time.ticks_us()
        r = fn(*a)
        spent[label] = spent.get(label, 0) + time.ticks_diff(time.ticks_us(), t0)
        return r
    setattr(owner, name, wrapped)


A = plugin.parts["art"].Art
for name in ("backdrop", "draw_pods", "draw_foes", "draw_shots", "draw_ship", "draw_sparks", "draw_rocks",
             "hud", "events"):
    timed(A, name, name)
timed(plugin.parts["game"].Game, "step", "game step")
timed(plugin.parts["pilot"].Pilot, "update", "pilot")
timed(plugin, "run", "whole frame")

start = time.ticks_ms()
frames = 0
worst = 0
shot = None
while time.ticks_diff(time.ticks_ms(), start) < SECONDS * 1000:
    t0 = time.ticks_ms()
    plugin.update()
    worst = max(worst, time.ticks_diff(time.ticks_ms(), t0))
    frames += 1
    if shot is None and time.ticks_diff(time.ticks_ms(), start) > 15000:
        shot = bytes(memoryview(screen))
g = plugin.game
print("wave %d, %s, %d frames, worst %d ms, foes %d, bolts %d, sparks %d" % (
    g.wave, plugin.parts["game"].STATE_NAMES[g.state], frames, worst, len(g.foes), len(g.bolts),
    plugin.art.sparks[0]))
for label in sorted(spent, key=lambda k: -spent[k]):
    print("%-12s %5.2f ms a frame" % (label, spent[label] / 1000 / frames))
if shot is not None:
    with open("/remote/cap/out/busy_00.raw", "wb") as fh:
        fh.write(shot)
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
