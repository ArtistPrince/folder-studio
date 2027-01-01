"""Packs raw RGBA pixels into a Windows .ico file. Standard library only."""
import struct
import zlib

SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 256)


def _png(size, rgba):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\0" + rgba[y * size * 4:(y + 1) * size * 4] for y in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def _bmp(size, rgba):
    """32-bit bitmap, bottom row first, followed by the 1-bit mask .ico needs."""
    bgra = bytearray(rgba)
    bgra[0::4], bgra[2::4] = rgba[2::4], rgba[0::4]
    stride = (size + 31) // 32 * 4
    pixels, mask = bytearray(), bytearray()
    for y in range(size - 1, -1, -1):
        row = bgra[y * size * 4:(y + 1) * size * 4]
        pixels += row
        bits = bytearray(stride)
        for x in range(size):
            if row[x * 4 + 3] == 0:
                bits[x // 8] |= 0x80 >> (x % 8)
        mask += bits
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0)
    return header + bytes(pixels) + bytes(mask)


def build(images):
    """images maps size to RGBA bytes. Returns the bytes of the .ico file."""
    for size, rgba in images.items():
        if size not in SIZES or len(rgba) != size * size * 4:
            raise ValueError("The icon picture has the wrong size.")
    if not images:
        raise ValueError("The icon picture is missing.")
    # 256 is stored as PNG, which keeps the file small. The rest stay bitmaps,
    # which every part of Windows can read.
    parts = [(s, _png(s, px) if s == 256 else _bmp(s, px)) for s, px in sorted(images.items())]
    offset = 6 + 16 * len(parts)
    head, body = struct.pack("<HHH", 0, 1, len(parts)), b""
    for size, data in parts:
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset + len(body))
        body += data
    return head + body
