"""Read the 56 specimen images against the ticket's checklist, in pixels.

Ticket 031-4 (issue #340), acceptance criterion 4: one slide per role,
both renderers, both variants, a verdict each. The reviewer pass runs on
this machine as a measuring instrument: the checklist items become pixel
and colour measurements over the exact bytes each renderer produced,
plus the exact palette arithmetic. One verdict line per image; exits
non-zero when any check fails.

    python -I docs/evidence/2026-11-28-presentation-templates/working-session/check_working_images.py

The rendered PNGs are 2000x1125 (150 dpi on the 13.33 by 7.5 inch
slide), so the half-inch margin is the outer 75 pixels on every side.
An ink pixel is one far from the background, the muted role and the
accent at once (glyph cores, not rules, captions or exhibit fills); a
muted pixel sits near the muted role; an accent pixel near the accent.
Glyph height is the span of text rows in a band; two thirds of the
point size is a generous floor for a glyph's ink. Slide order is the
layout table's role order, one slide per role.
"""

import re
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from nexuusbot.presentations.ooxml import WORKING_LAYOUT_TABLE, WORKING_PALETTE

SPECIMEN = HERE / "specimen"
DPI = 150
MARGIN_PX = int(0.5 * DPI)
WIDTH = 2000
PROSE_FLOOR_PT = 16
LABEL_FLOOR_PT = 12
EXHIBIT_TOP = 2.15
EXHIBIT_BOTTOM = 6.45  # the footer band (6.6 to 6.9) lies below this


def _hex_rgb(colour: str) -> tuple[int, int, int]:
    value = int(colour, 16)
    return (value >> 16) & 255, (value >> 8) & 255, value & 255


def _near(pixel, colour, tolerance=14) -> bool:
    return all(abs(pixel[i] - colour[i]) <= tolerance for i in range(3))


def _far(pixel, colour, distance=40) -> bool:
    return any(abs(pixel[i] - colour[i]) > distance for i in range(3))


def decode_any(path):
    """Decode an 8-bit RGB, non-interlaced PNG of any size into pixel rows.

    The parent instrument pins the PowerPoint render at exactly
    2000x1125; LibreOffice's PDF page is a hair wider and rasterizes to
    2001x1125, so the size is read from the file and the width travels
    with the rows (helpers take it from the map itself).
    """
    data = Path(path).read_bytes()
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
    width, height, _d, colour, _c, _f, interlace = struct.unpack(
        ">IIBBBBB", chunks["ihdr"])
    assert colour == 2 and interlace == 0, path
    raw = zlib.decompress(chunks["idat"])
    stride = width * 3
    rows = []
    previous = bytearray(stride)
    offset = 0
    for _y in range(height):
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
    if width > WIDTH:  # the slide's own frame; the extra column is page edge
        rows = [row[:WIDTH] for row in rows]
    return rows


def inch(value: float) -> int:
    """Pixels from the top for one length in inches on the 150 dpi render."""
    return int(value * DPI)


def row_maps(rows, palette):
    """Three boolean row maps: ink (glyph cores), muted, accent."""
    bg = _hex_rgb(palette["background"])
    muted = _hex_rgb(palette["muted"])
    accent = _hex_rgb(palette["accent"])
    ink, muted_rows, accent_rows = [], [], []
    for row in rows:
        ink.append([_far(px, bg) and _far(px, muted) and _far(px, accent) for px in row])
        muted_rows.append([_near(px, muted, 30) for px in row])
        accent_rows.append([_near(px, accent, 30) for px in row])
    return ink, muted_rows, accent_rows


