# CheerLights Scenes

A plugin for the Pimoroni Art Matrix: scenes in the [CheerLights](https://cheerlights.com/)
colour, the one colour that anyone in the world can set and that every CheerLights light then
shows. Made for the matrix's 128 x 128 square, after the scenes of
[cheerlights-unicorn](https://github.com/cheerlights/cheerlights-unicorn) for the Galactic
Unicorn's 53 x 11 strip.

<img src="cheerlights/thumbnail.png" width="256" alt="Coloured snow on the matrix">

## Scenes

| Scene | What it shows |
| --- | --- |
| Snow | Flakes in the colour fall on a village at night, whose windows glow in it. The nearest flakes settle into a drift along the bottom, so the drift keeps the recent colours as layers, oldest at the bottom; when it is full it sinks a pixel at a time. A new colour comes as a flurry. |
| String lights | Four strings of bulbs swagged across a garden at night, all in the colour, each twinkling at its own pace and lighting the dark round it. A new colour runs along the strings bulb by bulb. |
| Bulbs | The same strings in the recent colours in turn, newest first. A new colour enters at the first bulb and pushes the rest along. |
| Christmas tree | A tree in the snow, built and lit in 3D: its fairy lights and the star on top in the colour, each bulb glowing on the needles round it, the ones at the back dimmer through the branches; glass baubles in the recent colours, presents underneath in the ones before. A new colour runs down the garland from the star. In the sky, the days left until Christmas Day; on the day, MERRY CHRISTMAS. |
| Snow globe | A glass snow globe on a table, made in 3D: a little village inside, its windows, lamp and tree lights in the colour, fairy lights out of focus on the wall behind. Each new colour shakes it: the globe jolts, the snow swirls up off the ground and settles again over about half a minute. It shakes when it comes on screen too, and now and then on its own. |
| Street | A terrace of old houses on a snowy night, made in 3D, its two lampposts glowing in the colour. Its 16 windows hold the recent colours: each new colour flickers on in the next window, and now and then someone leaves a room and the light goes off for a few seconds. |
| Fire | Flames in the colour rising off a log fire, sparks drifting up. A new colour climbs the flames from the bottom. |
| Fireworks | Rockets over a city at night bursting in the recent colours, the current one most of all, with fading trails and a flash in the sky. A new colour gets a volley of its own. |
| Lava lamp | Wax in the colour warms in the pool at the bottom, rises, cools at the top and sinks, the blobs merging and parting. |
| Glow | The whole panel in the colour, a soft light that swells and settles, with out-of-focus lights in the recent colours drifting up. |
| Earth | The Earth at night from space, turning once every two minutes or so, its city lights in the colour. A thin crescent is still in daylight on one side, and cities come out of it into the night as the Earth turns. A new colour spreads across the cities from one of them. |
| Disco | A mirror ball in a dark brick club, made in 3D: spotlights shine at it through haze, and its spots sweep the walls, floor and ceiling as it turns, all in the colour. Its tiles glint now and then. The light-up floor runs chequers, chasing rows, sparkles and ripples in the recent colours. A new colour flashes the floor and spins the ball up for a moment. |
| Skyline | A city across a river at night, made in 3D. Its landmark tower is floodlit in the colour, the way real landmarks light up, and three other towers' crowns hold the recent colours. The reflections shimmer in the water, warning lights blink on the rooftops, and now and then a boat crosses. |
| Stained glass | Inside a dim stone chapel, made in 3D: a gothic window of 14 panes holds the recent colours, each new one fading into the next pane. Shafts of coloured moonlight cross the dusty air onto the floor and a pillar, dust motes sparkle in them, the light dims and swells as clouds pass, and candles flicker in the current colour. |
| Ferris wheel | A Ferris wheel at a fairground on a wet night, made in 3D, turning slowly with its gondolas hanging upright. Its rim and spoke bulbs chase, alternate, sparkle and pulse in the colour, and a new colour runs round the rim from the top. A carousel's roof bulbs move through the recent colours, stalls are strung with lights, and every bulb shimmers on the wet ground. |
| Bauble | A close-up of a big glass bauble hanging from a fir branch, made in 3D, its glass in the colour. Painted snowflakes and stars in the colour before turn with it, glitter glints as it goes round, and it reflects a window, a lamp and a fire's glow. Big out-of-focus fairy lights behind hold the recent colours, and a new colour brings a soft flash of the highlight. |
| Lighthouse | A lighthouse and keeper's cottage on a headland in sea mist, made in 3D. Its beam turns in the colour every 12 s, lighting the cottage, rocks and land as it passes, flaring with rays as it faces you and shrinking to a stub as it turns away. Waves break white on the rocks, the moon glints on the sea, the cottage windows hold recent colours, and a new colour flashes the lamp. |
| Forest | A misty wood at night, made in 3D: moonbeams slant through pines and broadleaf trees onto a clearing, and clusters of mushrooms on a mossy log, a stump and the roots glow in the colour, lighting the moss and mist round them and breathing slowly. Fireflies drift and blink between the trunks, and a new colour ripples out from one cluster to the rest. |
| Fountain | A carved stone fountain in a cobbled town square at night, made in 3D, lit from under the water in the colour. Its jets rise and fall in a show that changes every few seconds (all together, a wave round the ring, a tall centre jet, pulses), the droplets whitening near the lights, splashing and rippling as they land, and the bowls spill over. A new colour sets off a burst of every jet. |
| Tour | Every scene in turn, fading from one to the next. |

When the colour changes it glides to the new one, and its name shows along the bottom for a
few seconds (or always, or never).

![Every scene, drawn by the board](previews/board.png)

## Settings

| Setting | Choices |
| --- | --- |
| Scene | any of the above, or a tour of them all (default: snow) |
| Tour | how long each scene shows on the tour: 30 s, 1, 2 or 5 minutes (default 1 minute) |
| Colour name | for a few seconds when it changes (the default), always, or never |
| Christmas countdown | on the tree: on (the default) or off. It counts by the board's own clock and time zone, and hides until the clock has been set from the internet |

## Where the colour comes from

`cheerlights/cheer.py` gets the colour; it is the helper all of these CheerLights plugins
share (each carries a copy: `tools/sync_cheer.py` copies it out, `tests/test_cheer.py` tests
it). On vwillcox's [custom firmware](https://github.com/vwillcox/artmatrix), which follows CheerLights over MQTT, the colour
arrives the moment it changes. The service has only the colour now, so the first time the
plugin shows with it connected it makes one ThingSpeak read for the 16 before it (spaced 15
seconds from any other CheerLights plugin's read), keeping the service's colour on top if it is
newer than ThingSpeak's latest; after that it makes no requests at all. On stock firmware, or
while that service isn't connected, it reads CheerLights' public ThingSpeak channel, 1417,
over plain HTTP (no TLS handshake to stall a frame): `api.thingspeak.com/channels/1417/feeds.json`.
The first read takes the last 16 colours, for the history; after that it reads the last 4
every 15 seconds (30 after a failed read), and tells new ones apart by their entry id. It
only reads while the plugin is on screen, and at once when it comes back on, unless another
CheerLights plugin read the colour less than 15 seconds before: then that colour shows at
once, and the next read waits until it is 15 seconds old, so a rotation of these plugins
reads no more often than that between them. A colour from the service or another plugin goes
on top of the history. Until the first reading the scenes are in warm white.

The feed's hex values are web colours, some of them dim or muddy as light (green is #008000,
purple #800080), so the named CheerLights colours have a vivid version for the panel
(`VIVID` in `feed.py`); any other colour is its hex scaled up to full brightness. The names
are drawn in a small 5 x 7 font made for this plugin (`font.py`).

## How it is made

- `cheerlights/`: the plugin. `__init__.py` runs the colour, the choice of scene, the fade
  between scenes and the name; `feed.py` reads CheerLights; one module per scene
  (`lights.py` is both string lights and bulbs); `kern.py` holds the drawing every scene
  shares, in viper; `common.py` the big buffers, made once at import.
- The backdrops (`*.bin`) and `artdata.py` (where the bulbs, fairy lights, baubles and
  presents go, and their sprites) are drawn on a PC by `tools/make_art.py`. Each backdrop is
  a 256-colour picture plus a light plane, how strongly each pixel takes on the CheerLights
  colour (lit windows, the star, snow catching the light).
- The tree is modelled in Blender by `tools/tree3d.py` (whorls of flattened cones for
  branches with snow on whatever faces up, a garland of 130 bulbs each with its own small
  light, glass baubles, presents with ribbons, a star) and rendered three times into
  `art3d/tree`: moonlit with the lights off, lit only by the fairy lights and the star on
  plain grey, and with each bauble and present a flat colour of its own. `make_art.py` puts
  the first over the sky as the backdrop, turns the second back into linear light for the
  light plane (so the glow stays close round each bulb, in whatever the colour is), and cuts
  the baubles and presents out of the third as shaded sprites, exactly as much of each as
  shows past the branches. Where each bulb lands on screen, and how much of it the branches
  hide, comes from casting rays in the 3D scene.

        blender -b -P tools/tree3d.py -- art3d/tree    # about 30 s

![The tree on the board](previews/tree_board.png)

- The newer 3D scenes (snow globe, street, Earth, disco) are made the same way, each by a
  Blender script `tools/<scene>3d.py` that shares `tools/kit3d.py` (materials, passes,
  camera, rendering), and an art step `tools/art_<scene>.py` that shares `tools/art3d.py`
  (light planes, sprites, writing the board's files). Besides its backdrop a scene can have
  `<scene>art.py` (small tables) and `<scene>_data.bin` (big ones).
  The snow globe renders four passes: the picture, its lights alone, the village in one flat
  colour and the globe in another. From the last two come where the snow can fly (in the
  globe, in front of the village or in open water behind it) and, column by column, where
  it lands.

        blender -b -P tools/globe3d.py -- art3d/globe   # about 35 s
        uv run --with pillow python tools/art_globe.py --png previews/art

- Everything is drawn straight into the screen's pixels by viper kernels: snowflakes glide
  between pixels, the fire is heat spread up from embers and cooled by a drifting map, the
  lava is a field worked out on a 64 x 64 grid and smoothed up to the screen.

### Tools

    uv run --with pillow python tools/make_art.py --png previews/art   # backdrops + artdata.py
    uv run --with pillow python tools/art_globe.py --png previews/art  # and so on for each 3D scene
    uv run --python pypy@3.11 --with pillow python tools/run.py OUT --theme snow --seconds 20 \
        --at 2,10,20 --change 15:blue --sheet sheet.png                  # run it on the PC
    python3 tools/package.py                                            # package.json
    tools/build.sh                                                      # build/cheerlights (.mpy)
    TIME=150 cap/run.sh plugin.py      # run the build on the board over USB, writing nothing
    tools/deploy.sh                    # install build/cheerlights on the board

`tools/mock.py` is just enough of the Art Matrix to run the plugin on a PC, with a pretend
CheerLights feed that plays the colours given to `run.py`. `cap/plugin.py` runs each scene on
the board from this computer for 8 s, prints its frame times and saves a frame of each to
`cap/out` (`cap/themes.txt` picks some); `cap/run.sh` always resets the board afterwards and
waits for its web page.

### On the board

The build packs every `.bin` file (`tools/pack.py`: `CLZ1` then a zlib stream, about half
the size), and `common.open_bin` unpacks it as the scene loads, from memory, since
MicroPython's `deflate` reads a byte at a time. The plugin folder's own files stay plain for
the PC tools. When the board's storage is full, `REPLACE=1 FILES=... tools/deploy.sh`
deletes each file before copying its new version.

Measured over USB on 2026-12-12 with the real feed, from the .mpy build: mean frame times of
about 6 ms (snow), 7 (snow globe), 9 (street), 10 (skyline), 12 (forest), 13 (stained glass,
lighthouse, Ferris wheel), 14 (glow), 15 (fountain), 18–21 (string lights, bulbs, fireworks,
the 3D tree, bauble), 22 (fire), 24 (lava), 25 (disco) and 25–28 (Earth). The import takes about 1 s over USB and 280 kB of heap; each scene's first
frame, which loads its backdrop, takes up to a few hundred ms.

## Credits

The Earth scene's maps are NASA's: the city lights are "The Earth at Night" (Black Marble
2012, NASA Earth Observatory with NOAA NGDC), and the daytime surface is Blue Marble Next
Generation (Reto Stöckli, NASA Earth Observatory) with topography and bathymetry added by
NordNordWest. Both are public domain; the copies used came from Wikimedia Commons. See
`tools/data/SOURCES.md`.

## License

MIT. CheerLights is Hans Scharler's project; this plugin only reads its public feed.
