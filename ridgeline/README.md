# Ridgeline

A plugin for the Pimoroni Art Matrix: a tank battle that plays itself, seen through the
periscope of a tank on an open plain, in glowing wireframe, with no words on screen.

<img src="ridgeline/thumbnail.png" width="256" alt="Ridgeline on the matrix">

The view is framed by an octagonal visor. Enemy machines come over the skyline in
waves:

| | |
| --- | --- |
| Heavy tanks | slow; they find a flank, stop, turn their turret and fire a shell. Two hits |
| Skimmers | fast, low and pointed; they circle, then make a run and fire a bolt |
| Walkers | hop between spots and lob mortars; a ring on the ground shows where one will land |
| Drones | the odd one homes in and bursts |

The plain is scattered with crystals (drawn see-through), broken pylons, wrecks and
blocks. Shells glance off them at a shallow angle, and every kill leaves a smoking hulk
to hide behind. When the tank is hit, the glass cracks and the view shakes.

The pilot looks for the most dangerous enemy, leads moving targets, keeps cover between
itself and the guns, and dodges by playing each way out forward. A beginner is slow to
notice things off to the side, aims badly, charges in and gets flanked. An expert sees
almost everything, aims true and rarely stands still.

Below the visor: life pips, the reload bar, a chevron for each battle won (a star for
ten) and a little tank for each kill (a medal for ten). Round the visor's edge, a ring of
sensor dots lights up at each enemy's bearing, red while it aims, with white flecks for
shots coming in. Each battle has its own sky: dusk mesas and a low sun, a storm with
lightning and rain, ice under an aurora, or ember spires below a ringed planet. After a
game the visor shows a bar for each recent game, kills high and battles as dots, with
the best marked.

## Settings

| Setting | Choices |
| --- | --- |
| Pilot | beginner, average, skilled, expert: usually reach battle 3, 5, 8 and about 10 |
| Sky | shifting (each battle the next), or always dusk, storm, ice or ember |
| Glow | moving lines leave a short fading trail |
| Pace | slow, normal, fast |

The settings page also lists past games. They are saved to `/sd/ridgeline/games.json`
when there is an SD card, otherwise beside the plugin.

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/ridgeline` (it needs `uvx`,
which fetches `mpy-cross` 1.29). `tools/deploy.sh` copies that folder to
`/lib/plugins/ridgeline` over USB a file at a time, resets the board and waits for its
web page. The firmware adds a new plugin switched off: switch it on from the board's
settings page. `tools/package.py` writes the file list and hash into `package.json` with
the catalogue's own generator.

## How it's made

- `ridgeline/__init__.py`: settings, loading in stages, the frame loop, the record of
  games and a crash net (a crash starts a new game; four in two minutes go to the
  firmware).
- `ridgeline/game.py`: the rules, with no drawing.
- `ridgeline/pilot.py`: the pilot at four skills.
- `ridgeline/art.py`: the look: camera, skies, visor, effects, panel and scoreboard.
- `ridgeline/vec.py`: viper kernels: whole models projected, back-face lit and clipped
  in one call, plus ground specks, skylines, sparks, rain and flat lines.
- `ridgeline/shapes.py`: the models, made by `tools/forge.py`.

World units are kept as integers in sixteenths and angles in 1024ths of a turn, so the
kernels need no floats.

## Working on it

On a computer:

- `python3 sim/run.py [skill|all] [games] [seed]` plays many games with no drawing and
  reports battles reached, kills, aim and what hit the tank.
- `uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed]
  [battle=N] [name=play] [palette=...] [skill=...]` plays the plugin through `update()`
  against `tools/mock.py` and saves frames and a contact sheet to `previews/`.
- `tools/soak.py [hours] [seed]` runs every skill for hours of game time with the drawing
  switched off, to catch crashes and anything that grows.
- `tools/profile.py [seconds] [battle] [skill] [palette]` estimates the board's frame
  time from a run here: it times the plain Python and counts the kernels' memory
  accesses. `tools/profile.py vortex` fits its Python factor to Vortex's measured 15 ms.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=75 cap/run.sh plugin.py` times 30 seconds of
play and saves three screenshots to `cap/out`, and `TIME=75 cap/run.sh profile.py` times
each part of a frame on battle 12. `uv run --with pillow python tools/sheet.py play_`
turns the screenshots into a sheet.

The machines, skies and look are original, in the spirit of the vector arcade tank
games.
