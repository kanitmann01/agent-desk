"""SPA shell serving: the committed build behind "/", its assets, and the
honest fallback.

GET / serves static/spa/index.html when the build exists and the
server-rendered dashboard when it does not; the posture per test comes
from re-pointing app.SPA_DIR (conftest defaults it to nowhere). The last
section reads the COMMITTED bundle in this checkout: it must exist, be
self-hosted only, and carry no inline script, so the strict script CSP
holds without exception.
"""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.server import app as server_app
from nexuusbot.server import routes

COMMITTED_SPA_DIR = ROOT / "src" / "nexuusbot" / "server" / "static" / "spa"

# What Vite emits for the shell: one external module script, one external
# stylesheet, nothing inline, nothing remote.
SYNTHETIC_INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Nexuus Bot</title>
<script type="module" crossorigin src="/static/spa/assets/index-deadbeef.js"></script>
<link rel="stylesheet" href="/static/spa/assets/index-deadbeef.css">
</head>
<body><div id="root"></div></body>
</html>
"""


class ShellScan(HTMLParser):
    """Collect script and link tags, counting inline script bodies."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[dict] = []
        self.inline_script_chars = 0
        self.links: list[dict] = []
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self.scripts.append(a)
            self._in_script = "src" not in a
        if tag == "link":
            self.links.append(a)

    def handle_data(self, data):
        if self._in_script:
            self.inline_script_chars += len(data.strip())

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False


def _real_spa(monkeypatch):
    monkeypatch.setattr(server_app, "SPA_DIR", COMMITTED_SPA_DIR)


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def test_slash_serves_the_spa_shell_when_the_build_exists(booted, monkeypatch, tmp_path):
    spa = tmp_path / "spa"
    (spa / "assets").mkdir(parents=True)
    (spa / "index.html").write_text(SYNTHETIC_INDEX, encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)
    headers = booted.exchange()
    status, resp_headers, body = booted.request("GET", "/", headers)
    assert status == 200
    assert resp_headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    scan = ShellScan()
    scan.feed(page)
    # CSP-safe shell: every script external, module-typed, self-hosted.
    assert len(scan.scripts) == 1
    assert scan.scripts[0].get("src") == "/static/spa/assets/index-deadbeef.js"
    assert scan.scripts[0].get("type") == "module"
    assert scan.inline_script_chars == 0
    assert resp_headers["Cache-Control"] == "no-store"


def test_slash_falls_back_to_the_rendered_dashboard_without_a_build(booted, monkeypatch, tmp_path):
    monkeypatch.setattr(server_app, "SPA_DIR", tmp_path / "does-not-exist")
    headers = booted.exchange()
    status, _h, body = booted.request("GET", "/", headers)
    assert status == 200
    page = body.decode("utf-8")
    # The rendered dashboard, not the SPA document: widget articles, the
    # one static rail, and no island or page script.
    assert 'data-widget-id="sales-24h"' in page
    assert '<nav class="rail" id="main-rail"' in page
    assert 'id="server-shell-root"' not in page
    assert "/static/spa/assets/server-shell.js" not in page
    assert "/static/app.js" not in page
    assert "/static/spa/index.html" not in page


def _representative_path(route) -> str:
    """One concrete request path for a route row.

    Exact rows are their own path; a prefix gets a sample remainder (and its
    suffix, where it has one); a pattern gets "sample" for each wildcard.
    """
    if "*" in route.path:
        return route.path.replace("**", "sample").replace("*", "sample")
    if route.prefix:
        return route.path + "sample" + route.suffix
    return route.path


def _product_paths(booted, headers) -> list[str]:
    """Every GET row that serves both a document and a JSON client.

    That pair is the migrated-surface contract (spec 036): a browser gets
    the page, a fetch client gets the surface's JSON document. Rows that
    answer only one of them are APIs, assets or server-only tool pages,
    not product URLs -- so a newly migrated surface joins this set from the
    route table itself, with no list to maintain here.
    """
    json_headers = {**headers, "Accept": "application/json"}
    paths = []
    for route in routes.GET_ROUTES:
        path = _representative_path(route)
        _status, page_headers, _body = booted.request("GET", path, headers)
        if not page_headers.get("Content-Type", "").startswith("text/html"):
            continue
        _status, json_out, _body = booted.request("GET", path, json_headers)
        if json_out.get("Content-Type", "").startswith("application/json"):
            paths.append(path)
    return paths


