# Video Player for the Art Matrix

Plays video on [Pimoroni's Art Matrix](https://github.com/pimoroni/artmatrix) (128×128 RGB
LEDs): clips stored on the board or its SD card, and video streamed live from a computer
over Wi-Fi. Picture only, as the board has no speaker.

It is an ordinary plugin in the rotation. When its turn comes it carries on from where it
left off, and a stream waits while another plugin has the screen.

## Quick start

```bash
tools/deploy.sh /dev/ttyACM0                      # copy the plugin to the board, once
# switch Video Player on at http://<name>.local, then:
tools/amv.py stream demo --board <board's address>
```

`demo` is Big Buck Bunny. The tool fetches the 480p film from Blender's downloads the
first time (250 MB, kept in `~/.cache/artmatrix-video-player`). With no clips on the
board, the plugin shows the address to stream to.

## The tool

`tools/amv.py` needs Python 3.9 or later and ffmpeg, nothing else.

```bash
tools/amv.py stream film.mp4 --board 10.0.0.51        # play now, round and round
tools/amv.py stream a.mp4 b.mkv --board 10.0.0.51 --once
tools/amv.py convert film.mp4 film.amv --start 1:30 --duration 40
```

The source can be anything ffmpeg reads: a file, a URL, a webcam (`--input-args "-f v4l2"`).

| Option | |
|---|---|
| `--fps` | frames a second, default 25 |
| `--quality` | JPEG quality, 2 best to 31 worst, default 4 |
| `--fit` | `fill` crops to the square (default), `fit` adds bars, `stretch` squashes |
| `--start`, `--duration` | the part to take |
| `--filter` | an extra ffmpeg filter, such as `eq=saturation=1.3` |

## Adding clips from the settings page

The plugin's settings page at `http://<name>.local` has **Add a video**. Pick any video
your browser can play, on a phone or a computer, choose where to start, how long, the
frames a second and the shape, and press **Add to the board**. The browser shrinks it to
128×128 itself and sends it across; nothing else is needed. An `.amv` made with the tool
can be picked too, and is sent as it is. The page lists the clips, with a button to
delete each.

The page takes frames as the video plays in the browser. Some browsers play a video but
won't let a page have its frames: Firefox on Android gives black for every way of asking.
When that happens the page fetches ffmpeg built for the browser
([ffmpeg.wasm](https://github.com/ffmpegwasm/ffmpeg.wasm), 32 MB from unpkg.com, kept by
the browser afterwards) and converts the file with that instead, so the phone needs to be
online the first time. A browser whose fingerprinting protection scrambles canvas
pictures is told so, and has to allow this site first.

Clips go on the SD card if one is fitted, or else on the board's own storage (about
8 MB free, a minute or two of video). The card has to be in when the board starts.

Sending is slow, about 16 kB a second, because the firmware's web server takes a post in
between drawing frames: a 30 second clip takes two or three minutes.

## Stored clips

Clips are looked for in `/sd/video_player` on the SD card and in
`/lib/plugins/video_player/videos` on the board, and play one after another. Video takes
50 to 100 kB a second. A card can also be filled on a computer: make `.amv` files with
the tool and copy them into a `video_player` folder on it.

### The SD card's speed

The firmware runs the card's SPI bus at about 1.3 MHz, which reads 85 kB a second: too
slow for video, which played at 11 frames a second. So when a card is fitted the plugin
raises that bus to 8 MHz, which reads over 200 kB a second and plays 25 fps clips at 23
or more. It goes back if the card stops answering. The bus stays faster for other
plugins too, until the board restarts.

## Settings

- **Order:** in order, or shuffled.
- **Each turn on screen:** carry on, start the clip again, or play the next clip.
- **Streaming:** on or off. On listens on port 8700.
- **Clips:** the list, with delete, and **Add a video**.

## How it works

- An `.amv` is a 12 byte header (`AMV1`, frames a second ×100, the biggest frame's bytes,
  the frame count), then each frame as a 2 byte length and a 128×128 JPEG. A stream is
  the same bytes over TCP, sent a frame at a time as each falls due.
- The firmware's own decoder draws a JPEG from memory straight onto the screen in about
  14 ms, so the plugin has no decoder of its own.
- Clips play by the clock: frames it has passed are skipped, not rushed through.
- The stream is read without waiting. If several frames have arrived, only the last is
  shown. While another plugin has the screen nothing is read, the connection fills, and
  the tool stops sending until the board reads again.

Measured on an Art Matrix (firmware v1.0.0): a stored clip and a stream both hold 25
frames a second, with the plugin's `update()` taking 18 ms at worst.

## Licences

The code is under the MIT License (`LICENSE`). Big Buck Bunny is © Blender Foundation,
[peach.blender.org](https://peach.blender.org), under CC BY 3.0; it is fetched by the
tool, not included here.
