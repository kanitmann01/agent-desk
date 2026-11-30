"""Error pages give the manager a way forward (errors-settings-copy, ticket 01).

The unknown-address page carries a link back to the dashboard. The 401
page renders byte for byte as it did before the recovery label became a
parameter, so the authentication flow is untouched.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness  # noqa: E402
from nexuusbot.server import pages  # noqa: E402

# Captured from render_error_page at the signature before this change.
GOLDEN_401 = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in again, Nexuus Bot</title>
<script src="/static/theme-boot.js"></script>
<link rel="stylesheet" href="/static/app.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to main content</a>
<main id="main" class="error-card">
<h1>Sign in again</h1>
<p>Your session ended.</p>
<a class="btn btn-primary" href="/sign-in">Reconnect</a>
</main>
</body>
</html>
"""


def test_the_401_page_renders_byte_for_byte_as_before():
    out = pages.render_error_page(
        "Sign in again", "Your session ended.", recovery_href="/sign-in",
    )
    assert out == GOLDEN_401


@pytest.fixture()
def env():
    booted = server_harness.Booted()
    try:
        yield booted
    finally:
        booted.close()


def test_an_unknown_address_offers_a_way_back_to_the_dashboard(env):
    auth = env.exchange()
    status, _h, body = env.request("GET", "/definitely-not-a-page", auth)
    page = body.decode("utf-8")
    assert status == 404
    assert "Nothing here" in page
    assert 'href="/"' in page
    assert "Back to the dashboard" in page
    assert "Reconnect" not in page


def test_a_non_json_calendar_upload_names_the_file_without_parser_text():
    from nexuusbot.server import app as desk_app

    problem = desk_app.calendar_document_problem(b"not json at all")
    assert problem == (
        "That file isn't a calendar export. Upload the .json file your calendar "
        "sync produced."
    )
    for leak in ("Expecting value", "Traceback", "line 1 column"):
        assert leak not in problem
