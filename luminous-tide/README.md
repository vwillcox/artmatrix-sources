# Luminous Tide

[![CI](https://github.com/hSATAC/artmatrix-luminous-tide/actions/workflows/ci.yml/badge.svg)](https://github.com/hSATAC/artmatrix-luminous-tide/actions/workflows/ci.yml)

By [Ash Wu(hSATAC)](https://github.com/hSATAC)

> This copy is [vwillcox](https://github.com/vwillcox)'s fork of hSATAC's [Luminous Tide](https://github.com/hSATAC/artmatrix-luminous-tide), with two optional additions: light shafts in the [CheerLights](#cheerlights) colour and [sea sounds](#sound) through a Tiny FX W. Everything else is hSATAC's work. The original has no licence.

Three luminous jellyfish drift through a living reef. This MicroPython and Viper plugin runs locally on a 128 × 128 Pimoroni Art Matrix with stock firmware v1.0.0. It works offline by default. An optional JSON feed lets you shape the scene with your own data.

[![Three jellyfish drift in deep blue water. A cyan wave sweeps through the reef, ribbons of plankton light up and the water darkens again.](media/luminous-tide.gif)](https://raw.githubusercontent.com/hSATAC/artmatrix-luminous-tide/v0.4.0/media/luminous-tide.mp4)

The 20-second loop shows a quiet reef swelling into a luminous tide and settling again. Both previews use simulated counts rendered by the plugin at 20 FPS.

[Watch the 80-second simulation (MP4)](https://raw.githubusercontent.com/hSATAC/artmatrix-luminous-tide/v0.4.0/media/luminous-tide.mp4) to see all four tides. Daylight returns at 0:20, the currents strengthen at 0:40 and two streams of glowing plankton appear after 1:00.

## Install

1. Extract the [luminous_tide](luminous_tide/) folder from the source archive or download `luminous_tide.zip` from a successful [CI run](https://github.com/hSATAC/artmatrix-luminous-tide/actions/workflows/ci.yml?query=branch%3Amain) and unzip it.
2. Keep the display powered and connect its programming port to your computer using a USB data cable. Connect [Thonny](https://thonny.org/) to the board's existing MicroPython interpreter.
3. Open **View → Files**. In the device pane, navigate to `/lib/plugins/`. In the computer pane, right-click **luminous_tide** and upload the whole folder. Leave the other plugins in place.
4. Check the device paths below, then press **RESET**. Open the display's usual settings page and enable **Luminous Tide**. Allow time for the current rotation to reach it.

```text
/lib/plugins/luminous_tide/
    __init__.py
    artsound.py
    cheer.py
    config.html
    package.json
    thumbnail.png
```

The [stock plugin loader](https://github.com/pimoroni/artmatrix/blob/main/docs/plugins.md#how-it-runs) supplies `screen` and calls `update()`. Running the file directly in Thonny bypasses that loader. If the plugin is missing, check for duplicate folder nesting and confirm the two underscores on each side of `init`.

## Try it

Leave **JSON URL** blank to start with a random reef. Every ten seconds of animation the colony gets a fresh mix of activity. Three adults persist and up to nine young can coexist.

Watch for an adult gathering light for 14 frames (0.7 seconds at 20 FPS). It releases a wave in its own colour. Nearby jellyfish flash and recoil first, followed by more distant ones. The moving water sways tentacles and sea grass, scatters fish and lights up plankton.

For an unobstructed trial, let the scene run for a minute. Tap its name or thumbnail in the display settings to turn on **Show FPS**. After the first second the two digits at the lower left report rendered frames per second, rounded over roughly one second. The cap is 20 FPS. Watch the number during particle bursts and compare with steady swimming. The LED scan rate is separate.

Changing a setting saves the configuration and reloads the scene. Animation state and JSON responses stay in RAM. The [stock fetcher](https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/python/fetch.py) can save a new or changed DNS address to flash. A DNS lookup can briefly stall playback. Polling and animation pause while another plugin is showing.

## CheerLights

[CheerLights](https://cheerlights.com) is one colour that anyone in the world can change. Turn on **Light shafts in the CheerLights colour** and the shafts of light streaming down from the surface take that colour. Dark colours get extra light so their shafts still show, and the water under a shaft dims so red or violet light reads as red or violet on the blue sea. White light simply brightens it. The jellyfish, the reef and the tide keep their own colours.

When the colour changes, the shafts swell and ease into the new one over 1.5 seconds. The colony looks up: each jellyfish pulses in turn and a soft current stirs below the surface. The light table is rebuilt six times during the change and never in between.

`cheer.py`, the CheerLights helper all of vwillcox's CheerLights plugins carry, gets the colour. On [vwillcox's firmware](https://github.com/vwillcox/artmatrix), which follows CheerLights over MQTT, the light changes the moment the colour does and the plugin makes no requests. Otherwise, or while that service is not connected, the display reads ThingSpeak channel 1417 (`http://api.thingspeak.com/channels/1417/field/2/last.txt`) over plain HTTP every 15 seconds (the floor CheerLights asks for, 30 seconds after a failed read), only while the reef is showing and never in its first 2.5 seconds on screen. A colour another CheerLights plugin read less than 15 seconds before is used at once, so a rotation of them reads no more often than that between them. It uses the same non-blocking fetcher as the JSON feed and never has both requests in flight at once. Until a colour arrives, or if the reply is missing or not a colour, the light stays as it is. The setting is off by default.

## Sound

With a [Pimoroni Tiny FX W](https://shop.pimoroni.com/products/tiny-fx-w) and a speaker on the Art Matrix's Qw/ST port, the sea plays quietly, and only the sea: calm water moving all the time and waves breaking softly overhead, both a little louder at high tide; bubbles rising every 6 to 16 seconds, and as jellyfish hatch or pulse hard (those at most every 15 seconds, and never two bubbles within 3 seconds); and a soft wash as a wave breaks or the light changes colour. A ten-minute simulation sends about 11 short sounds a minute (8 bubbles, 2.5 washes), never more than three in any five seconds.

**Sound** is On by default. How loud is the Art Matrix's own **Sound volume** setting on its main settings page, in [vwillcox's firmware](https://github.com/vwillcox/artmatrix). With stock firmware it plays at Medium. Without a Tiny FX nothing happens: the plugin looks for one every 15 seconds at most and sends nothing. Sound trouble never stops a frame. Setting up the Tiny FX, its program and the sounds on the SD card is described in the [Sound Box README](https://github.com/vwillcox/artmatrix-sources/blob/main/sound/README.md). `artsound.py` is the Sound Box client, copied unchanged from there.

## Optional JSON feed

Random motion gives the reef a rhythm of its own. A feed lets you recognise things you care about in the way the jellyfish move. You might see the cyan jellyfish stir when birds visit your feeder, or a violet ripple when a friend across the ocean sends a message. Your server can keep the details private and share only the numbers.

Open **Luminous Tide** in the display settings. Enter an HTTP or HTTPS URL that the board can reach and set **Poll interval (seconds)** to a whole number from 1 to 3600. The default is 10. You can use a hostname or IPv4 address, an optional port, a path and a query string. Use a trusted endpoint with no secrets. The display stores the URL in its settings and the [stock TLS client](https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/python/fetch.py#L282-L288) skips certificate verification.

Respond to GET with HTTP 200 and up to 4 KiB of JSON. Include at least one recognised colour with a count or a recognised effect. Missing colours and effects count as zero. To keep the reef quiet, return `{"counts":{"cyan":0}}`. A timeout, a failed request, an oversized response or invalid data switches the colony to random activity until the next valid sample. Clear the URL to stop polling.

Every colour supports all four effects (`gather`, `current`, `bloom` and `wave`) in both formats. Under `counts` the reef scales the numbers for you. Without `counts`, the original 0–100 controls work unchanged.

### Send counts for automatic scaling

For a 10-second poll interval, send the number of events in the latest 10 seconds. Use non-negative whole numbers. If your source keeps a running total, send the difference between readings. No daily maximum or calibration is needed.

```json
{
  "counts": {
    "cyan": 3000,
    "orange": 2,
    "violet": 1
  }
}
```

One number per colour drives gathering, currents and blooms continuously between polls. A large count makes the colony busier. A rise relative to its usual activity gives that colour an extra boost. Changes in orange remain visible even when cyan is much busier. A rise from 2 to 23 can send an orange wave even with cyan near 3000.

The plugin compresses the range with a logarithm and compares each reading with a moving average for that colour and effect. It limits how far a single spike can shift the average. Values above one billion have the same effect as one billion. The averages stay in RAM and reset when the plugin reloads. A first reading sets the baseline. An automatic wave needs a count of at least 8 and at least three times the previous reading.

### Give each effect its own meaning

You can mix individual effects with a single count for another colour. The example below ties cyan currents to birds, lets the orange colony follow passing bikes and requests a violet wave for a message.

```json
{
  "counts": {
    "cyan": {"current": 4},
    "orange": 12,
    "violet": {"wave": 1}
  }
}
```

With individual effects, only a positive `wave` count requests a ripple. The strongest request wins. In counts mode the reef can start one wave every 160 animation frames (8 seconds at 20 FPS). Requests during that cooldown are skipped. Send zero after a single event to avoid repeated waves. A zero lets existing motion finish and stops new activity for that effect.

### Shape the whole reef with a tide

Pass an optional top-level `tide` alongside `counts` or the three colours in direct mode. Use a whole number from 0 to 100. The default is 40. For example, use the number of visitors in a park over a minute for the tide and individual bird sightings for each colour.

```json
{"tide": 85, "counts": {"cyan": 12, "orange": 6, "violet": 8}}
```

The water shifts gradually between levels. Try 5 for a dark sparse reef, 40 for daylight, 80 for turquoise water with stronger currents and 100 for drifting ribbons of bioluminescent plankton. A high tide also increases the frequency of feeding in counts mode and helps young jellyfish live longer. The tide alone cannot hatch a jellyfish or trigger a wave. Omit it to return to the usual light.

### Set effect levels directly

For exact strengths, omit the outer `counts` key. This keeps the original 0–100 format. The sample below draws plankton toward the cyan jellyfish, stirs the water, hatches an orange baby and sends a violet wave across the reef.

```json
{
  "cyan": {"gather": 70, "current": 30},
  "orange": {"bloom": 50},
  "violet": {"wave": 80}
}
```

Each colour accepts any combination of the four effects. Include at least one recognised effect. Use whole numbers from 0 to 100, with higher numbers giving stronger effects. Missing effects count as zero.

| Effect | What changes |
| --- | --- |
| `gather` | Draws more glowing plankton toward the adult and increases its size. |
| `current` | Stirs a stronger current, makes the adult pulse and increases its size. |
| `bloom` | Releases sparks and adds energy toward hatching a baby of the same colour. |
| `wave` | Sends a wave through the colony. Only the strongest colour launches a wave per response. |

With direct levels, each valid response replaces pending effects. A wave already in motion finishes first. A constant value triggers the effect again on every poll. Most effects start within 2.5 seconds at 20 FPS. A bloom of 36 or more hatches one baby. Smaller blooms accumulate energy and have a chance to hatch one early.

## Verification

CI checks formatting, runs the tests, validates the manifest and cross-compiles for the RP2350. A successful run provides the six-file install ZIP for 14 days. Tags such as `v0.4.0` must match the version in `package.json`.

To check and package locally, use Python 3.14 with pytest and Ruff. The last command requires a matching build of mpy-cross.

Version 0.4.0 was tested on a Pimoroni Art Matrix with a four-tide replay over USB. The Unix port of MicroPython also ran 36,000 frames with changing tides, feed interruptions and surface swaps. Local HTTP and HTTPS tests checked feed recovery. Frame rate depends on the colony and other work on the device.

Version 0.5.0 has not yet run on a board. Its tests pass, it cross-compiles, and the MicroPython 1.29 Unix port ran it with stand-in firmware modules: the feed and CheerLights together, a bad colour reply, and the sound cues. Version 0.6.0 has not run on a board either: its tests pass on CPython and it cross-compiles; the firmware's CheerLights service it can use was not yet on the board.

```sh
ruff check .
ruff format --check .
python -m pytest -q
python -m tools.package
mpy-cross -march=armv7emsp -o /tmp/luminous_tide.mpy luminous_tide/__init__.py
mpy-cross -march=armv7emsp -o /tmp/artsound.mpy luminous_tide/artsound.py
mpy-cross -march=armv7emsp -o /tmp/cheer.mpy luminous_tide/cheer.py
```

Use the MicroPython revision pinned in the [firmware build script](https://github.com/pimoroni/artmatrix/blob/v1.0.0/ci/micropython.sh). The cross-compiled file is only a compilation check. Upload the six source package files listed above.

`tools/build.sh` builds `build/luminous_tide` with every `.py` compiled to `.mpy` by mpy-cross 1.29 (through `uvx`), plus the other files `package.json` lists, for a quicker import on the board.

## Version history

| Version | What changed |
| --- | --- |
| v0.6.0 (this fork) | Sea sounds only: calm water, waves overhead and bubbles, with no fish or whales. The CheerLights colour comes from vwillcox's firmware the moment it changes, or from ThingSpeak every 15 seconds, shared with the other CheerLights plugins (`cheer.py`). |
| v0.5.0 (this fork) | Optional light shafts in the CheerLights colour. Optional reef sounds through a Tiny FX W on the Qw/ST port. |
| [v0.4.0](https://github.com/hSATAC/artmatrix-luminous-tide/tree/v0.4.0) | An optional tide changes the light, currents and hatch rate across the reef. Glowing plankton drift in ribbons at high tide. |
| [v0.3.0](https://github.com/hSATAC/artmatrix-luminous-tide/tree/v0.3.0) | Automatic scaling for raw counts and continuous activity between polls |
| [v0.2.0](https://github.com/hSATAC/artmatrix-luminous-tide/tree/v0.2.0) | Optional JSON feed with direct controls and offline fallback |
| [v0.1.1](https://github.com/hSATAC/artmatrix-luminous-tide/tree/v0.1.1) | Waves that travel through the jellyfish, fish and sea grass |
| [v0.1.0](https://github.com/hSATAC/artmatrix-luminous-tide/tree/v0.1.0) | Offline reef with three adult jellyfish and up to nine young |
