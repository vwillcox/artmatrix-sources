# Starlane

A plugin for the Pimoroni Art Matrix: a space trader that plays itself, in green
wireframe, with no words on screen.

<img src="starlane/thumbnail.png" width="256" alt="Starlane on the matrix">

A commander trades between the stars of a galaxy of about a thousand systems. At each
station the screens show the business:

- **Trade:** crates leave the hold for the market and new cargo comes aboard, beside a
  money gauge.
- **Hangar:** the ship turns slowly, with its fittings lit and its rank on the wall.
- **Chart:** the whole galaxy, then the neighbourhood, with the jump range and the route.

Then the ship launches down the tube and flies out, jumps through hyperspace, and flies
in to the next station. On the way there are pirates, police, other traders, bounty
hunters, asteroids and loose cargo. A director cuts between the cockpit (with its gauges
and sweep radar), chase and fly-by cameras, the enemy's view, and shots from beside the
spinning station as the ship rolls to match it and slots in.

When the ship is destroyed, the escape pod gets away and the insurers replace the ship.
Now and then a pirate goes after the pod. If it catches it, the commander's story ends
and a short memorial plays before the next commander starts out.

## Settings

| Setting | Choices |
| --- | --- |
| Skill | rookie, capable, veteran, ace: how well the commander flies and fights |
| Way of life | trader, hunter, miner, pirate, explorer: what they do with it |
| Pace | slow, normal, fast |
| Glow | phosphor afterglow behind moving lines |
| Use the CheerLights colour | off by default. When on, the green lines, stars and gauges take the current [CheerLights](https://cheerlights.com) colour, with the same shading (blue is lifted a little so dim lines stay visible). Warning colours, lasers and other ships' radar colours stay as they are |

The CheerLights colour comes from vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix)'s CheerLights service the
moment it changes, with no requests from the game. On stock firmware, or while that service
isn't connected, it is read from ThingSpeak channel 1417 over plain HTTP, only while
Starlane is on screen, every 15 seconds (30 after a failed read), and a read only starts
while the ship is docked at a station, where the screens are calm enough to hide its short
pause; a colour another CheerLights plugin read in the last 15 seconds is used at once
(`starlane/cheer.py`, the helper these plugins share). Either way a new colour is painted
on at the next station. The colour is kept when the settings are
saved. Without a connection the lines stay green.

The settings page also shows the commander's record: rank, credits, ship, fittings, days
and jumps, legal status, the last few entries of their log, and the commanders before
them. Ticking "start a new commander" there clears the save.

The career is saved after each station visit, to `/sd/starlane/career.json` when there is
an SD card, otherwise beside the plugin.

## Installing

`tools/build.sh` compiles the modules to `.mpy` for the board in `build/starlane` (it
needs `uvx`, which fetches `mpy-cross` 1.29). `tools/deploy.sh` copies that folder to
`/lib/plugins/starlane` over USB, resets the board and waits for its web page. The
firmware adds a new plugin switched off: switch it on from the board's settings page.

The `starlane` folder also runs as plain source, but importing it that way is slow.

## Working on it

All of these run on a computer:

- `python3 sim/run.py [skill] [way] [trips] [seed]` flies the commander through many
  trips with no drawing and reports deaths, fights, kills and progress.
- `uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed]` plays
  the whole plugin through `update()` against `tools/mock.py` and saves frames to
  `previews/`.
- `tools/soak.py [minutes] [seed]` runs every skill and way of life for a long time with
  drawing switched off, to catch crashes and anything that grows without limit.
- `tools/lost.py [seed]` forces the loss of the ship with a pirate chasing the pod.
- `tools/scene.py` renders set camera shots.

`cap/run.sh plugin.py` runs the plugin on the board over `mpremote mount`, timing frames
and saving some to `cap/out`; nothing is written to the board.

The galaxy, ships, prices and story are original. The game is a love letter to the
wireframe space traders of the 8-bit home computers.
