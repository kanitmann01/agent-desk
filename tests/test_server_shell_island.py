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
    "/", "/agents", "/inbox", "/assistant", "/memory", "/memory/graph",
    "/memory/sweep", "/memory/encrypt",
    "/mail", "/settings", "/settings/activity",
    "/capabilities", "/peers", "/walkthrough/calendar", "/what-this-touches",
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
    ("/peers", "/peers"),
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


def test_wizard_and_error_documents_keep_their_no_rail_shell(booted):
    from nexuusbot.server import wizard_view

    wizard = wizard_view.render_wizard_page({}, "test")
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", "/nothing-here", headers)
    error = body.decode("utf-8")
    assert status == 404
    for page in (wizard, error):
        assert "server-shell" not in page
        assert 'class="rail' not in page


def test_theme_boot_marks_scripting_before_paint_and_keeps_the_server_copy_equal():
    assert 'data-scripted' in pages.THEME_BOOT_JS
    assert ':root[data-scripted] [data-server-shell-fallback]{display:none}' in pages.STYLES
    assert ':root[data-scripted] .server-shell-mount{display:block}' in pages.STYLES
    assert ':root:not([data-scripted]) .server-shell-mount{display:none}' in pages.STYLES
    assert ':root.rail-collapsed .app{grid-template-columns:68px 1fr}' in pages.STYLES
    assert pages.THEME_BOOT_JS == (ROOT / "frontend/public/theme-boot.js").read_text(encoding="utf-8")


def test_fallback_and_shell_static_entries_match_the_golden_matrix():
    rows = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert len(rows) == 32

    def normalize(value):
        return re.sub(r"\s+", "", value)

    for row in rows:
        fallback = pages._rail_entries(row["active"], row["inboxWaiting"])
        assert normalize(fallback) == normalize(row["html"]), row["active"]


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
