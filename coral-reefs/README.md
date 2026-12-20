# Coral Reefs

A plugin for the Pimoroni Art Matrix: the world's coral reefs as they are today, from
healthy to bleached to dying, each one an animated underwater scene. The fish, corals and
visitors are the ones that live there.

<img src="previews/levels.png" width="784" alt="Eight reefs, from healthy to mass die-off">

## Where the readings come from

Every 6 hours the board reads the latest daily values for 29 reefs from
[NOAA Coral Reef Watch](https://coralreefwatch.noaa.gov)'s 5 km Regional Virtual Stations.
Each reading is the station's sea surface temperature, its Degree Heating Weeks (DHW: the
heat stress built up over the last 12 weeks) and its Bleaching Alert Area level (No
stress, Watch, Warning, Alert 1 to 5). Each fetch asks for only the last few hundred bytes
of the station's file, so a full round is small.

How each reef looks comes from its DHW, using NOAA's guidance:

| DHW | Shown as | On the reef |
| --- | --- | --- |
| under 1 | Healthy | Full colour, plenty of fish |
| 1 to 4 | Heat stressed | Colours start to pale |
| 4 to 8 | Bleaching | The least hardy corals (staghorn, elkhorn, table) turn white first |
| 8 to 12 | Severe bleaching | Most coral white. Hardy boulders and brain corals hold on longest |
| 12 to 16 | Corals dying | Dead coral goes olive-brown under algae, rubble builds up |
| 16 and up | Mass die-off | Weed and murky green water. Coral-eating fish are gone, grazers remain |

Each coral has its own hardiness, so a reef bleaches in patches as real ones do. Sponges,
sea fans, rock and weed don't bleach. Fewer fish live on a dying reef, and the mix shifts
from butterflyfish and anthias to parrotfish and surgeonfish.

DHW stays high for weeks after the heat itself has passed, so a reef can still be bleached
when NOAA's alert has dropped back to No stress or Watch. The card then says "Heat easing",
and its colour follows the heat built up rather than today's alert.

The scene shows what the heat readings predict for each reef. It is not a survey of the
reef itself.

## The reefs

| Region | Reefs | Visitors you may see |
| --- | --- | --- |
| Australia | Great Barrier Reef (north, central, south), Ningaloo | Green turtles, mantas, blacktip sharks, dugongs, whale sharks |
| Coral Triangle & Asia | Raja Ampat, Bali, Visayas, Okinawa | Mantas, hawksbills, a mola off Bali, whale sharks off the Philippines |
| Pacific islands | Palau, Fiji (soft corals), Tahiti & Moorea, Hawaii, Galapagos | Grey reef sharks, jellyfish, dolphins, a monk seal, hammerheads, sea lions, marine iguanas |
| Indian Ocean | Maldives, Seychelles, Chagos, Kenya | Mantas, whale sharks, eagle rays |
| Red Sea & Gulf | Egypt, Gulf of Aqaba, Sudan, Persian Gulf | Dolphins, dugongs, hammerheads |
| Caribbean & Atlantic | Florida Keys, Belize, Cozumel, Roatan, Cayman, Bahamas, Bonaire & Curacao, Bermuda | Manatees, nurse sharks, eagle rays, hawksbills |

Each region has its own corals and fish. The Indo-Pacific has staghorn, table corals,
anemones with clownfish, Moorish idols and regal tangs. The Caribbean has elkhorn, sea fans,
tube sponges, queen angels and sergeant majors. Hawaii has its own reef triggerfish and
yellow tangs. The Galapagos is cool green water over rock, with a few hardy corals.

<img src="previews/scene.png" width="384" alt="The northern Great Barrier Reef">

## Settings

- **Show**: a tour of the reefs, one reef, or a demo. The demo steps through every alert
  level, 15 seconds each, and fetches nothing.
- **Reef**: the reef to show when Show is One reef.
- **Tour: where**: the whole world, or one region.
- **Tour: which reefs**: every reef, only the healthy ones, those under any heat stress, or
  those bleaching now (NOAA Alert levels, or a DHW of 4 or more). If none match today the
  tour shows them all and says so.
- **Each reef for**: 20 s, 30 s, 1 min or 2 min.
- **Name and state**: on arrival (a card for a few seconds, then a small dot in the alert's
  colour), always, or off.
- **Sea temperature**: Celsius or Fahrenheit.

Below the settings is a table of every reef's latest reading.

## Installing

Copy the `coral_reefs` folder to `/lib/plugins/` on the board (290 kB), then switch it on
from the board's settings page. `tools/deploy.sh` does the copying over USB with mpremote.
The board needs Wi-Fi to fetch the readings. Until the first one arrives it says "Diving
in...". A reef with no reading yet is drawn healthy, with "No reading yet" on its card.

## How it's made

The fish, big visitors, corals and light effects are drawn in Python with numpy (shapes at
8 times the size, then shaded, outlined and shrunk) and packed into four PNG sheets:

```
uv run --with pillow --with numpy python tools/pack.py        # sheets and atlas.py
uv run --with pillow --with numpy python tools/thumbnail.py   # thumbnail.png
python3 tools/package.py                                      # package.json
```

On the board, a viper function recolours each coral for its state (bleached white, or dead
olive-brown with green flecks) and hazes the back rows toward the water's colour. Each scene
is built a piece at a time over the few seconds before its turn, so changing reef doesn't
stall the animation. On the board it draws at about 40 frames a second.

`tools/mock/` stands in for the board's drawing API on a computer (numpy), so the plugin
can be run and its frames saved without a board:

```
uv run --with pillow --with numpy python tools/mock/run.py OUT '{"show":"demo"}' 5 20 35
```

`cap/run.sh` runs the plugin on a board from this folder over `mpremote mount`, writing
nothing to the board's storage, and saves screenshots to `cap/out/`. `cap/plan.json` says
what to run and when to take each shot.

## Credits

Reef data: NOAA Coral Reef Watch, 5 km Regional Virtual Stations (public domain, US
Government work). NOAA Coral Reef Watch. 2018, updated daily. NOAA Coral Reef Watch Version
3.1 Daily 5 km Satellite Regional Virtual Station Time Series Data. College Park, Maryland,
USA: NOAA Coral Reef Watch.

## Sound (optional)

With a [Pimoroni Tiny FX W](https://shop.pimoroni.com/products/tiny-fx-w) and a small
speaker plugged into the Art Matrix's Qw/ST port, Coral Reefs plays the reef: the water, the crackle of snapping shrimp (loud on a healthy reef, fading as it bleaches), fish grunts, bubbles, passing dolphins and far-off whale song, quietly. Without one nothing
happens. Setting it up, and the sounds for the SD card (`/sd/sounds`, copied to the Tiny FX
the first time), are in [sound/README.md](../sound/README.md).

The **Sound** setting switches them on or off. How loud is *Sound volume* on the Art
Matrix's main settings page, in the [custom firmware](https://github.com/vwillcox/artmatrix);
Medium without it.
