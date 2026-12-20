# Adding a day's film to the Advent Calendar

Each door (1 to 25) has a short looping film made in Blender. A day is three files and
nothing else, so agents making different days never touch the same file:

| what | where |
| --- | --- |
| the Blender script (yours) | `tools/films/dayNN.py` |
| the packed film (made by the tools) | `sd/advent_calendar/dayNN.clip` |
| the door's thumbnail (made by the tools) | `sd/advent_calendar/dayNN.thm` |

`NN` is two digits: `day07.py`. The tools also write things to look at, never to commit or
copy: frames in `build/dayNN/`, `build/dayNN_sheet.png` (8 frames at 2x) and
`previews/dayNN.gif`.

**Don't edit** `tools/kit.py`, `tools/render.py`, `tools/pack.py`, `tools/film.sh`,
`tools/sd-copy.sh`, `cap/` or the plugin (`advent_calendar/`): other agents use them at the
same time. If you need a helper, put it in your own `dayNN.py`. The plugin needs no change for
a new day: it finds `dayNN.clip` and `dayNN.thm` on the card by name.

The scene list (original and generic: no trademarked characters):
1 snowman waving in falling snow (done); 2 robin hopping on a snowy branch (done); 3 candle
flickering in a frosty window (done); 4 gingerbread biscuits cooling, one sits up and waves
(done); 5 present whose bow pops and lid lifts with a burst of stars; 6 penguin sliding on ice;
7 bauble spinning on a branch, reflecting lights; 8 stocking on a mantel filling with sweets;
9 snowflake growing crystal arms; 10 cocoa mug with marshmallows and steam; 11 toy train
circling a tree; 12 reindeer munching a carrot; 13 candy cane twirling; 14 bells ringing in
holly; 15 Christmas pudding with a blue brandy flame; 16 polar bear catching snowflakes; 17 elf
hammering a toy at a workbench; 18 wreath on a front door; 19 cracker pulled - bang, paper hat
flies; 20 owl blinking in a snowy tree; 21 jack-in-the-box springing; 22 ice skater twirling on
a pond; 23 lit tree twinkling in a window at night; 24 sleigh and reindeer crossing a full
moon; 25 Christmas morning, presents under the tree, star shining.

## 1. Write tools/films/dayNN.py

Copy `tools/films/day01.py` (outdoors, snow, a character) or `day04.py` (indoors, a room)
and change it. The shape of every film:

```python
"""Day 7: a bauble spinning on a branch, reflecting the lights."""
from kit import *  # noqa: F401,F403   (all of kit.py: shapes, characters, sets, lights)

FRAMES = 54  # 4.5 s at 12 frames a second (48-60 is fine)


def build():
    # make the set from kit.py: sky(), night(), ground(), tree(), cabin(), room(), ...
    ...
    camera((x, y, z), (look_x, look_y, look_z), lens=50)

    def pose(t):  # t goes from 0 to 1 over the loop: move everything for that moment
        ...

    return FRAMES, pose
```

Rules that matter:

- **No Blender animation data.** `pose(t)` sets locations, rotations, scales and material
  strengths itself (that's how kit.py works; Blender 5's action API is a pain).
- **A seamless loop.** Everything goes round a whole number of times per loop, so frame 0
  follows the last frame: `wave(t, 3)` (three swings) is fine, `wave(t, 2.5)` is not. A one-off
  action (a bow popping, a lid lifting) must happen and then *undo* before t = 1, or be hidden
  by a cut you design (e.g. the lid closes again while the stars fade).
- **Frame 0 is the thumbnail** and what the film grows out of when the door opens: make it a
  good, readable still of the subject.
- **It's for 128 x 128.** One big, bold subject filling the middle; strong colour and light;
  no small text. Dark night blues behind work well on the LEDs. Look at frames at 128 px
  (`build/dayNN_sheet.png`), not at the 384 px render.
- **Keep it compressible** (see the size check below): fine detail everywhere (hundreds of tiny
  balls, busy textures, lots of snowflakes) makes big JPEGs. 25-45 snowflakes is plenty.
- Things stand on z = 0, x is right, the camera looks along +y, a character faces -y.

