"""Makes coral_reefs/thumbnail.png: one reef, healthy on the left and bleached on
the right, drawn by the plugin itself on the stand-in board.

    uv run --with pillow --with numpy python tools/thumbnail.py
"""

import os
import shutil
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "mock"))
import board  # noqa: E402

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
root = "/tmp/claude-1000/coral-mock/lib/plugins"
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "coral_reefs")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.join(HERE, "coral_reefs"), target)
board.SETTINGS.update({"show": "demo", "labels": "off"})
plugin = __import__(target)
Scene = plugin.scene_module.Scene


def render(pale, dead, seconds):
    scene = Scene("gbr_northern", pale, dead)
    scene.finish()
    ms = 0
    while ms < seconds * 1000:
        ms += 33
        scene.draw(ms, 0.033)
    a = board.builtins.screen.arr.astype(np.float64)
    al = np.maximum(a[..., 3:4], 1)
    return np.clip(a[..., :3] * 255 / al, 0, 255)


healthy = render(0.0, 0.0, 7.0)
bleached = render(1.0, 0.15, 7.0)
y, x = np.mgrid[0:128, 0:128]
edge = x - (64 + (y - 64) * 0.35)
out = np.where((edge < 0)[..., None], healthy, bleached)
line = np.abs(edge) < 0.8
out[line] = out[line] * 0.4 + 255 * 0.6
im = Image.fromarray(out.astype(np.uint8), "RGB")
im.save(os.path.join(HERE, "coral_reefs", "thumbnail.png"))
im.resize((512, 512), Image.NEAREST).save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-1000/thumb4x.png")
print("saved")
