# Last Light

A plugin for the Pimoroni Art Matrix: a city-defence game that plays itself. A little
harbour town at night, under a sky of falling meteor fragments and embers, with no words
on screen.

<img src="last_light/thumbnail.png" width="256" alt="Last Light on the matrix">

Three lighthouses stand on the quay among ten lit towers and houses. Each sends up
glowing flares. A flare climbs to a point (never higher than about a fifth of the way
down the sky) and opens into a ring of light, and anything the ring touches bursts. A
burst makes its own smaller ring in its own colour, which can catch others, so one flare
can set off a chain. A building that's hit goes dark and smokes. A lighthouse that's hit
is put out for the rest of the wave, and its flares with it. The game ends when every
window in town is dark: the lighthouse lamps go out one by one and the scene fades.

| | |
| --- | --- |
| Fragments | orange embers falling in showers out of one patch of sky |
| Splitters | violet, throbbing faster until they break into two or three pieces |
| Heavies | slow red rocks that take two rings: the first cracks them white-hot |
| Streaks | fast ice-blue lines |
| Gliders | burning kites that cross the sky dropping embers |

Each wave is longer and faster than the one before, and has a new sky colour, rolled up
from the horizon. Between waves the flares left over and then the lit windows are counted
up as rows of dots across the sky, each window flashing as it's counted. After every third
wave a dark building is lit again. After a game a tower rises for each recent game, as
tall as the waves it lasted, and the best one carries a lamp.

The only display is little pictures. Two rows of pips under each lighthouse show its
flares left this wave (red if it has been put out). At the top left are the waves: a gold
block for every five and a dot for each one more.

## The pilot

The pilot predicts where each falling thing will be and picks a lighthouse and a point
for the bloom. Better pilots notice sooner, think more often, aim truer, judge speed
better, and leave alone strays heading for dark buildings or bare quay. They also look
for points where one ring catches a cluster, wait for that when there's time, and
don't send a second flare after something a ring is already going to catch. Beginners
react late, lead their shots badly, fire at everything and often double up, so they
run out of flares.

`python3 sim/run.py all 20` (20 games each, seed 1):

| Pilot | Waves (median, range) | Game | Kills a flare | Flares wasted |
| --- | --- | --- | --- | --- |
| Beginner | 8 (7..9) | 3 min | 0.87 | 34% |
| Average | 11 (9..13) | 4.5 min | 0.90 | 31% |
| Skilled | 19 (12..22) | 9 min | 1.45 | 0% |
| Expert | 29 (17..42) | 15 min | 1.49 | 1% |

## Settings

| Setting | Choices |
| --- | --- |
| Pilot | beginner, average, skilled, expert |
| Pace | calm, normal, fierce (the whole game at 0.8, 1 or 1.3 times speed) |
| Glow | long glowing trails and echoing, glowing rings; off gives short trails and plain rings |
| Sky | the colours each wave's sky is chosen from: all, night blues, dusk, aurora |

The settings page also lists past games. They are saved to `/sd/last_light/games.json`
when there's an SD card, otherwise beside the plugin.

## How it's built

- `last_light/town.py`: the town as numbers: the quay, the sea, the lighthouses, ten
  buildings and every window.
- `game.py`: the rules, with no drawing: waves, showers, the five kinds of threat,
  flares, rings, chains, hits, the tally and relighting.
- `pilot.py`: the player.
- `art.py`: the drawing. The sky, town and sea's reflection are painted once into a
  background picture, and only the columns of a building are repainted when it changes.
  Each frame copies that picture, ripples the sea rows, and adds what moves as glowing
  lines, rings, soft glows and sparks.
- `vec.py`: viper helpers: glowing gradient trails, additive rings and glows, sparks,
  smoke, stars, the sky and sea painters, and the pilot's sums (`near`, `cover`,
  `middle`), so its search costs almost nothing per candidate.
- `__init__.py`: settings, staged loading, the crash net (a traceback goes to
  `errors.txt` beside the save file and a new game starts), and the scoreboard.

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/last_light` (about 52 kB, 9
files). `tools/deploy.sh` copies that folder to `/lib/plugins/last_light` over USB a file
at a time, resets the board and waits for its web page. `tools/package.py` writes the
file list and hash into `package.json`, as the plugins catalogue does.

## Working on it

On a computer:

- `python3 sim/run.py [skill|all] [games] [seed] [-v]` plays games with no drawing and
  prints waves reached, what put the lights out, kills per flare, wasted flares, stalls
  and CPU time.
- `uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [wave=N] [name=x] [from=S] [thumb=S] [skill=...]`
  plays through `update()` against `tools/mock.py` and saves frames and a contact sheet to
  `previews/`.
- `tools/soak.py [minutes] [seed]` runs every skill (each with different settings) for a
  long time with drawing stubbed out, checks the crash log, and prints the largest size of
  everything that could grow.
- `tools/estimate.py [wave] [skill] [seconds]` guesses the board's frame time. It scales
  this computer's Python time by a ratio taken from Vortex's measured frames, and adds the
  helpers' pixel counts and the background copy. It's only a guide.

On the board, from this computer over `mpremote mount` (nothing is written to the
board, and it's always reset afterwards): `TIME=75 cap/run.sh plugin.py` starts at wave
12, prints mean and worst frame times every 5 s, saves three screenshots to `cap/out`
(`tools/sheet.py ll_` turns them into PNGs) and ends with `CAPTURE DONE`.

The game, its look and its name are original, in the spirit of the arcade city-defence
games.
