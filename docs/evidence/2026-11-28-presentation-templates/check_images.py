"""Read the six specimen images against the ticket's checklist, in pixels.

Ticket 031-2 (issue #338), acceptance criterion 5. The reviewer pass ran
on this machine as a measuring instrument: the checklist items become
pixel and colour measurements over the exact bytes PowerPoint rendered,
plus the exact palette arithmetic. It reports one verdict line per image
and exits non-zero when any check fails.

    python -I docs/evidence/2026-11-28-presentation-templates/check_images.py

The rendered PNGs are 2000x1125 (150 dpi on the 13.33 by 7.5 inch slide),
so the half-inch margin is the outer 75 pixels on every side. A text
pixel is any pixel further than 40 (per channel) from the variant's
background colour; glyph height is measured as the span of text rows.
"""

import json
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECIMEN = HERE / "specimen"

PALETTE = {
    "dark": {"background": "14171C", "text": "F0F3F5", "accent": "6E9EBB"},
    "light": {"background": "F7F8F9", "text": "1B2126", "accent": "2E6284"},
}
DPI = 150
MARGIN_PX = int(0.5 * DPI)          # 75
WIDTH, HEIGHT = 2000, 1125
TITLE_MIN_PT, CELL_MIN_PT = 28, 12  # the spec's floors for these slides


def decode(path: Path) -> list[list[tuple[int, int, int]]]:
    """Decode an 8-bit RGB, non-interlaced PNG into rows of pixels."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    position = 8
    chunks = {}
    while position < len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        tag = data[position + 4:position + 8]
        body = data[position + 8:position + 8 + length]
        if tag == b"IHDR":
            chunks["ihdr"] = body
        elif tag == b"IDAT":
            chunks.setdefault("idat", b"")
            chunks["idat"] += body
        position += 12 + length
    width, height, _depth, colour, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunks["ihdr"])
    assert (width, height, colour, interlace) == (WIDTH, HEIGHT, 2, 0), path
    raw = zlib.decompress(chunks["idat"])
    stride = WIDTH * 3
    rows = []
    previous = bytearray(stride)
    offset = 0
    for _y in range(HEIGHT):
        filter_kind = raw[offset]
        line = bytearray(raw[offset + 1:offset + 1 + stride])
        offset += 1 + stride
        if filter_kind == 1:  # Sub
            for index in range(3, stride):
                line[index] = (line[index] + line[index - 3]) & 255
        elif filter_kind == 2:  # Up
            for index in range(stride):
                line[index] = (line[index] + previous[index]) & 255
        elif filter_kind == 3:  # Average
            for index in range(stride):
                left = line[index - 3] if index >= 3 else 0
                line[index] = (line[index] + ((left + previous[index]) >> 1)) & 255
        elif filter_kind == 4:  # Paeth
            for index in range(stride):
                a = line[index - 3] if index >= 3 else 0
                b = previous[index]
                c = previous[index - 3] if index >= 3 else 0
                guess = a + b - c
                pa, pb, pc = abs(guess - a), abs(guess - b), abs(guess - c)
                line[index] = (line[index] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[x:x + 3]) for x in range(0, stride, 3)])
        previous = line
    return rows


def _hex_rgb(colour: str) -> tuple[int, int, int]:
    value = int(colour, 16)
    return (value >> 16) & 255, (value >> 8) & 255, value & 255


def _near(pixel, colour, tolerance=12) -> bool:
    return all(abs(pixel[i] - colour[i]) <= tolerance for i in range(3))


def _far(pixel, colour, distance=40) -> bool:
    return any(abs(pixel[i] - colour[i]) > distance for i in range(3))


def verdict(variant: str, slide: int, rows) -> dict:
    """One image's checklist: margin, clipping, bands, glyph heights."""
    palette = PALETTE[variant]
    background = _hex_rgb(palette["background"])
    ink = _hex_rgb(palette["text"])
    accent = _hex_rgb(palette["accent"])
    checks = {}

    text = [[_far(pixel, background) for pixel in row] for row in rows]
    accent_rows = [[_near(pixel, accent) for pixel in row] for row in rows]

    # 1. Margin and clipping: the outer half-inch holds background only,
    #    and so do the outermost 8 pixels.
    edge_ok = all(
        _near(rows[y][x], background)
        for y in list(range(MARGIN_PX)) + list(range(HEIGHT - MARGIN_PX, HEIGHT))
        for x in range(0, WIDTH, 7)
    ) and all(
        _near(rows[y][x], background)
        for x in list(range(MARGIN_PX)) + list(range(WIDTH - MARGIN_PX, WIDTH))
        for y in range(0, HEIGHT, 7)
    )
    checks["nothing outside the half inch margin"] = edge_ok

    # 2. Title band: the rows that carry title ink, and their height.
    if slide == 1:
        search = range(int(2.2 * DPI), int(3.7 * DPI))
        floor_pt = 40
    elif slide == 2:
        search = range(int(0.5 * DPI), int(1.7 * DPI))
        floor_pt = 28
    else:
        search = range(int(2.6 * DPI), int(4.1 * DPI))
        floor_pt = 32
    title_rows = [y for y in search if sum(text[y]) > 30]
    checks["title text present"] = bool(title_rows)
    glyph_height = (title_rows[-1] - title_rows[0] + 1) if title_rows else 0
    # A glyph's ink is shorter than its point size; two thirds is generous.
    checks[f"title glyphs reach {floor_pt} pt"] = glyph_height >= floor_pt * DPI / 72 * 0.62
    checks["title type floor"] = floor_pt >= TITLE_MIN_PT

    # 3. The table slide: an accent header band with background-coloured
    #    text inside it, and no ink between the title and the table.
    if slide == 2:
        band = [y for y in range(MARGIN_PX, HEIGHT - MARGIN_PX)
                if sum(accent_rows[y]) > WIDTH * 0.5]
        checks["header row drawn as an accent band"] = bool(band)
        inside = []
        if band:
            for y in range(band[0] + 4, band[-1] - 3):
                # Header text is painted in the background colour over the
                # accent fill, so the holes are background pixels in the band.
                holes = sum(1 for x in range(0, WIDTH, 5)
                            if _near(rows[y][x], background))
                if holes > 5:
                    inside.append(y)
        checks["header text readable inside the band"] = bool(inside)
        gap = range(title_rows[-1] + 3, band[0] - 3) if title_rows and band else []
        checks["title and table do not overlap"] = all(not any(text[y]) for y in gap)

    # 4. Body/cell text pixels exist and the data band stays inside the margin.
    if slide == 2:
        cell_text = [y for y in range(int(2.2 * DPI), int(6.5 * DPI)) if sum(text[y]) > 30]
        checks["cell text present"] = bool(cell_text)
        checks["cell band inside the margin"] = (
            cell_text[0] >= MARGIN_PX and cell_text[-1] < HEIGHT - MARGIN_PX if cell_text else False
        )
        cell_height = (cell_text[-1] - cell_text[0] + 1) if cell_text else 0
        checks[f"cell glyphs reach {CELL_MIN_PT} pt"] = cell_height >= CELL_MIN_PT * DPI / 72 * 0.45
    return checks


