# Rock Clock

A clock for the Pimoroni Art Matrix, kept by a little ship in a glowing vector
rock-blasting game. No words on screen: just the time and the game.

<img src="rock_clock/thumbnail.png" width="256" alt="Rock Clock on the matrix">

The time sits across the middle in big outlined digits. Rocks drift above and below it
(they bounce off the digits) and the ship clears them, splitting big rocks into smaller
ones. When a crash can't be dodged it jumps into hyperspace; if it's hit, it breaks up
and comes back a moment later.

- **Each minute:** six seconds before, the ship flies to a spot under (or over) the digit
  that is about to change. It raises a deflector, so rocks bounce off it while it takes
  aim, and fires three shots. The first two make the digit flash and the third lands just
  as the minute turns. The digit shatters and its pieces spin back together as the new
  number. When more than one digit changes, the break runs along from the one that was
  hit.
- **Each hour:** eighteen seconds before, a saucer arrives and the two fight. Its shield
  holds until the hour, and its shots can destroy the ship. Four seconds before the hour
  it stops and glows as it charges. The ship lines up beside it, and the last shot lands
  on the hour. The saucer's blast spreads across the screen, breaking every rock and
  every digit that changes (the others just flash), and the new time rebuilds from the
  pieces.

The play area is the screen less the band the digits sit in. It wraps left to right,
and top to bottom round the screen's edges, so the digits are the walls of one long
strip.

When the clock first shows (and each time it comes back round in the rotation), the
time flies together from pieces. Before the board has the time from the internet it
shows dashes.

The minute and hour only play out while the clock is on screen. To see every hour's
fight, show the clock on its own or set a longer rotation time.

## Settings

| Setting | Choices |
| --- | --- |
| Clock | 24-hour or 12-hour |
| Look | neon colours, or all white like an old vector screen |
| Rocks | calm, some or lots |
| Trails | moving lines leave a fading glow |
| Use the CheerLights colour | off (the default) or on: the time's digits take the current [CheerLights](https://cheerlights.com) colour |

With the CheerLights switch on, the colour comes from vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix)'s
CheerLights service the moment it changes, with no requests from the clock. On stock
firmware, or while that service isn't connected, the clock reads ThingSpeak channel 1417
over plain HTTP while it is on screen, every 15 seconds (30 after a failed read), starting
a read only while no minute or hour is being played out; a colour another CheerLights
plugin read in the last 15 seconds is used at once (`rock_clock/cheer.py`, the helper these
plugins share). A new colour goes on while the digits are whole: they flash into it.
The rocks, ship, saucer and sparks keep their own colours. With it off the clock is
exactly as before and never goes online.

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/rock_clock` (it needs `uvx`,
which fetches `mpy-cross` 1.29). `tools/deploy.sh` copies that folder to
`/lib/plugins/rock_clock` over USB a file at a time, resets the board and waits for its
web page. The firmware adds a new plugin switched off: switch it on from the board's
settings page.

## Working on it

On a computer (`uv run --with pillow --with numpy python ...`):

- `tools/play.py HH:MM:SS seconds [every] [seed] [key=value ...]` runs the clock from
  that time against `tools/mock.py` and saves frames and a contact sheet to `previews/`.
  `tools/play.py 13:59:40 27 0.5` shows an hour. Adding `deaths` saves the moments
  before each time the ship is hit.
- `tools/soak.py [hours] [HH:MM] [seed] [key=value ...]` runs for hours of clock time
  with drawing off. It checks 2.5 seconds after every minute that the digits match the
  clock and are whole, and counts ship deaths, hyperspace jumps and minutes the ship
  missed. Over 4 hours: every minute right, about 1 to 2 deaths and 4 to 8 jumps an hour,
  no missed minutes.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=110 cap/run.sh plugin.py` runs it for 70 seconds,
so a minute always turns. It prints frame times and saves screenshots around the change;
`tools/sheet.py rc_` makes a sheet of them. A frame takes about 9 ms, 37 ms at worst
while a digit is breaking.

The game is original, in the spirit of the vector arcade rock blasters.
