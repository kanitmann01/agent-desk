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
# already SPA-owned, the rest migrated in this wave (spec 037).
MIGRATED_ADDRESSES = [
    "/",
    "/assistant",
    "/agents",
    "/calendar",
    "/inbox",
    "/mail",
    "/memory",
    "/settings",
]


@pytest.mark.parametrize("address", MIGRATED_ADDRESSES)
def test_without_a_bundle_the_address_answers_one_clear_page(booted, address):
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
    assert 'id="main-rail-fallback"' in page, address
    assert "<main id=\"main\"" in page, address
    heading = re.search(r"<h1>(.*?)</h1>", page, re.S)
    assert heading and heading.group(1).strip(), address
    # One page, not a shell with a hidden duplicate inside it.
    assert '<div id="root">' not in page, address
    assert "<noscript>" not in page, address