kit.py has (read it for arguments): `ball box cone ring roof stick limb group mat glow_of`,
characters `santa elf reindeer snowman present sack sleigh team`, sets `sky night ground drifts
stars twinkle moon aurora snowfall fall tree cabin room window fireplace flicker string_lights
blink pile sparkles trail fence cloud candy_pole`, `light camera look`, and for motion
`wave ease between bump TAU`. `mat(colour, rough, glow, metal, alpha, own=True)` gives a
material of its own to change per frame (`glow_of(m, strength)`); colours like `RED GOLD
GREEN SNOW WARM` are defined at the top. A depth-of-field camera works too (see `day02.py`).

## 2. Render and pack

From the project folder (`~/Projects/artmatrix-sources/advent-calendar`):

```bash
tools/film.sh 7 --frames 0,18,36   # a few test frames into build/day07/ (quick look, not packed)
tools/film.sh 7                    # the whole film: renders, packs, writes the .clip and .thm
```

A whole film renders in about 10-20 s (Eevee, 384 px, on the GPU). To look at test frames at
panel size: `magick build/day07/000.png -resize 128x128 -scale 300% /tmp/x.png`.

## 3. Check the size

`film.sh` ends with a line like:

```
day07.clip: 54 frames (4.5 s), 199.0 kB, quality 72, biggest frame 3911 bytes -> OK
```

`pack.py` lowers the JPEG quality from 84 (in steps of 4, down to 64) until the film is under
**224 kB** and no frame is over **4.5 kB** (a bigger frame takes too long to decode on the
board, over ~20 ms). If it says **TOO BIG**, simplify the scene (fewer flakes and stars, less
fine detail, frame the subject closer) or use fewer frames, and run it again. Quality 72 or
more looks best; 64 is the floor. Look at `build/dayNN_sheet.png` (one image, 8 frames).

## 4. Try it on the board

The board (`/dev/ttyACM0`, 10.0.0.51) is shared: **every** board command holds the lock
`/tmp/claude-1000/s/588321115999/scratchpad/board.lock` (the scripts below do it for you), and
the panel goes dark while it runs, so keep sessions short and few.

First copy the day's two files to the SD card (this also resets the board afterwards and waits
for its web page):

```bash
tools/sd-copy.sh sd/advent_calendar/day07.clip sd/advent_calendar/day07.thm
```

Then, optionally, watch it play once on the board with the date pretended to be that day
(nothing is written to the board; about 30 s; the board is reset afterwards):

```bash
tools/build.sh > /dev/null       # once: the plugin's .mpy files the test runs
DAY=7 TIME=60 cap/run.sh plugin.py
```

It prints the phases (`hold zoom wait swing grow film shrink unzoom`), `film stalls` (should
be 0: the film never waited for the card) and frame times; the film should reach `film` and
the 95% frame times stay under ~25 ms (the board's turn may be longer than the 10 s visit, so
the film may still be playing when it ends; that's fine). Frames it saved go to
`cap/out/day07_shot_*.raw`; turn them into PNGs with
`uv run --with pillow python cap/raw2png.py cap/out/day07_shot_*.raw`.

If a test leaves the board stopped or the web page doesn't answer, reset it:
`flock /tmp/claude-1000/s/588321115999/scratchpad/board.lock timeout 30 uvx mpremote connect /dev/ttyACM0 reset`
then `curl http://10.0.0.51/plugins.json`.

## 5. Done

The installed plugin picks the new film up by itself (after the reset `sd-copy.sh` does). The
door shows the film from that day's opening hour (06:00 by default); earlier doors show their
thumbnails. Report the line from step 3. Don't commit (nothing in this project is committed
by agents).

## How the plugin uses the files (for reference)

- `.clip` is the Santa Tracker's format: `"STC1"`, frames a second x100 and the frame count
  (16 bits each), each frame's start (32 bits each, one more for the end), then 128 x 128
  baseline JPEGs (4:4:4). The plugin reads it whole into a 232 kB buffer, 1-2 kB a frame while
  the calendar shows (the card is on a slow SPI bus), and starts playing once frame 0
  is in; the rest streams in as it plays.
- `.thm` is `"AVT1"`, width and height (16 bits each, both 18), then 18 x 18 RGBA bytes: frame
  0, shrunk, a little more contrast and colour. It sits in the open door's hole.
- A missing film or thumbnail never breaks anything: the door shows its number glowing instead.
