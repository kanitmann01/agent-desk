"""The agents surface's JSON helpers.

The server-rendered agents page is gone (spec 036/037): the SPA owns the
tab and reads the document these helpers shape. Only the derivations the
JSON document needs remain here, so the route and the SPA cannot drift.
"""

from __future__ import annotations

from nexuusbot.agents.runner import STATUS_BUILDING

def run_is_live(run: dict) -> bool:
    """Whether one run is still in flight and the page should follow it.

    The one predicate for the history's poll marker and the document's
    `live` flag: a presentation build and a running worker row both count.
    """
    return run.get("status") in ("running", STATUS_BUILDING)


def deck_form_state(runs, typed_agent: str = "", typed_brief: str = "",
                    typed_ideas: str = "") -> dict:
    """The deck form's memory: topic, ideas, template, recipe, variant.

    The newest deck run supplies each value, and a refusal's typed words
    win over the stored ones, so a second run starts where the first
    ended. One derivation for the rendered page and the JSON document.
    """
    last = next((run for run in runs if run.get("agentId") == "presentation"), None)
    artifact = (last or {}).get("artifact")
    artifact = artifact if isinstance(artifact, dict) else {}
    topic = (typed_brief if typed_agent == "presentation" and typed_brief
             else str(artifact.get("topic") or "").strip())
    if not topic and last is not None:
        topic = str(last.get("brief") or "").split("\nDirection: ", 1)[0]
    ideas = (typed_ideas if typed_agent == "presentation" and typed_ideas
             else str(artifact.get("ideas") or "").strip())
    return {
        "topic": topic,
        "ideas": ideas,
        "template": str(artifact.get("templateId") or ""),
        "recipe": str(artifact.get("recipe") or ""),
        "variant": str(artifact.get("variant") or ""),
    }


# The picker's own order and recipe wording, kept beside the one
# derivation both the page and the JSON document read.
PACK_ORDER = {"starter": 0, "executive": 1, "working": 2, "minimal": 3,
              "deck-kit": 4}
RECIPE_LABELS = {
    "briefing": "Generic briefing",
    "qbr": "QBR",
    "competitor-brief": "Competitor brief",
}


def pack_rows(packs) -> list[dict]:
    """The picker's packs as plain rows, in the picker's order.

    One derivation for the rendered picker and the JSON document, so the
    page and the SPA cannot drift: a variant is offered when the picker
    would draw it (a preview image exists, or the pack declares one),
    `thumbs` names those with a real preview file, and each recipe is its
    id (never the file name) with the picker's label.
    """
    rows = []
    ordered = sorted(
        packs, key=lambda item: (PACK_ORDER.get(item.id, len(PACK_ORDER)), item.id))
    for pack in ordered:
        variants = [
            variant for variant in ("dark", "light")
            if pack.thumb_path(variant) is not None or variant in pack.thumbs
        ]
        recipes: list[str] = []
        for path in pack.recipes:
            recipe_id = path.rsplit("/", 1)[-1].removesuffix(".json")
            if recipe_id not in recipes:
                recipes.append(recipe_id)
        rows.append({
            "id": pack.id,
            "name": pack.name,
            "variants": variants,
            "thumbs": [
                variant for variant in variants
                if pack.thumb_path(variant) is not None
            ],
            "recipes": recipes,
            "recipeLabels": {
                recipe_id: RECIPE_LABELS.get(recipe_id, recipe_id)
                for recipe_id in recipes
            },
        })
    return rows
