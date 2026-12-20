#!/usr/bin/env python3
"""Put a .uf2 on the Tiny FX W: ask it into its USB bootloader, wait for the RPI-RP2
drive, check the drive is an RP2040's, copy the file and let it restart.

    tools/flash_tfx.py ~/tinyfx-backup/firmware-1.2.2/tiny_fx_w-v1.2.2-pimoroni-micropython.uf2

Only the Tiny FX is touched: it is picked by its USB serial number, and the drive by
its RPI-RP2 label (the Art Matrix is an RP2350, whose bootloader drive is RP2350).
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVE = "/dev/disk/by-label/RPI-RP2"
TFX = "/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_de638c30d7336432-if00"


def wait_for(path, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if os.path.exists(path):
            return True
        time.sleep(0.25)
    return False


def main():
    uf2 = os.path.expanduser(sys.argv[1])
    assert uf2.endswith(".uf2") and os.path.isfile(uf2), uf2
    if not os.path.exists(DRIVE):
        print("asking the Tiny FX into its bootloader")
        subprocess.run([os.path.join(HERE, "tfx.sh"), "exec", "import machine; machine.bootloader()"],
                       timeout=60, check=False)
    if not wait_for(DRIVE, 20):
        sys.exit("no RPI-RP2 drive appeared")
    time.sleep(1)
    out = subprocess.run(["udisksctl", "mount", "-b", DRIVE], capture_output=True, text=True)
    print(out.stdout.strip() or out.stderr.strip())
    mount = None
    for line in open("/proc/mounts"):
        dev, point = line.split()[:2]
        if os.path.realpath(dev) == os.path.realpath(DRIVE):
            mount = point.replace("\\040", " ")
    if not mount:
        sys.exit("could not find where RPI-RP2 is mounted")
    info = open(os.path.join(mount, "INFO_UF2.TXT")).read()
    print(info.strip())
    if "RPI-RP2" not in info:
        sys.exit("that drive is not an RP2040 bootloader; nothing copied")
    print("copying", os.path.basename(uf2))
    with open(uf2, "rb") as src, open(os.path.join(mount, os.path.basename(uf2)), "wb") as dst:
        dst.write(src.read())
        dst.flush()
        try:
            os.fsync(dst.fileno())
        except OSError:
            pass  # the board restarts as the last block lands
    print("copied; waiting for the Tiny FX to come back on USB")
    if wait_for(TFX, 30):
        print("Tiny FX is back:", os.path.realpath(TFX))
    else:
        sys.exit("the Tiny FX did not come back on USB within 30 s")


main()
