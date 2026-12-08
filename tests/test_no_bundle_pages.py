"""The no-bundle page (ticket 037-15, issue #613).

When the built interface files are absent, every migrated address answers
one clear server-rendered document: the shared rail and main region with a
real heading, never the SPA shell, an empty root or a noscript duplicate.
The bundle's own shell is covered by tests/test_server_spa.py.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


# Every address the SPA owns in the rail: the dashboard and settings were
# already SPA-owned, the rest migrated in this wave (spec 037). Each marker
# is that address's own content, so a handler that returned the dashboard
# for every path would fail once per address, not pass.
MIGRATED_ADDRESSES = {
    "/": 'aria-label="Dashboard"',
    "/assistant": "<h1>Assistant</h1>",
    "/agents": "<h1>Agents</h1>",
    "/calendar": "<h1>Calendar</h1>",
    "/inbox": "<h1>Inbox</h1>",
    "/mail": "<h1>Mail</h1>",
    "/memory": "<h1>Memory</h1>",
    "/settings": "<h1>Settings</h1>",
}

# The addresses whose server view was deleted in 037-16: no bundle means the
# one plain page, not a second full UI.
PLAIN_FALLBACK_ADDRESSES = ["/agents", "/calendar", "/inbox", "/mail"]


@pytest.mark.parametrize("address, marker", MIGRATED_ADDRESSES.items())
def test_without_a_bundle_the_address_answers_one_clear_page(booted, address, marker):
    """No bundle: a full document with the rail, a main region and a heading.

    The posture is the suite default (conftest points SPA_DIR nowhere), so
    this is exactly what a source checkout without a build serves.
    """
    headers = booted.exchange()
    status, response_headers, body = booted.request("GET", address, headers)
    assert status == 200, address
    assert response_headers["Content-Type"].startswith("text/html"), address
    page = body.decode("utf-8")
    assert page.lstrip().startswith("<!doctype html>"), address
    # The shared page frame, the same on every address.
    assert 'id="main-rail"' in page, address
    assert "<main id=\"main\"" in page, address
    heading = re.search(r"<h1>(.*?)</h1>", page, re.S)
    assert heading and heading.group(1).strip(), address
    # One page, not a shell with a hidden duplicate inside it.
    assert marker in page, address
    assert '<div id="root">' not in page, address
    assert "<noscript>" not in page, address
    # No island and no page script: the fallback is plain server HTML.
    assert 'id="server-shell-root"' not in page, address
    assert "/static/app.js" not in page, address


@pytest.mark.parametrize("address", PLAIN_FALLBACK_ADDRESSES)
def test_a_migrated_address_without_a_bundle_is_the_plain_fallback(booted, address):
    """The migrated surface's server view is gone: with no build the address
    answers the shared plain page, which names the address and mounts nothing
    (spec 036, ticket 037-16)."""
    headers = booted.exchange()
    status, _response_headers, body = booted.request("GET", address, headers)
    assert status == 200, address
    page = body.decode("utf-8")
    assert "The interface files are not built in this checkout" in page, address
    assert "server-shell-root" not in page, address
    assert "/static/app.js" not in page, address
