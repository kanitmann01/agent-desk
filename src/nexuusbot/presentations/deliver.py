"""The one way a presentation becomes a file.

Fit, then write, then render. A research resume uses this same function,
so a deck that paused for sources still gets the fit check and the preview.
"""

from __future__ import annotations

from pathlib import Path
from zipfile import BadZipFile

from nexuusbot.presentations.fit import fit_outline
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.writer import (
    content_point_size,
    splice_slide,
    write_deck,
)


def _write_look(path: Path, blob: bytes) -> bytes:
    """Write one look, keeping the slides a delivered deck already has.

    A redo rewrites the deck with one more slide; the existing package is
    the base, so every unchanged slide keeps its part name and bytes.
    A file that cannot be read back is simply overwritten.
    """
    if path.is_file():
        try:
            blob = splice_slide(path.read_bytes(), blob)
        except (KeyError, ValueError, OSError, BadZipFile):
            pass
    path.write_bytes(blob)
    return blob


def deliver_deck(shell: bytes, recipe: dict, outline: dict, sources: list,
                 folder: Path, shorten, timeout: float, runner=None,
                 looks: list | None = None) -> dict:
    """Fit the outline once, write the chosen look, and render previews.

    `looks` is the pack's other declared shell variants: each is written
    from the same fitted outline, so one fill serves every look and no
    second model call is made. Each look's preview lands beside the
    chosen one, under its own preview folder.
    """
    folder.mkdir(parents=True, exist_ok=True)
    fitted, notes = fit_outline(
        outline, recipe, shorten, timeout, sources,
        min_pt=content_point_size(shell, recipe),
    )
    blob = write_deck(shell, recipe, fitted)
    blob = _write_look(folder / "deck.pptx", blob)
    rendered = render_deck(folder / "deck.pptx", folder / "preview", runner=runner)
    extra = []
    for look in looks or []:
        name = f"deck-{look['variant']}.pptx"
        other_blob = write_deck(look["shell"], look["recipe"], fitted)
        _write_look(folder / name, other_blob)
        other_rendered = render_deck(
            folder / name, folder / f"preview-{look['variant']}", runner=runner,
        )
        extra.append({
            "variant": look["variant"], "file": name, "rendered": other_rendered,
        })
    return {"fit": notes, "rendered": rendered, "blob": blob, "looks": extra}
