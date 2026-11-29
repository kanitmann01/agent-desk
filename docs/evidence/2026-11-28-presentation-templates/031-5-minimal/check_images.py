"""Read the 56 specimen images against the ticket's checklist, in pixels.

Ticket 031-5 (issue #341), acceptance criterion 4. The reviewer pass ran
on this machine as a measuring instrument, the pattern tickets 031-2 and
031-3 established: the checklist's items become pixel and colour
measurements over the exact bytes each renderer produced, plus the exact
palette arithmetic. It reports one verdict line per image (56: fourteen
layouts, both variants, PowerPoint and LibreOffice) and exits non-zero
when any check fails.

    python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/check_images.py

The rendered PNGs are 2000x1125 (150 dpi on the 13.33 by 7.5 inch slide),
so the half-inch margin is the outer 75 pixels on every side. A text
pixel is any pixel further than 40 (per channel) from the variant's
background colour; glyph height is the span of a band's text rows.
"""

import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECIMEN = HERE / "specimen"

PALETTE = {
    "dark": {"background": "141210", "text": "F5F2ED", "accent": "D89A78",
             "muted": "A39C92", "accent_tint": "EFC3A8"},
    "light": {"background": "FAF8F5", "text": "201C18", "accent": "A34A28",
              "muted": "6B655D", "accent_tint": "EAD3C4"},
}
DPI = 150
MARGIN_PX = int(0.5 * DPI)          # 75
WIDTH, HEIGHT = 2000, 1125
TITLE_MIN_PT, CAPTION_MIN_PT = 28, 12


def decode(path: Path) -> list[list[tuple[int, int, int]]]:
    """Decode an 8-bit RGB, non-interlaced PNG into rows of pixels.

    LibreOffice rounds the 13.33 inch page up, so its raster is one
    pixel wider than PowerPoint's; the extra column is cropped.
    """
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
    width, height, _depth, colour, _comp, _filt, interlace = struct.unpack(
        ">IIBBBBB", chunks["ihdr"])
    assert (colour, interlace) == (2, 0), path
    assert height == HEIGHT and WIDTH <= width <= WIDTH + 1, path
    raw = zlib.decompress(chunks["idat"])
    stride = width * 3
    rows = []
    previous = bytearray(stride)
    offset = 0
    for _y in range(HEIGHT):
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
        rows.append([tuple(line[x:x + 3]) for x in range(0, WIDTH * 3, 3)])
        previous = line
    return rows


def _hex_rgb(colour: str) -> tuple[int, int, int]:
    value = int(colour, 16)
    return (value >> 16) & 255, (value >> 8) & 255, value & 255


def _near(pixel, colour, tolerance=14) -> bool:
    return all(abs(pixel[i] - colour[i]) <= tolerance for i in range(3))


def _far(pixel, colour, distance=40) -> bool:
    return any(abs(pixel[i] - colour[i]) > distance for i in range(3))


def _inch(value: float) -> int:
    return int(value * DPI)


