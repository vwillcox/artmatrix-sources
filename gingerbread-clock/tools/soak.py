"""Runs Gingerbread Clock on this computer (tools/mock.py) for hours of clock time, a frame
every 80 ms, and checks that 25 s into every minute the icing shows the right time and
no minute or hour is still going on. Also hides the clock for a while now and then, as the
rotation does.

    python3 tools/soak.py [hours] [12]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402

hours = float(sys.argv[1]) if len(sys.argv) > 1 else 3
if "12" in sys.argv[2:]:
    mock.SETTINGS["hours"] = "12"
mock.SETTINGS["cheer"] = "on"
mock.COLOURS[:] = ["red", "red", "blue", "blue", "blue", "white"]
DAY = 1765584000
mock.clock["epoch"] = DAY + 10 * 3600 + 30 * 60
plugin = mock.load_plugin(os.path.join(HERE, "..", "gingerbread_clock"))

bad = checked = hidden = 0
t = 0
end = int(hours * 3600 * 1000)
while t < end:
    mock.clock["ms"] = t
    sec = (mock.clock["epoch"] + t // 1000) % 60
    if t % 1700000 < 60000:
        # off screen for a minute every ~28 minutes
        hidden += 1
        t += 1000
        continue
    plugin.update()
    if sec == 25 and t % 1000 < 80:
        local = mock.clock["epoch"] + t // 1000
        want = plugin.text_at(local)
        checked += 1
        late = plugin.event is not None and "recolour" not in str(plugin.event)  # a new colour may still be going on
        if plugin.face_text != want or late:
            bad += 1
            if bad < 6:
                print("at", want, "face", plugin.face_text, "event", plugin.event)
    t += 80
print("checked %d minutes, %d wrong, feed polls %d, colour %s" % (checked, bad, mock.polls["n"], plugin.colour))
