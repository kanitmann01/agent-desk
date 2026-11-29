"""One brief, four templates: the starter beside each new template.

Ticket 031-8 (issue #344), acceptance criterion 3. The same brief and the
same outline (title, section, bullets, closing, the roles the starter
and the new templates share) go through the real tool surface once per
template, in the dark variant, each with that template's own dark
recipe. Each deck is rendered through PowerPoint COM, and the four decks
are placed side by side.

The script takes the render lock in
`D:/20-projects/Personal Agents/.scratch/render.lock` (the spec 031
coordination rule: PowerPoint automations must not overlap).

    python docs/evidence/2026-11-28-presentation-templates/031-8-proof/before_after.py \
      | tee docs/evidence/2026-11-28-presentation-templates/031-8-proof/before-after-transcript.txt

Decks, renders and the contact panel land under
docs/evidence/2026-11-28-presentation-templates/031-8-proof/before-after/.
"""

from __future__ import annotations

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

from PIL import Image, ImageDraw, ImageFont

from nexuusbot.presentations.packs import load_packs
from nexuusbot.presentations.tools import run_tool

ROOT = HERE / "before-after"
LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
WORKTREE = "031-8-proof"
PDFTOPPM_DIR = Path("C:/Users/mannk/.zcode/preinstalled-tools/production/bin")

BRIEF = ("The quarter landed above plan: three conclusions, the decisions "
         "they force, and what happens next.")
OUTLINE = {
    "title": "The quarter landed above plan",
    "slides": [
        {"role": "title", "title": "The quarter landed above plan",
         "subtitle": "A briefing for the leadership team"},
        {"role": "section", "title": "Where the quarter landed"},
        {"role": "bullets", "title": "Three conclusions carry the quarter",
         "bullets": ["Revenue closed five percent above plan",
                     "The two new streams carried the gain",
                     "Cost held flat while volume grew"]},
        {"role": "closing", "asks": ["Approve the plan", "Fund pillar two",
                                     "Review in January"]},
    ],
}
TEMPLATES = (
    ("starter", "Starter (before)", "briefing"),
    ("executive", "Executive review", "executive-dark"),
    ("working", "Working session", "working-dark"),
    ("minimal", "Minimal", "minimal-dark"),
)


def _outline(template: str) -> dict:
    """The one outline, with the starter's own name for the bullets role.

    The starter's recipe calls the prose role `content`; the three new
    templates call it `bullets`. The title, section, bullets and closing
    carry the same words in every deck.
    """
    if template != "starter":
        return OUTLINE
    changed = json.loads(json.dumps(OUTLINE))
    for slide in changed["slides"]:
        if slide["role"] == "bullets":
            slide["role"] = "content"
    return changed

ROLES = ("Title", "Section", "Bullets", "Closing")
TILE = (480, 270)
GAP = 14
MARGIN = 24
LABEL = 26
HEADER = 84
BACKGROUND = (28, 28, 30)
INK = (245, 242, 237)
MUTED = (163, 156, 146)
RULE = (70, 70, 74)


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
                LOCK.unlink(missing_ok=True)
                continue
            print(f"render lock held by another run ({age:.0f}s old); waiting 30s",
                  flush=True)
            time.sleep(30)


def _release_lock() -> None:
    """Drop the lock this run took."""
    LOCK.unlink(missing_ok=True)


def _render(template: str, packs) -> dict:
    """Render one deck through PowerPoint, clearing a stuck instance first.

    PowerPoint COM occasionally leaves an instance behind between decks
    on this machine; the next render then reports no previews. Killing
    the instance and retrying once is the same recovery the specimen
    scripts use before they start.
    """
    for attempt in (1, 2):
        subprocess.run(["taskkill", "/F", "/IM", "POWERPNT.EXE"],
                       capture_output=True, check=False)
        time.sleep(2)
        rendered = run_tool("presentation_render",
                            {"file": f"{template}/deck.pptx"}, ROOT, packs=packs)
        if rendered.get("images"):
            return rendered
        print(f"{template}: no previews on attempt {attempt}; retrying",
              flush=True)
    raise SystemExit(f"{template}: PowerPoint produced no previews")


