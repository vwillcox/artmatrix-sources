# Advent Calendar for the Art Matrix

A traditional advent calendar for the Pimoroni Art Matrix (128 x 128 LEDs): a snowy village at
night with 25 little doors, numbered in the traditional muddle, a string of fairy lights round
the edge. The doors of the days gone by stand open, a tiny picture of that day's film in each.
Today's door glows. Each time the calendar comes round it zooms in on today's door, the door
swings open, that day's short film (made in Blender) plays full screen, and it zooms back out.

**Needs an SD card.** The calendar picture, the films and the thumbnails are kept on the card in
`/sd/advent_calendar` (the board's flash has no room for them). Without a card the doors still
open, but show their numbers instead of films.

- Door N opens from a set hour (06:00 by default) on 1-25 December. Before then it glows, shut.
- Before 1 December (and out of season) the calendar waits, closed, with gentle snow.
- 26 December to 5 January: every door is open and the films take turns.
- Settings: today's film only, or today's then the earlier days' in turn; the opening hour;
  "Use the CheerLights colour" for the lights and today's glow (off by default); and a test
  mode that pretends any date and time (a small TEST shows in the corner).

## Where things are

- `advent_calendar/` the plugin (MicroPython). `tools/build.sh` compiles it to `.mpy` in
  `build/advent_calendar`, `tools/deploy.sh` installs that in `/lib/plugins/advent_calendar`
  (about 30 kB of flash).
- The calendar picture, the films and the thumbnails live on the SD card in
  `/sd/advent_calendar/` (`calendar.jpg`, `dayNN.clip`, `dayNN.thm`), made here in `sd/` and
  copied with `tools/sd-copy.sh`. The card is on a slow SPI bus, so the plugin reads a little
  each frame (one 1-2 kB read) while the calendar shows, and the film streams in as it plays.
  It sets the bus to 8 MHz, as Video Player does (main.py leaves it at ~1.3 MHz). Anything
  missing on the card is drawn without: a plain night sky, or a door's number glowing.
- `tools/films/dayNN.py` one Blender script per day, `tools/films/calendar.py` the picture.
  **How to add a day: [tools/FILMS.md](tools/FILMS.md).**
- `tools/run.py` + `tools/mock.py` run the plugin on a PC; `cap/run.sh plugin.py` runs it on
  the board from this folder (nothing written to the board), printing frame times;
  `cap/page_shot.py` pictures the settings page at phone width.

## Credits

- Everything here was made for this plugin, in Blender 5.3 from plain shapes, apart from:
- `tools/kit.py` (the Blender toy box), `tools/pack.py`'s glow and the `.clip` format, from the
  Santa Tracker plugin (same author, MIT).
- `advent_calendar/feed.py` turns the CheerLights colour (cheerlights.com) into the lights'
  colour; `cheer.py`, the helper the CheerLights plugins share, gets it: from vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix)'s
  CheerLights service the moment it changes, or else from ThingSpeak channel 1417 every 15
  seconds while the calendar is on screen, a colour another CheerLights plugin read in the last
  15 seconds used at once. `font.py` is its 5 x 7 pixel font.
- No third-party images, fonts or models are used.
