"""Packs the build's data files (build/cheerlights/*.bin) to save the board's storage: each
becomes b"CLZ1" and then a zlib stream, which common.open_bin unpacks as it reads. Files
already packed are left alone. The plugin folder's own files stay plain for the PC tools.

    python3 tools/pack.py [build/cheerlights]
"""
import glob
import os
import sys
import zlib

MAGIC = b"CLZ1"
folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "cheerlights")
before = after = 0
for path in sorted(glob.glob(os.path.join(folder, "*.bin"))):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] == MAGIC:
        before += len(data)
        after += len(data)
        continue
    packed = MAGIC + zlib.compress(data, 9)
    with open(path, "wb") as f:
        f.write(packed)
    before += len(data)
    after += len(packed)
print("packed: %d kB -> %d kB" % (before // 1024, after // 1024))
