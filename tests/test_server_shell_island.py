"""The server-page shell island and its no-script fallback (issue #331)."""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.server import pages

GOLDEN = ROOT / "tests" / "fixtures" / "server-shell-rail.json"
PAGES = [
    "/", "/agents", "/inbox", "/calendar", "/assistant", "/memory",
    "/memory/graph", "/memory/sweep", "/memory/encrypt",
    "/mail", "/settings", "/settings/activity",
    "/capabilities", "/walkthrough/calendar", "/what-this-touches",
]


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def _get(booted, path):
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", path, headers)
    assert status == 200, (status, path)
    return body.decode("utf-8")


def _with_mark(page, scripted):
    return page.replace('<html lang="en">', '<html lang="en" data-scripted>', 1) if scripted else page


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("scripted", [False, True], ids=["no-script", "scripted"])
def test_every_server_page_carries_one_mount_asset_pair_and_fallback(booted, path, scripted):
    page = _with_mark(_get(booted, path), scripted)
    assert page.count('id="server-shell-root"') == 1, path
    mount = re.search(r'<div id="server-shell-root"[^>]*></div>', page)
    assert mount, path
    assert 'data-active="' in mount.group(), path
    assert 'data-inbox-waiting="' in mount.group(), path
    assert page.count('src="/static/spa/assets/server-shell.js"') == 1, path
    assert page.count('href="/static/spa/assets/server-shell.css"') == 1, path
    assert page.count('data-server-shell-fallback') == 1, path
    assert page.count('id="main-rail-fallback"') == 1, path
    assert page.count('id="main-rail"') == 0, path
    assert '<nav class="rail"' in page and 'aria-label="Main"' in page, path


@pytest.mark.parametrize("path,active", [
    ("/", "/"),
    ("/walkthrough/calendar", ""),
    ("/what-this-touches", ""),
])
def test_mount_keeps_the_server_pages_active_path(booted, path, active):
    page = _get(booted, path)
    mount = re.search(r'<div id="server-shell-root"[^>]*></div>', page)
    assert mount, path
    assert f'data-active="{active}"' in mount.group(), path


@pytest.mark.parametrize("scripted", [False, True], ids=["no-script", "scripted"])
def test_page_shell_pins_the_exact_script_and_stylesheet_lists(scripted):
    page = pages.page_shell("Agents", "/agents", "<p>Ready</p>", "test", inbox_count=3)
    if scripted:
        page = page.replace('<html lang="en">', '<html lang="en" data-scripted>', 1)
    assert re.findall(r'<script[^>]+src="([^"]+)"', page) == [
        "/static/theme-boot.js",
        "/static/spa/assets/server-shell.js",
        "/static/app.js",
    ]
    assert re.findall(r'<link rel="stylesheet" href="([^"]+)"', page) == [
        "/static/app.css",
        "/static/spa/assets/server-shell.css",
    ]
    assert 'data-active="/agents"' in page
    assert 'data-inbox-waiting="3"' in page


def test_the_wizard_page_keeps_its_no_rail_shell():
    """The wizard's focused page stays chrome-free. The 404 used to be one
    of these documents; it now carries the app shell and a Home link
    (audit finding 90, covered in test_server_shell)."""
    from nexuusbot.server import wizard_view

    wizard = wizard_view.render_wizard_page({}, "test")
    assert "server-shell" not in wizard
    assert 'class="rail' not in wizard


def test_theme_boot_marks_scripting_before_paint_and_keeps_the_server_copy_equal():
    assert 'data-scripted' in pages.THEME_BOOT_JS
    assert ':root[data-scripted] [data-server-shell-fallback]{display:none}' in pages.STYLES
    assert ':root[data-scripted] .server-shell-mount{display:block}' in pages.STYLES
    assert ':root:not([data-scripted]) .server-shell-mount{display:none}' in pages.STYLES
    assert ':root.rail-collapsed .app{grid-template-columns:68px 1fr}' in pages.STYLES
    assert pages.THEME_BOOT_JS == (ROOT / "frontend/public/theme-boot.js").read_text(encoding="utf-8")


def test_fallback_and_shell_static_entries_match_the_golden_matrix():
    rows = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert len(rows) == 36

    def normalize(value):
        return re.sub(r"\s+", "", value)

    for row in rows:
        fallback = pages._rail_entries(row["active"], row["inboxWaiting"])
        assert normalize(fallback) == normalize(row["html"]), row["active"]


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


def test_fallback_toggle_flips_its_arrow_toward_the_next_action():
    rail = pages._rail()
    assert '<path d="M14.5 6.5 8 12l6.5 5.5"/>' in rail
    assert 'aria-label="Collapse navigation"' in rail
    assert 'title="Collapse navigation"' in rail
    assert '.rail-toggle svg{transition:transform var(--dur) ease}' in pages.STYLES
    assert '.rail-collapsed .rail-toggle svg{transform:rotate(180deg)}' in pages.STYLES
    assert 'transition-duration:0.01ms!important' in pages.STYLES
    assert "app.classList.toggle('rail-collapsed', collapsed)" in pages.APP_JS
    assert "collapsed ? 'Expand navigation' : 'Collapse navigation'" in pages.APP_JS


def test_rail_swap_full_loads_an_spa_document_instead_of_adopting_its_noscript_main():
    # /assistant is the SPA shell with the legacy page in noscript; DOMParser
    # still sees that legacy #main, so the rail must not adopt it (ticket 037-1).
    source = pages.APP_JS
    guard = "if (parsed.getElementById('root')) {"
    assert guard in source
    assert source.index(guard) < source.index("var nextMain = parsed.getElementById('main');")


def test_fixed_name_assets_exist_and_are_served(booted, monkeypatch):
    from nexuusbot.server import app as server_app

    assets = ROOT / "src/nexuusbot/server/static/spa/assets"
    monkeypatch.setattr(server_app, "SPA_DIR", assets.parent)
    for name, marker in (("server-shell.js", "server-shell-root"), ("server-shell.css", ".sh-rail")):
        assert (assets / name).is_file(), name
        assert marker in (assets / name).read_text(encoding="utf-8"), name
        headers = booted.exchange()
        status, response, body = booted.request("GET", f"/static/spa/assets/{name}", headers)
        assert status == 200, name
        assert response["Content-Type"].startswith("text/javascript" if name.endswith(".js") else "text/css")
        assert marker.encode() in body
