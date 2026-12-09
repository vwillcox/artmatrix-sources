# Times each part of a Ridgeline frame on the board on a busy battle, for 20 seconds,
# from this computer (over mpremote mount). Prints the mean ms per frame of each part,
# then saves one screenshot to cap/out/busy_00.raw. Nothing is written to the board.
#
#   TIME=75 cap/run.sh profile.py
import time

SECONDS = 20
BATTLE = 12

plugin = __import__("/remote/ridgeline")
plugin.SAVE = "/remote/cap/out/games.json"
plugin.skill = "expert"
while plugin.game is None:
    plugin.update()
plugin.game.start_battle(BATTLE)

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
for name in ("draw_sky", "draw_field", "draw_things", "draw_shots", "draw_rings", "sights", "draw_cracks", "new_battle",
             "hud", "events"):
    timed(A, name, name)
V = plugin.parts["vec"]
for name in ("fade", "fill", "ground", "motes", "mask", "rain", "copy", "blips", "lines"):
    timed(V, name, "vec." + name)
timed(plugin.parts["game"].Game, "step", "game step")
timed(plugin.parts["pilot"].Pilot, "update", "pilot")
timed(plugin, "run", "whole frame")

start = time.ticks_ms()
frames = 0
worst = 0
while time.ticks_diff(time.ticks_ms(), start) < SECONDS * 1000:
    t0 = time.ticks_ms()
    plugin.update()
    worst = max(worst, time.ticks_diff(time.ticks_ms(), t0))
    frames += 1
g = plugin.game
print("battle %d, %s, %d frames, worst %d ms, foes %d, shots %d, motes %d" % (
    g.battle, plugin.parts["game"].STATE_NAMES[g.state], frames, worst, len(g.foes), len(g.shots),
    plugin.art.motes[0]))
for label in sorted(spent, key=lambda k: -spent[k]):
    print("%-14s %5.2f ms a frame" % (label, spent[label] / 1000 / frames))
with open("/remote/cap/out/busy_00.raw", "wb") as fh:
    fh.write(memoryview(screen))
print("CAPTURE DONE")
