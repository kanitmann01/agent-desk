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
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from nexuusbot.presentations.ooxml import (
    WORKING_PALETTE,
    WORKING_TYPE_SCALE,
    build_working_shell,
)
from nexuusbot.presentations.packs import TemplatePack
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.tools import run_tool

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
    """One recipe using all fourteen roles, with this variant's palette."""
    palette = WORKING_PALETTE[variant]
    exhibit = {"region": [0.7, 2.15, 11.93, 4.3], "ink": palette["text"],
               "muted": palette["muted"], "accent": palette["accent"]}
    matrix = {"field": [1.35, 2.35, 9.9, 3.85], "ink": palette["text"],
              "muted": palette["muted"], "accent": palette["accent"]}
    grid = {"region": [0.7, 2.15, 11.93, 4.3], "headerFill": palette["accent"],
            "headerInk": palette["background"], "cellInk": palette["text"],
            "headerPt": WORKING_TYPE_SCALE["table_header"],
            "cellPt": WORKING_TYPE_SCALE["table_cell"]}
    return {
        "id": f"working-tracer-{variant}",
        "name": f"Working tracer ({variant})",
        "sections": [],
        "slides": [
            {"role": "title", "layout": "Title Slide", "slots": {"title": {"maxChars": 60}}},
            {"role": "agenda", "layout": "Agenda"},
            {"role": "section", "layout": "Section"},
            {"role": "bullets", "layout": "Bullets"},
            {"role": "columns", "layout": "Columns", "slots": {"columns": dict(exhibit)}},
            {"role": "comparison", "layout": "Comparison", "slots": {"comparison": dict(grid)}},
            {"role": "table", "layout": "Table", "slots": {"table": dict(grid)}},
            {"role": "metrics", "layout": "Metrics", "slots": {"metrics": dict(exhibit)}},
            {"role": "bars", "layout": "Bars", "slots": {"bars": dict(exhibit)}},
            {"role": "timeline", "layout": "Timeline", "slots": {"timeline": dict(exhibit)}},
            {"role": "matrix", "layout": "Matrix", "slots": {"matrix": dict(matrix)}},
            {"role": "steps", "layout": "Steps", "slots": {"steps": dict(exhibit)}},
            {"role": "pillars", "layout": "Pillars", "slots": {"pillars": dict(exhibit)}},
            {"role": "closing", "layout": "Closing", "fixed": True},
        ],
    }