def glyph_rows(ink, y0, y1, threshold=30):
    """The rows in a band that carry ink, sampled across the width."""
    width = len(ink[0])
    return [y for y in range(y0, y1)
            if sum(1 for x in range(0, width, 4) if ink[y][x]) > threshold // 4]


def glyph_height(ink, y0, y1):
    """The span of the ink rows in a band, 0 when the band is empty."""
    found = glyph_rows(ink, y0, y1)
    return found[-1] - found[0] + 1 if found else 0


def has_ink(ink, y0, y1):
    """Whether any ink pixel sits in the band."""
    width = len(ink[0])
    return any(ink[y][x] for y in range(y0, y1, 2) for x in range(0, width, 2))


def regional_has_ink(match_rows, y0, y1, x0, x1):
    """Whether a box inside a pixel map carries any ink."""
    return any(match_rows[y][x] for y in range(y0, y1, 2)
               for x in range(x0, x1, 2))


def regional_y_clusters(match_rows, y0, y1, x0, x1, gap=8):
    """Text-line groups inside one column or cell of an exhibit."""
    cropped = [row[x0:x1] for row in match_rows[y0:y1]]
    return y_clusters(cropped, 0, len(cropped), gap=gap)


def regional_colour_hits(rows, colour, y0, y1, x0, x1, tolerance=12):
    """Pixels near one colour inside a box: header-text holes, for example."""
    return sum(1 for y in range(y0, y1, 2) for x in range(x0, x1, 2)
               if _near(rows[y][x], colour, tolerance))


def x_clusters(match_rows, y0, y1, gap=25):
    """Horizontal clusters of matching pixels in a band, left to right.

    A cluster is a run of columns whose matches sit within `gap` pixels
    of each other, so a slide's four columns count as four.
    """
    width = len(match_rows[0])
    columns = set()
    for y in range(y0, y1, 3):
        for x in range(0, width):
            if match_rows[y][x]:
                columns.add(x)
    groups = []
    for x in sorted(columns):
        if groups and x - groups[-1][-1] <= gap:
            groups[-1].append(x)
        else:
            groups.append([x])
    return groups


def count_groups(rows, gap=8):
    """How many runs of consecutive-ish row indices a list holds."""
    groups = 0
    previous = None
    for y in rows:
        if previous is None or y - previous > gap:
            groups += 1
        previous = y
    return groups


def text_row_bands(ink, y0, y1, low=0.04, high=0.90):
    """Rows in a band that look like text, not table borders.

    A drawn grid line spans nearly the whole width; a row of 12 pt cell
    text covers only a few percent of it. Vertical borders, at two
    pixels a column, stay under the floor with the glyph rows.
    """
    width = len(ink[0])
    sampled = range(0, width, 4)
    rows = []
    for y in range(y0, y1):
        share = sum(1 for x in sampled if ink[y][x]) / len(list(sampled))
        if low <= share <= high:
            rows.append(y)
    return rows


def y_clusters(match_rows, y0, y1, gap=8):
    """Vertical clusters of matching pixels in a band: text line groups."""
    rows_with_ink = [y for y in range(y0, y1)
                     if any(match_rows[y][x] for x in range(0, len(match_rows[0]), 4))]
    groups = []
    for y in rows_with_ink:
        if groups and y - groups[-1][-1] <= gap:
            groups[-1].append(y)
        else:
            groups.append([y])
    return groups


def blobs(match_rows, y0, y1, x0, x1, step=2, min_px=20):
    """Connected matching regions in a box: the matrix's placed dots.

    Four-connectivity on a map sampled every `step` pixels; a blob
    smaller than `min_px` sampled pixels is noise, not an item.
    """
    grid = {(y, x) for y in range(y0, y1, step) for x in range(x0, x1, step)
            if match_rows[y][x]}
    seen = set()
    count = 0
    for start in grid:
        if start in seen:
            continue
        seen.add(start)
        stack = [start]
        size = 0
        while stack:
            cy, cx = stack.pop()
            size += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                neighbour = (cy + dy * step, cx + dx * step)
                if neighbour in grid and neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        if size >= min_px:
            count += 1
    return count


def full_muted_row(muted_rows, y0, y1, share=0.8):
    """Whether some row in the band is a muted line across most of the width."""
    width = len(muted_rows[0])
    for y in range(y0, y1):
        if sum(1 for x in range(0, width, 4) if muted_rows[y][x]) > (width // 4) * share:
            return True
    return False


def accent_band_rows(accent_rows, y0, y1, share=0.5):
    """Rows in the band whose accent pixels span at least half the width."""
    width = len(accent_rows[0])
    return [y for y in range(y0, y1)
            if sum(1 for x in range(0, width, 4) if accent_rows[y][x]) > (width // 4) * share]


def tall_muted_column(muted_rows, y0, y1, x0, x1, floor):
    """Whether some column in the box holds a tall muted run: the cross.

    A drawn line spans nearly the whole box height, while an antialiasing
    halo around a label scatters; the vertical arm is a column's run
    length, not a cluster's width, so labels sitting on the line cannot
    merge it away.
    """
    best = 0
    for x in range(x0, x1):
        count = sum(1 for y in range(y0, y1, 2) if muted_rows[y][x])
        if count > best:
            best = count
    return best >= floor


def thin_muted_rules(muted_rows, y0, y1):
    """Narrow vertical muted strips in the band: the rules between columns."""
    clusters = x_clusters(muted_rows, y0, y1, gap=40)
    return [c for c in clusters if (c[-1] - c[0]) <= 12]


def verdict(role, rows, palette):
    """One image's checklist: margin, kicker label, title, role exhibit."""
    ink, muted_rows, accent_rows = row_maps(rows, palette)
    row = next(r for r in WORKING_LAYOUT_TABLE if r["layout"] == role)
    checks = {}

    # 1. The margin ring: the outer half-inch holds background only.
    bg = _hex_rgb(palette["background"])
    height, width = len(rows), len(rows[0])
    edge_ok = all(
        _near(rows[y][x], bg)
        for y in list(range(MARGIN_PX)) + list(range(height - MARGIN_PX, height))
        for x in range(0, width, 7)
    ) and all(
        _near(rows[y][x], bg)
        for x in list(range(MARGIN_PX)) + list(range(width - MARGIN_PX, width))
        for y in range(0, height, 7)
    )
    checks["nothing outside the half inch margin"] = edge_ok

    # 2. The kicker label above the title on content layouts: present,
    #    muted, taller than nothing, and shorter than the title's glyphs.
    kicker = row.get("kicker")
    title = row["title"]
    title_pt = title["pt"]
    if kicker:
        k0, k1 = inch(kicker["y"]), inch(kicker["y"] + kicker["h"])
        k_height = glyph_height(ink, k0, k1)
        checks["kicker label present"] = k_height > 0
        checks["kicker is muted, not a second title"] = (
            0 < k_height < LABEL_FLOOR_PT * DPI / 72 * 1.4 and (
                glyph_height(muted_rows, k0, k1) > 0))
        t0 = inch(title["y"])
        checks[f"title glyphs reach {title_pt} pt"] = (
            glyph_height(ink, t0, inch(title["y"] + title["h"]) + 8)
            >= title_pt * DPI / 72 * 0.62)
        checks["kicker glyphs sit under the title floor"] = (
            k_height < title_pt * DPI / 72 * 0.62)
    else:
        k0, k1 = inch(0.5), inch(0.78)
        checks["no kicker on the cover or closing"] = not has_ink(ink, k0, k1)

    # 3. The thin rule under the header band, on content layouts.
    rule = row.get("rule")
    if rule:
        checks["thin rule under the header band"] = full_muted_row(
            muted_rows, inch(rule["y"]) - 4, inch(rule["y"] + rule["h"]) + 6, share=0.7)

    # 4. The role's exhibit, each item visible, nothing where nothing belongs.
    top, bottom = inch(EXHIBIT_TOP), inch(EXHIBIT_BOTTOM)
    if role == "Title Slide":
        checks["cover subtitle present"] = has_ink(ink, inch(3.95), inch(4.55))
        checks["cover carries no exhibit"] = not has_ink(ink, inch(4.7), bottom)
    elif role == "Agenda":
        checks["eight agenda items visible"] = (
            len(y_clusters(ink, top, bottom)) >= 8)
    elif role == "Section":
        checks["divider keeps the lower slide quiet"] = not has_ink(ink, inch(4.2), bottom)
    elif role == "Bullets":
        checks["five bullet lines visible"] = (
            len(y_clusters(ink, top, bottom)) >= 5)
    elif role == "Columns":
        count, gap = 3, 0.4
        slot = (11.93 - gap * (count - 1)) / count
        column_boxes = [
            (inch(0.7 + (slot + gap) * index),
             inch(0.7 + (slot + gap) * index + slot))
            for index in range(count)
        ]
        checks["all three column headings visible"] = all(
            regional_has_ink(ink, top, inch(2.75), x0, x1)
            for x0, x1 in column_boxes)
        checks["thin rules between columns"] = (
            len(thin_muted_rules(muted_rows, inch(3.0), inch(5.5))) >= 2)
        checks["all twelve column point lines visible"] = all(
            len(regional_y_clusters(ink, inch(2.6), inch(5.5), x0, x1)) >= 4
            for x0, x1 in column_boxes)
    elif role in ("Comparison", "Table"):
        band = accent_band_rows(accent_rows, top, bottom)
        checks["header row drawn as an accent band"] = bool(band)
        if band:
            wanted_rows = 5 if role == "Comparison" else 6
            wanted_cols = 4 if role == "Comparison" else 5
            header_top, header_bottom = band[0], band[-1] + 1
            header_h = header_bottom - header_top
            data_top = header_bottom + 3
            data_h = (bottom - data_top) / wanted_rows
            grid_left, grid_right = inch(0.7), inch(12.63)
            cell_w = (grid_right - grid_left) / wanted_cols
            header_cells = [
                (grid_left + index * cell_w, grid_left + (index + 1) * cell_w)
                for index in range(wanted_cols)
            ]
            background = _hex_rgb(palette["background"])
            checks[f"all {wanted_cols} header cells carry text"] = all(
                regional_colour_hits(rows, background, header_top + 3,
                                     header_bottom - 3, int(x0) + 3, int(x1) - 3) > 5
                for x0, x1 in header_cells)
            data_cells = []
            for row_index in range(wanted_rows):
                y0 = int(data_top + row_index * data_h) + 3
                y1 = int(data_top + (row_index + 1) * data_h) - 3
                for x0, x1 in header_cells:
                    data_cells.append((y0, y1, int(x0) + 3, int(x1) - 3))
            checks[f"all {wanted_rows * wanted_cols} data cells carry text"] = all(
                regional_has_ink(ink, y0, y1, x0, x1)
                for y0, y1, x0, x1 in data_cells)
            checks["nothing between title and grid"] = not has_ink(
                ink, inch(2.0), band[0] - 3)
    elif role == "Metrics":
        checks["four figures"] = len(x_clusters(ink, top, inch(2.85))) >= 4
        checks["four labels"] = len(x_clusters(ink, inch(2.85), inch(3.3))) >= 4
        checks["four muted changes"] = len(x_clusters(muted_rows, inch(3.3), inch(3.7))) >= 4
    elif role == "Bars":
        checks["bars drawn in the accent"] = has_ink(accent_rows, top, inch(6.0)) or any(
            accent_rows[y][x] for y in range(top, inch(6.0), 2)
            for x in range(0, len(accent_rows[0]), 2))
        checks["muted baseline across the bars"] = full_muted_row(
            muted_rows, inch(5.95), inch(6.15), share=0.7)
        checks["eight category labels"] = (
            len(x_clusters(ink, inch(6.1), bottom)) >= 8)
        checks["muted value captions"] = (
            len(x_clusters(muted_rows, top, inch(5.9))) >= 8)
    elif role == "Timeline":
        checks["one line across the milestones"] = full_muted_row(
            muted_rows, inch(3.45), inch(3.6), share=0.7)
        checks["six accent markers"] = (
            len(x_clusters(accent_rows, inch(3.4), inch(3.7), gap=30)) >= 6)
        checks["six muted dates"] = (
            len(x_clusters(muted_rows, inch(2.8), inch(3.3))) >= 6)
        checks["six milestones below the line"] = (
            len(x_clusters(ink, inch(3.7), inch(4.8))) >= 6)
    elif role == "Matrix":
        checks["the cross divides the field"] = (
            # the horizontal arm is a full-width muted row, the vertical
            # arm a column whose muted run spans most of the field
            full_muted_row(muted_rows, inch(4.2), inch(4.36), share=0.55)
            and tall_muted_column(muted_rows, inch(2.4), inch(4.18),
                                  inch(1.35), inch(11.25), floor=120)
            and tall_muted_column(muted_rows, inch(4.44), inch(6.1),
                                  inch(1.35), inch(11.25), floor=120))
        # two specimen dots share an x range, so the items are counted as
        # connected blobs inside the field, not as x clusters
        checks["six items placed in the field"] = (
            blobs(accent_rows, top, bottom, inch(1.35), inch(11.25)) >= 6)
        checks["IMPACT named on the left edge"] = any(
            muted_rows[y][x] for y in range(inch(3.5), inch(5.0))
            for x in range(inch(0.6), inch(1.3)))
        checks["EFFORT named under the field"] = any(
            muted_rows[y][x] for y in range(inch(6.25), inch(6.6))
            for x in range(inch(7.9), len(rows[0]) - MARGIN_PX))
    elif role == "Steps":
        checks["one line across the steps"] = full_muted_row(
            muted_rows, inch(3.1), inch(3.22), share=0.7)
        checks["six accent markers on the line"] = (
            len(x_clusters(accent_rows, inch(3.0), inch(3.3), gap=30)) >= 6)
        checks["six muted numbers above"] = (
            len(x_clusters(muted_rows, inch(2.55), inch(2.95))) >= 6)
        checks["six step texts below"] = (
            len(x_clusters(ink, inch(3.4), inch(4.6))) >= 6)
    elif role == "Pillars":
        count, gap = 4, 0.4
        slot = (11.93 - gap * (count - 1)) / count
        pillar_boxes = [
            (inch(0.7 + (slot + gap) * index),
             inch(0.7 + (slot + gap) * index + slot))
            for index in range(count)
        ]
        checks["all four pillar headings visible"] = all(
            regional_has_ink(ink, top, inch(2.75), x0, x1)
            for x0, x1 in pillar_boxes)
        checks["thin rules between pillars"] = (
            len(thin_muted_rules(muted_rows, inch(3.0), inch(5.5))) >= 3)
        checks["all twelve pillar lines visible"] = all(
            len(regional_y_clusters(ink, inch(2.6), inch(5.5), x0, x1)) >= 3
            for x0, x1 in pillar_boxes)
    elif role == "Closing":
        checks["closing glyphs reach 32 pt"] = (
            glyph_height(ink, inch(2.8), inch(3.9)) >= 32 * DPI / 72 * 0.62)
        checks["closing keeps the lower slide quiet"] = not has_ink(ink, inch(4.2), bottom)
    return checks


def contrast_lines(variant):
    """The exact contrast arithmetic for text and header fills."""
    def luminance(colour):
        value = int(colour, 16)
        channel = []
        for shift in (16, 8, 0):
            piece = ((value >> shift) & 255) / 255
            channel.append(piece / 12.92 if piece <= 0.04045
                           else ((piece + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channel[0] + 0.7152 * channel[1] + 0.0722 * channel[2]

    def ratio(a, b):
        first, second = luminance(a), luminance(b)
        high, low = max(first, second), min(first, second)
        return (high + 0.05) / (low + 0.05)

    p = WORKING_PALETTE[variant]
    return [
        f"{variant}: body text {ratio(p['text'], p['background']):.2f}:1, "
        f"muted labels {ratio(p['muted'], p['background']):.2f}:1, "
        f"header text {ratio(p['background'], p['accent']):.2f}:1 (floor 4.5:1)",
    ]


def slide_images(folder):
    """The slide PNGs of one render folder, keyed by page number."""
    found = {}
    for path in sorted(folder.glob("slide-*.png")):
        match = re.search(r"slide-(\d+)\.png", path.name)
        if match:
            found[int(match.group(1))] = path
    return found


def main():
    """Read all 56 images, print one verdict line each, fail on any false."""
    roles = [row["layout"] for row in WORKING_LAYOUT_TABLE]
    failed = False
    lines = []
    for variant in ("dark", "light"):
        lines.extend(contrast_lines(variant))
        powerpoint = slide_images(SPECIMEN / variant / "preview")
        libreoffice = slide_images(SPECIMEN / variant / "preview-libreoffice")
        for renderer, images in (("powerpoint", powerpoint),
                                 ("libreoffice", libreoffice)):
            if len(images) != len(roles):
                lines.append(f"{variant} {renderer}: expected {len(roles)} images, "
                             f"found {sorted(images)}")
                failed = True
                continue
            for page, role in enumerate(roles, start=1):
                path = images[page]
                checks = verdict(role, decode_any(path), WORKING_PALETTE[variant])
                ok = all(checks.values())
                failed = failed or not ok
                detail = "; ".join(f"{name}: {'PASS' if passed else 'FAIL'}"
                                   for name, passed in checks.items())
                lines.append(f"{variant}/{renderer} {path.name} ({role}) "
                             f"{'PASS' if ok else 'FAIL'}  {detail}")
    report = "\n".join(lines) + "\n"
    (HERE / "image-verdicts.txt").write_text(report, encoding="utf-8")
    print(report)
    print(f"{len(lines) - 2} image verdicts written to image-verdicts.txt")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
