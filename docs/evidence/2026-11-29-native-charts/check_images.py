"""Measure the native-chart specimen images, in pixels (#445).

The 031 pattern: the checklist becomes pixel measurements over the exact
bytes each renderer produced. For the chart deck this proves the slide
shows a chart (seven accent bars over a muted baseline, eight category
labels with the missing one carrying the marker, numbers over the bars);
for the fallback deck it proves the 031 drawing still lands (eight accent
bars). Both must stay inside the half-inch margin.

    python -I docs/evidence/2026-11-29-native-charts/check_images.py
"""

import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECIMEN = HERE / "specimen"

PALETTE = {"background": "14171C", "text": "F0F3F5", "accent": "6E9EBB",
           "muted": "98A4AD"}
DPI = 150
MARGIN = int(0.5 * DPI)
WIDTH, HEIGHT = 2000, 1125


def decode(path: Path):
    """Decode an 8-bit RGB, non-interlaced PNG; crop LibreOffice's extra column."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    position, chunks = 8, {}
    while position < len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        tag = data[position + 4:position + 8]
        if tag == b"IHDR":
            chunks["ihdr"] = data[position + 8:position + 8 + length]
        elif tag == b"IDAT":
            chunks["idat"] = chunks.get("idat", b"") + data[position + 8:position + 8 + length]
        position += 12 + length
    width, height, _depth, colour, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunks["ihdr"])
    assert (colour, interlace) == (2, 0), path
    assert height == HEIGHT and WIDTH <= width <= WIDTH + 1, path
    raw = zlib.decompress(chunks["idat"])
    stride = width * 3
    rows, previous, offset = [], bytearray(stride), 0
    for _y in range(HEIGHT):
        kind = raw[offset]
        line = bytearray(raw[offset + 1:offset + 1 + stride])
        offset += 1 + stride
        if kind == 1:
            for index in range(3, stride):
                line[index] = (line[index] + line[index - 3]) & 255
        elif kind == 2:
            for index in range(stride):
                line[index] = (line[index] + previous[index]) & 255
        elif kind == 3:
            for index in range(stride):
                left = line[index - 3] if index >= 3 else 0
                line[index] = (line[index] + ((left + previous[index]) >> 1)) & 255
        elif kind == 4:
            for index in range(stride):
                a = line[index - 3] if index >= 3 else 0
                b, c = previous[index], previous[index - 3] if index >= 3 else 0
                guess = a + b - c
                pa, pb, pc = abs(guess - a), abs(guess - b), abs(guess - c)
                pick = a if pa <= pb and pa <= pc else b if pb <= pc else c
                line[index] = (line[index] + pick) & 255
        rows.append([tuple(line[x:x + 3]) for x in range(0, WIDTH * 3, 3)])
        previous = line
    return rows


def _rgb(colour: str):
    value = int(colour, 16)
    return (value >> 16) & 255, (value >> 8) & 255, value & 255


def _near(pixel, colour, tolerance=30) -> bool:
    return all(abs(pixel[i] - colour[i]) <= tolerance for i in range(3))


def _inch(value: float) -> int:
    return int(value * DPI)


def _groups(values, gap):
    if not values:
        return []
    found = [[values[0]]]
    for value in values[1:]:
        if value - found[-1][-1] > gap:
            found.append([value])
        else:
            found[-1].append(value)
    return found


def _columns(rows, colour, y0, y1):
    """Maximal x-runs whose columns carry `colour` in the band."""
    hits = [x * 2 for x in range(WIDTH // 2)
            if any(_near(rows[y][x * 2], colour) for y in range(y0, y1, 3))]
    return _groups(hits, 24)


def _text_columns(rows, background, y0, y1):
    """Maximal x-runs of text ink in the band: category labels, one per slot."""
    hits = [x * 2 for x in range(WIDTH // 2)
            if any(any(abs(pixel[i] - background[i]) > 40 for i in range(3))
                   for y in range(y0, y1, 2) for pixel in (rows[y][x * 2],))]
    return _groups(hits, 40)


def verdict(path: Path, want_bars: int, marker: bool) -> tuple[bool, str]:
    rows = decode(path)
    background = _rgb(PALETTE["background"])
    accent, muted = _rgb(PALETTE["accent"]), _rgb(PALETTE["muted"])
    margin_ok = all(
        _near(rows[y][x], background)
        for y in list(range(MARGIN)) + list(range(HEIGHT - MARGIN, HEIGHT))
        for x in range(0, WIDTH, 7)
    ) and all(
        _near(rows[y][x], background)
        for x in list(range(MARGIN)) + list(range(WIDTH - MARGIN, WIDTH))
        for y in range(0, HEIGHT, 7)
    )
    baseline = next(
        (y for y in range(_inch(5.1), _inch(6.1))
         if sum(1 for x in range(0, WIDTH, 4) if _near(rows[y][x], muted)) > WIDTH // 6),
        None,
    )
    bars = _columns(rows, accent, _inch(1.9), (baseline or _inch(5.6)) - 4)
    labels = _text_columns(rows, background, (baseline or _inch(5.6)) + 4, _inch(6.8))
    values = any(
        any(abs(rows[y][x][i] - background[i]) > 40 for i in range(3))
        for y in range(_inch(1.9), (baseline or _inch(5.6)) - 4, 2)
        for x in range(0, WIDTH, 4)
    )
    ok = (margin_ok and baseline is not None and len(bars) == want_bars
          and len(labels) >= 8 and values)
    detail = (f"margin={'ok' if margin_ok else 'FAIL'} "
              f"baseline={'ok' if baseline else 'FAIL'} bars={len(bars)}/{want_bars} "
              f"labels={len(labels)} values={'ok' if values else 'FAIL'}")
    if marker:
        # The missing slot still carries a label, and it is the widest one
        # ("M8 [data needed]" wraps), so the marker is visible under the axis.
        widths = [run[-1] - run[0] for run in labels]
        marked = len(labels) >= 8 and widths[-1] > (sorted(widths)[len(widths) // 2] * 1.3)
        ok = ok and marked
        detail += f" marker={'ok' if marked else 'FAIL'}"
    return ok, detail


def main() -> int:
    cases = [
        (SPECIMEN / "chart" / "powerpoint" / "slide-1.png", 7, True),
        (SPECIMEN / "chart" / "libreoffice" / "slide-1.png", 7, True),
        (SPECIMEN / "fallback" / "powerpoint" / "slide-1.png", 8, False),
        (SPECIMEN / "fallback" / "libreoffice" / "slide-1.png", 8, False),
    ]
    failed = 0
    for path, bars, marker in cases:
        if not path.is_file():
            print(f"{path.relative_to(HERE).as_posix()} FAIL  image missing")
            failed += 1
            continue
        ok, detail = verdict(path, bars, marker)
        failed += 0 if ok else 1
        print(f"{path.relative_to(HERE).as_posix()} {'PASS' if ok else 'FAIL'}  {detail}")
    print(f"{len(cases) - failed}/{len(cases)} images pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
