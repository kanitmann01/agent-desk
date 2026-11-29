"""Regenerate the Minimal template's committed thumbnails: one command.

Ticket 031-5 (issue #341), acceptance criterion 6. The thumbnails are
320x180 renders of a real content slide: slide 9 of the specimen pass
(the big number, the one figure that fills a slide), rendered through
PowerPoint at 2000x1125, then evenly downscaled by
`thumbs.thumbnail_from_render`, whose bytes are a pure function of the
render. When the deck changes, the specimen pass (``specimen.py``)
re-renders slide-09.png first, then this command re-derives the committed
thumbs from it. A committed thumbnail that no longer matches its render
fails
``tests/test_presentation_minimal.py::test_the_committed_thumbnails_are_fresh_renders_at_320_by_180``.

Run from the repository root:

    python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/regenerate_thumbs.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from nexuusbot.presentations.thumbs import thumbnail_from_render

THUMBS = HERE / "thumbs"
RENDER = HERE / "specimen" / "{variant}" / "preview" / "slide-09.png"


def main() -> int:
    """Write thumbs/dark.png and thumbs/light.png from the render pass."""
    THUMBS.mkdir(parents=True, exist_ok=True)
    for variant in ("dark", "light"):
        source = Path(str(RENDER).format(variant=variant))
        blob = thumbnail_from_render(source.read_bytes())
        target = THUMBS / f"{variant}.png"
        target.write_bytes(blob)
        print(f"{target.relative_to(REPO)} <- {source.relative_to(REPO)} "
              f"({len(blob)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
