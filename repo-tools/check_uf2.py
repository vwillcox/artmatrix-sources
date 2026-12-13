"""Checks the fork's .uf2 files: the firmware-only one must carry the custom main.py and
pages in its ROMFS, and the with-filesystem one must have them in its littlefs image too.

    uv run --with littlefs-python==0.12.0 python3 -I check_uf2.py FIRMWARE_DIR UF2...
"""
import struct
import sys

UF2_MAGIC = (0x0A324655, 0x9E5D5157, 0x0AB16F30)
FLASH = 0x10000000

firmware_dir = sys.argv[1]
wanted = {
    "main.txt": open(f"{firmware_dir}/main.py", "rb").read(),
    "html/settings.html": open(f"{firmware_dir}/html/settings.html", "rb").read(),
    "html/install.html": open(f"{firmware_dir}/html/install.html", "rb").read(),
}


def flash_image(path):
    data = open(path, "rb").read()
    blocks = {}
    for off in range(0, len(data), 512):
        m0, m1, flags, addr, size, _n, _total, _fam = struct.unpack_from("<8I", data, off)
        if (m0, m1) != UF2_MAGIC[:2] or struct.unpack_from("<I", data, off + 508)[0] != UF2_MAGIC[2]:
            raise SystemExit(f"{path}: bad UF2 block at {off}")
        if flags & 1:  # not main flash
            continue
        blocks[addr] = data[off + 32: off + 32 + size]
    top = max(a + len(b) for a, b in blocks.items())
    image = bytearray(b"\xff" * (top - FLASH))
    for addr, chunk in blocks.items():
        image[addr - FLASH: addr - FLASH + len(chunk)] = chunk
    return bytes(image)


def romfs_has(image):
    # each bundled file's bytes appear whole in the image (ROMFS stores files uncompressed)
    return {name: content in image for name, content in wanted.items()}


def littlefs_files(image):
    from littlefs import LittleFS
    block = 4096
    # the littlefs superblock has "littlefs" 8 bytes into a block
    found = None
    for off in range(0, len(image) - block, block):
        if image[off + 8: off + 16] == b"littlefs":
            found = off
            break
    if found is None:
        return None
    fs_bytes = image[found:]
    count = len(fs_bytes) // block
    for blocks in (count, 13 * 1024 * 1024 // block):
        try:
            buf = bytearray(fs_bytes.ljust(blocks * block, b"\xff")[: blocks * block])
            fs = LittleFS(block_size=block, block_count=blocks, mount=False)
            fs.context.buffer = buf
            fs.mount()
            return fs
        except Exception as e:  # noqa: BLE001
            err = e
    raise SystemExit(f"littlefs mount failed: {err}")


for path in sys.argv[2:]:
    image = flash_image(path)
    print(f"{path}: {len(image) / 1024 / 1024:.2f} MB of flash")
    for name, ok in romfs_has(image).items():
        print(f"  ROMFS carries {name}: {'yes' if ok else 'NO'}")
    if "with-filesystem" in path:
        fs = littlefs_files(image)
        for name, dest in (("main.txt", "main.py"), ("html/settings.html", "html/settings.html"),
                           ("html/install.html", "html/install.html")):
            with fs.open(dest, "rb") as f:
                same = f.read() == wanted[name]
            print(f"  filesystem {dest} is the custom one: {'yes' if same else 'NO'}")
        print("  filesystem has:", sorted(fs.listdir("/")))
        print("  plugins:", sorted(fs.listdir("/lib/plugins")))
