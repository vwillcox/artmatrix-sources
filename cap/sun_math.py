# Seaside's sun and moon maths (seaside/sun.py's solar() and moon()) on the board, to
# compare line by line with this computer's. Nothing is written to the board. From the
# repository's top folder:
#
#   uvx mpremote connect /dev/ttyACM0 mount . exec "import cap.sun_math"
#
# or, to have the board reset and checked afterwards: cap/run.sh sun_math.py
#
# Each case's time is made on the board with time.mktime() (its clock is utc), so the
# seconds are the board's own. The sun, one line per case: name, seconds, elevation
# (degrees), hour angle (radians), the mean moon's age (0..1). The moon likewise: altitude
# (degrees), hour angle (radians), lit fraction, waxing (1 or 0). Then the board's epoch, how
# it holds 0.1, and what solar() and moon() cost. Regenerate the reference below with
#   uv run --no-project --with ephem --with astral --with timezonefinder python tools/test_sun.py --cap
import gc
import struct
import time

# name, utc time, lat, lng
CASES = [
    ("london_noon", (2026, 6, 21, 12, 0, 0), 51.51, -0.13),
    ("london_dawn", (2026, 12, 21, 8, 0, 0), 51.51, -0.13),
    ("tromso_night", (2026, 6, 21, 23, 0, 0), 69.65, 18.96),
    ("tromso_dark", (2026, 12, 21, 11, 0, 0), 69.65, 18.96),
    ("tromso_mup", (2027, 4, 8, 12, 0, 0), 69.65, 18.96),  # the moon up all day
    ("tromso_mdown", (2028, 5, 8, 12, 0, 0), 69.65, 18.96),  # and down all day
    ("mcmurdo", (2027, 6, 21, 1, 0, 0), -77.85, 166.67),
    ("quito", (2028, 3, 20, 17, 0, 0), -0.18, -78.47),
    ("sydney_dawn", (2030, 12, 21, 18, 45, 0), -33.87, 151.21),
    ("apia", (2031, 9, 23, 5, 0, 0), -13.83, -171.76),
    ("kiritimati", (2035, 3, 20, 22, 30, 0), 1.87, -157.43),
    ("ny_dst_day", (2033, 11, 6, 6, 30, 0), 40.71, -74.01),
    ("clock_2021", (2021, 1, 1, 0, 0, 0), 51.51, -0.13),
    ("epoch_0", (1970, 1, 1, 0, 0, 0), 0.0, 180.0),
]


def load():
    # sun.py alone, not the plugin, the way cap/plugin.py imports over the mount; else just
    # its maths, everything above the light section
    try:
        m = __import__("/remote/seaside/sun")
        return m.solar, m.moon
    except ImportError as e:
        print("import failed (%s): running the maths alone" % e)
    with open("/remote/seaside/sun.py") as fh:
        src = fh.read()
    cut = src.find("the light\n")
    ns = {}
    exec(src[:src.rfind("\n", 0, cut)] if cut > 0 else src, ns)
    return ns["solar"], ns["moon"]


def cost(fn, n=200):
    # microseconds and bytes allocated a call
    t = time.mktime((2030, 6, 21, 12, 0, 0, 0, 0))
    gc.collect()
    gc.disable()
    a = gc.mem_alloc()
    t0 = time.ticks_us()
    for _ in range(n):
        fn(t, 51.51, -0.13)
    us = time.ticks_diff(time.ticks_us(), t0)
    b = gc.mem_alloc()
    gc.enable()
    return us // n, (b - a) // n


solar, moon = load()
print("sun: name, seconds, elevation, hour angle, mean moon age")
for name, tup, lat, lng in CASES:
    t = time.mktime(tup + (0, 0))
    e, ha, age = solar(t, lat, lng)
    print("%-12s %10d %9.3f %8.4f %7.4f" % (name, t, e, ha, age))
print("moon: name, seconds, altitude, hour angle, lit fraction, waxing")
for name, tup, lat, lng in CASES:
    t = time.mktime(tup + (0, 0))
    alt, ha, frac, waxing = moon(t, lat, lng)
    print("%-12s %10d %9.3f %8.4f %7.4f %d" % (name, t, alt, ha, frac, waxing))

g = time.gmtime(0)
print("epoch %d-%02d-%02d" % (g[0], g[1], g[2]))
print("0.1 is held as %08x" % struct.unpack("<I", struct.pack("<f", 0.1))[0])
print("solar() %d us a call, %d bytes allocated a call" % cost(solar))
print("moon() %d us a call, %d bytes allocated a call" % cost(moon))
print("SUN MATH DONE")

