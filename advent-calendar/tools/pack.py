#!/usr/bin/env python3
"""Shrinks Blender's frames to the panel's 128 x 128 and packs them for the Advent Calendar.

    uv run --with pillow --with numpy tools/pack.py film NN <frames folder>
    uv run --with pillow --with numpy tools/pack.py picture <render.png>

film writes sd/advent_calendar/dayNN.clip (the film) and dayNN.thm (the door's thumbnail,
made from the first frame, which is what the film grows out of), plus previews/dayNN.gif and
build/dayNN_sheet.png to look at. picture writes sd/advent_calendar/calendar.jpg.

A .clip is the Santa Tracker's format: "STC1", frames a second x100 and the number of frames
(16 bits each), where each frame starts in the file (32 bits each, and one more for the end),
then the frames, each a 128 x 128 JPEG (4:4:4). JPEG quality starts at 84 and steps down until
the film is under LIMIT bytes. A .thm is "AVT1", width and height (16 bits each), then RGBA.
"""
import io
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "sd", "advent_calendar")
SIZE = 128
FPS = 12
LIMIT = 224 * 1024  # the plugin holds up to 232 kB (store.FILM_MAX); about 2 s to read at 8 MHz
BIGGEST = 4608  # a frame bigger than this takes too long to decode on the board (over ~20 ms)
THUMB = 18  # layout.THUMB


def frames(folder):
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith(".png")]


def bloom(picture, over=0.72, spread=9, much=0.9):
    """Lets the bright parts spill light, as lit things do (from the Santa Tracker)."""
    a = np.asarray(picture, dtype=np.float32) / 255
    bright = np.clip(a - over, 0, 1) / (1 - over)
    halo = Image.fromarray((bright * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(spread))
    wide = Image.fromarray((bright * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(spread * 3))
    a = a + much * 0.6 * np.asarray(halo, dtype=np.float32) / 255 + much * 0.5 * np.asarray(wide, dtype=np.float32) / 255
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def small(picture):
    return bloom(picture).resize((SIZE, SIZE), Image.LANCZOS)


def jpegs(pictures, quality):
    out = []
    for p in pictures:
        data = io.BytesIO()
        p.save(data, "JPEG", quality=quality, subsampling=0, optimize=True)
        out.append(data.getvalue())
    return out


def write_clip(packed, path, fps=FPS):
    start = 8 + 4 * (len(packed) + 1)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sHH", b"STC1", round(fps * 100), len(packed)))
        for data in packed:
            f.write(struct.pack("<I", start))
            start += len(data)
        f.write(struct.pack("<I", start))
        for data in packed:
            f.write(data)
    return start


def write_thumb(picture, path):
    t = bloom(picture).resize((THUMB, THUMB), Image.LANCZOS)
    t = ImageEnhance.Color(ImageEnhance.Contrast(t).enhance(1.15)).enhance(1.2)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sHH", b"AVT1", THUMB, THUMB))
        f.write(t.convert("RGBA").tobytes())


def film(day, folder):
    paths = frames(folder)
    big = [Image.open(p).convert("RGB") for p in paths]
    pictures = [small(p) for p in big]
    for quality in range(84, 63, -4):
        packed = jpegs(pictures, quality)
        if sum(map(len, packed)) + 8 + 4 * len(packed) <= LIMIT and max(map(len, packed)) <= BIGGEST:
            break
    os.makedirs(OUT, exist_ok=True)
    clip = os.path.join(OUT, f"day{day:02d}.clip")
    size = write_clip(packed, clip)
    write_thumb(big[0], os.path.join(OUT, f"day{day:02d}.thm"))
    # to look at: an animated preview, and a sheet of eight frames at twice the size
    os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
    shown = [Image.open(io.BytesIO(d)) for d in packed]
    shown[0].save(os.path.join(ROOT, "previews", f"day{day:02d}.gif"), save_all=True, append_images=shown[1:],
                  duration=round(1000 / FPS), loop=0)
    picks = [shown[i * len(shown) // 8] for i in range(8)]
    sheet = Image.new("RGB", (4 * 132 - 4, 2 * 132 - 4), (40, 40, 40))
    for i, p in enumerate(picks):
        sheet.paste(p, ((i % 4) * 132, (i // 4) * 132))
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(os.path.join(ROOT, "build", f"day{day:02d}_sheet.png"))
    ok = size <= LIMIT and max(map(len, packed)) <= BIGGEST
    print(f"day{day:02d}.clip: {len(packed)} frames ({len(packed) / FPS:.1f} s), {size / 1024:.1f} kB, quality {quality}, "
          f"biggest frame {max(map(len, packed))} bytes -> {'OK' if ok else 'TOO BIG: simplify the scene (less fine detail, fewer flakes)'}")
    return ok


def picture(path):
    p = small(Image.open(path).convert("RGB"))
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "calendar.jpg")
    p.save(out, "JPEG", quality=90, subsampling=0, optimize=True)
    print(f"{out}: {os.path.getsize(out)} bytes")


if __name__ == "__main__":
    if sys.argv[1] == "film":
        sys.exit(0 if film(int(sys.argv[2]), sys.argv[3]) else 1)
    picture(sys.argv[2])