def test_no_product_url_ships_server_markup_when_the_bundle_exists(booted, monkeypatch, tmp_path):
    """The guard: with a built interface, every product URL is the SPA shell.

    The product URLs are the rail's addresses plus every route row that
    answers both a document and a JSON client (see _product_paths), so the
    set comes from the app's own route table rather than a hand-kept list.
    A handler that grows a server-rendered branch in front of the shell
    breaks this test, which is the point (spec 036, ticket #615).
    """
    headers = booted.exchange()
    rail = json.loads(
        (ROOT / "src/nexuusbot/server/static/navigation.json").read_text(encoding="utf-8")
    )
    product = sorted({entry["href"] for entry in rail} | set(_product_paths(booted, headers)))
    server_harness.install_spa(monkeypatch, tmp_path)
    for path in product:
        status, resp_headers, body = booted.request("GET", path, headers)
        assert status == 200, path
        assert resp_headers["Content-Type"].startswith("text/html"), path
        page = body.decode("utf-8")
        assert "<div id=\"root\"></div>" in page, path
        assert 'id="main-rail' not in page, path
        assert "<main id=\"main\"" not in page, path
        assert 'id="server-shell-root"' not in page, path
        assert "/static/app.js" not in page, path


def test_spa_assets_serve_with_correct_mime(booted, monkeypatch, tmp_path):
    spa = tmp_path / "spa"
    (spa / "assets").mkdir(parents=True)
    (spa / "index.html").write_text(SYNTHETIC_INDEX, encoding="utf-8")
    (spa / "assets" / "index-deadbeef.js").write_text("console.log(1)", encoding="utf-8")
    (spa / "assets" / "index-deadbeef.css").write_text("body{}", encoding="utf-8")
    (spa / "assets" / "logo-deadbeef.svg").write_text("<svg/>", encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)
    headers = booted.exchange()
    for path, mime in [
        ("/static/spa/assets/index-deadbeef.js", "text/javascript"),
        ("/static/spa/assets/index-deadbeef.css", "text/css"),
        ("/static/spa/assets/logo-deadbeef.svg", "image/svg+xml"),
    ]:
        status, resp_headers, body = booted.request("GET", path, headers)
        assert status == 200, path
        assert resp_headers["Content-Type"].startswith(mime), path
        assert resp_headers["Cache-Control"] == "no-store", path


def test_spa_assets_refuse_paths_outside_the_build(booted, monkeypatch, tmp_path):
    spa = tmp_path / "spa"
    spa.mkdir()
    (spa / "index.html").write_text(SYNTHETIC_INDEX, encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)
    headers = booted.exchange()
    for path in [
        "/static/spa/../app.py",
        "/static/spa/%2e%2e/app.py",
        "/static/spa/../../pyproject.toml",
        "/static/spa/assets/missing-deadbeef.js",
    ]:
        status, _h, _b = booted.request("GET", path, headers)
        assert status == 404, path


def test_marketplace_deep_links_serve_the_spa_shell_after_the_gate(booted, monkeypatch, tmp_path):
    spa = tmp_path / "spa"
    (spa / "assets").mkdir(parents=True)
    (spa / "index.html").write_text(SYNTHETIC_INDEX, encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)
    headers = booted.exchange()
    for path in ("/marketplace", "/marketplace/plugin/ar-aging",
                 "/marketplace/pack/manager",
                 "/marketplace/plugin/ar-aging/manage"):
        status, resp_headers, body = booted.request("GET", path, headers)
        assert status == 200, path
        assert resp_headers["Content-Type"].startswith("text/html"), path
        assert resp_headers["Cache-Control"] == "no-store", path
        # write_text uses the platform newline; compare the shell's content.
        assert body.decode("utf-8").replace("\r\n", "\n") == SYNTHETIC_INDEX, path

    # A typo is a 404 even though the SPA shell renders the not-found view.
    for path in ("/marketplace/unknown", "/marketplace/category",
                 "/marketplace/plugin/ar-aging/nope"):
        status, resp_headers, body = booted.request("GET", path, headers)
        assert status == 404, path
        assert resp_headers["Content-Type"].startswith("text/html"), path
        assert body.decode("utf-8").replace("\r\n", "\n") == SYNTHETIC_INDEX, path

    status, _h, body = booted.request("GET", "/api/marketplace/unknown", headers)
    assert status == 404
    payload = json.loads(body)
    assert payload["error"] == "catalog:not-found"
    assert "static/spa" not in body.decode("utf-8")


