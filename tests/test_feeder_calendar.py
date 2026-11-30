"""The calendar reminder feeder: Outlook reminders without the cloud flow.

Every collector test builds its own notification store with the real
Windows schema under tmp_path (the test_feeder_wpn fixture technique), so
no test opens the live %LOCALAPPDATA% store. The toast XML carries a
sentinel in the third text node, the preview line; it must never reach
an event. The writer must produce bytes the calendar bridge's own parser
accepts, the runner must record skipped unparsable reminders honestly,
and the bridge must keep the flow file ahead of the reminder feed.
"""

import dataclasses
import json
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from test_feeder_wpn import NOW, OUTLOOK, OTHER, SENTINEL, make_store, toast

from nexuusbot.calendar.core import CalendarEvent, parse_calendar_document
from nexuusbot.calendar.watcher import (
    Adapters,
    CalendarBridge,
    default_calendar_candidates,
    default_feeder_file,
    default_read_calendar,
)
from nexuusbot.feeder.calendar_contract import ReminderBatch, ReminderCollector
from nexuusbot.feeder.calendar_runner import CALENDAR_NO_COLLECTOR_CAUSE, CalendarFeeder
from nexuusbot.feeder.calendar_writer import render_calendar_document, write_calendar
from nexuusbot.feeder.collectors.wpn_reminders import WpnReminderCollector, event_from_texts
from nexuusbot.feeder.collectors.wpn_store import (
    MISSING_STORE_CAUSE,
    NO_HANDLER_CAUSE,
    NOT_WINDOWS_CAUSE,
)
from nexuusbot.feeder.platform import default_reminder_collectors
from nexuusbot.settings import DEFAULTS, TOGGLES

GENERATED_AT = datetime(2026, 11, 25, 8, 0, tzinfo=timezone.utc)
BRIDGE_CLOCK_TS = GENERATED_AT.timestamp() + 3600  # the bridge reads an hour later
# An event the bridge still expects: two hours ahead of its frozen clock.
FUTURE_START = datetime.fromtimestamp(BRIDGE_CLOCK_TS).astimezone() + timedelta(hours=2)
BOARD_REVIEW = ("Reminder: Board review", "10:00 AM, 11/25/2026")
ONE_ON_ONE = ("Reminder: 1:1 with Dana", "2:30 PM, 11/26/2026")


def future_event(subject: str, event_id: str = "wpn-reminder-1-910001") -> CalendarEvent:
    """One reminder-shaped event the frozen clock still looks forward to."""
    return CalendarEvent(id=event_id, subject=subject, start=FUTURE_START,
                         end=FUTURE_START)


def reminder_rows() -> list[tuple]:
    """The reminder-shaped store: good reminders, a duplicate toast, an
    unparsable time, a plain mail toast, and another app's reminder."""
    return [
        (OUTLOOK, 910001, "toast", toast(*BOARD_REVIEW, SENTINEL), NOW - timedelta(seconds=100)),
        (OUTLOOK, 910002, "toast", toast(*ONE_ON_ONE, SENTINEL), NOW - timedelta(seconds=200)),
        # A second toast for the same event (banner and condensed arrive
        # as two rows): one event, not two.
        (OUTLOOK, 910003, "toast", toast(*BOARD_REVIEW, SENTINEL), NOW - timedelta(seconds=50)),
        (OUTLOOK, 910004, "toast", toast("Reminder: Budget sync", "tomorrow-ish, someday", SENTINEL),
         NOW - timedelta(seconds=60)),
        (OUTLOOK, 910005, "toast", toast("Example Sender", "Quarterly Report Q3", SENTINEL),
         NOW - timedelta(seconds=70)),
        (OTHER, 910006, "toast", toast("Reminder: Fake", "9:00 AM, 11/25/2026", SENTINEL),
         NOW - timedelta(seconds=5)),
    ]


@pytest.fixture
def store(tmp_path):
    return make_store(tmp_path / "wpndatabase.db", reminder_rows())


class _batch_collector:
    """A reminder collector that always answers one fixed batch."""

    name = "fake"

    def __init__(self, events, skipped=0) -> None:
        self.batch = ReminderBatch(events=list(events), skipped=skipped)

    def available(self):
        return True, ""

    def collect(self, since, limit):
        return self.batch


