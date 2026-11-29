"""Tiny PNG previews for a template tile. Stdlib only, no brand art."""

from __future__ import annotations

import struct
import zlib


def _chunk(tag: bytes, data: bytes) -> bytes:
    """One PNG chunk: length, tag, data, crc."""
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def png(width: int, height: int, paint) -> bytes:
    """An RGB PNG. `paint(x, y)` returns a 3-byte colour."""
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            row.extend(paint(x, y))
        rows.append(bytes(row))
    raw = zlib.compress(b"".join(rows), 9)
    return b"".join([
        b"\x89PNG\r\n\x1a\n",
        _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)),
        _chunk(b"IDAT", raw),
        _chunk(b"IEND", b""),
    ])


def _rgb(hex_colour: str) -> bytes:
    """Three bytes from a six-digit hex colour."""
    value = int(hex_colour, 16)
    return bytes(((value >> 16) & 255, (value >> 8) & 255, value & 255))


def variant_thumb(variant: str) -> bytes:
    """A 320x180 stand-in of the shell: a field, a bar, a title block."""
    if variant == "dark":
        field, ink, bar = _rgb("1C1C1F"), _rgb("F4F4F2"), _rgb("5C6B73")
    elif variant == "light":
        field, ink, bar = _rgb("F7F7F5"), _rgb("1C1C1F"), _rgb("5C6B73")
    else:
        raise ValueError(f"unknown variant {variant}")

    def paint(x: int, y: int) -> bytes:
        """One pixel: a bar, a title rule, or the field."""
        if y < 14:
            return bar
        if 78 <= y <= 96 and 36 <= x <= 220:
            return ink
        if 108 <= y <= 116 and 36 <= x <= 160:
            return bar
        return field

    return png(320, 180, paint)


def decode_png(data: bytes) -> tuple[int, int, list[bytes]]:
    """Decode an 8-bit RGB, non-interlaced PNG into (width, height, filterless rows)."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    position = 8
    width = height = 0
    idat = b""
    while position < len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        tag = data[position + 4:position + 8]
        body = data[position + 8:position + 8 + length]
        if tag == b"IHDR":
            width, height, depth, colour, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", body)
            assert (depth, colour, interlace) == (8, 2, 0), "only 8-bit RGB PNGs"
        elif tag == b"IDAT":
            idat += body
        position += 12 + length
    raw = zlib.decompress(idat)
    stride = width * 3
    rows: list[bytes] = []
    previous = bytearray(stride)
    offset = 0
    for _y in range(height):
        kind = raw[offset]
        line = bytearray(raw[offset + 1:offset + 1 + stride])
        offset += 1 + stride
        if kind == 1:  # Sub
            for index in range(3, stride):
                line[index] = (line[index] + line[index - 3]) & 255
        elif kind == 2:  # Up
            for index in range(stride):
                line[index] = (line[index] + previous[index]) & 255
        elif kind == 3:  # Average
            for index in range(stride):
                left = line[index - 3] if index >= 3 else 0
                line[index] = (line[index] + ((left + previous[index]) >> 1)) & 255
        elif kind == 4:  # Paeth
            for index in range(stride):
                a = line[index - 3] if index >= 3 else 0
                b = previous[index]
                c = previous[index - 3] if index >= 3 else 0
                guess = a + b - c
                pa, pb, pc = abs(guess - a), abs(guess - b), abs(guess - c)
                line[index] = (line[index] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        previous = line
    return width, height, rows


def thumbnail_from_render(render: bytes, width: int = 320, height: int = 180) -> bytes:
    """A tile thumbnail from a rendered slide: an even box downscale.

    The bytes are a pure function of the render, so a committed thumbnail
    can be pinned against the render it came from (and a stale thumb
    fails the test that pins it).
    """
    source_w, source_h, rows = decode_png(render)

    def paint(x: int, y: int) -> bytes:
        """The average of the source pixels this tile covers."""
        x0 = x * source_w // width
        x1 = (x + 1) * source_w // width
        y0 = y * source_h // height
        y1 = (y + 1) * source_h // height
        red = green = blue = count = 0
        for sy in range(y0, max(y1, y0 + 1)):
            row = rows[sy]
            for sx in range(x0, max(x1, x0 + 1)):
                red += row[sx * 3]
                green += row[sx * 3 + 1]
                blue += row[sx * 3 + 2]
                count += 1
        return bytes((red // count, green // count, blue // count))

    return png(width, height, paint)
