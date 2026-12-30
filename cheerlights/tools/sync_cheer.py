#!/usr/bin/env python3
"""Copies cheer.py, the CheerLights helper, from CheerLights Scenes into every plugin that
follows the colour, so all the copies stay the same. Plugins are installed one by one, so
each carries its own.

    python3 cheerlights/tools/sync_cheer.py           copy it where it differs
    python3 cheerlights/tools/sync_cheer.py --check   only say which differ (exit 1 if any)
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "cheerlights" / "cheerlights" / "cheer.py"
PLUGINS = [
    "gingerbread-clock/gingerbread_clock",
    "advent-calendar/advent_calendar",
    "rock-clock/rock_clock",
    "stack-clock/stack_clock",
    "vortex/vortex",
    "starlane/starlane",
    "weather-scenes/weather_scenes",
    "luminous-tide/luminous_tide",
    "new-year-countdown/new_year_countdown",
]

check = "--check" in sys.argv
master = MASTER.read_bytes()
differ = 0
for plugin in PLUGINS:
    copy = ROOT / plugin / "cheer.py"
    if copy.is_file() and copy.read_bytes() == master:
        continue
    differ += 1
    if check:
        print("differs:", copy.relative_to(ROOT))
    else:
        copy.write_bytes(master)
        print("copied:", copy.relative_to(ROOT))
if not differ:
    print(f"all {len(PLUGINS)} copies are the same as {MASTER.relative_to(ROOT)}")
sys.exit(1 if check and differ else 0)
