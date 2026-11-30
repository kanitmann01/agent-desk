"""The connected Outlook calendar: recorded Graph pages in, the bridge's document out.

The collector is fed recorded /me/calendarView pages through a fake
get_json, against a frozen clock, so no test reaches Microsoft. What it
must prove: the window and the UTC preference it asks for, nextLink
paging, cancelled meetings dropped, attendee names kept, a broken row
counted rather than invented, and a connected account beating the
OneDrive flow file.
"""

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_feeder_calendar import BRIDGE_CLOCK_TS, GENERATED_AT
from test_feeder_calendar import TestBridgeWiring as _Wiring

from nexuusbot.calendar.core import parse_calendar_document
from nexuusbot.calendar.watcher import Adapters, CalendarBridge, default_feeder_file, default_read_calendar
from nexuusbot.feeder.calendar_runner import CalendarFeeder
from nexuusbot.microsoft.graph import NOT_CONNECTED_CAUSE, GraphCalendarCollector

FIXTURES = ROOT / "tests" / "fixtures" / "graph"
NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc).timestamp()


def recorded(*names):
    """A get_json that replays recorded pages in order and logs each request."""
    pages = [json.loads((FIXTURES / name).read_text(encoding="utf-8")) for name in names]
    calls = []

    def get_json(url, headers=None):
        calls.append((url, headers or {}))
        return pages[len(calls) - 1]

    return get_json, calls


def collector(get_json, connected=True):
    return GraphCalendarCollector(lambda: connected, get_json, clock=lambda: NOW)


def test_the_collector_pages_skips_cancelled_and_keeps_attendee_names():
    get_json, calls = recorded("calendar_page1.json", "calendar_page2.json")
    batch = collector(get_json).collect(datetime.now(timezone.utc), 500)

    assert [e.subject for e in batch.events] == ["Pipeline review", "Quarterly plan with Northwind"]
    review = batch.events[0]
    assert review.attendee_names == ("Priya Sharma", "dana@contoso.com")
    assert review.attendees == 2
    assert review.location == "Room 4"
    assert review.start == datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc)
    assert review.end.tzinfo is not None
    assert batch.skipped == 1  # the row without a start time
    assert batch.complete is True

    first_url, first_headers = calls[0]
    assert first_headers["Prefer"] == 'outlook.timezone="UTC"'
    query = parse_qs(urlsplit(first_url).query)
    start = datetime.fromisoformat(query["startDateTime"][0])
    end = datetime.fromisoformat(query["endDateTime"][0])
    local_midnight = datetime.fromtimestamp(NOW).astimezone().replace(
        hour=0, minute=0, second=0, microsecond=0)
    assert start == local_midnight
    assert (end - start).days == 15  # today plus the next fortnight
    assert "body" not in query["$select"][0]
    assert calls[1][0].endswith("%24skip=2")  # the nextLink was followed as given


def test_the_limit_stops_paging():
    get_json, calls = recorded("calendar_page1.json", "calendar_page2.json")
    batch = collector(get_json).collect(datetime.now(timezone.utc), 1)
    assert len(calls) == 1
    assert [e.subject for e in batch.events] == ["Pipeline review"]


def test_without_a_connected_account_the_collector_says_so():
    get_json, calls = recorded()
    assert collector(get_json, connected=False).available() == (False, NOT_CONNECTED_CAUSE)
    assert calls == []


def test_the_feeder_writes_a_document_the_bridge_parses(tmp_path):
    get_json, _ = recorded("calendar_page1.json", "calendar_page2.json")
    path = tmp_path / "calendar-feeder.json"
    status = CalendarFeeder([collector(get_json)], path, clock=lambda: NOW).run_once()

    assert status["collector"] == "microsoft"
    assert status["written"] == 2 and status["skipped"] == 1
    document = parse_calendar_document(json.loads(path.read_text(encoding="utf-8")))
    assert document.events[0].attendee_names == ("Priya Sharma", "dana@contoso.com")


def test_an_empty_calendar_is_written_as_a_free_fortnight(tmp_path):
    path = tmp_path / "calendar-feeder.json"
    path.write_text(json.dumps({"generatedAt": GENERATED_AT.isoformat(),
                                "events": [{"id": "old", "start": GENERATED_AT.isoformat()}]}))
    empty = lambda url, headers=None: {"value": []}  # noqa: E731
    CalendarFeeder([collector(empty)], path, clock=lambda: NOW).run_once()
    assert json.loads(path.read_text(encoding="utf-8"))["events"] == []


class TestConnectedPrecedence:
    w = _Wiring()  # its OneDrive and feeder-file helpers, not its tests

    def bridge(self, connected):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        adapters = Adapters(read_calendar=default_read_calendar, clock=lambda: BRIDGE_CLOCK_TS)
        return CalendarBridge(conn, adapters, llm=lambda p: "", connected=lambda: connected)

    def test_a_connected_account_beats_the_onedrive_file(self, monkeypatch, tmp_path):
        home = self.w.fake_home(monkeypatch, tmp_path)
        self.w.plant_onedrive(home)
        self.w.write_feeder_file(tmp_path, subject="From Outlook")
        assert self.bridge(True).poll()["path"] == str(default_feeder_file())

    def test_without_the_account_the_onedrive_file_still_wins(self, monkeypatch, tmp_path):
        home = self.w.fake_home(monkeypatch, tmp_path)
        onedrive = self.w.plant_onedrive(home)
        self.w.write_feeder_file(tmp_path)
        assert self.bridge(False).poll()["path"] == str(onedrive)

    def test_the_env_override_still_beats_the_account(self, monkeypatch, tmp_path):
        self.w.fake_home(monkeypatch, tmp_path)
        self.w.write_feeder_file(tmp_path)
        monkeypatch.setenv("AGENTDESK_CALENDAR_FILE", "")
        assert self.bridge(True).poll()["state"] == "empty"
