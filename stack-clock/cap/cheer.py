# cap/plugin.py with the CheerLights colour switched on, from build/stack_clock (run
# tools/build.sh first): frame times while the feed is read over Wi-Fi and the time is
# rebuilt in the colour. Start it with: TIME=110 cap/run.sh cheer.py
CHEER = True
exec(open("/remote/cap/plugin.py").read())