class _down_collector:
    name = "fake"

    def __init__(self, name, cause) -> None:
        self.name = name
        self.cause = cause

    def available(self):
        return False, self.cause

    def collect(self, since, limit):
        return ReminderBatch([], 0)


class _raising_collector:
    name = "fake"

    def available(self):
        return True, ""

    def collect(self, since, limit):
        raise RuntimeError("the fake collector failed")


class TestReminderCollector:
    def test_the_collector_satisfies_the_reminder_contract_and_names_itself(self, store):
        collector = WpnReminderCollector(store_path=store)
        assert isinstance(collector, ReminderCollector)
        assert collector.name == "wpn-reminders"
        assert collector.available() == (True, "")

    def test_reminder_toasts_become_calendar_events(self, store):
        collector = WpnReminderCollector(store_path=store)
        batch = collector.collect(NOW - timedelta(seconds=300), limit=10)
        subjects = [event.subject for event in batch.events]
        assert subjects == ["Board review", "1:1 with Dana"]
        board = batch.events[0]
        assert board.start.date() == date(2026, 11, 25)
        assert (board.start.hour, board.start.minute) == (10, 0)
        assert board.start.tzinfo is not None  # aware local, like the bridge parses
        assert board.end == board.start  # reminders carry no end time
        assert board.location == ""
        assert board.attendees == 0
        # The duplicate toast (910003) arrived newest, so it is the row
        # the dedupe kept for the Board review event.
        assert board.id.endswith("910003")
        dana = batch.events[1]
        assert dana.start.date() == date(2026, 11, 26)
        assert (dana.start.hour, dana.start.minute) == (14, 30)

    def test_non_reminder_and_non_outlook_rows_yield_nothing(self, store):
        collector = WpnReminderCollector(store_path=store)
        batch = collector.collect(NOW - timedelta(seconds=300), limit=10)
        assert all("Quarterly" not in event.subject for event in batch.events)
        assert all("Fake" not in event.subject for event in batch.events)
        assert batch.skipped == 1  # only the Outlook row with an unreadable time

    def test_the_preview_sentinel_never_appears_in_any_output(self, store):
        collector = WpnReminderCollector(store_path=store)
        batch = collector.collect(NOW - timedelta(seconds=300), limit=10)
        for event in batch.events:
            for field in dataclasses.fields(event):
                assert SENTINEL not in str(getattr(event, field.name))
        assert SENTINEL not in repr(batch)

    def test_a_rerun_is_idempotent(self, store):
        collector = WpnReminderCollector(store_path=store)
        since = NOW - timedelta(seconds=300)
        assert collector.collect(since, 10) == collector.collect(since, 10)

    def test_an_unparsable_time_is_skipped_never_invented(self, store):
        collector = WpnReminderCollector(store_path=store)
        batch = collector.collect(NOW - timedelta(seconds=300), limit=10)
        assert batch.skipped == 1
        assert all("Budget sync" not in event.subject for event in batch.events)

    def test_duplicate_toasts_of_one_event_yield_one_event(self, tmp_path):
        path = make_store(tmp_path / "wpndatabase.db", reminder_rows()[:3])
        batch = WpnReminderCollector(store_path=path).collect(
            NOW - timedelta(seconds=300), limit=10)
        assert len(batch.events) == 2
        assert len({event.id for event in batch.events}) == 2
        assert all(event.id.endswith(("910001", "910002", "910003"))
                   for event in batch.events)

    def test_the_limit_and_the_since_window_are_honoured(self, store):
        collector = WpnReminderCollector(store_path=store)
        assert collector.collect(NOW, 0) == ReminderBatch([], 0)
        recent = collector.collect(NOW - timedelta(seconds=55), limit=10)
        assert [event.subject for event in recent.events] == ["Board review"]

    def test_event_from_texts_reads_the_pinned_reminder_shape(self):
        event = event_from_texts(1, 910001, BOARD_REVIEW)
        assert event is not None
        assert event.subject == "Board review"
        assert "910001" in event.id
        assert event_from_texts(1, 910002, ("Example Sender", "A subject")) is None

    def test_off_windows_or_a_missing_store_reports_the_cause(self, tmp_path, monkeypatch):
        missing = WpnReminderCollector(store_path=tmp_path / "absent.db")
        assert missing.available() == (False, MISSING_STORE_CAUSE)
        monkeypatch.setattr(sys, "platform", "darwin")
        ok, cause = WpnReminderCollector(store_path=tmp_path / "absent.db").available()
        assert ok is False and cause == NOT_WINDOWS_CAUSE

    def test_a_store_without_an_outlook_handler_says_why(self, tmp_path):
        path = make_store(tmp_path / "wpndatabase.db", [
            (OTHER, 1, "toast", toast("Other App", "Other subject", SENTINEL), NOW)])
        con = sqlite3.connect(path)
        try:
            con.execute("DELETE FROM NotificationHandler WHERE PrimaryId = ?", (OUTLOOK,))
            con.commit()
        finally:
            con.close()
        collector = WpnReminderCollector(store_path=path)
        assert collector.available() == (False, NO_HANDLER_CAUSE)
        with pytest.raises(RuntimeError, match="Outlook notification handler"):
            collector.collect(NOW - timedelta(days=1), 10)

    def test_the_platform_branch_offers_the_windows_reader_alone(self):
        assert [type(c) for c in default_reminder_collectors("win32")] == [WpnReminderCollector]
        assert default_reminder_collectors("darwin") == ()
        assert default_reminder_collectors("linux") == ()


