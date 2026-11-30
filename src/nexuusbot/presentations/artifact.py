"""The artifact card a presentation run stores.

One builder for every stage of a run: the pack identity keys, and the
run-folder prefix on the written file paths, are written here and
nowhere else, so the fresh run, the paused research card and the
resumed write cannot drift apart.
"""

from __future__ import annotations

# The phases a run's record moves through. The page's phase line reads
# these off the artifact, so the wait and the record cannot disagree.
PHASE_PLANNING = "planning"
PHASE_FILLING = "filling"
PHASE_WRITING = "writing"
PHASE_WRITTEN = "written"

LIVE_PHASES = (PHASE_PLANNING, PHASE_FILLING, PHASE_WRITING)


def deck_artifact(pack, variant: str, recipe: str, phase: str = "",
                  folder: str = "", rendered: dict | None = None,
                  looks: list | None = None, **fields) -> dict:
    """The artifact dict for one presentation run stage.

    The pack identity is written once here. A written deck passes the
    run folder and the rendered preview, so the file, pdf and image
    paths get their folder prefix in one place. `looks` carries the
    other shell variants the same fill was written into; the chosen
    look stays first and keeps the top-level file keys every existing
    reader uses. Callers add whatever else their stage contributes
    (plan, sources, kept ids).
    """
    artifact = {
        "kind": "presentation",
        "templateId": pack.id,
        "templateVersion": pack.version,
        "digest": pack.digest,
        "variant": variant,
        "recipe": recipe,
    }
    if phase:
        artifact["phase"] = phase
    if rendered is not None:
        artifact["file"] = f"{folder}/deck.pptx"
        artifact["renderer"] = rendered["renderer"]
        artifact["previewNote"] = rendered["note"]
        artifact["pdf"] = f"{folder}/{rendered['pdf']}" if rendered["pdf"] else ""
        artifact["images"] = [f"{folder}/{image}" for image in rendered["images"]]
        rows = [_look_row(folder, variant, artifact["file"], rendered)]
        for look in looks or []:
            rows.append(
                _look_row(folder, look["variant"],
                          f"{folder}/{look['file']}", look["rendered"])
            )
        artifact["looks"] = rows
    artifact.update(fields)
    return artifact


def _look_row(folder: str, variant: str, file: str, rendered: dict) -> dict:
    """One written look's file, previews and renderer, folder-prefixed."""
    return {
        "variant": variant,
        "file": file,
        "renderer": rendered["renderer"],
        "previewNote": rendered["note"],
        "pdf": f"{folder}/{rendered['pdf']}" if rendered["pdf"] else "",
        "images": [f"{folder}/{image}" for image in rendered["images"]],
    }
