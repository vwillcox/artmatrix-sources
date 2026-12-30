"""Every skyline on the settings page is in cities.bin and loads, for every time zone too.

    uv run --python pypy@3.11 python tools/test_cities.py
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402,F401

config = sys.modules["config"] = type(sys)("config")
config.time_zone = "uk"
p = __import__(os.path.join(os.path.dirname(HERE), "new_year_countdown"))
assert p.city_now == "london"
raw = open(p.HERE + "/cities.bin", "rb").read()
packed = {raw[1 + 20 * i:17 + 20 * i].decode().strip() for i in range(raw[0])}
listed = {k for _g, keys in p.CITIES for k in keys.split()} | {"city"}
assert packed == listed, packed ^ listed
assert set(p.ZONE_CITY.values()) <= listed
seen = set()
for name in sorted(listed):
    p.city_choice = name
    p.load_city()
    assert p.city_now == name
    seen.add(bytes(p.BG))
assert len(seen) == len(listed)
p.city_choice = "auto"
sys.path.insert(0, os.path.expanduser("~/Projects/artmatrix/firmware/lib"))
import re  # noqa: E402

fw = [os.path.join(d, "timezones.py") for d, _s, f in os.walk(os.path.expanduser("~/Projects/artmatrix")) if "timezones.py" in f][0]
zones = re.findall(r'^    \("(\w+)", ".*?", -?\d+,', open(fw).read(), re.M)
assert set(p.ZONE_CITY) <= set(zones), set(p.ZONE_CITY) - set(zones)
for z in zones:
    config.time_zone = z
    p.load_city()
    assert p.city_now == p.ZONE_CITY.get(z, "city")
assert p.city_options.count("<option") == len(listed) + 1 and p.city_options.count(" selected") == 1
print("ok: %d skylines, %d time zones" % (len(listed), len(zones)))