class TestCalendarWriter:
    def events(self):
        return [
            event_from_texts(1, 910002, ONE_ON_ONE),
            event_from_texts(1, 910001, BOARD_REVIEW),
        ]

    def test_the_written_document_parses_with_the_bridge_parser(self, tmp_path):
        target = tmp_path / "calendar-feeder.json"
        written = write_calendar(self.events(), target, generated_at=GENERATED_AT)
        assert written == 2
        document = parse_calendar_document(json.loads(target.read_text(encoding="utf-8")))
        assert document.generated_at == GENERATED_AT
        assert [event.subject for event in document.events] == ["Board review", "1:1 with Dana"]
        assert all(event.location == "" and event.attendees == 0
                   and event.end == event.start for event in document.events)

    def test_the_write_is_deterministic(self, tmp_path):
        target = tmp_path / "calendar-feeder.json"
        write_calendar(self.events(), target, generated_at=GENERATED_AT)
        first = target.read_bytes()
        write_calendar(self.events(), target, generated_at=GENERATED_AT)
        assert target.read_bytes() == first

    def test_the_write_is_atomic_and_replaces_the_previous_file(self, tmp_path):
        target = tmp_path / "calendar-feeder.json"
        target.write_bytes(b"previous")
        write_calendar(self.events()[:1], target, generated_at=GENERATED_AT)
        assert json.loads(target.read_text(encoding="utf-8"))["events"]
        assert list(tmp_path.glob("*.tmp")) == []

    def test_the_document_shape_carries_the_flow_contract_keys(self, tmp_path):
        target = tmp_path / "calendar-feeder.json"
        write_calendar(self.events()[:1], target, generated_at=GENERATED_AT)
        payload = json.loads(target.read_text(encoding="utf-8"))
        assert set(payload) == {"generatedAt", "events"}
        assert set(payload["events"][0]) == {
            "id", "subject", "start", "end", "location", "attendees"}

    def test_the_renderer_holds_no_surprise_keys(self):
        document = render_calendar_document(self.events()[:1], GENERATED_AT)
        assert set(document) == {"generatedAt", "events"}


