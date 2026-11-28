"""Build the three-slide Executive review specimen deck, both variants.

Ticket 031-2 (issue #338), acceptance criterion 5. The deck comes from a
hand-written outline through the real tool surface (``presentation_create``,
``presentation_inspect``, ``presentation_render``): the Executive review
shells built by the layout-table builder, a synthetic pack directory
isolated under a temp folder (no registry change; the plugin itself ships
in ticket 031-7), and no model call.

Run from the repository root, with no other PowerPoint instance running
(two COM automations that overlap leave a lingering POWERPNT.EXE whose
next Open fails with a bogus 0x80070002/0x80004005; see EVIDENCE.md):

    python -I docs/evidence/2026-11-28-presentation-templates/specimen.py

Prints one JSON block per step; the transcript is saved next to this
script as specimen-transcript.txt. Decks land in specimen/<variant>/deck.pptx
with the rendered PDF and PNGs in specimen/<variant>/preview/.
"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from nexuusbot.presentations.ooxml import (
    EXECUTIVE_PALETTE,
    EXECUTIVE_TYPE_SCALE,
    build_executive_shell,
)
from nexuusbot.presentations.packs import TemplatePack
from nexuusbot.presentations.tools import run_tool

OUTLINE = {
    "title": "Q3 in one table",
    "slides": [
        {"role": "title", "title": "Q3 landed above plan"},
        {
            "role": "table",
            "title": "The quarter against its targets",
            "table": {
                "header": ["Measure", "This quarter", "Target", "Change"],
                "rows": [
                    ["Revenue", "4.2M", "4.0M", "+5.0%"],
                    ["Gross margin", "61%", "58%", "+3.0 pts"],
                    ["Churn", "1.8%", "2.0%", "-0.2 pts"],
                    ["Cash runway", "19 months", "18 months", "+1 month"],
                ],
            },
            "notes": "Sources: none supplied for this specimen.",
        },
        {"role": "closing"},
    ],
}


def _pack(variant: str, root: Path) -> TemplatePack:
    """A synthetic Executive review pack: builder shells plus one recipe."""
    pack_dir = root / "executive"
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / "shells").mkdir(exist_ok=True)
    (pack_dir / "recipes").mkdir(exist_ok=True)
    for face in ("dark", "light"):
        (pack_dir / "shells" / f"executive-{face}.pptx").write_bytes(
            build_executive_shell(variant=face))
    # One recipe per variant: the table rule carries that variant's palette,
    # so the header fill and cell inks always match the shell being written.
    recipes = []
    for face in ("dark", "light"):
        palette = EXECUTIVE_PALETTE[face]
        recipe = {
            "id": f"executive-tracer-{face}",
            "name": f"Executive tracer ({face})",
            "sections": [],
            "slides": [
                {"role": "title", "layout": "Title Slide",
                 "slots": {"title": {"maxChars": 60}}},
                {"role": "table", "layout": "Table", "slots": {
                    "title": {"maxChars": 60},
                    "table": {"region": [0.9, 1.7, 11.5, 4.6],
                              "headerFill": palette["accent"],
                              "headerInk": palette["background"],
                              "cellInk": palette["text"],
                              "headerPt": EXECUTIVE_TYPE_SCALE["table_header"],
                              "cellPt": EXECUTIVE_TYPE_SCALE["table_cell"]}}},
                {"role": "closing", "layout": "Closing", "fixed": True},
            ],
        }
        (pack_dir / "recipes" / f"executive-tracer-{face}.json").write_text(
            json.dumps(recipe), encoding="utf-8")
        recipes.append(f"recipes/executive-tracer-{face}.json")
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
    """Create, inspect and render the specimen for both variants."""
    desk = Path(tempfile.mkdtemp(prefix="agentdesk-templates-"))
    os.environ["AGENTDESK_TEMPLATES"] = str(desk)
    root = HERE / "specimen"
    shutil.rmtree(root, ignore_errors=True)
    pack = _pack("dark", desk)
    for variant in ("dark", "light"):
        created = run_tool(
            "presentation_create",
            {"outline": OUTLINE, "template": "executive",
             "recipe": f"executive-tracer-{variant}", "variant": variant},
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
            "inspect_ok": seen["ok"],
            "problems": seen["problems"],
            "slide_texts": [row["texts"] for row in seen["slides"]],
            "renderer": rendered["renderer"],
            "pdf": str((root / rendered["pdf"]).resolve()) if rendered["pdf"] else "",
            "images": [str((root / item).resolve()) for item in rendered["images"]],
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
