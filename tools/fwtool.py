#!/usr/bin/env python3
"""Inspect / repack Godox iT30Pro L firmware update files.

Layout: <image> + md5(image)[16] + filename[n] + u16le(n) + magic[8]
Image loads at 0x0800C000 (STM32F4-family, Cortex-M4, Thumb).

Usage:
  fwtool.py info   <fw.bin>
  fwtool.py split  <fw.bin> <image_out.bin>
  fwtool.py pack   <image.bin> <fw_out.bin> [filename-in-trailer]
"""
import hashlib
import struct
import sys

MAGIC = bytes.fromhex("aa55669977882233")
BASE = 0x0800C000


def parse(data: bytes):
    if data[-8:] != MAGIC:
        raise ValueError("trailer magic not found")
    n = struct.unpack("<H", data[-10:-8])[0]
    name = data[-10 - n:-10]
    md5 = data[-10 - n - 16:-10 - n]
    image = data[:-10 - n - 16]
    return image, md5, name


def pack(image: bytes, name: bytes) -> bytes:
    return image + hashlib.md5(image).digest() + name + struct.pack("<H", len(name)) + MAGIC


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd, path = argv[1], argv[2]
    data = open(path, "rb").read()
    if cmd == "info":
        image, md5, name = parse(data)
        sp, reset = struct.unpack("<II", image[:8])
        ok = hashlib.md5(image).digest() == md5
        print(f"name      {name.decode(errors='replace')}")
        print(f"image     {len(image)} bytes, 0x{BASE:08X}-0x{BASE + len(image):08X}")
        print(f"md5       {md5.hex()} ({'OK' if ok else 'MISMATCH'})")
        print(f"initial SP 0x{sp:08X}  reset 0x{reset:08X}")
    elif cmd == "split":
        image, _, _ = parse(data)
        open(argv[3], "wb").write(image)
        print(f"wrote {len(image)} bytes to {argv[3]}")
    elif cmd == "pack":
        name = (argv[4] if len(argv) > 4 else "iT30ProL_V1.01.bin").encode()
        out = pack(data, name)
        open(argv[3], "wb").write(out)
        print(f"wrote {len(out)} bytes to {argv[3]} (md5 {hashlib.md5(data).hexdigest()})")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
