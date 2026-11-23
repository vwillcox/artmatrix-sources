# Delve

A plugin for the Pimoroni Art Matrix: a cave digger that plays itself, with no words on
screen.

<img src="delve/thumbnail.png" width="256" alt="Delve on the matrix">

A stout little miner, with a domed helmet and a lamp that throws a warm beam ahead of it,
digs through each cave for gems. Every cave is bigger than the screen, and the view glides
after the miner. Everything runs on a tick, about seven a second:

| | |
| --- | --- |
| Boulders and gems | fall into open space, and roll off boulders, gems and rock when there's room. One landing on the miner is the end of it |
| Pushing | the miner can push a single boulder sideways into open space |
| Glowmites | glowing mites that creep along the walls. Drop a boulder on one and it bursts into a ring of gems |
| Hunters | red beetles that chase the miner through any open space. Touching one is deadly, but a boulder kills them too |
| Crystal moss | creeps through open space. Boxed in, it hardens into gems; grown too big, into boulders. Glowmites that touch it burst |
| The exit | a dark arch in the rock, which lights up once enough gems are collected |

The miner plans for itself:

- It works out the cheapest way to the nearest gem it wants, or to the open exit, through soil and open space. Tiles under loose boulders and near creatures count as further away.
- Before each move, it plays the cave ahead a few ticks with the real rules. It won't take a move that gets it crushed, caught or shut in.
- It gives up on gems it can't get to, and digs about to shake things loose.
- When a creature is close, it sometimes drops a boulder on it.
- If it is truly boxed in, it blows itself up and the cave starts again, freshly made.

Each cave is made fresh. It has its own colours, its own soil and its own veins through the
rock: crystal shards, roots or glowing seams. The caves get harder as it goes deeper, with
more boulders, glowmites and hunters, moss, a higher gem count and less time. Every fourth
cave can be dark, lit only by the helmet lamp.

There is a strip along the top of the screen:

- lives, as helmets;
- the gems still needed, as a bar that flashes when the exit opens;
- the time left, as a draining bar that turns red and blinks near the end;
- a dot for each cave reached.

Between caves an iris opens and closes. After a game, a bar for each recent game rises,
striped in the colours of the caves it cleared.

## Settings

| Setting | Choices |
| --- | --- |
| Pilot | beginner, average, skilled, expert: usually clear about 4, 15, 35 and 40 or more caves |
| Pace | slow, normal, fast |
| Cave size | small (30 x 18 tiles), normal (40 x 22), large (52 x 28) |
| Dark caves | never, every fourth cave, always |

The settings page also lists past games. They are saved to `/sd/delve/games.json` when
there is an SD card, otherwise beside the plugin. A crash is written to `errors.txt` in
the same folder and a new game starts. If it keeps crashing (more than three times in two
minutes), the crash is passed on to the firmware.

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/delve`. It needs `uvx`, which
fetches `mpy-cross` 1.29. `tools/deploy.sh` then:

- copies that folder to `/lib/plugins/delve` over USB, one file at a time;
- resets the board and waits for its web page.

The firmware adds a new plugin switched off: switch it on from the board's settings page.
`python3 tools/package.py` rewrites `delve/package.json` (the file list and hash) with
the artmatrix-plugins catalogue's own generator.

## Working on it

On a computer:

- `python3 sim/run.py [skill|all] [games] [seed]` plays many games with no drawing. It reports caves cleared, deaths by cause, stalls (self-destructs) and how long caves take. It needs `uv run --with pillow --with numpy` for `tools/mock.py`.
- `uv run --with pillow --with numpy python tools/play.py seconds [every] [seed] [skip] [level=N] [skill=...]` plays the plugin through `update()` against `tools/mock.py`. It saves frames and a contact sheet to `previews/`. Add `deaths` to save a sheet of the moments before each death.
- `tools/soak.py [hours] [seed] [key=value ...]` plays for hours with the drawing switched off. It checks the cave every few frames and stops at the first crash.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards):

- `TIME=75 cap/run.sh plugin.py` times every frame and its parts (tick, pilot, drawing), prints the free memory, and saves screenshots to `cap/out`.
- `busy.py` does the same from cave 18.
- `python3 tools/sheet.py dl_` turns the screenshots into a contact sheet.

Drawing uses viper:

- the tiles are pre-rendered 8 x 8 bitmaps for each theme, blitted with clipping and the scroll offset;
- things that moved this tick slide smoothly between tiles;
- sparks, the iris and the beam are viper too. A dark cave is lit as it is drawn, so each pixel is still written once: tiles wholly beyond the lamp come from a dimmed copy of the theme's tiles (made with them, a step at a time), and only tiles crossing the lamp's fading ring are worked out pixel by pixel.

The cave's falling, the moss and the pilot's route finding are viper over byte grids.
Work is spread out so no frame takes long:

- the pilot thinks in the frames between ticks, and on the board stops looking ahead after 12 ms;
- the next cave is made a step a frame while the exit or death moment plays, and the iris stays shut until it's ready (a game's first cave behind the loader or the bars);
- the next cave's colours are drawn a tile a frame during play.

The caves, creatures, miner and look are original, in the spirit of the cave-digging
games.