class TestCalendarRunner:
    def make_feeder(self, tmp_path, collectors):
        return CalendarFeeder(
            collectors=list(collectors),
            path=tmp_path / "calendar-feeder.json",
            clock=lambda: GENERATED_AT.timestamp(),
            status_path=tmp_path / "calendar-feeder-status.json",
            lock_path=tmp_path / "calendar-feeder.lock",
            platform="test-os",
        )

    def test_a_pass_writes_the_document_and_records_ok(self, tmp_path):
        events = [event_from_texts(1, 910001, BOARD_REVIEW)]
        feeder = self.make_feeder(tmp_path, [_batch_collector(events, skipped=2)])
        status = feeder.run_once()
        assert status["lastResult"] == "ok"
        assert status["collector"] == "fake"
        assert status["written"] == 1
        assert status["skipped"] == 2
        assert status["platform"] == "test-os"
        document = parse_calendar_document(
            json.loads((tmp_path / "calendar-feeder.json").read_text(encoding="utf-8")))
        assert document.generated_at == GENERATED_AT
        assert [event.subject for event in document.events] == ["Board review"]

    def test_a_pass_with_no_reminders_writes_no_empty_document(self, tmp_path):
        feeder = self.make_feeder(tmp_path, [_batch_collector([], skipped=0)])
        status = feeder.run_once()
        assert status["lastResult"] == "ok"
        assert status["written"] == 0
        assert not (tmp_path / "calendar-feeder.json").exists()

    def test_an_unavailable_collector_records_the_cause(self, tmp_path):
        feeder = self.make_feeder(tmp_path, [_down_collector("fake", "cannot read today")])
        status = feeder.run_once()
        assert status["lastResult"] == "unavailable"
        assert status["lastError"] == "cannot read today"
        assert status["written"] == 0
        assert not (tmp_path / "calendar-feeder.json").exists()

    def test_no_collector_at_all_names_that_honestly(self, tmp_path):
        status = self.make_feeder(tmp_path, []).run_once()
        assert status["lastResult"] == "unavailable"
        assert status["lastError"] == CALENDAR_NO_COLLECTOR_CAUSE

    def test_a_failing_pass_becomes_an_error_never_a_raise(self, tmp_path):
        feeder = self.make_feeder(tmp_path, [_raising_collector()])
        status = feeder.run_once()
        assert status["lastResult"] == "error"
        assert "fake" in status["lastError"]
        assert not (tmp_path / "calendar-feeder.json").exists()

    def test_the_status_is_persisted_for_a_restart(self, tmp_path):
        feeder = self.make_feeder(tmp_path, [_batch_collector([], 0)])
        feeder.run_once()
        saved = json.loads(
            (tmp_path / "calendar-feeder-status.json").read_text(encoding="utf-8"))
        assert saved["lastResult"] == "ok"


