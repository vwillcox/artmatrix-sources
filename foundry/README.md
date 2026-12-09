# Foundry

A first-person corridor shooter for the Pimoroni Art Matrix (128x128) that plays itself.
A small maintenance robot works its way through a half-abandoned foundry: conveyor halls,
molten channels, furnaces and rusting steel. It uses an arc welder against welding arms
that swing out of the walls, rolling crusher drums, hovering spark drones and, on the
casting floor, a press-walker. To leave a level it finds the coloured keys, opens the
doors and reaches the green exit pad. It is drawn in textured 3D with the firmware's
pico3d renderer. There is no text on screen and no sound.

The plugin is in `foundry/`, with category "3D".

## What's on screen

- A 3D view, 128x112, with the arc welder at the bottom.
- A 16-pixel HUD strip with:
  - a health bar;
  - charge pips;
  - key icons (cyan, magenta, green);
  - a row of level-progress dots.
- The screen edges flash red on the side a hit came from.
- Between games, a ladder shows how many levels each recent game cleared.

## Settings

- **Pilot**: beginner, average, skilled or expert. Lower skills react later, aim worse,
  get lost, waste charge and forget to pick up kits.
- **Pace**: slow, normal or fast.
- **Glow**: dim, normal or bright. Sets how much light the molten metal and furnaces
  throw on the walls.
- **Level order**: in order, or shuffled each time round.
- **Forget past games**: clears the record of games.

## How it is built

### Levels

Levels are ASCII maps in `levels/`. `tools/levels.py` compiles each map on the PC into
`foundry/data/lvN.bin` and writes a preview to `previews/map_lvN.png`. Each file holds:

- the grid and the things in it;
- the doors;
- baked light, one byte per face corner, indexing a 255-entry palette;
- a potentially-visible set for each 2x2 block of cells, so the board only walks the
  cells that can be seen.

### Pictures

- `tools/texgen.py` makes the 16 wall and floor tiles procedurally (`tex.bin`, a
  128x128 atlas).
- `tools/spritegen.py` renders the enemies and pickups from small 3D models at 8 angles
  (`spr.bin`). It also paints the tool (`tool.bin`).

All the data comes to about 89 KB.

### On the board

- **`view.py`** builds one pico3d mesh per open cell, a slice at a time while the level
  loads. Each frame it draws the doors, then the visible cells nearest first, then up to
  18 cut-out sprite cards.
- **`game.py`** runs the rules.
- **`pilot.py`** is the player:
  - it keeps a map of what it has seen and plans a route to kits, charge, keys and the
    exit, exploring frontiers when it doesn't know the way;
  - it fights by facing threats, strafing, dodging slag and retreating along its trail.
- **`art.py`** draws the arc, sparks, tool, HUD and transitions.
- **`vec.py`** holds the viper kernels: the visible-set walk, line of sight, the BFS
  that the routes use, and the 2D drawing.

## Frame budget

| Part | Cost |
| --- | --- |
| Visible cells | up to about 57 a frame (view sets average 60–81, at most 150 per block, before the view-wedge test) |
| Triangles | at most about 180 (2 per face) |
| Sprite quads | up to 18 |
| 3D, estimated by `tools/mock.py` from the board's measured rates | mean about 9 ms, worst about 12 ms |
| Game, pilot and 2D overlay | a few ms more |

The estimate uses these board rates:

- 0.49 µs per written pixel on two cores;
- 0.12 µs per depth-rejected pixel;
- 8 µs per triangle;
- 35 µs per render call.

The goal is under 20 ms a frame. The 3D view is 112 rows rather than 128, which saves
about an eighth of the fill and leaves room for the HUD.

## Tools (PC only)

```sh
R="uv run --with numpy --with pillow python"
$R tools/texgen.py; $R tools/spritegen.py; $R tools/levels.py   # rebuild the data
$R tools/play.py 30 2 1 [stage=N] [name=X]                       # frames + contact sheet in previews/
$R sim/run.py all 3 1                                            # pilot statistics by skill
$R tools/soak.py 90                                              # long run with the drawing off
tools/build.sh                                                   # .mpy build in build/foundry
```

These scripts reach the board:

- `tools/deploy.sh` copies the build to the board and then resets it.
- `cap/run.sh plugin.py` runs the plugin from this folder over `mpremote mount` for
  30 s. It prints the frame times and saves three raw frames to `cap/out`.
  `tools/sheet.py play_` then turns those frames into a sheet.