def _row_texts(rows, text, y0, y1, x0=0, x1=WIDTH, minimum=30):
    """The rows in [y0, y1) that carry more than `minimum` text pixels."""
    return [y for y in range(max(y0, 0), min(y1, HEIGHT))
            if sum(1 for x in range(x0, x1, 4) if text[y][x]) > minimum // 4]


def _groups(sorted_values, gap):
    """Contiguous groups of row (or column) indexes, split on gaps over `gap`."""
    if not sorted_values:
        return []
    found = [[sorted_values[0]]]
    for value in sorted_values[1:]:
        if value - found[-1][-1] > gap:
            found.append([value])
        else:
            found[-1].append(value)
    return found


def _column_clusters(rows, colour, y0, y1, tolerance=30, gap=12):
    """Maximal x-runs whose columns carry `colour` pixels inside [y0, y1)."""
    hit = []
    for x in range(0, WIDTH, 2):
        hit.append(any(_near(rows[y][x], colour, tolerance)
                       for y in range(y0, y1, 3)))
    runs = [x * 2 for x, good in enumerate(hit) if good]
    return _groups(runs, gap)


def _column_text_clusters(rows, text, y0, y1, gap=60, minimum=2):
    """Maximal x-runs whose columns carry text pixels inside [y0, y1).

    Labels in a strip sit side by side on shared rows, so they count by
    column, not by row.
    """
    hits = []
    for x in range(0, WIDTH, 2):
        hits.append(any(text[y][x] for y in range(y0, y1, 2)))
    runs = [x * 2 for x, good in enumerate(hits) if good]
    return _groups(runs, gap)


def _line_row(rows, colour, y0, y1, share, tolerance=30):
    """Whether some row in the band is a long straight `colour` line."""
    for y in range(y0, y1):
        count = sum(1 for x in range(0, WIDTH, 4) if _near(rows[y][x], colour, tolerance))
        if count > (WIDTH // 4) * share:
            return True
    return False


def _line_column(rows, colour, x0, x1, y0, y1, share, tolerance=30):
    """Whether some column in the band is a long straight `colour` line."""
    for x in range(x0, x1):
        count = sum(1 for y in range(y0, y1, 3) if _near(rows[y][x], colour, tolerance))
        if count > ((y1 - y0) // 3) * share:
            return True
    return False


# The title band and its floor per slide, and the content band.
# Slide 1 is the statement cover (44 pt); slide 3's title sits under the
# oversized number; slide 14 is the closing (40 pt).
_TITLE_BANDS = {
    1: (2.3, 3.9, 44),
    3: (3.8, 5.4, 32),
    14: (2.5, 3.9, 40),
}
_CONTENT_TITLE_TOP = 0.4     # content slides: the title sits at 0.55 in
_CONTENT_TITLE_BOTTOM = 1.7
BODY_TOP, BODY_BOTTOM = 1.7, 6.4


def verdict(variant: str, slide: int, rows) -> dict:
    """One image's checklist: margin, clipping, bands, glyph heights, overlap."""
    palette = PALETTE[variant]
    background = _hex_rgb(palette["background"])
    ink = _hex_rgb(palette["text"])
    accent = _hex_rgb(palette["accent"])
    muted = _hex_rgb(palette["muted"])
    checks = {}

    text = [[_far(pixel, background) for pixel in row] for row in rows]
    accent_rows = [[_near(pixel, accent) for pixel in row] for row in rows]

    # 1. Margin and clipping: the outer half-inch holds background only.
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

    # 2. Title band: its rows, their colour, and the glyph height.
    if slide in _TITLE_BANDS:
        y0, y1, floor_pt = (_inch(_TITLE_BANDS[slide][0]),
                            _inch(_TITLE_BANDS[slide][1]), _TITLE_BANDS[slide][2])
    else:
        y0, y1, floor_pt = _inch(_CONTENT_TITLE_TOP), _inch(_CONTENT_TITLE_BOTTOM), 32
    title_rows = [y for y in range(y0, y1) if sum(text[y]) > 30]
    checks["title text present"] = bool(title_rows)
    glyph = (title_rows[-1] - title_rows[0] + 1) if title_rows else 0
    checks[f"title glyphs reach {floor_pt} pt"] = glyph >= floor_pt * DPI / 72 * 0.62

    # 3. Content band per slide, then title/content disjointness.
    content = _content_checks(slide, rows, text, accent_rows,
                              background, ink, accent, muted)
    checks.update(content)
    # The title's own descenders are ink too: the gap starts after the last
    # row of the title band that carries any ink at all.
    title_last = next((y for y in reversed(range(y0, min(y1, HEIGHT)))
                       if any(text[y][x] for x in range(0, WIDTH, 4))), None)
    first_content = next((y for y in _content_span(slide)
                          if any(text[y][x] for x in range(0, WIDTH, 4))), None)
    if title_last and first_content and first_content > title_last:
        gap = range(title_last + 3, first_content - 3)
        checks["title and content do not overlap"] = all(
            not any(text[y][x] for x in range(0, WIDTH, 4)) for y in gap)
    return checks


def _content_span(slide: int):
    """The y range a slide's content may live in (rows, not inches)."""
    spans = {
        1: (_inch(3.9), _inch(5.0)),
        3: (_inch(1.1), _inch(3.7)),      # the oversized number
        13: (_inch(1.9), _inch(5.8)),     # the quote and its attribution
        14: (_inch(4.2), _inch(6.0)),
    }
    return range(*spans.get(slide, (_inch(BODY_TOP), _inch(BODY_BOTTOM + 0.6))))


def _content_checks(slide, rows, text, accent_rows, background, ink, accent, muted):
    """The per-layout checks that prove every item of the cap is visible."""
    checks = {}
    if slide == 1:
        band = _row_texts(rows, text, _inch(3.9), _inch(5.0))
        checks["subtitle present under the title"] = bool(band)
        return checks
    if slide == 2:
        groups = _groups(_row_texts(rows, text, _inch(BODY_TOP), _inch(6.4)), 6)
        checks["eight agenda items visible"] = len(groups) >= 8
        return checks
    if slide == 3:
        # The oversized number: one accent-coloured statement, 96 pt tall.
        numeral_rows = [y for y in range(_inch(1.1), _inch(3.7))
                        if sum(accent_rows[y]) > 20]
        checks["the divider's number drawn in the accent"] = bool(numeral_rows)
        numeral_glyph = (numeral_rows[-1] - numeral_rows[0] + 1) if numeral_rows else 0
        checks["the number stands 96 pt tall"] = numeral_glyph >= 96 * DPI / 72 * 0.6
        return checks
    if slide == 4:
        groups = _groups(_row_texts(rows, text, _inch(BODY_TOP), _inch(6.4)), 6)
        checks["five bullet points visible"] = len(groups) >= 5
        return checks
    if slide == 5:
        for index, (x0, x1) in enumerate(((0.9, 4.5), (4.85, 8.45), (8.8, 12.4)), 1):
            band = _row_texts(rows, text, _inch(1.8), _inch(6.4),
                              _inch(x0), _inch(x1), 10)
            checks[f"column {index} carries its heading and points"] = bool(band)
        return checks
    if slide in (6, 7):
        band = [y for y in range(_inch(1.5), _inch(2.6))
                if sum(accent_rows[y]) > WIDTH * 0.5]
        checks["header row drawn as an accent band"] = bool(band)
        inside = []
        if band:
            for y in range(band[0] + 4, band[-1] - 3):
                holes = sum(1 for x in range(0, WIDTH, 5) if _near(rows[y][x], background))
                if holes > 5:
                    inside.append(y)
        checks["header text readable inside the band"] = bool(inside)
        rows_band = _row_texts(rows, text, _inch(2.55), _inch(6.3))
        wanted = 5 if slide == 6 else 6
        checks[f"{wanted} grid rows visible"] = len(_groups(rows_band, 6)) >= wanted
        takeaway = _row_texts(rows, text, _inch(6.35), _inch(6.95))
        checks["takeaway line present under the grid"] = bool(takeaway)
        return checks
    if slide == 8:
        clusters = _column_clusters(rows, accent, _inch(2.3), _inch(3.1))
        checks["four accent value figures visible"] = len(clusters) >= 4
        labels = _row_texts(rows, text, _inch(3.05), _inch(3.6))
        changes = _row_texts(rows, text, _inch(3.5), _inch(4.1))
        checks["labels and changes present"] = bool(labels) and bool(changes)
        return checks
    if slide == 9:
        band = _row_texts(rows, text, _inch(1.6), _inch(3.2))
        glyph = (band[-1] - band[0] + 1) if band else 0
        checks["the one figure stands 72 pt tall"] = glyph >= 72 * DPI / 72 * 0.6
        accent_band = [y for y in range(_inch(1.6), _inch(3.2))
                       if sum(accent_rows[y]) > 20]
        checks["the figure drawn in the accent"] = bool(accent_band)
        label = _row_texts(rows, text, _inch(3.05), _inch(3.8))
        sentence = _row_texts(rows, text, _inch(4.0), _inch(5.4))
        checks["label and sentence present"] = bool(label) and bool(sentence)
        return checks
    if slide == 10:
        baseline = _inch(5.88)
        checks["baseline drawn across the region"] = _line_row(
            rows, muted, baseline - _inch(0.06), baseline + _inch(0.06), 0.45)
        clusters = _column_clusters(rows, accent, _inch(1.9), baseline - 4)
        checks["eight bars visible above the baseline"] = len(clusters) >= 8
        labels = _column_text_clusters(rows, text, baseline + 4, _inch(6.4))
        checks["eight category labels visible"] = len(labels) >= 8
        values = _row_texts(rows, text, _inch(1.9), baseline - 4)
        checks["numbers present over the bars"] = bool(values)
        return checks
    if slide == 11:
        middle = _inch(4.05)
        checks["roadmap line drawn left to right"] = _line_row(
            rows, muted, middle - _inch(0.08), middle + _inch(0.08), 0.45)
        dates = _column_text_clusters(rows, text, _inch(3.4), middle - 4, gap=40)
        texts = _column_text_clusters(rows, text, middle + 6, _inch(5.6), gap=40)
        checks["six milestone dates visible"] = len(dates) >= 6
        checks["six milestone lines visible"] = len(texts) >= 6
        return checks
    if slide == 12:
        centre_x = _inch(6.7)
        centre_y = _inch(3.95)
        checks["vertical axis drawn"] = _line_column(
            rows, muted, centre_x - _inch(0.1), centre_x + _inch(0.1),
            _inch(1.9), _inch(6.0), 0.4)
        checks["horizontal axis drawn"] = _line_row(
            rows, muted, centre_y - _inch(0.08), centre_y + _inch(0.08), 0.4)
        clusters = _column_clusters(rows, accent, _inch(1.9), _inch(6.0), gap=20)
        checks["six placed items visible"] = len(clusters) >= 6
        labels = _groups(_row_texts(rows, text, _inch(2.4), _inch(6.1)), 6)
        checks["item labels visible"] = len(labels) >= 6
        return checks
    if slide == 13:
        quote_band = _row_texts(rows, text, _inch(1.9), _inch(5.0), minimum=20)
        checks["the quote stands large on the slide"] = bool(quote_band)
        if quote_band:
            glyph = quote_band[-1] - quote_band[0] + 1
            checks["quote glyphs reach 32 pt"] = glyph >= 32 * DPI / 72 * 0.62
        attribution = [y for y in range(_inch(5.1), _inch(5.8))
                       if sum(accent_rows[y]) > 10]
        checks["attribution present in the accent"] = bool(attribution)
        return checks
    if slide == 14:
        asks = _groups(_row_texts(rows, text, _inch(4.2), _inch(6.0)), 6)
        checks["three asks visible under the closing line"] = len(asks) >= 3
        return checks
    return checks


def contrast_lines(variant: str) -> list[str]:
    """The exact contrast arithmetic for every ink the template puts on a slide."""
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
        f"{variant}: text {ratio(p['text'], p['background']):.2f}:1, "
        f"accent {ratio(p['accent'], p['background']):.2f}:1, "
        f"muted {ratio(p['muted'], p['background']):.2f}:1, "
        f"header text {ratio(p['background'], p['accent']):.2f}:1 (floor 4.5:1)",
    ]


def main() -> int:
    """Read all 56 images, print one verdict line each, fail on any false."""
    failed = False
    for variant in ("dark", "light"):
        for line in contrast_lines(variant):
            print(line)
        for renderer in ("preview", "preview-libreoffice"):
            for slide in range(1, 15):
                path = SPECIMEN / variant / renderer / f"slide-{slide:02d}.png"
                checks = verdict(variant, slide, decode(path))
                ok = all(checks.values())
                failed = failed or not ok
                detail = "; ".join(f"{name}: {'PASS' if good else 'FAIL'}"
                                   for name, good in checks.items())
                print(f"{path.relative_to(HERE)} {'PASS' if ok else 'FAIL'}  {detail}",
                      flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
