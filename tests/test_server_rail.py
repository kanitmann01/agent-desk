"""The server rail: one navigation definition, one static markup contract."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.server import pages

GOLDEN = ROOT / "tests" / "fixtures" / "server-shell-rail.json"


def test_the_committed_golden_matches_the_server_rail_entries():
    rows = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert len(rows) == 18

    def normalize(value):
        return re.sub(r"\s+", "", value)

    for row in rows:
        fallback = pages._rail_entries(row["active"], row["inboxWaiting"])
        assert normalize(fallback) == normalize(row["html"]), row["active"]


def test_theme_boot_marks_scripting_before_paint_and_keeps_the_server_copy_equal():
    assert 'data-scripted' in pages.THEME_BOOT_JS
    assert pages.THEME_BOOT_JS == (ROOT / "frontend/public/theme-boot.js").read_text(encoding="utf-8")


def test_navigation_and_fallback_use_one_unique_stroke_icon_per_entry():
    expected = [
        "M3 10.5 12 3l9 7.5V21h-6v-7H9v7H3Z",
        "M4 4h16l2 10v6H2v-6Zm2 10h12",
        "M7 2v4M17 2v4M3 9h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z",
        "M21 11.5a8.5 8.5 0 0 1-12.7 7.4L3 21l2.1-5.3A8.5 8.5 0 1 1 21 11.5Z",
        "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8",
        "M4 7c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
        "M4 4h16v16H4ZM2 6l10 7L22 6",
        "M12 22v-5M9 8V2M15 8V2M18 8H6v3a6 6 0 0 0 12 0V8Z",
        "M9 3h6l.5 3 2 1.2 2.9-1 3 5.2-2.3 2v2.3l2.3 2-3 5.2-2.9-1-2 1.2-.5 3H9l-.5-3-2-1.2-2.9 1-3-5.2 2.3-2v-2.3l-2.3-2 3-5.2 2.9 1 2-1.2L9 3ZM12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z",
    ]
    assert [item["icon"] for item in pages._NAVIGATION] == expected
    assert len(set(expected)) == 9
    assert all("mark" not in item for item in pages._NAVIGATION)

    fallback = pages._rail_entries("/inbox", 3)
    assert fallback.count('class="sh-rail-icon"') == 9
    assert "sh-rail-mark" not in fallback
    assert re.findall(r'<path d="([^"]+)"', fallback) == expected
    icon = re.search(r'<svg class="sh-rail-icon"[^>]*>', fallback)
    assert icon is not None
    for attribute in (
        'width="16"', 'height="16"', 'viewBox="0 0 24 24"',
        'fill="none"', 'stroke="currentColor"', 'stroke-width="1.7"',
        'stroke-linecap="round"', 'aria-hidden="true"',
    ):
        assert attribute in icon.group(), attribute