def _font(size: int):
    """A real face when the machine has one, else Pillow's default."""
    for path in ("C:/Windows/Fonts/segoeui.ttf",
                 "C:/Windows/Fonts/arial.ttf"):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _panel(root: Path) -> Image.Image:
    """Four columns of four slides: the starter, then each new template."""
    width = MARGIN * 2 + len(TEMPLATES) * TILE[0] + (len(TEMPLATES) - 1) * GAP
    height = MARGIN * 2 + HEADER + 4 * (TILE[1] + LABEL + GAP)
    sheet = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    title_font, label_font, small = _font(24), _font(15), _font(13)
    draw.text((MARGIN, MARGIN - 6),
              "One brief, four templates, one dark recipe each: "
              "the starter beside the three new templates",
              fill=INK, font=title_font)
    draw.text((MARGIN, MARGIN + 24),
              f'Brief: "{BRIEF}"  Same outline, same four roles, PowerPoint render.',
              fill=MUTED, font=small)
    for column, (template, name, _recipe) in enumerate(TEMPLATES):
        x = MARGIN + column * (TILE[0] + GAP)
        draw.text((x, MARGIN + 50), name, fill=INK, font=label_font)
        for number in range(1, 5):
            top = MARGIN + HEADER + (number - 1) * (TILE[1] + LABEL + GAP)
            with Image.open(root / template / "preview" / f"slide-{number}.png") as source:
                tile = source.convert("RGB").resize(TILE, Image.LANCZOS)
            sheet.paste(tile, (x, top))
            draw.text((x, top + TILE[1] + 4),
                      f"{number}. {ROLES[number - 1]}", fill=MUTED, font=small)
    return sheet


def _bullets(root: Path) -> Image.Image:
    """The bullets slide alone, four across, for the closest comparison."""
    width = MARGIN * 2 + len(TEMPLATES) * TILE[0] + (len(TEMPLATES) - 1) * GAP
    height = MARGIN * 2 + HEADER + TILE[1] + LABEL
    sheet = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    title_font, label_font = _font(22), _font(15)
    draw.text((MARGIN, MARGIN - 6),
              "The same bullets slide in each template (PowerPoint)", fill=INK,
              font=title_font)
    for column, (template, name, _recipe) in enumerate(TEMPLATES):
        x = MARGIN + column * (TILE[0] + GAP)
        top = MARGIN + HEADER
        with Image.open(root / template / "preview" / "slide-3.png") as source:
            tile = source.convert("RGB").resize(TILE, Image.LANCZOS)
        sheet.paste(tile, (x, top))
        draw.text((x, top + TILE[1] + 5), name, fill=INK, font=label_font)
    return sheet


def main() -> int:
    """Build, inspect, render and compose the one-brief comparison."""
    _acquire_lock()
    try:
        subprocess.run(["taskkill", "/F", "/IM", "POWERPNT.EXE"],
                       capture_output=True, check=False)
        os.environ["PATH"] = str(PDFTOPPM_DIR) + os.pathsep + os.environ["PATH"]
        desk = Path(tempfile.mkdtemp(prefix="agentdesk-before-after-"))
        packs = load_packs(REPO / "registry", desk / "templates")
        shutil.rmtree(ROOT, ignore_errors=True)
        ROOT.mkdir(parents=True)
        (ROOT / "outline.json").write_text(
            json.dumps({"brief": BRIEF, "outline": OUTLINE,
                        "starter_outline": _outline("starter")}, indent=2),
            encoding="utf-8")
        for template, _name, recipe in TEMPLATES:
            created = run_tool(
                "presentation_create",
                {"outline": _outline(template), "template": template,
                 "recipe": recipe, "variant": "dark"},
                ROOT, packs=packs,
            )
            folder = ROOT / created["file"].split("/")[0]
            folder.rename(ROOT / template)
            seen = run_tool("presentation_inspect",
                            {"file": f"{template}/deck.pptx"}, ROOT, packs=packs)
            rendered = _render(template, packs)
            print(json.dumps({
                "template": template,
                "recipe": recipe,
                "variant": "dark",
                "deck": f"{template}/deck.pptx",
                "slides": len(seen["slides"]),
                "inspect_ok": seen["ok"],
                "problems": seen["problems"],
                "slide_texts": [row["texts"] for row in seen["slides"]],
                "renderer": rendered["renderer"],
                "images": rendered["images"],
            }, indent=2), flush=True)
        panel = _panel(ROOT)
        panel.save(ROOT / "one-brief.png")
        bullets = _bullets(ROOT)
        bullets.save(ROOT / "one-brief-bullets.png")
        print(json.dumps({"panel": "before-after/one-brief.png",
                          "bullets": "before-after/one-brief-bullets.png",
                          "size": [panel.width, panel.height]}, indent=2))
    finally:
        _release_lock()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
