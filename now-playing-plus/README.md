# Now Playing Plus

A plugin for the Pimoroni Art Matrix: what's playing on Spotify, animated. It takes the
bundled Now Playing plugin further, with four ways to show a track, colours taken from
each cover, and a wall of past covers when nothing is playing.

<img src="previews/looks.png" width="768" alt="A picture disc, a black record, a cassette, the cover, the glow look and the record wall">

(The covers above are the made-up ones from the demo.)

## The looks

- **Record**: the cover on a record on a turntable, turning at 16, 33 or 45 rpm. The
  tonearm follows the song from the outer groove in towards the label. Paused, the record
  slows to a stop. For a new track the arm lifts and parks, the record rolls away, the next
  one rolls in and the arm comes back down. As a picture disc the cover fills the record;
  as black vinyl it's on a big round label, sized so the label's edge trims only the
  cover's corners, with the colours at the cover's edges carried on out to fill the rest.
- **Cassette**: the cover is the tape's label, with the title on its strip and side A
  marked. The reels turn, the small one faster, and the tape winds across from one to the
  other as the song plays. The time is above it and the artist below. For a new track
  the tape slides up and away in one smooth movement as the next follows it up into
  place, and the colours, time and artist change over with it.
- **Cover**: the cover edge to edge, with a light glinting across it now and then and a
  thin progress bar along the bottom. A new track turns the old cover over like a card.
  Paused, the cover greys and dims under a pause sign.
- **Glow**: the cover over soft lights in its own colours, drifting slowly round behind
  it, with a progress bar, the title and the artist below. A new track's cover grows into
  place as its colours seep in.
- **Mix**: the next of the four for each new track.

Each look picks its colours from the cover: the most vivid colour, made bright enough to
glow on the panel, another of a different hue, and darker and paler shades of the first.
A grey or black-and-white cover gets a near-white palette.

## Also

- **Title card**: the title and artist on a card that slides up when a track starts or
  playback resumes, then slides away. Or a strip along the bottom all the time, or none.
- **Record wall**: when nothing is playing, or after 10 minutes paused, a 4 x 4 wall of
  the covers that have played, dimmed, turning over one at a time. It uses the covers
  already saved, read small as they're needed, so it costs no extra storage. Or choose
  the last track, paused, or a dark screen.
- **Podcasts** show with the show's artwork.
- **Titles in other alphabets**: characters the panel's fonts can't draw are dropped, and
  curly quotes and dashes become straight ones. A title with nothing left falls back to
  the artist.
- **No cover**: a track Spotify has no picture for (a local file, say) gets a made-up
  cover, the same one each time.
- **Demo**: plays five made-up tracks with made-up covers, pausing one, then shows the
  wall, all without Spotify.

## Spotify

It signs in the same way as Now Playing, and needs only the same permission (what's
currently playing). If Now Playing is already connected, this plugin uses that sign-in,
so there's nothing to set up: the settings page says "Using Now Playing's sign-in" until
it has connected, then "Connected", and from then on it keeps its own copy. Spotify can
replace the sign-in each time it's renewed. When that happens, the new one is written
back to Now Playing's copy too, so Now Playing still works if you switch back to it later.
Don't run both at once, or one of them may need connecting again.

Covers Now Playing has already saved are used from its folder. New ones are saved in this
plugin's `albums` folder, at most 40 (about 40 kB each).

## Installing

Copy the `now_playing_plus` folder to `/lib/plugins/` on the board (about 120 kB), then
switch it on from the board's settings page. `tools/deploy.sh` does the copying over USB
with mpremote and resets the board.

## Screenshots

`cap/run.sh [runs...]` runs the plugin on the board from this computer over USB, with the
settings and timings in `cap/plan.json`, and saves PNGs in `cap/out`. Nothing is written
to the board's storage, and the board is reset afterwards. `tools/sheet.py` puts PNGs side
by side.

On the board a frame takes about 30 ms for the picture disc and black vinyl, 25 ms
for the glow, 18 ms for the cassette and 8 ms for the cover. A new track's first frame takes
about 0.1 s more, to read its cover and pick its colours.
