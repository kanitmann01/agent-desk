"""Build, inspect and render the fourteen-role Executive review specimen deck.

Ticket 031-3 (issue #339), acceptance criteria 2 and 3. The deck carries
one slide per role, every role at the cap the spec gives it (eight agenda
items, five bullets, three columns of four points, five criteria against
three options, a six-row table, four figures, one big number, eight bars,
six milestones, six matrix items, four pillars, three asks). It comes from
a hand-written outline through the real tool surface
(``presentation_create``, ``presentation_inspect``, ``presentation_render``):
the Executive review shells built by the layout-table builder, a synthetic
pack directory isolated under a temp folder (no registry change; the
plugin itself ships in ticket 031-7), and no model call. Each variant's
deck is rendered twice: through PowerPoint COM (the pipeline's own choice)
and through LibreOffice entered via the runner seam. 14 slides x 2
variants x 2 renderers = 56 images.

Run from the repository root. The script takes the render lock in
`D:/20-projects/Personal Agents/.scratch/render.lock` (spec 031-3
coordination rule: COM automations must not overlap), kills stray
POWERPNT processes first, and runs every render serially:

    python -I docs/evidence/2026-11-28-presentation-templates/031-3-executive/specimen.py \
      | tee docs/evidence/2026-11-28-presentation-templates/031-3-executive/specimen-transcript.txt

Decks land in specimen/<variant>/deck.pptx with the PowerPoint PDF and
PNGs in specimen/<variant>/preview/ and the LibreOffice PDF and PNGs in
specimen/<variant>/preview-libreoffice/.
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
REPO = HERE.parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

LIBREOFFICE_DIR = Path("C:/Program Files/LibreOffice/program")
PDFTOPPM_DIR = Path("C:/Users/mannk/.zcode/preinstalled-tools/production/bin")
LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
WORKTREE = "031-8-proof"

from nexuusbot.presentations.ooxml import build_executive_shell, executive_recipe
from nexuusbot.presentations.packs import TemplatePack
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.tools import run_tool

NOTES = "Sources: none supplied for this specimen."

# One slide per role, every role at its cap from the spec.
OUTLINE = {
    "title": "Q3 landed above plan",
    "slides": [
        {"role": "title", "title": "Q3 landed above plan",
         "subtitle": "The quarter against every target we set"},
        {"role": "agenda", "title": "What the quarter covers",
         "notes": NOTES,
         "bullets": [f"Point {index} of the agenda" for index in range(1, 9)]},
        {"role": "section", "title": "Where the quarter landed"},
        {"role": "bullets", "title": "Three conclusions carry the quarter",
         "notes": NOTES,
         "bullets": [f"Conclusion {index}, stated in one line"
                     for index in range(1, 6)]},
        {"role": "columns", "title": "Three streams, compared",
         "notes": NOTES,
         "columns": [
             {"heading": f"Stream {index}",
              "bullets": [f"Stream {index} point {point}" for point in range(1, 5)]}
             for index in range(1, 4)
         ]},
        {"role": "comparison", "title": "Option B wins on cost and speed",
         "notes": NOTES,
         "comparison": {
             "criteria": [f"Criterion {index}" for index in range(1, 6)],
             "options": [
                 {"name": f"Option {letter}",
                  "values": [f"{letter}{index}" for index in range(1, 6)]}
                 for letter in "ABC"
             ],
         },
         "takeaway": "Option B is the recommendation."},
        {"role": "table", "title": "The quarter against its targets",
         "notes": NOTES,
         "table": {
             "header": ["Measure", "This quarter", "Target", "Change"],
             "rows": [
                 [f"Measure {index}", f"{index}.0x", f"{index}.1x", "+1.0%"]
                 for index in range(1, 7)
             ],
         },
         "takeaway": "Every measure landed within one percent of target."},
        {"role": "metrics", "title": "Four numbers carry the quarter",
         "notes": NOTES,
         "metrics": [
             {"label": f"Metric {index}", "value": f"{index}.5",
              "unit": "x target", "change": f"+{index}.0%"}
             for index in range(1, 5)
         ]},
        {"role": "bignum", "title": "One result carries the year",
         "notes": NOTES,
         "bignum": {"value": "4.2M", "label": "Revenue in Q3",
                    "sentence": "The quarter closed five percent above plan."}},
        {"role": "bars", "title": "Revenue climbed eight months straight",
         "notes": NOTES,
         "bars": {"label": "Revenue by month",
                  "values": [{"label": f"M{index}", "value": index}
                             for index in range(1, 9)]}},
        {"role": "timeline", "title": "The rollout lands by June",
         "notes": NOTES,
         "timeline": [
             {"date": f"2027-0{index}", "text": f"Milestone {index} lands"}
             for index in range(1, 7)
         ]},
        {"role": "matrix", "title": "Two bets sit in the sweet spot",
         "notes": NOTES,
         "matrix": {"axes": {"x": "Effort", "y": "Reach"},
                    "items": [{"label": f"Bet {index}", "x": 0.15 * index,
                               "y": 0.8 - 0.12 * index}
                              for index in range(1, 7)]}},
        {"role": "pillars", "title": "The plan stands on four pillars",
         "notes": NOTES,
         "pillars": [
             {"heading": f"Pillar {index}",
              "bullets": [f"Pillar {index} line {line}" for line in range(1, 4)]}
             for index in range(1, 5)
         ]},
        {"role": "closing", "asks": ["Approve the plan", "Fund pillar two",
                                     "Review in January"]},
    ],
}


def _acquire_lock() -> None:
    """Take the render lock, waiting while another worktree holds it."""
    while True:
        try:
            LOCK.parent.mkdir(parents=True, exist_ok=True)
            handle = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(handle, f"{WORKTREE} {time.strftime('%Y-%m-%dT%H:%M:%S')}".encode())
            os.close(handle)
            return
        except FileExistsError:
            age = time.time() - LOCK.stat().st_mtime
            if age > 30 * 60:
                LOCK.unlink(missing_ok=True)  # stale: older than half an hour
                continue
            print(f"render lock held by another run ({age:.0f}s old); waiting 30s",
                  flush=True)
            time.sleep(30)


def _release_lock() -> None:
    LOCK.unlink(missing_ok=True)


def _pack(root: Path) -> TemplatePack:
    """A synthetic Executive review pack: builder shells plus both recipes."""
    pack_dir = root / "executive"
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / "shells").mkdir(exist_ok=True)
    (pack_dir / "recipes").mkdir(exist_ok=True)
    recipes = []
    for face in ("dark", "light"):
        (pack_dir / "shells" / f"executive-{face}.pptx").write_bytes(
            build_executive_shell(variant=face))
        # One recipe per variant: its table rules carry that variant's
        # palette, so header fills and cell inks match the shell written.
        recipe = {**executive_recipe(face), "id": f"executive-{face}",
                  "name": f"Executive review ({face})"}
        (pack_dir / "recipes" / f"executive-{face}.json").write_text(
            json.dumps(recipe), encoding="utf-8")
        recipes.append(f"recipes/executive-{face}.json")
    manifest = {
        "id": "presentation-executive",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "executive",
                "name": "Executive review",
                "variants": {"dark": "shells/executive-dark.pptx",
                             "light": "shells/executive-light.pptx"},
                "recipes": recipes,
            }],
            "tools": [
                {"name": "presentation_create"},
                {"name": "presentation_inspect"},
                {"name": "presentation_render"},
            ],
        },
    }
    (pack_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return TemplatePack(
        id="executive", name="Executive review", version="0.1.0", digest="",
        root=pack_dir,
        variants={"dark": "shells/executive-dark.pptx",
                  "light": "shells/executive-light.pptx"},
        recipes=recipes, thumbs={}, source="test",
    )


def main() -> int:
    """Create, inspect and render the specimen for both variants, serially."""
    _acquire_lock()
    try:
        for image in ("POWERPNT.EXE", "soffice.bin", "soffice.exe"):
            subprocess.run(["taskkill", "/F", "/IM", image],
                           capture_output=True, check=False)
        os.environ["PATH"] = str(LIBREOFFICE_DIR) + os.pathsep + str(PDFTOPPM_DIR) \
            + os.pathsep + os.environ["PATH"]
        desk = Path(tempfile.mkdtemp(prefix="agentdesk-templates-"))
        os.environ["AGENTDESK_TEMPLATES"] = str(desk)
        root = HERE / "specimen"
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(exist_ok=True)
        pack = _pack(desk)
        for variant in ("dark", "light"):
            created = run_tool(
                "presentation_create",
                {"outline": OUTLINE, "template": "executive",
                 "recipe": f"executive-{variant}", "variant": variant},
                root, packs=[pack],
            )
            folder = root / created["file"].split("/")[0]
            folder.rename(root / variant)
            seen = run_tool("presentation_inspect", {"file": f"{variant}/deck.pptx"},
                            root, packs=[pack])
            rendered = run_tool("presentation_render", {"file": f"{variant}/deck.pptx"},
                                root, packs=[pack])
            print(json.dumps({
                "variant": variant,
                "deck": str((root / variant / "deck.pptx").resolve()),
                "bytes": seen["bytes"],
                "slides": len(seen["slides"]),
                "inspect_ok": seen["ok"],
                "problems": seen["problems"],
                "slide_texts": [row["texts"] for row in seen["slides"]],
                "renderer": rendered["renderer"],
                "images": rendered["images"],
            }, indent=2), flush=True)
            libre = render_deck(root / variant / "deck.pptx",
                                root / variant / "preview-libreoffice",
                                runner=subprocess.run)
            print(json.dumps({
                "variant": variant, "renderer": "libreoffice",
                "renderer_used": libre["renderer"],
                "pdf": str((root / libre["pdf"]).resolve()) if libre["pdf"] else "",
                "images": [str((root / item).resolve()) for item in libre["images"]],
                "note": libre["note"],
            }, indent=2), flush=True)
    finally:
        _release_lock()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
