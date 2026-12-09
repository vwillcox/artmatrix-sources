# Coast Road

A plugin for the Pimoroni Art Matrix: a road race that drives itself, seen from behind
a little open-top electric roadster, with no words on screen.

<img src="coast_road/thumbnail.png" width="256" alt="Coast Road on the matrix">

The roadster (mint green, with a glowing pink tail-light strip that brightens when it
brakes) races the clock down an endless winding road. Bends swing the road across the
screen, hills rise and fall and hide what is over the top, and the hills on the horizon
scroll round as the road turns. The road runs through stretches of:

| | |
| --- | --- |
| Cliffs | rock, a dark cliff edge and rolling surf beside the road, sea stacks, a lighthouse |
| Sands | beach and surf, beach huts, yachts out at sea |
| Harbour | a fishing village: colour-washed cottages, boats, lamp posts |
| Wind farm | turbines turning on the cliff tops or the fields |
| Woods, farm, village | pines and oaks, hedges and barns, cottages either side |
| Tunnels | a stepped hillside with a concrete mouth, orange lamps inside |
| Bridges | over an inlet, with rails and boats below |

Now and then the road forks. Signs with pictures (waves, trees, a house, a turbine)
show where each way goes, the driver keeps to one side, and the other road peels away;
the coast way and the inland way have their own stretches. The sky runs through the day:
dawn, noon, sunset (with the sun glittering on the sea), and night, with stars, the
moon, lit windows, a lighthouse beam and the roadster's headlights.

Traffic (cars in four colours, vans, buses and camper vans) keeps to its lanes at its
own pace and sometimes changes lane. The driver overtakes, slows for bends and for
traffic it can't get past, and at the lower skills sometimes clips a car: the roadster
spins round in a shower of sparks and loses most of its speed.

The time bar along the top runs down; driving through a gate arch at the end of each
stage tops it up (a little less each stage). When it runs out the roadster rolls to a
stop, the picture fades and a bar for each recent game rises, the best capped with a
little arch. Pips under the time bar count the stages done; the bar up the right edge is
the speed.

## Settings

| Setting | Choices |
| --- | --- |
| Driver | beginner, average, skilled, expert: usually about 5, 9, 14 and 18 stages |
| Scenery | mixed (forks between coast and inland), coast, forest, or night (mixed, always at night) |
| Traffic | light, normal, heavy |

The settings page also lists past games. They are saved to `/sd/coast_road/games.json`
when there is an SD card, otherwise beside the plugin.

## How it is drawn

Everything heavy is in `coast_road/vec.py`, in viper. `road()` projects every segment
edge ahead once, then paints the ground a row at a time from the bottom up as horizontal
spans (each row once, so hills hide what is behind them), with fog by distance and the
headlight pool as a second pass. `backdrop()` fills the rows above it a column at a time
(sky gradient, sun or moon with a halo, stars, two ridges, sea or land). `place()` turns
tunnels, bridges, gates, roadside sprites and traffic into a list of jobs, far to near,
and `run_jobs()` draws them: rectangles, lines and nearest-pixel scaled sprites from one
palette-indexed atlas. Colours are tables (8 fog levels, 2 headlight levels) rebuilt
twice a second for the time of day.

| File | Job |
| --- | --- |
| `coast_road/__init__.py` | settings, staged loading, the crash net, `update()`, the settings page |
| `coast_road/track.py` | the road: stretches, bends, hills, forks, gates, roadside things (no drawing) |
| `coast_road/game.py` | the race: the roadster, traffic, bumps, the clock and gates (no drawing) |
| `coast_road/pilot.py` | the driver and its four skills |
| `coast_road/art.py` | camera, colour tables, the roadster, sparks, HUD, scoreboard |
| `coast_road/vec.py` | the viper kernels |
| `coast_road/atlas.py` | sprites, made by `tools/sprites.py` (don't edit) |

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/coast_road` (it needs `uvx`,
which fetches `mpy-cross` 1.29). `tools/deploy.sh` copies that folder to
`/lib/plugins/coast_road` over USB a file at a time, resets the board and waits for its
web page. The firmware adds a new plugin switched off: switch it on from the board's
settings page. `python3 tools/package.py` writes the file list and hash into
`package.json`.

## Working on it

On a computer:

- `python3 sim/run.py [skill|all] [games] [seed] [traffic=..] [scenery=..]` plays many
  games with no drawing: stages reached, game length, bumps, time off the road, speed.
- `uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed]
  [name=..] [scenery=..] [phase=0.47] [end=S] [key=value]` plays through `update()`
  against `tools/mock.py` and saves frames and a contact sheet to `previews/`
  (`end=S` runs the clock out at S seconds to show the ending).
- `uv run --with pillow python tools/sprites.py` rebuilds the atlas from the pixel art
  and saves `previews/atlas.png`.
- `uv run --with pillow --with numpy python tools/soak.py [minutes] [seed]` runs every
  skill for a long time with drawing stubbed out, to catch crashes and growth.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=75 cap/run.sh plugin.py` runs it for 30 s,
printing frame times and saving three screenshots; `uv run --with pillow python
tools/sheet.py play_` turns them into a sheet.

Coast Road, its roadster, its scenery and look are original, in the spirit of the
behind-the-car arcade road racers.
