"""Write the mixed-role Deck Kit specimen and its read-back.

Run from the repo root:

    PYTHONPATH=src python docs/evidence/2026-12-07-039-4-role-design/specimen.py

It writes sample-deck.pptx beside this file and prints the inspect
transcript that is saved as sample-deck.txt.
"""

from __future__ import annotations

from pathlib import Path

from nexuusbot.presentations.ooxml import build_deck_kit_shell, deck_kit_recipe
from nexuusbot.presentations.tools import ROLE_BODY_FIELDS
from nexuusbot.presentations.writer import _sample_slide, package_problems, slide_texts, write_deck

HERE = Path(__file__).resolve().parent


def mixed_outline() -> dict:
    """One slide per schema role, each in the role's accepted sample shape."""
    slides = []
    for index, role in enumerate(ROLE_BODY_FIELDS, start=1):
        slide = _sample_slide(role, "The mixed role deck", index)
        if role == "title":
            slide.update(title="The mixed role deck",
                         subtitle="One deck, every role")
        elif role == "agenda":
            slide["bullets"] = ["Context", "Evidence", "Decision"]
        slides.append(slide)
    return {"title": "The mixed role deck", "slides": slides}


def main() -> None:
    outline = mixed_outline()
    blob = write_deck(build_deck_kit_shell(variant="dark"),
                      deck_kit_recipe("dark"), outline)
    (HERE / "sample-deck.pptx").write_bytes(blob)
    print(f"roles: {len(outline['slides'])}")
    print(f"problems: {package_problems(blob)}")
    for index, row in enumerate(slide_texts(blob), start=1):
        print(f"slide {index}: {row['texts']}")


if __name__ == "__main__":
    main()
