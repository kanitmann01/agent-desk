"""The plugin authoring guide names every source the registry accepts.

The guide's binding vocabulary and its data source configs are the list a
plugin author codes against. Both must equal the validator's registry in
both directions: no missing source, no invented source.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from nexuusbot.validator.lint import KNOWN_DATA_SOURCE_TYPES

GUIDE = ROOT / "docs" / "design" / "plugin-authoring-v2.md"


def _section(text: str, heading: str, end: str) -> str:
    """The lines between one heading and the next named heading."""
    return text.split(heading, 1)[1].split(end, 1)[0]


def _listed_ids(section: str) -> list[str]:
    """Every backticked-free source id that starts one bullet's list."""
    ids: list[str] = []
    for line in section.splitlines():
        if not line.startswith("- "):
            continue
        left = line[2:].split(":", 1)[0]
        for part in left.split(","):
            match = re.match(r"([a-z][a-z-]*)", part.strip())
            if match:
                ids.append(match.group(1))
    return ids


def _assert_registry_match(listed: list[str], where: str) -> None:
    known = set(KNOWN_DATA_SOURCE_TYPES)
    assert set(listed) == known, (
        f"{where}: missing {sorted(known - set(listed))}, "
        f"extra {sorted(set(listed) - known)}"
    )
    assert len(listed) == len(set(listed)), f"{where}: a source is listed twice"


def test_the_binding_vocabulary_lists_every_registry_source():
    text = GUIDE.read_text(encoding="utf-8")
    section = _section(text, "## Binding vocabulary emitted by the host",
                       "## sample.json")
    _assert_registry_match(_listed_ids(section), "binding vocabulary")


def test_the_data_source_configs_list_every_registry_source():
    text = GUIDE.read_text(encoding="utf-8")
    section = _section(text, "## Data source configs",
                       "## Verification each family agent runs")
    _assert_registry_match(_listed_ids(section), "data source configs")
