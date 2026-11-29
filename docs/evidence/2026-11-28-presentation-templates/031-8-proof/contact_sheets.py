"""Draw the six contact sheets: every template and variant, both renderers.

Ticket 031-8 (issue #344), acceptance criterion 3. Each sheet carries
fourteen layouts for one template and variant: the top half is the
PowerPoint render, the bottom half is the LibreOffice render of the same
deck. The images are the committed evidence from each template's own
pass; nothing is rendered here.

    python -I docs/evidence/2026-11-28-presentation-templates/031-8-proof/contact_sheets.py

Writes contact-sheets/<template>-<variant>.png at 400 x 225 per tile,
labelled with the slide number and layout.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
OUT = HERE / "contact-sheets"

TEMPLATES = (
    ("executive", "Executive review", "031-3-executive", [
        "Title Slide", "Agenda", "Divider", "Bullets", "Columns",
        "Comparison", "Table", "Metrics", "Bignum", "Bars", "Timeline",
        "Matrix", "Pillars", "Closing"]),
    ("working", "Working session", "working-session", [
        "Title Slide", "Agenda", "Section", "Bullets", "Columns",
        "Comparison", "Table", "Metrics", "Bars", "Timeline", "Matrix",
        "Steps", "Pillars", "Closing"]),
    ("minimal", "Minimal", "031-5-minimal", [
        "Title Slide", "Agenda", "Divider", "Bullets", "Columns",
        "Comparison", "Table", "Metrics", "Bignum", "Bars", "Timeline",
        "Matrix", "Quote", "Closing"]),
)

TILE = (400, 225)
GAP = 12
MARGIN = 24
LABEL = 24
HEADER = 34
COLUMNS = 4
BACKGROUND = (28, 28, 30)
INK = (245, 242, 237)
MUTED = (163, 156, 146)
RULE = (70, 70, 74)


def _font(size: int):
    """A real face when the machine has one, else Pillow's default."""
    for path in ("C:/Windows/Fonts/segoeui.ttf",
                 "C:/Windows/Fonts/arial.ttf"):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _block(rows: int) -> int:
    """Height of one renderer block: its header plus the labelled grid."""
    return HEADER + rows * (TILE[1] + LABEL + GAP) + GAP


def _sheet(template: dict, variant: str, paths: dict) -> Image.Image:
    """One template and variant: PowerPoint above, LibreOffice below."""
    rows = (len(template[3]) + COLUMNS - 1) // COLUMNS
    width = MARGIN * 2 + COLUMNS * TILE[0] + (COLUMNS - 1) * GAP
    height = MARGIN * 2 + HEADER + _block(rows) * 2 + 20
    sheet = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    title_font, label_font, small = _font(24), _font(15), _font(13)
    draw.text((MARGIN, MARGIN - 4),
              f"{template[1]}  |  {variant}  |  14 layouts, two renderers",
              fill=INK, font=title_font)
    y = MARGIN + HEADER
    for renderer, heading in (("powerpoint", "PowerPoint"),
                              ("libreoffice", "LibreOffice")):
        draw.text((MARGIN, y), f"{heading} render", fill=MUTED, font=label_font)
        draw.line((MARGIN, y + 24, width - MARGIN, y + 24), fill=RULE)
        y += HEADER
        for index, layout in enumerate(template[3]):
            column, row = index % COLUMNS, index // COLUMNS
            x = MARGIN + column * (TILE[0] + GAP)
            top = y + row * (TILE[1] + LABEL + GAP)
            with Image.open(paths[(renderer, index + 1)]) as source:
                tile = source.convert("RGB").resize(TILE, Image.LANCZOS)
            sheet.paste(tile, (x, top))
            draw.text((x, top + TILE[1] + 3),
                      f"{index + 1:02d}  {layout}", fill=INK, font=label_font)
        y += _block(rows)
    draw.text((MARGIN, height - MARGIN + 2),
              "Rendered at 150 dpi (2000 x 1125), scaled to 400 x 225. "
              "Verdicts: 031-8-proof/verdicts.md.",
              fill=MUTED, font=small)
    return sheet


def main() -> int:
    """Write the six sheets and print their names."""
    OUT.mkdir(exist_ok=True)
    for template in TEMPLATES:
        folder = EVIDENCE / template[2] / "specimen"
        for variant in ("dark", "light"):
            paths = {}
            for renderer, sub in (("powerpoint", "preview"),
                                  ("libreoffice", "preview-libreoffice")):
                for number in range(1, len(template[3]) + 1):
                    image = folder / variant / sub / f"slide-{number:02d}.png"
                    if not image.is_file():
                        raise SystemExit(f"missing {image}")
                    paths[(renderer, number)] = image
            sheet = _sheet(template, variant, paths)
            target = OUT / f"{template[0]}-{variant}.png"
            sheet.save(target)
            print(f"{target.relative_to(EVIDENCE)} {sheet.width}x{sheet.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
