# Times each part of a Vortex frame on the board, on a busy late level, for 15 seconds,
# from this computer (over mpremote mount). Prints the mean ms per frame of each part.
# Nothing is written to the board.
import time

SECONDS = 15
LEVEL = 20

plugin = __import__("/remote/vortex")
plugin.SAVE = "/remote/cap/out/games.json"
plugin.skill = "expert"
while plugin.game is None:
    plugin.update()
plugin.game.start_level(LEVEL)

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
for name in ("draw_tube", "draw_thing", "draw_threads", "draw_shots", "draw_ship", "draw_stars", "draw_parts",
             "hud", "events"):
    timed(A, name, name)
timed(plugin.parts["vec"], "fade", "fade")
timed(plugin.parts["game"].Game, "step", "game step")
timed(plugin.parts["pilot"].Pilot, "update", "pilot")
timed(plugin, "run", "whole frame")

start = time.ticks_ms()
frames = 0
while time.ticks_diff(time.ticks_ms(), start) < SECONDS * 1000:
    plugin.update()
    frames += 1
g = plugin.game
print("level %d, %s, %d frames, things %d, sparks %d" % (
    g.level, plugin.parts["game"].STATE_NAMES[g.state], frames, len(g.things), plugin.art.sparks[0]))
for label in sorted(spent, key=lambda k: -spent[k]):
    print("%-12s %5.1f ms a frame" % (label, spent[label] / 1000 / frames))
print("CAPTURE DONE")
