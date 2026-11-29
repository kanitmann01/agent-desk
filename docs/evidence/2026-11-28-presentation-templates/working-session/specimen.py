"""Build, inspect and render the Working session specimen: one slide per role.

Ticket 031-4 (issue #340), acceptance criterion 4. The deck carries
fourteen slides, one per role, every role at its spec cap. It is created
from a hand-written outline through the real tool surface
(``presentation_create``, ``presentation_inspect``, ``presentation_render``):
the Working session shells built by the layout-table builder, a synthetic
pack directory isolated under a temp folder (no registry change; the
plugin itself ships in ticket 031-7), and no model call. After the
pipeline render (PowerPoint COM on this machine), the same decks are
rendered again through LibreOffice via the renderer's runner seam, so
both renderers' images land under specimen/<variant>/ for the 56-image
verdict pass (check_working_images.py).

Run from the repository root, with no other PowerPoint instance running
(two COM automations that overlap leave a lingering POWERPNT.EXE whose
next Open fails; see the parent evidence pack). The script takes the
renderer lock at D:/20-projects/Personal Agents/.scratch/render.lock and
honours one held by another worktree:

    python -I docs/evidence/2026-11-28-presentation-templates/working-session/specimen.py

Prints one JSON block per step; the transcript is saved next to this
script as specimen-transcript.txt. Decks land in specimen/<variant>/deck.pptx
with the PowerPoint render in preview/ and the LibreOffice render in
preview-libreoffice/.
"""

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
for folder in (REPO / "src", REPO / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from nexuusbot.presentations.ooxml import (
    WORKING_PALETTE,
    build_working_shell,
    working_recipe,
)
from nexuusbot.presentations.packs import TemplatePack
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.tools import run_tool
from test_presentation_working import _working_outline

LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
LOCK_NAME = ".worktrees/031-4-working"
LOCK_MAX_AGE = timedelta(minutes=30)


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
    """End lingering renderer automation instances before the render.

    Two COM automations that overlap leave a lingering POWERPNT.EXE whose
    next Open fails with a bogus error, and this week's second hazard: a
    lingering soffice.bin makes every soffice launcher die with
    0xC0000409 until it exits, even for decks that convert fine once the
    state clears (both found on this machine, recorded in the evidence).
    Under the lock no other automation is rendering, so strays at this
    moment are exactly that hazard. The product never does this:
    render.py stays honest.
    """
    for image in ("POWERPNT.EXE", "soffice.bin", "soffice.exe"):
        listing = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}"],
                                 capture_output=True, text=True, check=False)
        if image in (listing.stdout or ""):
            print(f"ending a stray {image} instance before rendering", flush=True)
            subprocess.run(["taskkill", "/F", "/IM", image],
                           capture_output=True, check=False)
            time.sleep(3)


def release_lock() -> None:
    """Hand the renderer lock back."""
    try:
        LOCK.unlink(missing_ok=True)
    except OSError as exc:
        print(f"could not remove the render lock: {exc}", flush=True)


def _recipe(variant: str) -> dict:
    """The shared Working recipe, named for this variant's pack entry."""
    recipe = working_recipe(variant)
    recipe["id"] = f"working-tracer-{variant}"
    return recipe


def _outline() -> dict:
    """The canonical fourteen-role specimen, every role at its cap."""
    return _working_outline()


