# Skyguard

A plugin for the Pimoroni Art Matrix: a side-scrolling planet-defence shooter that plays
itself, on a glowing alien world, with no words on screen and no sound.

<img src="skyguard/thumbnail.png" width="256" alt="Skyguard on the matrix">

A small dart-shaped ship with a long plasma flame flies left and right over a planet that
wraps round (eight screens wide). Little domed pods walk about on the ground. Things come
for them:

| | |
| --- | --- |
| Raiders | violet claw-craft that swoop down, grab a pod and climb away with it. Shoot one and its pod falls: the ship can catch it and set it down. A pod dropped from too high doesn't survive |
| Hunters | a raider that gets a pod off the top of the screen turns into a fast, jittery red hunter that chases the ship and shoots |
| Sowers | slow green discs that leave a trail of blinking mines in the air |
| Hives | amber clusters that burst into a swarm of three motes when hit |
| Brutes | heavy armoured eyes that take four hits and fire spreads of three |

The ship's lance is a bright core with two strands twisting round it. It has a few
shockwaves (an expanding ring that clears the screen) and an emergency warp to somewhere
random, which goes wrong one time in six.

Lose every pod and the planet cracks: glowing fissures spread through the ground, its
layers turn to lava, and it breaks up and falls away. The waves after that are fought in
open space, against hunters, until a new planet rises from below a few waves later and
new pods beam down. Every fifth wave, settlers top the pods back up.

The screen: a strip across the top shows the whole planet as dots, curving like a
planet's edge, with brackets round what's on screen (pods cyan, raiders violet, a raider
with a pod flashing red and white, hunters orange, sowers green, hives amber, brutes
blue, the ship white). Spare ships are
little ships bottom left, shockwaves are pips bottom right. The planet is drawn in layers
for depth: two layers of stars, a ringed moon, a far mountain range at half speed, the
ground with its glowing ridge and wavy coloured strata, and dark rocks in front that move
faster than the ground. After a game, a bar for each recent game (the wave it reached)
rises over the planet, with the best capped in white.

## The pilot

It reads the whole planet from the minimap and picks the raider nearest to getting away
with a pod that it can still reach, turns, chases it and lances it; catches falling pods
and carries them down; otherwise hunts the nearest foe. Before every move it plays a few
options a moment ahead in its head (up or down a little or a lot, or flat out along the
planet either way) against the shots and rammers it has noticed, and takes the first
that comes through clear. It saves the shockwave for when nothing clears, a crowd, or a
pod about to be carried off; it warps only when a hit is certain.

Lower skills look less often and less far ahead, notice less, misjudge braking (so they
overshoot), fire when not quite lined up or hesitate when they are, misjudge catches,
read only part of the minimap, and panic with the shockwave or the warp when things get
busy.

## Settings

| Setting | Choices |
| --- | --- |
| Pilot | beginner, average, skilled, expert: usually reach wave 9, 11, 18 and about 24 |
| Speed | normal, fast (1.3 times) |
| Planet look | varied (a new colour scheme for every planet), or always violet, emerald, ember, ice, coral or acid |
| Trails | the ship's exhaust leaves a fading trail |

The settings page also lists past games. They are saved to `/sd/skyguard/games.json`
when there is an SD card, otherwise beside the plugin; the game works fully without one.

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/skyguard` (it needs `uvx`,
which fetches `mpy-cross` 1.29; `__init__.py` ships as source). `tools/deploy.sh` copies
that folder to `/lib/plugins/skyguard` over USB a file at a time, resets the board and
waits for its web page. The firmware adds a new plugin switched off: switch it on from the
board's settings page. `python3 tools/package.py` rewrites `skyguard/package.json` (file
list and hash) with the artmatrix-plugins catalogue's own generator.

## Working on it

The plugin is `skyguard/`:

- `__init__.py`: settings, loading in stages over several frames, the crash net (errors
  go to `errors.txt` beside the saved games, and a new game starts), `update()`, the
  record of games and the settings page's `process_config()` and `games_rows()`.
- `game.py`: the rules, with no drawing. `pilot.py`: the pilot. `art.py`: all drawing.
- `vec.py`: viper kernels that write straight into the framebuffer: the whole backdrop a
  column at a time, sprites, sprites assembling from scattered points, the lance, the
  flame, sparks, the minimap, the moon, lines, rings and bars.
- `planet.py`: the planet's shapes (sums of waves round its width, carved in viper),
  used by the rules for the ground and by the drawing for everything else.

On a computer:

- `python3 sim/run.py [skill|all] [games] [seed] [-v]` plays many games with no drawing
  and reports the waves reached, what killed the ship, pods saved and lost, planets
  cracked, shockwaves, warps, stalled waves and CPU time.
- `uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [wave=N] [name=x] [skill=..] [look=..]`
  plays the plugin through `update()` against `tools/mock.py` and saves frames and a
  contact sheet to `previews/`.
- `tools/scenes.py crack|over|busy` forces the planet cracking (and the new one rising),
  the end of a game and its scoreboard, or a crowded late wave.
- `tools/soak.py [minutes] [seed]` runs every skill for a long time with the drawing
  switched off, to catch crashes and anything that grows.
- `tools/thumb.py [seconds] [seed]` saves a frame as the thumbnail.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=75 cap/run.sh plugin.py` runs it for 30 s,
printing mean and worst frame times and saving three screenshots to `cap/out`;
`TIME=75 cap/run.sh busy.py` does a late wave with the expert and times each part of a
frame. `uv run --with pillow python tools/sheet.py play_` turns the screenshots into a
contact sheet.

The game, its look, its enemies and its pilot are original, in the spirit of the
side-scrolling planet-defence shooters.
