# Gently see whether the Art Matrix's USB console answers: open it, send Ctrl-C twice,
# print whatever comes back within a few seconds. Writes nothing to the board.
import sys
import time

import serial

AM = "/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e0702be1aec06212-if00"
try:
    s = serial.Serial(AM, 115200, timeout=0.2)
except Exception as e:
    sys.exit(f"can't open the port: {e}")
got = b""
end = time.time() + 2
while time.time() < end:
    got += s.read(256)
print("before Ctrl-C:", got[-300:])
s.write(b"\r\x03\x03")
got = b""
end = time.time() + 4
while time.time() < end:
    got += s.read(256)
print("after Ctrl-C:", got[-500:])
s.close()