def _libreoffice_runner(argv, timeout):
    """The runner seam for the LibreOffice leg, with three machine facts.

    Recorded on this machine, 2026-11-28: a shell without the LibreOffice
    program folder on PATH resolves no binary at all; soffice.COM, which
    ``shutil.which`` prefers, dies with 0xC0000409 under captured
    output, and so does this soffice build when its UserInstallation
    profile sits on the long, space-bearing worktree path; and a stray
    soffice.bin from another automation poisons every launcher until it
    exits. So the runner names soffice.exe by path and keeps the
    profile in a fresh, short, space-free temp folder, which converts
    the same deck in seconds. render.py stays untouched: the seam exists
    so a script can drive the renderer it names.
    """
    argv = list(argv)
    if not str(argv[0]).lower().endswith(".exe"):
        argv[0] = r"C:\Program Files\LibreOffice\program\soffice.exe"
    profile = Path(tempfile.mkdtemp(prefix="lo-profile-"))
    for index, piece in enumerate(argv):
        if piece.startswith("-env:UserInstallation="):
            argv[index] = f"-env:UserInstallation={profile.as_uri()}"
    try:
        return subprocess.run(argv, timeout=timeout, check=False, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def _pack(desk: Path) -> TemplatePack:
    """A synthetic Working session pack: builder shells plus one recipe per variant."""
    pack_dir = desk / "working"
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / "shells").mkdir(exist_ok=True)
    (pack_dir / "recipes").mkdir(exist_ok=True)
    recipes = []
    for variant in ("dark", "light"):
        (pack_dir / "shells" / f"working-{variant}.pptx").write_bytes(
            build_working_shell(variant=variant))
        (pack_dir / "recipes" / f"working-tracer-{variant}.json").write_text(
            json.dumps(_recipe(variant)), encoding="utf-8")
        recipes.append(f"recipes/working-tracer-{variant}.json")
    manifest = {
        "id": "presentation-working",
        "version": "0.1.0",
        "contributes": {
            "presentationTemplates": [{
                "id": "working",
                "name": "Working session",
                "variants": {"dark": "shells/working-dark.pptx",
                             "light": "shells/working-light.pptx"},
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
        id="working", name="Working session", version="0.1.0", digest="",
        root=pack_dir,
        variants={"dark": "shells/working-dark.pptx", "light": "shells/working-light.pptx"},
        recipes=recipes, thumbs={}, source="test",
    )


def main() -> int:
    """Create, inspect and render the specimen for both variants and renderers."""
    desk = Path(tempfile.mkdtemp(prefix="agentdesk-templates-"))
    os.environ["AGENTDESK_TEMPLATES"] = str(desk)  # isolated desk, never the real one
    root = HERE / "specimen"
    shutil.rmtree(root, ignore_errors=True)
    pack = _pack(desk)
    transcript_lines = []
    acquire_lock()
    try:
        for variant in ("dark", "light"):
            created = run_tool(
                "presentation_create",
                {"outline": _outline(), "template": "working",
                 "recipe": f"working-tracer-{variant}", "variant": variant},
                root, packs=[pack],
            )
            folder = root / created["file"].split("/")[0]
            folder.rename(root / variant)
            seen = run_tool("presentation_inspect", {"file": f"{variant}/deck.pptx"},
                            root, packs=[pack])
            rendered = run_tool("presentation_render", {"file": f"{variant}/deck.pptx"},
                                root, packs=[pack])
            # the LibreOffice leg enters render_deck through its runner seam,
            # the plain subprocess the parent evidence used
            lo = render_deck(root / variant / "deck.pptx",
                             root / variant / "preview-libreoffice",
                             runner=_libreoffice_runner)
            block = {
                "variant": variant,
                "deck": str((root / variant / "deck.pptx").resolve()),
                "bytes": seen["bytes"],
                "inspect_ok": seen["ok"],
                "problems": seen["problems"],
                "slide_count": len(seen["slides"]),
                "slide_texts": [row["texts"] for row in seen["slides"]],
                "renderer": rendered["renderer"],
                "powerpoint_images": rendered["images"],
                "libreoffice_renderer": lo["renderer"],
                "libreoffice_images": lo["images"],
                "libreoffice_note": lo["note"],
            }
            print(json.dumps(block, indent=2), flush=True)
            transcript_lines.append(json.dumps(block, indent=2))
    finally:
        release_lock()
    (HERE / "specimen-transcript.txt").write_text(
        "\n\n".join(transcript_lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
