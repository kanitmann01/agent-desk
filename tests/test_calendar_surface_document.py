"""The Calendar surface's JSON document (ticket 037-5, issue #603).

GET /calendar answers a fetch client (Accept: application/json) with one
document: the same view the server page renders - configured state, cause,
generatedAt, today, week (prep and conflict marks on every event), the
page's notice and the offline flag. Without the header the server page is
unchanged, and no new route is added.
"""

import json
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.calendar.watcher import Adapters as CalendarAdapters
from nexuusbot.calendar.watcher import CalendarBridge

NOW = datetime.now().astimezone().replace(microsecond=0)

# Two overlapping meetings today (so both carry the conflict mark) and
# one tomorrow, inside the page's seven-day window.
FIXTURE_DOC = {
    "generatedAt": NOW.isoformat(),
    "events": [
        {
            "id": "evt-1",
            "subject": "Q4 pipeline review",
            "start": NOW.replace(hour=14, minute=0).isoformat(),
            "end": NOW.replace(hour=15, minute=0).isoformat(),
            "location": "Room Beaufort",
            "attendees": 6,
        },
        {
            "id": "evt-2",
            "subject": "Budget sign-off",
            "start": NOW.replace(hour=14, minute=30).isoformat(),
            "end": NOW.replace(hour=15, minute=30).isoformat(),
        },
        {
            "id": "evt-3",
            "subject": "Vendor call",
            "start": (NOW + timedelta(days=1)).replace(
                hour=10, minute=0).isoformat(),
            "end": (NOW + timedelta(days=1)).replace(
                hour=11, minute=0).isoformat(),
        },
    ],
}


def _bridge(db_path: Path, calendar_file: Path) -> CalendarBridge:
    def read_calendar():
        if calendar_file.is_file():
            return str(calendar_file), calendar_file.read_bytes()
        return None

    adapters = CalendarAdapters(
        read_calendar=read_calendar, clock=lambda: NOW.timestamp())
    return CalendarBridge(sqlite3.connect(db_path, check_same_thread=False),
                          adapters)


def _get(booted, path: str, accept: str = ""):
    headers = booted.exchange()
    if accept:
        headers["Accept"] = accept
    return booted.request("GET", path, headers)


def _document(booted, path: str = "/calendar", accept: str = "application/json"):
    status, headers, body = _get(booted, path, accept)
    assert status == 200, path
    assert headers["Content-Type"].startswith("application/json"), path
    return json.loads(body)


# The keys the document promises by name: the page's whole view, then the
# page state around it.
VIEW_KEYS = ["configured", "state", "cause", "path", "generatedAt", "today", "week"]
PAGE_KEYS = ["notice", "noticeKind", "offline"]


@pytest.fixture()
def booted(tmp_path):
    watched = tmp_path / "calendar_sync.json"
    watched.write_text(json.dumps(FIXTURE_DOC), encoding="utf-8")
    server = server_harness.Booted(
        calendar=_bridge(tmp_path / "calendar.sqlite3", watched))
    server.watched = watched
    try:
        yield server
    finally:
        if server.server.calendar is not None:
            server.server.calendar.stop_polling()
        server.close()


@pytest.fixture()
def auth(booted):
    return booted.exchange()


def test_calendar_json_read_carries_the_page_view(booted, auth):
    booted.post_json("/sources/calendar-bridge/retest", {}, auth)
    document = _document(booted)
    for key in VIEW_KEYS + PAGE_KEYS:
        assert key in document, f"/calendar JSON is missing {key!r}"
    assert document["configured"] is True
    assert document["state"] == "healthy"
    assert document["cause"] == ""
    assert document["path"].endswith("calendar_sync.json")
    assert document["offline"] is False
    assert document["generatedAt"] == NOW.isoformat()
    # Today's meetings, soonest first, each with its prep list and the
    # conflict mark the overlapping pair earns.
    assert [row["subject"] for row in document["today"]] == [
        "Q4 pipeline review", "Budget sign-off"]
    assert all(row["conflict"] for row in document["today"])
    assert all(row["prep"] for row in document["today"])
    # The week keeps the days that carry meetings, tomorrow included.
    week_days = [day["date"] for day in document["week"]]
    assert NOW.date().isoformat() in week_days
    assert (NOW + timedelta(days=1)).date().isoformat() in week_days
    tomorrow = next(day for day in document["week"]
                    if day["date"] == (NOW + timedelta(days=1)).date().isoformat())
    assert tomorrow["events"][0]["subject"] == "Vendor call"
    assert tomorrow["events"][0]["conflict"] is False


def test_calendar_json_read_carries_the_notice(booted):
    document = _document(booted, "/calendar?notice=Calendar%20saved&notice_kind=alert")
    assert document["notice"] == "Calendar saved"
    assert document["noticeKind"] == "alert"


