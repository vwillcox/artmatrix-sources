# Seaside

A plugin for the Pimoroni Art Matrix: a calm, sunny stretch of shore, close up at the
water's edge. Nothing to read and nothing to do, just the place.

<img src="seaside/thumbnail.png" width="256" alt="Seaside on the matrix">

Small waves roll in over a textured sea, break into a line of white foam and run up the
golden sand with a lacy, uneven edge, the sand showing through the thin water. Then they
slide back, leaving the sand dark and glossy, catching the sky and the sun's glints, and
it slowly dries back to gold in patches. Some waves stop short, some run far up, now and
then a bigger one. Above it all the sun glares down out of the sky, with a glittering path
on the water beneath it.

Every scene is different: where the sun is and how much it glares, a deep clear blue sky
or a soft hazy one, with or without small clouds or high wisps drifting by, a turquoise,
azure or blue-green sea, pale to deep gold sand, the angle and curve of the shore, and how
big the waves are and how often they come. Sometimes there is a headland or an islet on
the horizon, a sail creeping along it, or a gull gliding over.

![Twelve scenes](previews/scenes.png)

![A wave coming in, a frame every 0.13 s](previews/waves.png)

## Settings

| Setting | Choices |
| --- | --- |
| New scene | each time it comes on screen (the default), or every 5, 15 or 60 minutes, fading out and back in |
| Waves | normal (a wave about every 7 s) or calm (about every 10 s, running up more slowly) |
| Sun | always midday (the default), or follow the day where you live |

### Following the day

Left at midday, every scene is the bright sun of the pictures above. Following the day,
the light is the real sun's where the board is: full day, a golden hour as the sun sinks,
sunset with the sky going orange and rose, twilight, then a dark night with the stars
over the water, and dawn in paler pinks and gold. The sun comes up on one side of the sea
and goes down on the other. The moon is the real one too: it rises out of the sea and sets
into it when it really does, in its real phase, and lays a path of light on the water.
With the moon up the night is lighter, the more so the fuller and higher it is; with it
set, or new, the night is darker and the stars brighter. By day it shows faintly when
it's up and not too thin. The light is looked at every half a minute and
changes a little at a time, and a scene coming on screen starts in the light of the
moment.

The place is the Weather plugin's location, the one Weather Scenes uses too. If the
Weather plugin hasn't been given one, it's a city in the board's time zone (Settings,
time zone), which is near enough for the sun's times. Until the board has set its clock
it stays at midday.

## How it is drawn

Each frame only what moves is drawn: the open sea (two drifting ripple layers, a slow
swell and the sun's glitter), the band of shore where the waves run (water, foam, wet and
drying sand), a sail's hull and a gull. The sky, clouds, distant land and dry sand are
built once per scene into a picture of their own, a step a frame, and the next scene is
built in the background while this one shows, so a new scene appears at once. All the
per-pixel work is in viper (`seaside/kern.py`); `seaside/scene.py` picks the scene and
runs the waves; `seaside/tex.bin` holds four 128x128 texture tiles (ripples, foam lace,
soft noise and grain) made by `tools/make_textures.py`.

If frames run long on the board, the plugin draws the deep water's rows on alternate
frames, and if that isn't enough, every row of water.

## Installing

`tools/build.sh` compiles `kern.py`, `scene.py` and `sun.py` to `.mpy` in `build/seaside`
(it needs `uvx`, which fetches `mpy-cross` 1.29), and copies `__init__.py`, the textures,
the settings page, `package.json` and the thumbnail beside them. Copy that folder to
`/lib/plugins/seaside` on the board. The firmware adds a new plugin switched off: switch
it on from the board's settings page. `python3 tools/package.py` rewrites
`seaside/package.json` (file list and hash) after a change.

## Working on it

On a computer, `tools/run.py` runs the plugin through `update()` against `tools/mock.py`
and saves frames:

    uv run --python pypy@3.11 --with pillow python tools/run.py OUT --visits 12 --seconds 8
    uv run --python pypy@3.11 --with pillow python tools/run.py OUT --seconds 9 --start 5 --every 4
    uv run --with pillow python tools/sheet.py sheet.png 4 2 OUT/*.png

`--visits` brings it on screen again and again (a new scene each time), `--profile`
prints the host time per frame and per kernel and how many pixels each kind of work
touched. PyPy runs the viper kernels as plain Python many times faster than CPython;
both work.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=75 cap/run.sh` runs it for 40 s, printing frame
times with each kernel's share, saving two screenshots to `cap/out` (turn them into PNGs
with `tools/raw2png.py`) and going off screen for 3 s half way to time a new scene.
`TIME=110 cap/run.sh sun.py` follows the day through midsummer in London (noon, an hour
before sunset, sunset, 40 minutes after, midnight, half an hour before sunrise and
sunrise), then a November moonset, forced through `sun.FORCE`: a line of frame times for each, and a screenshot each
that `uv run --with pillow python tools/sun_sheet.py` puts side by side in
`cap/out/sun_sheet.png`.

The scenes, textures and look are original.

## Sound (optional)

With a [Pimoroni Tiny FX W](https://shop.pimoroni.com/products/tiny-fx-w) and a small
speaker plugged into the Art Matrix's Qw/ST port, Seaside plays the sea, a crash as each wave breaks on screen and the hiss as it slides back, and the gulls as they fly over, quietly. Without one nothing
happens. Setting it up, and the sounds for the SD card (`/sd/sounds`, copied to the Tiny FX
the first time), are in [sound/README.md](../sound/README.md).

The **Sound** setting switches them on or off. How loud is *Sound volume* on the Art
Matrix's main settings page, in the [custom firmware](https://github.com/vwillcox/artmatrix);
Medium without it.
