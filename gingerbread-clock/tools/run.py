"""Runs Gingerbread Clock on this computer (tools/mock.py) and saves a contact sheet:

    python3 tools/run.py SCENE [--frames]

SCENE: minute (a minute changes), two (two digits change), hour (the hour), cheer (the
CheerLights colour arrives and changes), demo (demo mode), twelve (12-hour, the hour).
Writes previews/SCENE.png: a grid of frames, each labelled with its time in ms. --frames
also writes every 4th frame to cap/out/pc/ for a video.
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import mock  # noqa: E402

scene = sys.argv[1] if len(sys.argv) > 1 else "minute"
DAY = 1765584000  # 2025-12-13 00:00 UTC
STEP = 15  # ms a frame
plans = {
    # start (seconds into the day), settings, run ms, capture times (ms)
    "minute": (10 * 3600 + 23 * 60 + 56, {}, 9000, [0, 2300, 2600, 2900, 3300, 3700, 4200, 4700, 5200, 5700, 6400, 8500]),
    "two": (10 * 3600 + 29 * 60 + 56, {"icing": "pink"}, 11000, [0, 2000, 2400, 2800, 3300, 4200, 5200, 6200, 7200, 8200, 9200, 10800]),
    "hour": (10 * 3600 + 59 * 60 + 58, {}, 22000, [0, 2300, 2700, 4000, 7000, 10000, 10600, 11200, 11800, 12200, 12800, 21000]),
    "twelve": (12 * 3600 + 59 * 60 + 58, {"hours": "12", "icing": "mint"}, 21000, [0, 2300, 5000, 8000, 11000, 20000]),
    "cheer": (10 * 3600 + 23 * 30, {"cheer": "on"}, 20000, [0, 300, 1000, 2000, 3500, 5000, 7000, 9000, 11000, 13000, 16000, 19500]),
    "demo": (10 * 3600 + 5 * 60, {"demo": "on"}, 60000, list(range(0, 60000, 5000))),
}
start, settings, length, shots = plans[scene]
mock.SETTINGS.update(settings)
mock.clock["epoch"] = DAY + start
mock.clock["ms"] = 0
plugin = mock.load_plugin(os.path.join(ROOT, "gingerbread_clock"))

frames = []
most = 0
t = 0
out_dir = os.path.join(ROOT, "cap", "out", "pc")
if "--frames" in sys.argv:
    os.makedirs(out_dir, exist_ok=True)
n = 0
while t <= length:
    mock.clock["ms"] = t
    mock.screen.blits = plugin.face.blits = 0
    plugin.update()
    most = max(most, mock.screen.blits + plugin.face.blits)
    if shots and t >= shots[0]:
        frames.append((shots.pop(0), mock.snapshot()))
    if "--frames" in sys.argv and n % 4 == 0:
        mock.snapshot().save(os.path.join(out_dir, "%05d.png" % (n // 4)))
    t += STEP
    n += 1

cols = 4
rows = (len(frames) + cols - 1) // cols
S = 2
sheet = Image.new("RGB", (cols * (128 * S + 6), rows * (128 * S + 20)), (30, 30, 30))
d = ImageDraw.Draw(sheet)
for i, (ms, im) in enumerate(frames):
    x, y = (i % cols) * (128 * S + 6), (i // cols) * (128 * S + 20)
    sheet.paste(im.resize((128 * S, 128 * S), Image.NEAREST), (x, y))
    d.text((x + 4, y + 128 * S + 4), "%d ms" % ms, fill=(220, 220, 220))
os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
sheet.save(os.path.join(ROOT, "previews", scene + ".png"))
print(scene, "frames", n, "most blits in a frame", most, "face:", plugin.face_text, "event:", plugin.event)
