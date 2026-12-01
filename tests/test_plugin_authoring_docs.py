"""The authoring guide's source lists pin to the validator registry (#10).

The guide is what a plugin author reads; KNOWN_DATA_SOURCE_TYPES is what
the validator enforces. A type in one list and not the other either hides
a supported source from authors or ships a manifest the validator refuses,
so both guide lists are compared with the registry in both directions.
"""

import re
from pathlib import Path

from nexuusbot.validator.lint import KNOWN_DATA_SOURCE_TYPES

GUIDE = (
    Path(__file__).resolve().parents[1]
    / "docs"
    / "design"
    / "plugin-authoring-v2.md"
)


def bullet_heads(section_heading: str) -> list[str]:
    """The text before the colon of every `- bullet` under one ## heading."""
    text = GUIDE.read_text(encoding="utf-8")
    body = text.split(f"## {section_heading}\n", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^- ([^:\n]+):", body, re.MULTILINE)


def test_binding_vocabulary_lists_every_registry_source():
    listed = {name.strip() for head in bullet_heads(
        "Binding vocabulary emitted by the host") for name in head.split(",")}
    assert listed == set(KNOWN_DATA_SOURCE_TYPES)


def test_data_source_configs_list_every_registry_source():
    # `- http-get (only competitor-watch): ...` names its type first.
    listed = {head.split(" ", 1)[0] for head in bullet_heads("Data source configs")}
    assert listed == set(KNOWN_DATA_SOURCE_TYPES)
