"""Build, inspect and render the fourteen-role Minimal specimen deck.

Ticket 031-5 (issue #341), acceptance criterion 4. The deck carries one
slide per role, every role at the cap the spec gives it (eight agenda
items, five bullets, three columns of four points, five criteria against
three options, a six-row table, four figures, one big number, eight bars,
six milestones, six matrix items, one quote with its attribution, three
asks). It comes from a hand-written outline through the real tool surface
(``presentation_create``, ``presentation_inspect``, ``presentation_render``):
the Minimal shells built by the layout-table builder, a synthetic pack
directory isolated under a temp folder (no registry change; the plugin
itself ships in ticket 031-7), and no model call. Each variant's deck is
rendered twice: through PowerPoint COM (the pipeline's own choice) and
through LibreOffice entered via the runner seam. 14 slides x 2 variants
x 2 renderers = 56 images.

Run from the repository root. The script takes the render lock in
`D:/20-projects/Personal Agents/.scratch/render.lock` (spec 031
coordination rule: COM automations must not overlap), kills stray POWERPNT
processes first, and runs every render serially:

    python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/specimen.py \
      | tee docs/evidence/2026-11-28-presentation-templates/031-5-minimal/specimen-transcript.txt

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
WORKTREE = "031-5-minimal"

from nexuusbot.presentations.ooxml import build_minimal_shell, minimal_recipe
from nexuusbot.presentations.packs import TemplatePack
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.tools import run_tool

NOTES = "Sources: none supplied for this specimen."

# One slide per role, every role at its cap from the spec.
OUTLINE = {
    "title": "Say one thing well",
    "slides": [
        {"role": "title", "title": "Say one thing well",
         "subtitle": "A talk in three sections, no more"},
        {"role": "agenda", "title": "Where the talk goes",
         "notes": NOTES,
         "bullets": [f"Point {index} of the talk" for index in range(1, 9)]},
        {"role": "section", "title": "Where the quarter landed"},
        {"role": "bullets", "title": "Three conclusions carry the talk",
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
        {"role": "quote", "title": "What the room said",
         "notes": NOTES,
         "quote": {"quote": "The desk turned a one-line brief into the talk we gave.",
                   "attribution": "A manager, after the first walk"}},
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
    """A synthetic Minimal pack: builder shells plus both recipes."""
    pack_dir = root / "minimal"
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / "shells").mkdir(exist_ok=True)
    (pack_dir / "recipes").mkdir(exist_ok=True)
    recipes = []
    for face in ("dark", "light"):
        (pack_dir / "shells" / f"minimal-{face}.pptx").write_bytes(
            build_minimal_shell(variant=face))
        # One recipe per variant: its table rules carry that variant's
        # palette, so header fills and cell inks match the shell written.
        recipe = {**minimal_recipe(face), "id": f"minimal-{face}",
                  "name": f"Minimal ({face})"}
        (pack_dir / "recipes" / f"minimal-{face}.json").write_text(
            json.dumps(recipe), encoding="utf-8")
        recipes.append(f"recipes/minimal-{face}.json")
    manifest = {
        "id": "presentation-minimal",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "minimal",
                "name": "Minimal",
                "variants": {"dark": "shells/minimal-dark.pptx",
                             "light": "shells/minimal-light.pptx"},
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
        id="minimal", name="Minimal", version="0.1.0", digest="",
        root=pack_dir,
        variants={"dark": "shells/minimal-dark.pptx",
                  "light": "shells/minimal-light.pptx"},
        recipes=recipes, thumbs={}, source="test",
    )


def main() -> int:
    """Create, inspect and render the specimen for both variants, serially."""
    _acquire_lock()
    try:
        subprocess.run(["taskkill", "/F", "/IM", "POWERPNT.EXE"],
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
                {"outline": OUTLINE, "template": "minimal",
                 "recipe": f"minimal-{variant}", "variant": variant},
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