def _outline() -> dict:
    """Every role at its spec cap: the specimen the verdict pass reads."""
    return {
        "title": "Working session specimen",
        "slides": [
            {"role": "title", "title": "The analysis, end to end",
             "subtitle": "Everything the team looks at together"},
            {"role": "agenda", "title": "Where we are going",
             "bullets": ["Context", "Findings", "Options", "Trade-offs",
                         "Decision", "Owners", "Risks", "Next steps"],
             "notes": "Sources: none supplied for this specimen."},
            {"role": "section", "title": "The findings"},
            {"role": "bullets", "title": "What the data says",
             "bullets": ["Volume is up a fifth", "Churn holds under two percent",
                         "Support waits shorten", "Costs track the plan"],
             "notes": "Sources: none supplied for this specimen."},
            {"role": "columns", "title": "Three streams side by side",
             "columns": [
                 {"heading": "Demand", "points": ["Volume up", "Mix shifts", "Seasonality flat", "Pipeline fills"]},
                 {"heading": "Delivery", "points": ["Cycle time down", "Quality steady", "Backlog clears", "Hiring lands"]},
                 {"heading": "Cost", "points": ["Unit cost holds", "Cloud spend trims", "Licences fold", "Plan tracks"]},
             ],
             "notes": "Sources: none supplied for this specimen."},
            {"role": "comparison", "title": "Build, buy or partner",
             "comparison": {
                 "header": ["Criterion", "Build", "Buy", "Partner"],
                 "rows": [
                     ["Cost", "high", "medium", "low"],
                     ["Speed", "slow", "fast", "medium"],
                     ["Control", "full", "limited", "shared"],
                     ["Risk", "medium", "low", "medium"],
                     ["Fit", "exact", "close", "close"],
                 ],
             },
             "notes": "Sources: none supplied for this specimen."},
            {"role": "table", "title": "The quarter by measure",
             "table": {
                 "header": ["Measure", "This quarter", "Target", "Change", "Owner"],
                 "rows": [
                     ["Revenue", "4.2M", "4.0M", "+5.0%", "Sales"],
                     ["Gross margin", "61%", "58%", "+3.0 pts", "Finance"],
                     ["Churn", "1.8%", "2.0%", "-0.2 pts", "Success"],
                     ["Runway", "19 months", "18 months", "+1 month", "Finance"],
                     ["Cycle time", "9 days", "10 days", "-1 day", "Delivery"],
                     ["CSAT", "4.4", "4.3", "+0.1", "Support"],
                 ],
             },
             "notes": "Sources: none supplied for this specimen."},
            {"role": "metrics", "title": "The quarter in four figures",
             "metrics": [
                 {"label": "Revenue", "value": "4.2", "unit": "M", "change": "+5.0% vs target"},
                 {"label": "Gross margin", "value": "61", "unit": "%", "change": "+3.0 pts"},
                 {"label": "Churn", "value": "1.8", "unit": "%", "change": "-0.2 pts"},
                 {"label": "Runway", "value": "19", "unit": "months", "change": "+1 month"},
             ],
             "notes": "Sources: none supplied for this specimen."},
            {"role": "bars", "title": "Volume by month",
             "bars": {"measure": "Orders by month",
                      "values": [{"label": "Apr", "value": 31}, {"label": "May", "value": 34},
                                 {"label": "Jun", "value": 38}, {"label": "Jul", "value": 41},
                                 {"label": "Aug", "value": 39}, {"label": "Sep", "value": 44},
                                 {"label": "Oct", "value": 47}, {"label": "Nov", "value": 52}]},
             "notes": "Sources: none supplied for this specimen."},
            {"role": "timeline", "title": "The plan to March",
             "timeline": {"milestones": [
                 {"date": "Dec", "text": "Spec frozen"},
                 {"date": "Jan", "text": "Pilot live"},
                 {"date": "Feb", "text": "Rollout"},
                 {"date": "Mar", "text": "Review"},
                 {"date": "Apr", "text": "Handover"},
                 {"date": "May", "text": "Retire old"},
             ]},
             "notes": "Sources: none supplied for this specimen."},
            {"role": "matrix", "title": "Where the work sits",
             "matrix": {"items": [
                 {"label": "Quick wins", "x": 0.18, "y": 0.82},
                 {"label": "Big bets", "x": 0.78, "y": 0.8},
                 {"label": "Fill-ins", "x": 0.2, "y": 0.22},
                 {"label": "Question marks", "x": 0.8, "y": 0.2},
                 {"label": "Core", "x": 0.5, "y": 0.55},
                 {"label": "Watch", "x": 0.55, "y": 0.14},
             ]},
             "notes": "Sources: none supplied for this specimen."},
            {"role": "steps", "title": "How a change ships",
             "steps": ["Draft", "Review", "Sign", "Pilot", "Roll", "Retire"],
             "notes": "Sources: none supplied for this specimen."},
            {"role": "pillars", "title": "The plan stands on four pillars",
             "pillars": [
                 {"heading": "Demand", "lines": ["Feed the pipeline", "Keep the mix", "Price with care"]},
                 {"heading": "Delivery", "lines": ["Shorten the cycle", "Hold the quality", "Land the hiring"]},
                 {"heading": "Cost", "lines": ["Trim the cloud bill", "Fold the licences", "Track the plan"]},
                 {"heading": "People", "lines": ["Staff the pilot", "Share the on-call", "Grow the leads"]},
             ],
             "notes": "Sources: none supplied for this specimen."},
            {"role": "closing"},
        ],
    }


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
