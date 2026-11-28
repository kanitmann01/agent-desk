"""Prove the render pipeline on this machine: one tool-built deck, two renderers.

Ticket 031-2 (issue #338), acceptance criterion 1. The deck is written by
``presentation_create`` (the starter template, no model call), then rendered
once through PowerPoint (COM, the pipeline's own choice here) and once more
through LibreOffice (the same ``render_deck`` pipeline, entered through its
runner seam because this machine also has PowerPoint registered and the
pipeline picks PowerPoint first).

Run from the repository root with the repo's Python 3.14:

    AGENTDESK_TEMPLATES=$(mktemp -d) python -I \
      docs/evidence/2026-11-28-presentation-templates/render_proof.py

The script prints one JSON block per step with absolute output paths; the
transcript is saved next to this script as render-proof-transcript.txt.
It reads no desk data folder (the templates user dir is pointed at a fresh
temp folder) and touches no keychain.
"""

import json
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys_path = str(REPO / "src")
if sys_path not in __import__("sys").path:
    __import__("sys").path.insert(0, sys_path)

from nexuusbot.presentations.render import render_deck, which_renderer
from nexuusbot.presentations.tools import run_tool

LIBREOFFICE_DIR = Path("C:/Program Files/LibreOffice/program")


def _resolved(result: dict, out_dir: Path) -> dict:
    """Absolute paths for the transcript, plus the pipeline's own result."""
    shown = dict(result)
    shown["pdf_abs"] = str((out_dir.parent / result["pdf"]).resolve()) if result.get("pdf") else ""
    shown["images_abs"] = [
        str((out_dir.parent / item).resolve()) for item in result.get("images") or []
    ]
    return shown


def main() -> int:
    """Build one deck with the tool, render it through both renderers."""
    root = HERE / "render-proof"
    os.environ["AGENTDESK_TEMPLATES"] = tempfile.mkdtemp(prefix="agentdesk-templates-")
    created = run_tool(
        "presentation_create", {"brief": "the Q3 business review", "render": False}, root,
    )
    deck = (root / created["file"]).resolve()
    print(json.dumps({
        "step": "create", "deck": str(deck), "bytes": created["bytes"],
        "slides": created["slides"], "renderer_on_machine": which_renderer(),
    }, indent=2))

    powerpoint = render_deck(deck, root / "render-powerpoint")
    print(json.dumps({"step": "render-powerpoint",
                      **_resolved(powerpoint, root / "render-powerpoint")}, indent=2))

    os.environ["PATH"] = str(LIBREOFFICE_DIR) + os.pathsep + os.environ["PATH"]
    libreoffice = render_deck(deck, root / "render-libreoffice", runner=subprocess.run)
    print(json.dumps({"step": "render-libreoffice",
                      **_resolved(libreoffice, root / "render-libreoffice")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
