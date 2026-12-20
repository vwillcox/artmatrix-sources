# Gingerbread Clock

A clock for the Pimoroni Art Matrix: the time piped in royal icing on a big glossy
gingerbread biscuit, on a floured board, with a piped scalloped border, gumdrops and
sprinkles. No words on screen.

<img src="gingerbread_clock/thumbnail.png" width="256" alt="Gingerbread Clock on the matrix">

- **Each minute:** a palette knife comes down beside the digit that is about to change,
  sweeps across it pushing the icing along in a ridge (the bare biscuit shows behind the
  blade) and lifts away with it. A piping bag glides in and pipes the new digit stroke by
  stroke, bead by bead. The knife starts early enough that the new icing begins as the
  minute turns. When two digits change, the knife takes both in one sweep.
- **Each hour:** the old biscuit slides away and a fresh one slides in. The whole time is
  piped onto it, colon and all, then a little gingerbread man runs in, jumps and throws a
  shower of sprinkles. They stick where they land, icing included, until the next hour's
  fresh biscuit.
- When the clock comes round in the rotation it shows the time straight away; the minute
  and hour only play out while it is on screen. Before the board has the time from the
  internet it shows dashes.

## Settings

| Setting | Choices |
| --- | --- |
| Clock | 24-hour, 12-hour (a one-digit hour sits in the middle) |
| Icing | White, Pink, Mint, Lemon, Sky, Lilac |
| Use the CheerLights colour | Off (default) or on: the icing follows the CheerLights colour, and a new colour is scraped off and piped again |
| Run time fast (demo) | A minute every few seconds, round each hour, to see the knife, the bag and the gingerbread man |

The CheerLights colour comes from vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix)'s CheerLights service the
moment it changes, with no requests from the clock. On stock firmware, or while that service
isn't connected, it is read from ThingSpeak channel 1417 over plain HTTP, only while the
clock is on screen, every 15 seconds (30 after a failed read), and a read never starts while
icing is going on, in the four seconds before a minute or as the clock fades in (the first
read can stall a frame for DNS). A colour another CheerLights plugin read in the last 15
seconds is used at once. The colour is kept when the settings are saved.

## How it's made

- `tools/scene3d.py` (Blender 5.3, `blender -b -P tools/scene3d.py -- art3d/out all`):
  the biscuit scene from straight above, one Blender unit to a board pixel, and the
  sprites under the same light: an icing bead, the piping bag, the palette knife and the
  gingerbread man (a metaball body, four poses). All modelled and textured in the script.
- `tools/pack.py`: scales the renders down (premultiplied alpha) and writes
  `gingerbread_clock/art.bin`: the biscuit as a 128x128 JPEG, the sprites as one 128-colour
  palette PNG with alpha, and their map.
- `tools/font.py`: the piping font. Each digit is a few strokes (lines, arcs, curves),
  walked at 1 px steps; the points go into `__init__.py` as bytes. Writes `art3d/font.png`.
- On the board the biscuit is decoded once; the face (biscuit and settled icing) is copied
  to the screen each frame and only what moves is drawn over it. Icing is stamped into the
  face a few beads a frame as the bag pipes. Nothing per frame makes new objects when the
  clock is idle, so the garbage collector is left alone.
- `tools/mock.py`, `tools/run.py SCENE` (minute, two, hour, twelve, cheer, demo) and
  `tools/soak.py [hours] [12]` run it on a computer; `cap/run.sh` runs it on the board
  from this folder over USB (nothing written to the board) and prints frame times;
  `cap/page_shot.py` pictures the settings page at phone size.
- `tools/build.sh` compiles the plugin to one `__init__.mpy` and lists what goes on flash;
  `tools/deploy.sh` installs it; `tools/package.py` writes `package.json`.

On the board (2026-12-13): frames 2.3 ms on average, 2.6 ms at the 95th percentile,
7.5 ms at worst while icing; a CheerLights read takes about 20 ms (34 ms the first time).
On flash it takes 40 kB (ten 4 kB blocks, folder included); 228 kB of heap.

## Credits

- All the art (biscuit, icing, gumdrops, sprinkles, piping bag, palette knife,
  gingerbread man) was made for this plugin in Blender from scratch; no outside assets.
- CheerLights (cheerlights.com) is a project by Hans Scharler; the colour comes from its
  public ThingSpeak channel. `cheer.py` is the CheerLights helper the CheerLights Scenes
  plugin and the others share (copied, unchanged), and the vivid display colours are Scenes'.
