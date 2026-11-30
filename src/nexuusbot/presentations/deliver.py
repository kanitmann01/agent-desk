"""The one way a presentation becomes a file.

Fit, then write, then render. A research resume uses this same function,
so a deck that paused for sources still gets the fit check and the preview.
"""

from __future__ import annotations

from pathlib import Path

from nexuusbot.presentations.fit import fit_outline
from nexuusbot.presentations.render import render_deck
from nexuusbot.presentations.writer import content_point_size, write_deck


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
    (folder / "deck.pptx").write_bytes(blob)
    rendered = render_deck(folder / "deck.pptx", folder / "preview", runner=runner)
    extra = []
    for look in looks or []:
        name = f"deck-{look['variant']}.pptx"
        other_blob = write_deck(look["shell"], look["recipe"], fitted)
        (folder / name).write_bytes(other_blob)
        other_rendered = render_deck(
            folder / name, folder / f"preview-{look['variant']}", runner=runner,
        )
        extra.append({
            "variant": look["variant"], "file": name, "rendered": other_rendered,
        })
    return {"fit": notes, "rendered": rendered, "blob": blob, "looks": extra}
