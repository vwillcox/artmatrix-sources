"""Draws every sprite and packs them into the plugin's sheets.

    uv run --with pillow --with numpy python tools/pack.py

Writes coral_reefs/fish.png, big.png, reef.png and fx.png, and coral_reefs/atlas.py
saying where each sprite's frames are. Frames sit side by side in a row, all facing
right; the board makes the left-facing ones itself.
"""

import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from corals import STILL, SWAY, SWAY_FRAMES, still, sway  # noqa: E402
from creatures import BIG, FISH, fish  # noqa: E402
from fx import caustics, surface  # noqa: E402

OUT = os.path.join(HERE, "..", "coral_reefs")
MAX_WIDTH = 512


def shelf_pack(items):
    # items: (name, [frames]). each row of frames goes on the first shelf it fits
    shelves = []  # [y, height, x]
    placed = []
    y_end = 0
    for name, frames in sorted(items, key=lambda it: -it[1][0].height):
        w = frames[0].width * len(frames)
        h = frames[0].height
        for shelf in shelves:
            if shelf[2] + w <= MAX_WIDTH and h <= shelf[1]:
                x, y = shelf[2], shelf[0]
                shelf[2] += w
                break
        else:
            x, y = 0, y_end
            shelves.append([y_end, h, w])
            y_end += h
        placed.append((name, frames, x, y))
    width = max(s[2] for s in shelves)
    sheet = Image.new("RGBA", (width, y_end), (0, 0, 0, 0))
    atlas = {}
    for name, frames, x, y in placed:
        for i, im in enumerate(frames):
            sheet.paste(im, (x + i * im.width, y))
        atlas[name] = (x, y, frames[0].width, frames[0].height, len(frames))
    return sheet, atlas


def same_size(frames):
    # frames of one sprite must share a size: pad them to the largest, bottom-centred
    w = max(im.width for im in frames)
    h = max(im.height for im in frames)
    out = []
    for im in frames:
        if im.size == (w, h):
            out.append(im)
        else:
            pad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            pad.paste(im, ((w - im.width) // 2, h - im.height))
            out.append(pad)
    return out


def main():
    sheets = {}
    entries = {}

    print("fish")
    sheets["fish"], atlas = shelf_pack([(n, same_size([fish(s, i, 4) for i in range(4)])) for n, s in FISH.items()])
    entries.update({n: ("fish",) + v for n, v in atlas.items()})

    print("visitors")
    sheets["big"], atlas = shelf_pack([(n, same_size([fn(s, i, k) for i in range(k)])) for n, (fn, s, k) in BIG.items()])
    entries.update({n: ("big",) + v for n, v in atlas.items()})

    print("corals")
    items = [(n, [still(n)]) for n in STILL]
    items += [(n, same_size([sway(n, i) for i in range(SWAY_FRAMES)])) for n in SWAY]
    sheets["reef"], atlas = shelf_pack(items)
    entries.update({n: ("reef",) + v for n, v in atlas.items()})

    print("light")
    sheets["fx"], atlas = shelf_pack([("caustics", caustics()), ("surface", surface())])
    entries.update({n: ("fx",) + v for n, v in atlas.items()})

    for name, sheet in sheets.items():
        path = os.path.join(OUT, name + ".png")
        sheet.save(path, optimize=True)
        print(f"{name}.png {sheet.width}x{sheet.height} {os.path.getsize(path)} bytes")

    heat = {n: v[3] for n, v in list(STILL.items()) + list(SWAY.items())}
    lines = [
        '"""Where each sprite is in the sheets. Made by tools/pack.py, don\'t edit."""',
        "",
        "# name: (sheet, x, y, width, height, frames), frames side by side from x",
        "SPRITES = {",
    ]
    for n in sorted(entries):
        lines.append(f"    {n!r}: {entries[n]!r},")
    lines += [
        "}",
        "",
        "# how a coral takes heat: None doesn't bleach (sponges, rock, weed), else how",
        "# hardy it is, 0 the first to bleach",
        "HEAT = {",
    ]
    for n in sorted(heat):
        lines.append(f"    {n!r}: {heat[n]!r},")
    lines += ["}", "", f"SWAYING = {tuple(sorted(SWAY))!r}", ""]
    with open(os.path.join(OUT, "atlas.py"), "w") as f:
        f.write("\n".join(lines))
    print("atlas.py", len(entries), "sprites")


if __name__ == "__main__":
    main()
