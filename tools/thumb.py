"""Plays Skyguard on this computer and saves the frame at a chosen moment as the plugin's
128x128 thumbnail (skyguard/thumbnail.png), plus a 3x copy in previews/thumb_big.png.

    uv run --with pillow --with numpy python tools/thumb.py [seconds] [seed] [key=value ...]
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 3.3
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
mock.SETTINGS.update(dict(a.split("=") for a in sys.argv[3:] if "=" in a))
random.seed(seed)
plugin = __import__(str(ROOT / "skyguard"))
plugin.SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/skyguard/thumb.json"
for _ in range(int(seconds * 1000 / 33)):
    mock.clock["ms"] += 33
    plugin.update()
from PIL import Image  # noqa: E402
img = Image.fromarray(
    __import__("builtins").screen.arr[..., :3].copy(), "RGB")
img.save(ROOT / "skyguard" / "thumbnail.png")
mock.save(str(ROOT / "previews" / "thumb_big.png"))
print("thumbnail at %.1f s" % seconds)