# What the board should print: this computer, in the board's number format (single
# precision, two low bits dropped, as tools/test_sun.py models it). The board's own sin,
# cos and so on may differ in the last bit, so expect the last digit to wobble now and then,
# and by up to 0.01 degrees with the sun or moon near overhead, where asin magnifies it.
# The times per call are the board's own: there is no reference for them.
# REFERENCE-BOARD
#   sun: name, seconds, elevation, hour angle, mean moon age
#   london_noon  1782043200    61.921  -0.0101  0.2112
#   london_dawn  1797840000    -1.290  -1.0406  0.4025
#   tromso_night 1782082800     3.118  -3.0808  0.2267
#   tromso_dark  1797850800    -3.140   0.0778  0.4067
#   tromso_mup   1807185600    26.429   0.3225  0.0654
#   tromso_mdown 1841400000    36.242   0.3463  0.4752
#   mcmurdo      1813539600   -11.287   0.0218  0.5558
#   quito        1837184400    84.711  -0.0920  0.8230
#   sydney_dawn  1924109100    -0.126  -1.8690  0.8918
#   apia         1947906000     4.750   1.4854  0.2186
#   kiritimati   2058042600    87.464  -0.0310  0.3851
#   ny_dst_day   2014871400   -55.714  -2.6601  0.4647
#   clock_2021   1609459200   -61.478   3.1243  0.5696
#   epoch_0               0    66.932  -0.0143  0.7660
#   moon: name, seconds, altitude, hour angle, lit fraction, waxing
#   london_noon  1782043200     2.055  -1.4976  0.4569 1
#   london_dawn  1797840000   -14.938   2.8406  0.8905 1
#   tromso_night 1782082800    -4.937   1.6483  0.5044 1
#   tromso_dark  1797850800     7.448  -2.3634  0.8996 1
#   tromso_mup   1807185600    38.222   0.0395  0.0286 1
#   tromso_mdown 1841400000   -39.357  -2.6968  0.9969 1
#   mcmurdo      1813539600    11.334   2.7419  0.9630 0
#   quito        1837184400    34.656   0.9219  0.2470 0
#   sydney_dawn  1924109100    31.839  -1.1093  0.1251 0
#   apia         1947906000    80.510   0.1217  0.4047 1
#   kiritimati   2058042600   -54.438  -2.5649  0.8988 1
#   ny_dst_day   2014871400    46.921   0.6186  0.9945 1
#   clock_2021   1609459200    55.000  -0.4443  0.9628 0
#   epoch_0               0    -2.259   1.6105  0.4957 0
#   epoch 1970-01-01
#   0.1 is held as 3dcccccf
# REFERENCE-END
# The real sun and moon, for the same cases (PyEphem: centres, no refraction, the moon's
# altitude from the place, not the earth's centre; hour angles; the sun lines' last column
# is the moon's true age, from the last new moon to the next; the moon's lit fraction and
# waxing are from the earth's centre):
# REFERENCE-REAL
#   sun: name, seconds, elevation, hour angle, true moon age
#   london_noon  1782043200    61.923  -0.0102  0.2178
#   london_dawn  1797840000    -1.296  -1.0407  0.4125
#   tromso_night 1782082800     3.118  -3.0808  0.2335
#   tromso_dark  1797850800    -3.144   0.0776  0.4167
#   tromso_mup   1807185600    26.429   0.3226  0.0511
#   tromso_mdown 1841400000    36.243   0.3463  0.4633
#   mcmurdo      1813539600   -11.291   0.0219  0.5535
#   quito        1837184400    84.705  -0.0921  0.8158
#   sydney_dawn  1924109100    -0.131  -1.8691  0.8998
#   apia         1947906000     4.747   1.4855  0.2173
#   kiritimati   2058042600    87.463  -0.0310  0.3721
#   ny_dst_day   2014871400   -55.716  -2.6602  0.4691
#   clock_2021   1609459200   -61.480   3.1243  0.5866
#   epoch_0               0    66.929  -0.0143  0.7672
#   moon: name, seconds, altitude, hour angle, lit fraction, waxing
#   london_noon  1782043200     2.055  -1.4980  0.4604 1
#   london_dawn  1797840000   -14.932   2.8405  0.8920 1
#   tromso_night 1782082800    -4.907   1.6478  0.5079 1
#   tromso_dark  1797850800     7.453  -2.3635  0.9009 1
#   tromso_mup   1807185600    38.212   0.0395  0.0292 1
#   tromso_mdown 1841400000   -39.354  -2.6968  0.9970 1
#   mcmurdo      1813539600    11.350   2.7418  0.9632 0
#   quito        1837184400    34.652   0.9219  0.2482 0
#   sydney_dawn  1924109100    31.877  -1.1090  0.1245 0
#   apia         1947906000    80.483   0.1220  0.4074 1
#   kiritimati   2058042600   -54.475  -2.5655  0.9000 1
#   ny_dst_day   2014871400    46.907   0.6186  0.9946 1
#   clock_2021   1609459200    55.003  -0.4441  0.9628 0
#   epoch_0               0    -2.223   1.6098  0.4982 0
# REFERENCE-END
