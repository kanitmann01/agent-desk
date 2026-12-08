"""The Inbox surface's JSON document (ticket 037-7, issue #605).

GET /inbox answers a fetch client (Accept: application/json) with one
document: the waiting cards, the dismissed cards, the sample-data flag and
the counts. Each card is the inbox store's own serializer, so the SPA and
the server page cannot disagree about a card. Without the header the server
page is unchanged, and no new route is added.
"""

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.inbox.store import InboxStore

# The shape Card.to_json promises by name: the whole API payload.
CARD_KEYS = [
    "id", "kind", "origin", "title", "body", "actionLabel", "status",
    "createdTs", "createdIso", "windowHours", "expired", "notified",
    "dismissedDays", "draft", "snoozedUntil", "meta",
]

NEW_CARD = {
    "kind": "suggestion",
    "origin": "You asked for this breakdown 5 times.",
    "title": "Save it as one click?",
    "body": "The same three steps every time.",
    "actionLabel": "Save it",
    "meta": {"href": "/settings"},
}


class Clock:
    """A clock the test moves by hand, so card ages are exact."""

    def __init__(self, when: datetime) -> None:
        self.now = when.timestamp()

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _get(booted, path: str, accept: str = ""):
    headers = booted.exchange()
    if accept:
        headers["Accept"] = accept
    return booted.request("GET", path, headers)


def _document(booted, path: str = "/inbox"):
    status, headers, body = _get(booted, path, "application/json")
    assert status == 200, path
    assert headers["Content-Type"].startswith("application/json"), path
    return json.loads(body)


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def auth(booted):
    return booted.exchange()


def test_inbox_json_read_is_empty_by_default(booted, auth):
    document = _document(booted)
    # No field is invented for the SPA: the four the ticket names, no more.
    assert set(document) == {"waiting", "dismissed", "sampleData", "counts"}
    assert document["waiting"] == []
    assert document["dismissed"] == []
    assert document["sampleData"] is False
    assert document["counts"] == {"waiting": 0, "notified": 0, "dismissed": 0}


def test_inbox_json_read_reuses_the_card_serializer(booted, auth):
    status, _h, body = booted.post_json("/inbox/cards", NEW_CARD, auth)
    assert status == 201
    posted = json.loads(body)
    booted.server.inbox.mark_notified(posted["id"])
    document = _document(booted)
    # The page and the API describe the card with one serializer, not two.
    assert document["waiting"] == [{**posted, "notified": True}]
    assert list(document["waiting"][0]) == CARD_KEYS
    assert document["dismissed"] == []
    assert document["counts"]["waiting"] == 1
    assert document["counts"]["notified"] == 1
    assert document["counts"]["dismissed"] == 0


def test_inbox_json_read_carries_dismissed_cards_and_their_age():
    clock = Clock(datetime(2026, 11, 11, 9, 0, 0).astimezone())
    store = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    server = server_harness.Booted(inbox_store=store)
    try:
        auth = server.exchange()
        status, _h, body = server.post_json("/inbox/cards", NEW_CARD, auth)
        assert status == 201
        card_id = json.loads(body)["id"]
        status, _h, _b = server.post_json(
            f"/inbox/cards/{card_id}/dismiss", {}, auth)
        assert status == 200
        clock.advance(2 * 86400)
        document = _document(server)
        assert document["waiting"] == []
        assert [card["id"] for card in document["dismissed"]] == [card_id]
        assert document["dismissed"][0]["status"] == "dismissed"
        assert document["dismissed"][0]["dismissedDays"] == 2.0
        assert document["counts"] == {
            "waiting": 0, "notified": 0, "dismissed": 1}
    finally:
        server.close()


def test_inbox_json_read_marks_an_expired_window():
    clock = Clock(datetime(2026, 11, 11, 9, 0, 0).astimezone())
    store = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    store.add("suggestion", "origin line", "Time-bound card", window_hours=1)
    clock.advance(2 * 3600)
    server = server_harness.Booted(inbox_store=store)
    try:
        document = _document(server)
        card = document["waiting"][0]
        assert card["windowHours"] == 1
        assert card["expired"] is True
    finally:
        server.close()


def test_inbox_json_read_carries_the_sample_data_flag(booted, auth):
    assert _document(booted)["sampleData"] is False
    booted.server.settings.set("sample_data", True)
    assert _document(booted)["sampleData"] is True


def test_inbox_json_read_without_a_store_is_503(booted):
    booted.server.inbox = None
    status, headers, body = _get(booted, "/inbox", "application/json")
    assert status == 503
    assert headers["Content-Type"].startswith("application/json")
    assert json.loads(body) == {"error": "the inbox is not available"}


def test_inbox_page_without_the_header_is_the_plain_fallback(booted, auth):
    """037-16: the rendered inbox view is gone; no build answers the one
    plain page, and the document keeps the card."""
    status, _h, _b = booted.post_json("/inbox/cards", NEW_CARD, auth)
    assert status == 201
    status, headers, body = _get(booted, "/inbox")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "<h1>Inbox</h1>" in page
    assert "The interface files are not built in this checkout" in page
    document = _document(booted)
    assert any(card["title"] == "Save it as one click?" for card in document["waiting"])


def test_inbox_surface_answers_the_tab_contract(booted, spa_build):
    """With a build /inbox is the SPA shell, a JSON client still gets the
    document, and without the build the server page answers (037-8)."""
    server_harness.assert_tab_contract(
        booted, "/inbox", ["waiting", "dismissed", "sampleData", "counts"],
        spa=spa_build, server_marker="<h1>Inbox</h1>")


def test_inbox_actions_keep_their_form_answers_with_the_spa_build(booted, spa_build):
    """The shell owns the GET only: a form post still answers with its 303
    back to the page, carrying the notice."""
    auth = booted.exchange()
    status, _h, body = booted.post_json("/inbox/cards", NEW_CARD, auth)
    assert status == 201
    card_id = json.loads(body)["id"]
    headers = booted.exchange()
    headers.update({
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": "0",
    })
    status, response_headers, _body = booted.request(
        "POST", f"/inbox/cards/{card_id}/accept", headers, b"")
    assert status == 303
    assert response_headers["Location"].startswith("/inbox?notice=")

    # And the redirect's landing is still the shell, not a server page.
    status, _h, body = _get(booted, "/inbox?notice=The+card+was+accepted.")
    assert status == 200
    assert body.decode("utf-8").replace("\r\n", "\n") == spa_build.shell


def test_inbox_subpaths_are_never_the_spa_shell(booted, spa_build):
    """Only /inbox itself is the shell: a subpath, GET or POST, is the
    server's own 404 page even while the bundle is installed (037-8)."""
    status, _h, body = _get(booted, "/inbox/anything")
    assert status == 404
    page = body.decode("utf-8").replace("\r\n", "\n")
    assert page != spa_build.shell
    assert '<div id="root">' not in page
    assert "Nothing here" in page

    auth = booted.exchange()
    status, _h, body = booted.post_json("/inbox/anything", {}, auth)
    assert status == 404
    page = body.decode("utf-8").replace("\r\n", "\n")
    assert page != spa_build.shell
    assert '<div id="root">' not in page
