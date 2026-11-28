"""Regenerate the Working session thumbnails: one command, both variants.

Ticket 031-4 (issue #340), acceptance criterion 6. Each thumbnail is a
render of a real content slide (the `steps` exhibit, one slide per
variant) at 320 by 180: the deck is written through the real writer,
rendered through the pipeline's renderer (PowerPoint COM on this
machine), and the page is rasterized at the committed size with
pdftoppm. The committed files live in thumbs/ beside this script, and
tests/test_presentation_working pins them by sha256.

Run from the repository root, with no other PowerPoint instance running
(two COM automations that overlap leave a lingering POWERPNT.EXE whose
next Open fails; see the parent evidence pack). The command takes the
renderer lock at D:/20-projects/Personal Agents/.scratch/render.lock
and honours one held by another worktree:

    python -I docs/evidence/2026-11-28-presentation-templates/working-session/thumbs.py

Prints the sha256 of each written thumbnail; paste the values into
test_the_working_thumbnails_are_pinned_320_by_180_renders.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from nexuusbot.presentations.ooxml import (
    WORKING_PALETTE,
    WORKING_TYPE_SCALE,
    build_working_shell,
)
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.writer import package_problems, write_deck

LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
LOCK_NAME = ".worktrees/031-4-working"
LOCK_MAX_AGE = timedelta(minutes=30)
THUMBS = HERE / "thumbs"


def acquire_lock() -> None:
    """Take the renderer lock, waiting out a lock another worktree holds."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    while LOCK.is_file():
        age = datetime.now() - datetime.fromtimestamp(LOCK.stat().st_mtime)
        if age >= LOCK_MAX_AGE:
            print(f"lock is stale ({age}), taking it over", flush=True)
            break
        print(f"render lock held by {LOCK.read_text(encoding='utf-8').strip()}; "
              f"waiting 30s (age {age})", flush=True)
        time.sleep(30)
    LOCK.write_text(f"{LOCK_NAME} {datetime.now().isoformat(timespec='seconds')}",
                    encoding="utf-8")
    clear_stray_powerpoint()


def clear_stray_powerpoint() -> None:
    """End a lingering POWERPNT automation instance before the render.

    Two COM automations that overlap leave a lingering POWERPNT.EXE whose
    next Open fails with a bogus error, even for files that open fine
    once the state clears (see the parent evidence pack). Under the lock
    no other automation is rendering, so a stray instance at this moment
    is that hazard. The product never does this: render.py stays honest.
    """
    listing = subprocess.run(["tasklist", "/FI", "IMAGENAME eq POWERPNT.EXE"],
                             capture_output=True, text=True, check=False)
    if "POWERPNT.EXE" in (listing.stdout or ""):
        print("ending a stray POWERPNT automation instance before rendering", flush=True)
        subprocess.run(["taskkill", "/F", "/IM", "POWERPNT.EXE"],
                       capture_output=True, check=False)
        time.sleep(3)


def release_lock() -> None:
    """Hand the renderer lock back."""
    try:
        LOCK.unlink(missing_ok=True)
    except OSError as exc:
        print(f"could not remove the render lock: {exc}", flush=True)


def _recipe(variant: str) -> dict:
    """The steps rule for one variant: region and that variant's palette."""
    palette = WORKING_PALETTE[variant]
    return {
        "id": "working-tracer",
        "sections": [],
        "slides": [{
            "role": "steps", "layout": "Steps",
            "slots": {"steps": {"region": [0.7, 2.15, 11.93, 4.3],
                                "ink": palette["text"], "muted": palette["muted"],
                                "accent": palette["accent"]}},
        }],
    }


def _outline() -> dict:
    """One real steps slide: the six moves of the specimen deck."""
    return {
        "title": "How a change ships",
        "slides": [{"role": "steps", "title": "How a change ships",
                    "steps": ["Draft", "Review", "Sign", "Pilot", "Roll", "Retire"],
                    "notes": "Sources: none supplied for this specimen."}],
    }


def main() -> int:
    """Write, render and rasterize both thumbnails, then print their hashes."""
    desk = Path(tempfile.mkdtemp(prefix="agentdesk-working-thumbs-"))
    os.environ["AGENTDESK_TEMPLATES"] = str(desk)  # isolated desk, never the real one
    results = {}
    acquire_lock()
    try:
        for variant in ("dark", "light"):
            blob = write_deck(build_working_shell(variant=variant),
                              _recipe(variant), _outline())
            problems = package_problems(blob)
            if problems:
                raise SystemExit(f"the {variant} deck did not validate: {problems}")
            folder = desk / variant
            folder.mkdir(parents=True, exist_ok=True)
            deck = folder / "deck.pptx"
            deck.write_bytes(blob)
            # each variant renders into its own folder: one shared folder
            # would leave the first variant's PDF and page images in place
            # and the second leg would re-report them as its own
            rendered = render_deck(deck, folder / "preview")
            if not rendered["pdf"]:
                raise SystemExit(f"the {variant} render produced no PDF: {rendered}")
            pdf = (folder / "preview" / Path(rendered["pdf"]).name)
            results[variant] = {
                "renderer": rendered["renderer"],
                "deck": str(deck),
                "pdf": str(pdf),
            }
            pdftoppm = shutil.which("pdftoppm")
            if pdftoppm is None:
                raise SystemExit("pdftoppm is not installed; cannot rasterize")
            out_prefix = desk / f"thumb-{variant}"
            subprocess.run(
                [pdftoppm, "-png", "-scale-to-x", "320", "-scale-to-y", "180",
                 str(pdf), str(out_prefix)],
                timeout=60, check=True, capture_output=True,
            )
            pages = sorted(desk.glob(f"thumb-{variant}-*.png"))
            if len(pages) != 1:
                raise SystemExit(f"expected one page, got {[p.name for p in pages]}")
            target = THUMBS / f"working-{variant}.png"
            shutil.copyfile(pages[0], target)
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            results[variant]["thumb"] = str(target)
            results[variant]["sha256"] = digest
    finally:
        release_lock()
        shutil.rmtree(desk, ignore_errors=True)
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
