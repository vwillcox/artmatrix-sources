# Reads and writes nothing on the board's storage: does the firmware have deflate, and does
# readinto fill a buffer from a zlib stream?
#     uvx mpremote connect /dev/ttyACM0 run cap/deflate_check.py
import io

import deflate

z = deflate.DeflateIO(io.BytesIO(bytes.fromhex("78da4b4c4a4e042300113d0373")), deflate.ZLIB)
b = bytearray(9)
print("readinto", z.readinto(b), bytes(b))
print("has __enter__", hasattr(z, "__enter__"))
