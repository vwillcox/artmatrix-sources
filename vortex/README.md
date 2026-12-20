# Vortex

A plugin for the Pimoroni Art Matrix: a tube shooter that plays itself, in glowing
wireframe, with no words on screen.

<img src="vortex/thumbnail.png" width="256" alt="Vortex on the matrix">

A claw-shaped ship rides the rim of a tube seen end-on and shoots down its lanes at
everything climbing up them:

| | |
| --- | --- |
| Climbers | come straight up and sometimes shoot |
| Weavers | drift across the lanes as they climb, shooting more often |
| Splitters | break into two climbers when hit |
| Layers | climb part way, leaving a thread behind them, then drop back |
| Chargers | wait at the bottom with their lane flashing red, then rush up |
| Crawlers | anything that reaches the rim walks round it towards the ship |

A crawler that reaches the ship's lane drags it down the tube, unless the ship shoots it
as it arrives. Glowing orbs give a spread shot, a shield or a helper ship on the far side
of the tube. Once a level, the ship can flash the whole tube clear.

When a level is cleared the ship dives down the tube (threads left in its lane wreck it)
and through a starfield to the next tube. There are sixteen tubes, each a different shape
and colour, and the game gets faster all the way. Lives, the level, the flash and powers
are little pictures and dots at the top. After a game the tube spins away and a bar for
each recent game rises, with the best marked.

## Settings

| Setting | Choices |
| --- | --- |
| Pilot | beginner, average, skilled, expert: usually reach level 5, 14, 29 and about 40 |
| Pace | slow, normal, fast |
| Trails | moving lines leave a fading glow |
| Use the CheerLights colour | off (default) or on: the tube takes the current [CheerLights](https://cheerlights.com) colour (dark colours lifted so it stays visible), and the ship and its lane a contrast colour; enemies keep their own colours |

The settings page also lists past games. They are saved to `/sd/vortex/games.json` when
there is an SD card, otherwise beside the plugin.

With CheerLights on, the colour comes from vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix)'s CheerLights service the moment it changes, with no requests from the plugin. On stock firmware, or while that service isn't connected, it is read from ThingSpeak channel 1417 over plain HTTP, only while Vortex is on screen, every 15 seconds (30 after a failed read); a read only starts in the dive between tubes or on the scoreboard after a game, so a new colour shows on the next tube. A colour another CheerLights plugin read in the last 15 seconds is used at once. `vortex/cheer.py` is the CheerLights helper all these plugins share.

## Installing

`tools/build.sh` compiles the modules to `.mpy` in `build/vortex` (it needs `uvx`, which
fetches `mpy-cross` 1.29). `tools/deploy.sh` copies that folder to `/lib/plugins/vortex`
over USB a file at a time, resets the board and waits for its web page. The firmware adds
a new plugin switched off: switch it on from the board's settings page.

## Working on it

On a computer:

- `python3 sim/run.py [skill] [games] [seed]` plays many games with no drawing and
  reports the levels reached and what killed the ship.
- `uv run --with pillow --with numpy python tools/play.py [seconds] [every] [seed] [level=N]`
  plays the plugin through `update()` against `tools/mock.py` and saves frames to
  `previews/`.
- `tools/tubes_sheet.py` draws every tube; `tools/ending.py` forces the last life to be
  lost; `tools/soak.py` runs every skill for a long time to catch crashes.

On the board, from this computer over `mpremote mount` (nothing is written to the board,
and it is always reset afterwards): `TIME=75 cap/run.sh plugin.py` times a short run and
saves a screenshot, `busy.py` does the same on level 20, and `profile.py` times each part
of a frame. A busy level takes about 15 ms a frame.

The tubes, enemies and look are original, in the spirit of the vector arcade tube
shooters.
