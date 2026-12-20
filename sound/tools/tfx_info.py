# Read-only look at the Tiny FX: firmware, flash, memory, files, and what the
# receiver will need (I2CTarget, I2S). Changes nothing.
import gc
import os
import sys

print("impl:", sys.implementation)
print("uname:", os.uname())
s = os.statvfs("/")
print("flash fs: block", s[0], "total kB", s[0] * s[2] // 1024, "free kB", s[0] * s[3] // 1024)
gc.collect()
print("heap free", gc.mem_free(), "alloc", gc.mem_alloc())
try:
    from machine import I2CTarget
    print("I2CTarget: yes", [k for k in dir(I2CTarget) if not k.startswith("_")])
except ImportError as e:
    print("I2CTarget: no", e)
try:
    from machine import I2S
    print("I2S: yes")
except ImportError:
    print("I2S: no")
import machine
print("freq", machine.freq())


def walk(d, depth=0):
    for name, kind, *_ in os.ilistdir(d):
        p = d.rstrip("/") + "/" + name
        if kind == 0x4000:
            print("  " * depth + p + "/")
            walk(p, depth + 1)
        else:
            print("  " * depth + p, os.stat(p)[6])


walk("/")
