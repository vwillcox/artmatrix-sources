# Art Matrix Sound Box

Quiet background sounds for Art Matrix plugins (Weather Scenes, Seaside, Coral Reefs,
Luminous Tide),
played by a [Pimoroni Tiny FX W](https://shop.pimoroni.com/products/tiny-fx-w) with a
speaker, plugged into one of the Art Matrix's Qw/ST ports.

    Art Matrix plugin ──cues over Qw/ST (I2C)──▶ Tiny FX W ──▶ speaker
          │                                         ▲
          └── SD card: /sd/sounds (the master copy) ┘ copied across when it changes

- **The plugins send cues, not sound.** "Keep the rain playing at this level", "a wave
  breaks in 0.4 s", "thunder in 2 s". That costs the Art Matrix about 0.3 ms a frame.
  Streaming the sound itself down the cable would hold the Art Matrix up about a quarter
  of the time.
- **The Tiny FX mixes up to 10 sounds** and fades everything out 1.5 s after the cues
  stop: when the rotation moves on to a plugin without sound, or the display is
  switched off. With nothing playing it switches its amp off.
- **The sounds live on the SD card** in `/sd/sounds`. The first time a plugin with sound
  is on screen, it compares the card's `index.txt` with what the Tiny FX holds and copies
  across anything missing or changed, a little each frame (the Tiny FX is silent while
  that happens). Change the sounds by changing the card.
- **No Tiny FX, no cost:** a plugin looks for one every 15 seconds, a failed look takes a
  fraction of a millisecond, and nothing else happens.
- Each plugin has a **Sound** setting, On or Off. **How loud** is one setting for them all,
  *Sound volume* (Off, Quiet, Medium, Loud) on the Art Matrix's main settings page, in the
  [custom firmware](https://github.com/vwillcox/artmatrix): it is heard at once, while a
  plugin plays. Without that firmware it is Medium.

## The parts

| | |
|---|---|
| `tinyfx/soundbox.py`, `tinyfx/main.py` | the Tiny FX program. Answers on I2C address `0x2A`; mixes IMA ADPCM (4-bit) or 16-bit WAVs, mono, 22050 Hz, or 11025 Hz for deep sounds (half the space) |
| `artsound.py` | the Art Matrix end, copied into each plugin's folder: `bed(slot, name, gain)`, `play(name, gain, delay_ms)`, `update()` once a frame |
| `bank.py`, `tools/make_bank.py` | the sound bank: which recording each sound comes from and how it is cut, looped and levelled; builds `bank/` |
| `raw/` | the recordings (not in git: 443 MB); `raw/SOURCES.md` says where each came from and its licence |
| `bank/` | the built sounds (37, 1.9 MB: weather, seaside, a Georgia reef, and calm water and muffled waves for Luminous Tide), `index.txt` and `CREDITS.txt`: copy to the SD card as `/sounds`. Every recording is public domain or CC0 |

## Setting up a Tiny FX W

1. It needs Pimoroni's Tiny FX W firmware 1.2.2 or later (MicroPython 1.29, which has
   `machine.I2CTarget`). The 2024 firmware is too old. `tools/flash_tfx.py FILE.uf2` puts
   it on over USB.
2. Copy `tinyfx/soundbox.py` and `tinyfx/main.py` to it (`tools/tfx.sh fs cp ...`).
   Holding its Boot button while it starts skips the Sound Box.
3. Plug it into a Qw/ST port. **Power:** the Qw/ST cable only carries 3.3 V. The speaker
   amp works best with the Tiny FX's own USB-C or battery input. On 3.3 V alone the Sound
   Box keeps the volume low: Medium and Loud then sound alike.
4. Put `bank/` on the Art Matrix's SD card as `/sd/sounds` (`tools/deploy_am.sh sounds`).
   The plugins copy it to the Tiny FX by themselves. `tools/tfx_seed.sh` puts it on the
   Tiny FX over its own USB instead, which is quicker.

## The cable protocol

The Tiny FX's I2C memory (16-bit addresses): `0x00` id `0xA5`, `0x01` version, `0x02`
the last packet taken, `0x03` flags (1 playing, 2 copying, 4 volume capped, 8 a sound
was missing), `0x04` supply volts × 20, `0x05-06` free flash kB, `0x07` last error,
`0x08-0b` the bank id (crc32 of the card's index.txt it last matched), `0x10-` the reply
to the last packet that has one. A packet goes to `0x40`: seq, type, length (2 bytes),
payload; the Art Matrix waits until `0x02` shows its seq before sending the next.

Types: `C` cues, one a line (`b slot name gain fade_ms`, `p name gain delay_ms`,
`v master`, `x` all off, `k` keep going; gains 0-255), and for copying `S` begin, `Q`
query a file, `X` delete what wasn't asked about, `O` open, `D` data, `F` finish, `E`
end with the bank id, `A` abandon.

## Tools

- `tools/tfx.sh` mpremote to the Tiny FX only (by its USB serial number)
- `tools/am_run.sh SCRIPT` runs a script on the Art Matrix from RAM, then always resets
  it and waits for its web page; `tools/bundle.py` puts `artsound.py` inside a script for it
- `tools/tfx_test_mix.py` times the mixer on the Tiny FX; `tools/am_link.py` drives it
  from the Art Matrix
- `tools/deploy_am.sh sounds|seaside|weather_scenes|coral_reefs` installs on the Art Matrix
  over USB (sounds to the SD card), then resets it and waits for its web page
- `tools/tfx_seed.sh` puts the bank on the Tiny FX over USB (`HOLD="a b"` leaves some for
  the SD card copy to do); `tools/tfx_demo.py` plays a tour of the bank on the Tiny FX
- `tools/am_qwst.py` (through `am_run.sh`) checks the Tiny FX from the Art Matrix and plays
  the beach; `tools/am_listen.py` shows the Art Matrix's console without stopping it
- `tools/survey.py` finds steady stretches and sharp moments in a recording, for `bank.py`
- `tools/package_plugin.py` rewrites a plugin's package.json with Pimoroni's generator
- `ARTSOUND_LOG=1` with a plugin's simulator on a computer prints the cues it would send