def test_marketplace_deep_link_still_needs_a_session(booted, monkeypatch, tmp_path):
    spa = tmp_path / "spa"
    spa.mkdir()
    (spa / "index.html").write_text(SYNTHETIC_INDEX, encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)
    status, _h, _body = booted.request(
        "GET", "/marketplace/plugin/ar-aging", headers=booted.host_header())
    assert status == 401


def test_plugins_redirects_to_installed_for_one_release(booted):
    headers = booted.exchange()
    status, resp_headers, body = booted.request("GET", "/plugins", headers)
    assert status == 302
    assert resp_headers["Location"] == "/marketplace/installed"
    assert body == b""


def test_committed_bundle_exists_and_is_referenced():
    """The build artifact is committed, so end users never need node."""
    index = COMMITTED_SPA_DIR / "index.html"
    assert index.is_file(), (
        "static/spa/index.html is missing: run npm ci && npm run build in "
        "frontend/ and commit the output"
    )
    page = index.read_text(encoding="utf-8")
    # The shipped tab title is the product's one approved name (spec 032):
    # the bundle a browser downloads says what the source says.
    assert "<title>Nexuus Bot</title>" in page, (
        "the committed SPA shell does not carry the approved tab title; "
        "rebuild the bundle from the renamed source"
    )
    # No remote resource URLs: the app is offline by construction.
    for banned in ("http://", "https://", "//cdn."):
        assert banned not in page, banned
    scan = ShellScan()
    scan.feed(page)
    assert scan.inline_script_chars == 0, "no inline script under the strict CSP"
    assert scan.scripts, "the shell must load the SPA bundle"
    for script in scan.scripts:
        src = script.get("src", "")
        assert src.startswith("/static/spa/"), src
        # Every referenced asset is itself committed (no half-committed build).
        relative = src[len("/static/spa/"):]
        assert (COMMITTED_SPA_DIR / relative).is_file(), src
    for link in scan.links:
        href = link.get("href", "")
        if not href or href.startswith("#"):
            continue
        assert href.startswith("/static/spa/") or href.startswith("data:"), href
        if href.startswith("/static/spa/"):
            assert (COMMITTED_SPA_DIR / href[len("/static/spa/"):]).is_file(), href


def test_the_committed_shell_carries_one_noscript_sentence():
    """The one script-off answer is a sentence in the shell, not a server page
    duplicated per address (ticket 037-15)."""
    page = (COMMITTED_SPA_DIR / "index.html").read_text(encoding="utf-8")
    assert page.count("<noscript>") == 1
    assert page.count("</noscript>") == 1
    sentence = page.split("<noscript>", 1)[1].split("</noscript>", 1)[0].strip()
    assert sentence, "the noscript answer must not be empty"
    assert "<" not in sentence, "the noscript answer is one sentence, not a page"
    assert sentence.endswith(".")


def test_committed_bundle_references_only_known_static_kinds():
    """Every asset file in the committed build has a served MIME type."""
    if not COMMITTED_SPA_DIR.is_dir():
        pytest.fail("static/spa/ is missing: the SPA build must be committed")
    for asset in COMMITTED_SPA_DIR.rglob("*"):
        if asset.is_file() and asset.name != "index.html":
            suffix = asset.suffix.lower()
            assert suffix in server_app._SPA_MIME, (
                f"{asset.name}: no MIME mapping in app._SPA_MIME"
            )


def test_the_server_theme_boot_matches_the_spa_copy():
    # Server pages and the SPA apply the stored theme with the same
    # script; the two copies must not drift.
    from pathlib import Path

    from nexuusbot.server import pages
    spa_copy = Path(__file__).resolve().parents[1] / "frontend" / "public" / "theme-boot.js"
    assert pages.THEME_BOOT_JS == spa_copy.read_text(encoding="utf-8")
