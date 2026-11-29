"""Build the native-chart specimen and render it with both renderers (#445).

The bars role writes a `c:chart` part; this deck is one bars slide with a
missing figure, so the chart data and the "data needed" category marker
are both visible. A second deck is written through the writer's fallback
(`charts=False`) to show the 031 shape drawing still renders. Each deck
goes through PowerPoint COM (the pipeline's own choice on this machine)
and LibreOffice entered directly, because `soffice` is installed but not
on PATH. One slide per deck, so the evidence stays small.

Run from the repository root (the render lock is the 031-3 coordination
rule: COM automations must not overlap):

    python -I docs/evidence/2026-11-29-native-charts/specimen.py \
      | tee docs/evidence/2026-11-29-native-charts/specimen-transcript.txt
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

LIBREOFFICE = Path("C:/Program Files/LibreOffice/program/soffice.exe")
PDFTOPPM = Path("C:/Users/mannk/.zcode/preinstalled-tools/production/bin/pdftoppm.exe")
LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
SPECIMEN = HERE / "specimen"

from nexuusbot.presentations.ooxml import build_executive_shell, executive_recipe
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.writer import chart_data, package_problems, write_deck

OUTLINE = {
    "title": "The quarter",
    "slides": [{
        "role": "bars",
        "title": "Revenue climbed seven months straight",
        "bars": {"label": "Revenue by month", "values": [
            {"label": f"M{index}", "value": index} for index in range(1, 8)
        ] + [{"label": "M8", "value": "[data needed]"}]},
        "notes": "Sources: memory 1.",
    }],
}


def _lock():
    """Take the shared render lock, so two COM automations never overlap."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + 600
    while time.time() < deadline:
        try:
            LOCK.mkdir()
            return
        except FileExistsError:
            time.sleep(2)
    raise SystemExit("the render lock was not free after ten minutes")


def _libreoffice(deck: Path, folder: Path) -> dict:
    """Convert through soffice, staged in a short temp folder."""
    folder.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="t445-"))
    try:
        source = staging / "deck.pptx"
        shutil.copyfile(deck, source)
        result = subprocess.run(
            [str(LIBREOFFICE), f"-env:UserInstallation={(staging / 'profile').as_uri()}",
             "--headless", "--convert-to", "pdf", "--outdir", str(staging), str(source)],
            capture_output=True, text=True, timeout=180,
        )
        pdf = staging / "deck.pdf"
        if result.returncode != 0 or not pdf.is_file():
            return {"renderer": "none", "note": result.stderr[-300:]}
        shutil.copyfile(pdf, folder / "deck.pdf")
        subprocess.run([str(PDFTOPPM), "-png", str(pdf), str(folder / "slide")],
                       check=False, capture_output=True, timeout=180)
        return {"renderer": "libreoffice", "note": "",
                "images": sorted(p.name for p in folder.glob("*.png"))}
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def main() -> int:
    if SPECIMEN.exists():
        shutil.rmtree(SPECIMEN)
    shell = build_executive_shell()
    recipe = executive_recipe("dark")
    chart_blob = write_deck(shell, recipe, OUTLINE)
    fallback_blob = write_deck(shell, recipe, OUTLINE, charts=False)
    (SPECIMEN / "chart").mkdir(parents=True)
    (SPECIMEN / "fallback").mkdir(parents=True)
    chart_deck = SPECIMEN / "chart" / "deck.pptx"
    fallback_deck = SPECIMEN / "fallback" / "deck.pptx"
    chart_deck.write_bytes(chart_blob)
    fallback_deck.write_bytes(fallback_blob)

    print(json.dumps({
        "chart_problems": package_problems(chart_blob),
        "fallback_problems": package_problems(fallback_blob),
        "chart_data": chart_data(chart_blob),
        "fallback_chart_data": chart_data(fallback_blob),
    }, indent=2))

    _lock()
    try:
        for name, deck in (("chart", chart_deck), ("fallback", fallback_deck)):
            folder = SPECIMEN / name
            print(name, "powerpoint:", json.dumps(render_deck(deck, folder / "powerpoint")))
            print(name, "libreoffice:", json.dumps(_libreoffice(deck, folder / "libreoffice")))
    finally:
        LOCK.rmdir()
    return 0


if __name__ == "__main__":
    sys.exit(main())