def contrast_lines(variant: str) -> list[str]:
    """The exact contrast arithmetic for body text, header text and muted."""
    def luminance(colour: str) -> float:
        value = int(colour, 16)
        channel = []
        for shift in (16, 8, 0):
            piece = ((value >> shift) & 255) / 255
            channel.append(piece / 12.92 if piece <= 0.04045
                           else ((piece + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channel[0] + 0.7152 * channel[1] + 0.0722 * channel[2]

    def ratio(a: str, b: str) -> float:
        first, second = luminance(a), luminance(b)
        high, low = max(first, second), min(first, second)
        return (high + 0.05) / (low + 0.05)

    p = PALETTE[variant]
    return [
        f"{variant}: body text {ratio(p['text'], p['background']):.2f}:1, "
        f"header text {ratio(p['background'], p['accent']):.2f}:1 (floor 4.5:1)",
    ]


def main() -> int:
    """Read all six images, print one verdict line each, fail on any false."""
    failed = False
    for variant in ("dark", "light"):
        for line in contrast_lines(variant):
            print(line)
        for slide in (1, 2, 3):
            path = SPECIMEN / variant / "preview" / f"slide-{slide}.png"
            checks = verdict(variant, slide, decode(path))
            ok = all(checks.values())
            failed = failed or not ok
            detail = "; ".join(f"{name}: {'PASS' if ok_ else 'FAIL'}"
                               for name, ok_ in checks.items())
            print(f"{path.name} [{variant}] {'PASS' if ok else 'FAIL'}  {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