def test_calendar_empty_state_is_the_document():
    server = server_harness.Booted()
    try:
        document = _document(server)
    finally:
        server.close()
    assert document["configured"] is True
    assert document["state"] == "empty"
    assert document["offline"] is False
    assert document["generatedAt"] is None
    assert document["today"] == [] and document["week"] == []


def test_calendar_disabled_state_is_representable(booted):
    booted.server.settings.set("calendar_enabled", False)
    document = _document(booted)
    assert document["configured"] is True
    assert document["state"] == "disabled"
    assert document["offline"] is True
    assert document["today"] == [] and document["week"] == []
    # The server view is deleted (037-16); the document above is the contract.


def test_calendar_off_state_is_representable(booted):
    booted.server.calendar = None
    document = _document(booted)
    assert document["configured"] is False
    assert document["state"] == "off"
    assert document["offline"] is True
    assert document["today"] == [] and document["week"] == []
    # The server view is deleted (037-16); the document above is the contract.


def test_calendar_unreadable_state_is_representable(booted, auth):
    booted.watched.write_text("this is not a calendar", encoding="utf-8")
    booted.post_json("/sources/calendar-bridge/retest", {}, auth)
    document = _document(booted)
    assert document["state"] == "unreadable"
    assert document["offline"] is False
    assert document["cause"].startswith("Can't read the calendar file")
    assert document["today"] == [] and document["week"] == []
    # The server view is deleted (037-16); the document above is the contract.


def test_calendar_stale_state_is_representable(booted, auth):
    old = json.loads(json.dumps(FIXTURE_DOC))
    old["generatedAt"] = (NOW - timedelta(hours=12)).isoformat()
    booted.watched.write_text(json.dumps(old), encoding="utf-8")
    booted.post_json("/sources/calendar-bridge/retest", {}, auth)
    document = _document(booted)
    assert document["state"] == "stale"
    assert document["offline"] is False
    assert "old" in document["cause"]
    # Stale data still describes the day: the page keeps showing it.
    assert document["today"]


def test_calendar_page_without_the_header_is_the_plain_fallback(booted, auth):
    """037-16: the rendered calendar view is gone; no build answers the one
    plain page, while the JSON document keeps the day's content."""
    booted.post_json("/sources/calendar-bridge/retest", {}, auth)
    status, headers, body = _get(booted, "/calendar")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "<h1>Calendar</h1>" in page
    assert "The interface files are not built in this checkout" in page
    document = _document(booted)
    assert document["today"]


def test_calendar_tab_serves_the_spa_shell_the_document_and_the_fallback(
        booted, monkeypatch, tmp_path):
    """037-6: with a build, GET /calendar is the shell; JSON keeps its
    document; without the build the rendered page is unchanged."""
    spa = server_harness.install_spa(monkeypatch, tmp_path)
    server_harness.assert_tab_contract(
        booted, "/calendar", VIEW_KEYS + PAGE_KEYS,
        spa=spa, server_marker="<h1>Calendar</h1>")


def test_a_subpath_is_not_the_tab_and_never_answers_the_shell(
        booted, monkeypatch, tmp_path):
    """The route table owns the tab by its exact path, so /calendar/extra is
    not this surface: it answers the desk's not-found body, not index.html.
    """
    spa = server_harness.install_spa(monkeypatch, tmp_path)
    for path in ("/calendar/extra", "/calendar/"):
        status, _headers, body = _get(booted, path)
        assert status == 404, path
        assert body.decode("utf-8").replace("\r\n", "\n") != spa.shell, path


def test_calendar_query_still_reaches_the_shell_and_the_document(
        booted, monkeypatch, tmp_path):
    """The tab path with its notice query is still the SPA address, and
    the notice rides the JSON document."""
    spa = server_harness.install_spa(monkeypatch, tmp_path)
    spa.serve()
    status, headers, body = _get(booted, "/calendar?notice=Calendar%20saved")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert body.decode("utf-8").replace("\r\n", "\n") == spa.shell
    document = _document(booted, "/calendar?notice=Calendar%20saved")
    assert document["notice"] == "Calendar saved"


def test_calendar_form_post_keeps_its_redirect_with_the_spa_build(
        booted, monkeypatch, tmp_path):
    """A no-JS form post is an action, not a page: it redirects even when
    the SPA shell exists, and never answers index.html."""
    server_harness.install_spa(monkeypatch, tmp_path).serve()
    headers = booted.exchange()
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    body = b"return_to=%2Fcalendar"
    status, response_headers, answer = booted.request(
        "POST", "/sources/calendar-bridge/retest", headers, body)
    assert status == 303
    assert response_headers["Location"].startswith("/calendar?notice=")
    assert answer == b""
