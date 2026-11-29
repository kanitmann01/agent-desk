"""Consolidate the three templates' render evidence into one verdict table.

Ticket 031-8 (issue #344), acceptance criterion 2. Each template's own
pass (#411, #420, #433) recorded a verdict for its fourteen layouts in
both variants through PowerPoint and through LibreOffice. This script
reads those verdict files with the committed PNGs beside them, proves
the matrix is exactly 14 x 2 x 2 = 56 per template and 168 in total,
and writes:

- verdicts.md: the one consolidated table (one row per image), the
  per-template totals, and the recorded WCAG arithmetic;
- verdicts.csv: the same rows with the full per-image checklist.

It renders nothing. It exits non-zero on a missing image, a duplicate
cell, a FAIL, or a row whose image is not on disk.

    python -I docs/evidence/2026-11-28-presentation-templates/031-8-proof/consolidate.py
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent

TEMPLATES = (
    {
        "dir": "031-3-executive",
        "id": "executive",
        "name": "Executive review",
        "layouts": [
            "Title Slide", "Agenda", "Divider", "Bullets", "Columns",
            "Comparison", "Table", "Metrics", "Bignum", "Bars", "Timeline",
            "Matrix", "Pillars", "Closing",
        ],
    },
    {
        "dir": "working-session",
        "id": "working",
        "name": "Working session",
        "layouts": [
            "Title Slide", "Agenda", "Section", "Bullets", "Columns",
            "Comparison", "Table", "Metrics", "Bars", "Timeline", "Matrix",
            "Steps", "Pillars", "Closing",
        ],
    },
    {
        "dir": "031-5-minimal",
        "id": "minimal",
        "name": "Minimal",
        "layouts": [
            "Title Slide", "Agenda", "Divider", "Bullets", "Columns",
            "Comparison", "Table", "Metrics", "Bignum", "Bars", "Timeline",
            "Matrix", "Quote", "Closing",
        ],
    },
)

ROW = re.compile(
    r"^(?P<path>.*?slide-\d+\.png)\s+"
    r"(?:\((?P<role>[^)]+)\)\s+)?"
    r"(?P<verdict>PASS|FAIL)\s{2}(?P<detail>.*)$"
)


def _parts(line: str, template: dict) -> dict | None:
    """One verdict line as a row, or None for a summary or contrast line."""
    match = ROW.match(line)
    if not match:
        return None
    path = match.group("path").strip().replace("\\", "/")
    number = int(re.search(r"slide-(\d+)\.png$", path).group(1))
    if match.group("role"):
        variant, rest = path.split("/", 1)
        renderer = rest.split(" ", 1)[0]
    elif "/preview-libreoffice/" in path:
        variant = path.split("/")[1]
        renderer = "libreoffice"
    elif "/preview/" in path:
        variant = path.split("/")[1]
        renderer = "powerpoint"
    else:
        raise SystemExit(f"cannot place {path}")
    detail = match.group("detail").strip()
    pieces = [piece for piece in detail.split("; ") if piece]
    checks = [piece for piece in pieces if piece.endswith(": PASS")]
    stamp = f"slide-{number:02d}.png"
    if path.startswith("specimen/"):
        actual = path
    else:
        actual = (f"specimen/{variant}/"
                  f"{'preview-libreoffice' if renderer == 'libreoffice' else 'preview'}/"
                  f"{stamp}")
    return {
        "template": template["id"],
        "template_name": template["name"],
        "variant": variant,
        "renderer": renderer,
        "slide": number,
        "layout": template["layouts"][number - 1],
        "verdict": match.group("verdict"),
        "checks": len(checks),
        "expected": len(pieces),
        "detail": detail,
        "image": actual,
    }


def main(evidence_root: Path | None = None,
         out_dir: Path | None = None) -> int:
    """Read the three verdict files, check the matrix, write the table.

    `evidence_root` and `out_dir` exist for the test that corrupts a copy;
    the command uses this script's own folder for both.
    """
    evidence = EVIDENCE if evidence_root is None else Path(evidence_root)
    target = HERE if out_dir is None else Path(out_dir)
    rows: list[dict] = []
    contrast: list[str] = []
    for template in TEMPLATES:
        folder = evidence / template["dir"]
        verdict_file = folder / "image-verdicts.txt"
        if not verdict_file.is_file():
            raise SystemExit(f"missing {verdict_file}")
        for line in verdict_file.read_text(encoding="utf-8").splitlines():
            if "floor 4.5:1" in line:
                contrast.append(f"{template['name']}: {line.strip()}")
            row = _parts(line, template)
            if row is not None:
                rows.append(row)
                image = folder.joinpath(*row["image"].split("/"))
                if not image.is_file():
                    raise SystemExit(f"missing image {image}")
        count = sum(1 for row in rows if row["template"] == template["id"])
        if count != 56:
            raise SystemExit(
                f"{template['name']}: {count} verdict rows, expected 56")

    cells = {(row["template"], row["variant"], row["renderer"], row["slide"])
             for row in rows}
    if len(cells) != 168:
        raise SystemExit(f"{len(cells)} unique cells, expected 168")
    if any(row["verdict"] != "PASS" for row in rows):
        raise SystemExit("a recorded verdict is FAIL")
    for template in TEMPLATES:
        layouts = len(template["layouts"])
        for variant in ("dark", "light"):
            for renderer in ("powerpoint", "libreoffice"):
                found = [row for row in rows
                         if row["template"] == template["id"]
                         and row["variant"] == variant
                         and row["renderer"] == renderer]
                if sorted(row["slide"] for row in found) != list(range(1, layouts + 1)):
                    raise SystemExit(
                        f"{template['name']} {variant} {renderer}: incomplete")

    order = {template["id"]: index for index, template in enumerate(TEMPLATES)}
    renderer_order = {"powerpoint": 0, "libreoffice": 1}
    rows.sort(key=lambda row: (order[row["template"]], row["variant"],
                               renderer_order[row["renderer"]], row["slide"]))
    lines = [
        "# Consolidated render verdicts: 168 images",
        "",
        "Ticket 031-8 (issue #344). Every layout of every template and",
        "variant, through PowerPoint and through LibreOffice. One row per",
        "image; the full recorded checklist is in `verdicts.csv`.",
        "",
        "| Template | Variant | Renderer | Slide | Layout | Verdict | Checks |",
        "|---|---|---|---:|---|---|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['template_name']} | {row['variant']} | {row['renderer']} "
            f"| {row['slide']} | {row['layout']} | {row['verdict']} "
            f"| {row['checks']}/{row['expected']} |")
    lines += [
        "",
        "## Totals",
        "",
        "| Template | PowerPoint | LibreOffice | Images |",
        "|---|---|---|---:|",
    ]
    for template in TEMPLATES:
        found = [row for row in rows if row["template"] == template["id"]]
        ppt = sum(1 for row in found if row["renderer"] == "powerpoint")
        libre = sum(1 for row in found if row["renderer"] == "libreoffice")
        lines.append(
            f"| {template['name']} | {ppt} PASS | {libre} PASS "
            f"| {len(found)}/56 |")
    lines += [
        f"| **All three** | **84 PASS** | **84 PASS** | **{len(rows)}/168** |",
        "",
        "No image failed. No cell is missing or duplicated. Every verdict",
        "was produced by the committed pixel instrument beside each",
        "template's images (the checks measure the rendered bytes; no",
        "image was read by a model).",
        "",
        "## Recorded WCAG arithmetic",
        "",
        *[f"- {line}" for line in contrast],
        "",
        "The pattern is the established one: the exact palette values are",
        "measured against the 4.5:1 floor arithmetically, and the",
        "vision-pass-open caveat stands: no model looked at an image in",
        "this chain.",
        "",
    ]
    (target / "verdicts.md").write_text("\n".join(lines), encoding="utf-8")
    with (target / "verdicts.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "template", "template_name", "variant", "renderer", "slide",
            "layout", "verdict", "checks", "expected", "image", "detail"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} verdict rows, {len(cells)} unique cells, 0 FAIL")
    print(f"wrote {target / 'verdicts.md'} and {target / 'verdicts.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