class TestBridgeWiring:
    def fake_home(self, monkeypatch, tmp_path) -> Path:
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.delenv("AGENTDESK_CALENDAR_FILE", raising=False)
        monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
        return tmp_path

    def plant_onedrive(self, home: Path) -> Path:
        target = home / "OneDrive" / "agent-desk" / "calendar_sync.json"
        target.parent.mkdir(parents=True)
        write_calendar([future_event("Flow meeting")], target,
                       generated_at=GENERATED_AT)
        return target

    def write_feeder_file(self, tmp_path, subject="Reminded meeting") -> Path:
        target = default_feeder_file()
        target.parent.mkdir(parents=True, exist_ok=True)
        write_calendar([future_event(subject)], target, generated_at=GENERATED_AT)
        return target

    def make_bridge(self, feeder=None, fetch_status=None):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        adapters = Adapters(read_calendar=default_read_calendar,
                            clock=lambda: BRIDGE_CLOCK_TS)
        return CalendarBridge(conn, adapters, llm=lambda p: "",
                              feeder=feeder, fetch_status=fetch_status)

    def feeder_that_writes(self, tmp_path, calls):
        """A feeder stand-in: writes the file, then reports like the runner."""
        def run():
            calls.append(1)
            self.write_feeder_file(tmp_path)
            return {"lastResult": "ok", "collector": "wpn-reminders", "written": 1,
                    "skipped": 0, "lastRunTs": GENERATED_AT.timestamp()}
        return run

    def test_the_feeder_file_is_the_last_candidate_after_onedrive(self, monkeypatch, tmp_path):
        home = self.fake_home(monkeypatch, tmp_path)
        plain = self.plant_onedrive(home)
        company = home / "OneDrive - Contoso" / "agent-desk" / "calendar_sync.json"
        company.parent.mkdir(parents=True)
        company.write_bytes(b"{}")

        candidates = default_calendar_candidates()
        assert candidates[-1] == default_feeder_file()
        assert candidates.index(plain) < candidates.index(company)
        assert candidates.index(company) < candidates.index(candidates[-1])

    def test_the_env_override_stays_exclusive(self, monkeypatch, tmp_path):
        self.fake_home(monkeypatch, tmp_path)
        monkeypatch.setenv("AGENTDESK_CALENDAR_FILE", str(tmp_path / "elsewhere.json"))
        assert default_calendar_candidates() == [Path(tmp_path / "elsewhere.json")]

    def test_the_feeder_file_lives_in_the_data_folder_never_onedrive(self, monkeypatch, tmp_path):
        home = self.fake_home(monkeypatch, tmp_path)
        assert default_feeder_file() == tmp_path / "data" / "calendar-feeder.json"
        monkeypatch.delenv("AGENTDESK_DATA", raising=False)
        assert default_feeder_file() == home / ".agent-desk" / "calendar-feeder.json"

    def test_the_data_dir_resolution_cannot_drift_from_the_apps(self, monkeypatch, tmp_path):
        from nexuusbot.server.app import default_data_dir

        self.fake_home(monkeypatch, tmp_path)
        assert default_data_dir() == Path(tmp_path / "data")
        monkeypatch.delenv("AGENTDESK_DATA", raising=False)
        assert default_data_dir() == Path.home() / ".agent-desk"

    def test_with_the_feeder_on_and_no_flow_file_the_bridge_reads_the_feed(
            self, monkeypatch, tmp_path):
        self.fake_home(monkeypatch, tmp_path)
        feeder_file = self.write_feeder_file(tmp_path)
        calls = []
        bridge = self.make_bridge(feeder=self.feeder_that_writes(tmp_path, calls))
        status = bridge.poll()
        assert status["state"] == "healthy"
        assert status["path"] == str(feeder_file)
        assert calls == [1]  # the pass ran once, ahead of the read
        assert status["fetch"]["written"] == 1

    def test_the_flow_file_still_beats_the_reminder_feed(self, monkeypatch, tmp_path):
        home = self.fake_home(monkeypatch, tmp_path)
        onedrive = self.plant_onedrive(home)
        self.write_feeder_file(tmp_path)
        bridge = self.make_bridge(feeder=self.feeder_that_writes(tmp_path, []))
        status = bridge.poll()
        assert status["path"] == str(onedrive)
        assert status["state"] == "healthy"

    def test_an_explicit_choice_beats_both(self, monkeypatch, tmp_path):
        from nexuusbot.calendar.store import set_calendar_path

        home = self.fake_home(monkeypatch, tmp_path)
        self.plant_onedrive(home)
        self.write_feeder_file(tmp_path)
        chosen = tmp_path / "chosen" / "mine.json"
        chosen.parent.mkdir(parents=True)
        write_calendar([future_event("Mine", "evt-mine")], chosen,
                       generated_at=GENERATED_AT)

        bridge = self.make_bridge(feeder=self.feeder_that_writes(tmp_path, []))
        set_calendar_path(bridge.conn, str(chosen))
        assert bridge.poll()["path"] == str(chosen)

    def test_a_failing_feeder_pass_never_stops_the_poll(self, monkeypatch, tmp_path):
        self.fake_home(monkeypatch, tmp_path)

        def feeder():
            raise RuntimeError("the reminder pass broke")

        bridge = self.make_bridge(feeder=feeder)
        status = bridge.poll()
        assert status["state"] == "empty"
        assert status["fetch"]["lastResult"] == "error"
        assert "reminder" in status["fetch"]["lastError"]

    def test_poll_without_a_feeder_or_seed_carries_no_fetch_key(self):
        assert "fetch" not in self.make_bridge().poll()

    def test_fetch_now_runs_one_pass_and_rereads(self, monkeypatch, tmp_path):
        self.fake_home(monkeypatch, tmp_path)
        calls = []
        bridge = self.make_bridge(feeder=self.feeder_that_writes(tmp_path, calls))
        status = bridge.fetch_now()
        assert calls == [1]  # one pass, not one per read
        assert status["fetch"]["written"] == 1
        assert status["state"] == "healthy"

    def test_fetch_now_without_a_feeder_answers_none(self):
        assert self.make_bridge().fetch_now() is None

    def test_the_day_view_does_not_carry_the_feeder_status(self, monkeypatch, tmp_path):
        self.fake_home(monkeypatch, tmp_path)
        self.write_feeder_file(tmp_path)
        bridge = self.make_bridge(feeder=lambda: {"lastResult": "ok", "written": 1})
        bridge.poll()
        assert "fetch" not in bridge.day_view()

    def test_set_feeder_flips_the_wiring_live(self):
        bridge = self.make_bridge()
        assert bridge.fetch_now() is None
        bridge.set_feeder(lambda: {"lastResult": "ok", "written": 0})
        assert bridge.fetch_now()["fetch"]["written"] == 0
        bridge.set_feeder(None)
        assert bridge.fetch_now() is None

    def test_a_seeded_status_keeps_the_card_honest_across_a_restart(self):
        seeded = {"lastResult": "ok", "written": 3, "lastRunTs": 1.0}
        bridge = self.make_bridge(fetch_status=seeded)
        assert bridge.status()["fetch"] == seeded


