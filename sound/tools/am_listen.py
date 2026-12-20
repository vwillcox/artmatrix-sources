# Listens to the Art Matrix's USB console without sending anything (so main.py keeps
# running), printing each line with the time, for SECONDS (default 200).
#   uv run --with pyserial python tools/am_listen.py 200
import sys
import time

import serial

AM = "/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e0702be1aec06212-if00"
seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 200
s = serial.Serial(AM, 115200, timeout=0.5)
end = time.time() + seconds
buf = b""
t0 = time.time()
while time.time() < end:
    buf += s.read(512)
    while b"\n" in buf:
        line, buf = buf.split(b"\n", 1)
        text = line.decode("utf-8", "replace").rstrip()
        if text:
            print("%6.1f %s" % (time.time() - t0, text), flush=True)
s.close()
