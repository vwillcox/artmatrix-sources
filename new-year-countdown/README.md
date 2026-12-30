# New Year Countdown

A countdown to New Year for the Pimoroni Art Matrix, in neon over a night city. Ten rockets
wait along the front, one in each of the last ten [CheerLights](https://cheerlights.com)
colours: the oldest on the left, the colour now on the right.

<img src="new_year_countdown/thumbnail.png" width="256" alt="New Year Countdown on the matrix">

- **Before New Year's Eve** it shows the days left; **on the day**, the hours, minutes and seconds.
  The neon is the CheerLights colour now.
- **The last 30 seconds** fill the panel, inside a ring of 30 lights that go out one a second.
  It steps up at **30, 20, 10 and 5**: bigger digits, more sparks, a brighter sky.
- **From 10** a fuse is lit each second and the number takes that rocket's colour.
- **Midnight:** all ten go up, each bursting in its own colour, then fireworks in the ten
  colours play over HAPPY NEW YEAR and the year, all through 1 January. A new CheerLights
  colour gets a volley of its own.

## Settings

| Setting | |
| --- | --- |
| Stay on screen for midnight | On (default): once it comes round in the last 10 minutes of the year it stays until 3 minutes past. It can't bring itself on, so the rotation has to reach it in those 10 minutes |
| Show me now (demo) | Plays the last 33 seconds and the fireworks each time it comes on |

Midnight is by the board's clock (whole seconds, set over the network) and its time zone.

## How it works

- `feed.py` is CheerLights Scenes' own, with `update(quiet)`: no ThingSpeak read starts in
  the last minute, as a name lookup can stall a frame. The custom firmware's CheerLights
  service still brings a new colour at once. With no history read yet, one is allowed.
- Staying on screen sets the firmware main program's `last_changed`, which Pimoroni's v1.0.0
  and the custom firmware both time the turn from. If a firmware hasn't it, turns go on as usual.
- `tools/make_art.py` writes `art.bin`: CheerLights Scenes' fireworks city, and the digits as
  distances from the middle of a neon tube, so one set is smooth at every size.
- `tools/run.py` runs it on a computer at any date (`--date 2026-12-31T23:59:25`);
  `cap/run.sh` runs the demo on the board over USB, writing nothing to it, and prints frame
  times. `tools/build.sh`, then `repo-tools/build_repo.py`, then `tools/deploy.sh` installs it.
