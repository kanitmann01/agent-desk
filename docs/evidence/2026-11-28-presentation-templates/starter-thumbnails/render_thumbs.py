"""Render the starter picker thumbnails from a real briefing deck.

The deck is built model-free through the host tool surface with the starter's
briefing recipe. Slide 3, the first content slide, is rendered for each variant
and downscaled to 320 by 180. The full-size renders are committed beside this
script so the thumbnail freshness test can regenerate the exact bytes.

Run from the repository root with no other renderer walk running:

    python -I docs/evidence/2026-11-28-presentation-templates/starter-thumbnails/render_thumbs.py

The script takes D:/20-projects/Personal Agents/.scratch/render.lock and uses a
fresh temporary data folder. It needs PowerPoint or LibreOffice plus pdftoppm.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from nexuusbot.presentations.packs import load_packs  # noqa: E402
from nexuusbot.presentations.thumbs import thumbnail_from_render  # noqa: E402
from nexuusbot.presentations.tools import run_tool  # noqa: E402

LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
LOCK_NAME = ".worktrees/031-7-pack-ships"
LOCK_MAX_AGE = timedelta(minutes=30)
THUMBS = REPO / "registry" / "plugins" / "presentation-starter" / "thumbs"
RENDERS = HERE / "renders"
BRIEF = "The Q3 business review"


def acquire_lock() -> None:
    """Take the shared renderer lock, waiting out another worktree."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    while LOCK.is_file():
        age = datetime.now() - datetime.fromtimestamp(LOCK.stat().st_mtime)
        if age >= LOCK_MAX_AGE:
            print(f"render lock is stale ({age}); taking it over", flush=True)
            break
        holder = LOCK.read_text(encoding="utf-8").strip()
        print(f"render lock held by {holder}; waiting 30 seconds", flush=True)
        time.sleep(30)
    LOCK.write_text(
        f"{LOCK_NAME} {datetime.now().isoformat(timespec='seconds')}",
        encoding="utf-8",
    )


def release_lock() -> None:
    """Release the shared renderer lock."""
    try:
        LOCK.unlink(missing_ok=True)
    except OSError as exc:
        print(f"could not remove render lock: {exc}", file=sys.stderr)


def _slide_number(path: str) -> int:
    """The one-based page number in a rendered slide filename."""
    match = re.search(r"slide-(\d+)\.png$", Path(path).name)
    if match is None:
        raise ValueError(f"not a rendered slide path: {path}")
    return int(match.group(1))


def main() -> int:
    """Build, render and write both starter thumbnails, then print their pins."""
    tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-starter-thumbs-"))
    templates = tmp_root / "templates"
    templates.mkdir()
    os.environ["AGENTDESK_DATA"] = str(tmp_root / "data")
    os.environ["AGENTDESK_TEMPLATES"] = str(templates)
    os.environ["AGENTDESK_LLM_BASE"] = ""
    os.environ["AGENTDESK_LLM_KEY"] = ""
    os.environ["AGENTDESK_LLM_MODEL"] = ""
    root = tmp_root / "decks"
    packs = load_packs(REPO / "registry", templates)
    results = []
    acquire_lock()
    try:
        outlined = run_tool(
            "presentation_outline",
            {"brief": BRIEF, "template": "starter", "recipe": "briefing"},
            root, packs=packs,
        )
        assert outlined["outline"]["slides"][2]["role"] == "content"
        for variant in ("dark", "light"):
            created = run_tool(
                "presentation_create",
                {"outline": outlined["outline"], "template": "starter",
                 "recipe": "briefing", "variant": variant, "render": False},
                root, packs=packs,
            )
            inspected = run_tool(
                "presentation_inspect", {"file": created["file"]}, root, packs=packs)
            assert inspected["ok"], inspected["problems"]
            rendered = run_tool(
                "presentation_render", {"file": created["file"]}, root, packs=packs)
            if rendered["renderer"] == "none" or not rendered["images"]:
                raise SystemExit(f"the {variant} render produced no slides: {rendered}")
            source_rel = next(
                item for item in rendered["images"] if _slide_number(item) == 3)
            source = (root / source_rel).read_bytes()
            source_width, source_height = struct.unpack(">II", source[16:24])
            render_path = RENDERS / f"{variant}.png"
            render_path.write_bytes(source)
            thumb = thumbnail_from_render(source)
            thumb_path = THUMBS / f"{variant}.png"
            thumb_path.write_bytes(thumb)
            deck = root / created["file"]
            results.append({
                "variant": variant,
                "recipe": "briefing",
                "content_slide": 3,
                "renderer": rendered["renderer"],
                "render": str(render_path.relative_to(REPO)),
                "render_size": [source_width, source_height],
                "thumb": str(thumb_path.relative_to(REPO)),
                "thumb_size": [320, 180],
                "thumb_sha256": hashlib.sha256(thumb).hexdigest(),
                "deck_sha256": hashlib.sha256(deck.read_bytes()).hexdigest(),
            })
    finally:
        release_lock()
        shutil.rmtree(tmp_root, ignore_errors=True)
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