class TestSettingsRegistry:
    def test_the_toggle_exists_with_a_false_default(self):
        assert TOGGLES["calendar_feeder"] is False
        assert DEFAULTS["calendar_feeder"] is False

    def test_the_store_round_trips_the_toggle(self):
        from nexuusbot.settings import SettingsStore

        settings = SettingsStore(sqlite3.connect(":memory:"))
        assert settings.get("calendar_feeder") is False
        settings.set("calendar_feeder", True)
        assert settings.get("calendar_feeder") is True
        assert settings.toggle("calendar_feeder") is False


def _hermetic_env(monkeypatch, tmp_path) -> None:
    """Pin the env so a server test reads no real store and no real data."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "no-store"))
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("AGENTDESK_CALENDAR_FILE", raising=False)


def test_the_toggle_is_accepted_and_the_block_renders(monkeypatch, tmp_path):
    _hermetic_env(monkeypatch, tmp_path)
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json("/settings/toggle", {"key": "calendar_feeder"}, auth)
        assert status == 200
        assert json.loads(body) == {"key": "calendar_feeder", "value": True}
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        assert "Calendar reminders" in page
        assert "Reminders only, not a calendar" in page
        assert "data-setting='calendar_feeder'" in page
        assert "/settings/calendar/fetch-now" in page
        # The block sits after the Outlook alerts block, inside the sources card.
        assert page.index("Outlook alerts") < page.index("Calendar reminders")
        assert page.index("id='sources'") < page.index("Calendar reminders")
    finally:
        booted.close()


def test_the_tools_card_switch_order_and_the_fetch_route(monkeypatch, tmp_path):
    _hermetic_env(monkeypatch, tmp_path)
    calls = []

    def feeder():
        calls.append(1)
        return {"lastResult": "unavailable", "collector": "wpn-reminders",
                "lastError": "No Windows notification store was found on this machine.",
                "written": 0, "skipped": 0}

    bridge = CalendarBridge(
        sqlite3.connect(":memory:", check_same_thread=False),
        Adapters(read_calendar=lambda: None, clock=lambda: BRIDGE_CLOCK_TS),
        llm=lambda p: "",
        feeder=feeder,
    )
    booted = server_harness.Booted(calendar=bridge)
    try:
        auth = booted.exchange()
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        tools = page[page.index("id='sources'"):]
        tools = tools[:tools.index("</section>")]
        assert re.findall(r"data-setting='([^']+)'", tools) == [
            "mail_enabled", "mail_feeder", "calendar_feeder"]
        status, _h, body = booted.post_json("/settings/calendar/fetch-now", {}, auth)
        assert status == 200
        payload = json.loads(body)
        assert payload["ran"] is True
        assert payload["fetch"]["lastResult"] == "unavailable"
        assert calls == [1]
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        assert "No Windows notification store was found" in page
        assert "0 reminders" not in page  # no count in an attention state
        form = dict(auth)
        form["Content-Type"] = "application/x-www-form-urlencoded"
        status, headers, _b = booted.request(
            "POST", "/settings/calendar/fetch-now", form, b"")
        assert status == 303
        # The form post confirms on the page it came back to.
        assert headers["Location"].startswith("/settings?notice=")
        assert "Fetched%20the%20calendar%20reminders%20just%20now." in headers["Location"]
        assert headers["Location"].endswith("#sources")
    finally:
        booted.close()


def test_the_fetch_route_answers_off_when_no_feeder_is_wired(monkeypatch, tmp_path):
    _hermetic_env(monkeypatch, tmp_path)
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json("/settings/calendar/fetch-now", {}, auth)
        assert status == 200
        payload = json.loads(body)
        assert payload["ran"] is False
        assert "off" in payload["error"]
    finally:
        booted.close()


def test_the_touches_page_discloses_the_reminder_reader(monkeypatch, tmp_path):
    _hermetic_env(monkeypatch, tmp_path)
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        page = booted.request("GET", "/what-this-touches", auth)[2].decode("utf-8")
        assert "Calendar reminders" in page
        assert "Reminders only, not a calendar" in page
        assert "starts no scheduled task" in page
    finally:
        booted.close()
