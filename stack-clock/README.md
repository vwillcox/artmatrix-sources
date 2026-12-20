# Stack Clock

A clock for the Pimoroni Art Matrix: the time built from falling blocks, over a
falling-block game that plays itself. No words on screen.

<img src="stack_clock/thumbnail.png" width="256" alt="Stack Clock on the matrix">

Each digit is built from pieces of three to five blocks that drop in from above the
screen. Each piece turns and slides on the way down as if someone were steering it, and
lands with a flash and a puff of dust. Every digit has five or six different builds
(worked out by `tools/tile.py`), so the same digit goes together differently each time.

Under the time, a well plays itself. Each piece is shown in the box on the left before
it comes. The player tries every turn and column, chooses a low, flat, hole-free stack,
drops the piece and clears full rows. The column on the right is the minute's fuse: it
fills a block every four seconds.

- **Each minute:** about 14 seconds before, the player keeps one column open. Then a
  long white bar slides into view above it and waits, glowing. As the minute turns it
  slams down and clears the rows, and sparks rise from them to the time. The digit that
  changes flashes, clears a row at a time in sparks, and is built again from new pieces.
- **Each hour:** the bar's clear wipes the whole time, colon and all. Everything
  rebuilds in that hour's set of colours, like going up a level.
- **Topping out:** if the stack ever reaches the top, it greys from the bottom up and
  breaks apart, and the game starts again.

With the CheerLights colour switched on, the digits and colon are built in shades of it (the game keeps its own colours). The colour comes from vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix)'s CheerLights service the moment it changes, with no requests from the clock; on stock firmware, or while that service isn't connected, it is read from ThingSpeak channel 1417 over plain HTTP every 15 seconds (30 after a failed read), only while the clock is on screen, a read starting only while nothing is being built or cleared. A colour another CheerLights plugin read in the last 15 seconds is used at once (`stack_clock/cheer.py`, the helper these plugins share). A new colour rebuilds the whole time in it, at the next quiet moment. Until the first colour arrives the time uses the usual colours.

The time rains in afresh each time the clock comes round in the rotation. Before the
board has the time it shows dashes. The minute only plays out while the clock is on
screen.

## Settings

| Setting | Choices |
| --- | --- |
| Clock | 24-hour or 12-hour |
| Colours | a new set each hour, or always the same |
| Pace | how fast the well plays: calm, normal or busy |
| Use the CheerLights colour | off (the default), or on: the time is built in shades of the [CheerLights](https://cheerlights.com) colour, which anyone can change |

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/stack_clock` (it needs `uvx`,
which fetches `mpy-cross` 1.29). `tools/deploy.sh` copies that folder to
`/lib/plugins/stack_clock` over USB a file at a time, resets the board and waits for its
web page. The firmware adds a new plugin switched off: switch it on from the board's
settings page.

## Working on it

On a computer (`uv run --with pillow --with numpy python ...`):

- `python3 tools/tile.py [tilings per digit] [seed]` finds ways to build each digit
  and writes `stack_clock/font.py`. Each tiling uses pieces of 2 to 5 blocks, and every
  piece can fall straight into place and land on (or wedge against) one already there.
- `tools/play.py HH:MM:SS seconds [every] [seed] [key=value ...]` runs the clock from
  that time and saves frames and a contact sheet to `previews/`.
- `tools/soak.py [hours] [HH:MM] [seed] [key=value ...]` runs for hours of clock time
  with drawing off. It checks 4.5 seconds after every minute that the digits match the
  clock and are fully built. Over 6 hours: every minute right and every minute changed
  by the bar, with about one top-out every two hours.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=110 cap/run.sh plugin.py` runs it for 70 seconds
so a minute always turns. It prints frame times and saves screenshots around the bar;
`tools/sheet.py sc_` makes a sheet of them. A frame takes about 8 ms, 25 ms at worst. The
player weighs up each piece over a few frames so the game never stutters.

An original falling-block game: mixed piece sizes, no fixed colour for each shape.
