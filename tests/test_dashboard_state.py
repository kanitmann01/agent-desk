"""Both dashboard surfaces agree, and reading them stays a pure read.

One state decides settings, source modes, research and plugin cards for the
server-rendered fallback and GET /api/dashboard. These tests walk each honest
mode through the real HTTP seam and compare the JSON payload with the article
the fallback page draws. The last tests pin the read/spend split: GETs never
spend a pilot view, the explicit view report does.
"""

import json
import os
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.calendar.watcher import Adapters as CalendarAdapters
from nexuusbot.calendar.watcher import CalendarBridge
from nexuusbot.excel.core import WorkbookLocked, WorkbookUnreadable
from nexuusbot.excel.watcher import Adapters as ExcelAdapters
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.excel.xlsx import parse_workbook_bytes
from nexuusbot.plugins.config import InstanceStore
from nexuusbot.plugins.runtime import PluginRuntime
from nexuusbot.server import dashboard_state
from excel_fixtures import base_workbook, make_xlsx
from plugins_fixtures import valid_zip

NOW = datetime(2026, 11, 11, 9, 0, 0).astimezone()


def test_refresh_note_counts_to_the_callers_now_not_the_logs_clock():
    """The note's window ends at the timestamp the dashboard was built
    for; the activity log's own clock stamps rows and does not move the
    window out from under the caller."""
    class Log:
        clock = staticmethod(lambda: 10_000_000.0)

        def __init__(self) -> None:
            self.window = None

        def count_since(self, kind, subject, since, until):
            self.window = (kind, subject, since, until)
            return dashboard_state.REFRESH_NOTE_THRESHOLD

    log = Log()
    note = dashboard_state.refresh_note(log, "excel-watch", 1_000_000.0)
    assert note == "You refreshed this 3 times this week."
    assert log.window == (
        "plugin.refresh", "excel-watch",
        1_000_000.0 - dashboard_state.REFRESH_WINDOW_SECONDS, 1_000_000.0,
    )

CALENDAR_DOC = {
    "generatedAt": NOW.isoformat(),
    "events": [
        {
            "id": "evt-1",
            "subject": "Q4 pipeline review",
            "start": NOW.replace(hour=14).isoformat(),
            "end": NOW.replace(hour=15).isoformat(),
            "location": "Room Beaufort",
            "attendees": 6,
        }
    ],
}

# The bridge's breakdown is a stubbed model call in this suite.
STUB_LLM = lambda prompt: '{"subtasks": ["Read the agenda"], "followups": []}'  # noqa: E731

CHANGED_ROWS = [
    ["Product line", "Units", "Revenue"],
    ["Atlas ERP modules", 44.0, 176000.0],
]


class FixedClock:
    """A clock the test moves, so the 24 h delta window is deterministic."""

    def __init__(self) -> None:
        self.now = NOW.timestamp()

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_calendar(calendar_file: Path | None) -> CalendarBridge:
    """A bridge that reads the file this test writes, through real adapters."""
    def read_calendar():
        if calendar_file is not None and calendar_file.is_file():
            return str(calendar_file), calendar_file.read_bytes()
        return None

    adapters = CalendarAdapters(read_calendar=read_calendar,
                                clock=lambda: NOW.timestamp())
    return CalendarBridge(sqlite3.connect(":memory:", check_same_thread=False),
                          adapters, llm=STUB_LLM)


class WidgetScan(HTMLParser):
    """Collect each rendered article.widget: id, freshness, title and text."""

    def __init__(self) -> None:
        super().__init__()
        self.widgets: list[dict] = []
        self._widget: dict | None = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "article" and "widget" in classes:
            self._widget = {
                "id": attributes.get("data-widget-id"),
                "status": attributes.get("data-freshness-status"),
                "title": "",
                "text": [],
            }
            return
        if self._widget is not None and tag == "h2":
            self._in_title = True

    def handle_endtag(self, tag):
        if self._widget is None:
            return
        if tag == "h2":
            self._in_title = False
        if tag == "article":
            self._widget["text"] = " ".join(" ".join(self._widget["text"]).split())
            self._widget["title"] = " ".join(self._widget["title"].split())
            self.widgets.append(self._widget)
            self._widget = None

    def handle_data(self, data):
        if self._widget is None:
            return
        if self._in_title:
            self._widget["title"] += data
        self._widget["text"].append(data)


def scan_page(page_html: str) -> list[dict]:
    """Every rendered widget on one fallback page, in document order."""
    scan = WidgetScan()
    scan.feed(page_html)
    scan.close()
    return scan.widgets


def widget_by_id(page_html: str, widget_id: str) -> dict:
    """The one rendered widget carrying this id, or a readable failure."""
    found = [w for w in scan_page(page_html) if w["id"] == widget_id]
    assert len(found) == 1, f"expected one {widget_id!r} widget, found {found}"
    return found[0]


@pytest.fixture()
def booted(tmp_path, monkeypatch):
    # The desk keeps preferences and the last-seen snapshots under the data
    # dir, which the gate shares across suites: a test that writes either
    # (the explicit view report records snapshots) must move it first.
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def auth(booted):
    return booted.exchange()


def get_payload(booted, auth) -> dict:
    """GET /api/dashboard, exactly as the SPA reads it."""
    status, headers, body = booted.request("GET", "/api/dashboard", auth)
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    return json.loads(body)


def get_page(booted, auth) -> str:
    """GET /, the server-rendered fallback (conftest keeps the SPA absent)."""
    status, headers, body = booted.request("GET", "/", auth)
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    return body.decode("utf-8")


def install_plugin(booted, auth, tmp_path: Path) -> None:
    """Install the sales fixture plugin over the API, as the desk does."""
    status, _h, out = booted.post_json(
        "/api/plugins/install",
        {"zip_path": str(valid_zip(tmp_path / "plugin.zip")), "source": "zip"},
        auth)
    assert status == 200, out


def pilot_views(booted) -> dict:
    """The stored pilot_views_left per installed plugin."""
    state = booted.server.plugins._read()
    return {plugin_id: entry["pilot_views_left"]
            for plugin_id, entry in state["plugins"].items()}


def test_sales_modes_agree_between_payload_and_rendered_page(booted, auth):
    # Unconfigured: the watch exists, nothing has been registered.
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["sales"]["mode"] == "unconfigured"
    card = widget_by_id(page, "sales-24h")
    assert card["status"] == "attention"
    assert "No workbook is connected yet" in card["text"]

    # No watch at all is the same honest mode, with the same card.
    booted.server.excel.stop_polling()
    booted.server.excel = None
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["sales"]["mode"] == "unconfigured"
    card = widget_by_id(page, "sales-24h")
    assert card["status"] == "attention"
    assert "No workbook is connected yet" in card["text"]

    # The settings toggle is the one cause of the disabled mode.
    status, _h, _b = booted.post_json("/settings/toggle", {"key": "excel_enabled"}, auth)
    assert status == 200
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["flags"]["excelEnabled"] is False
    assert payload["sales"]["mode"] == "disabled"
    card = widget_by_id(page, "sales-24h")
    assert card["status"] == "attention"
    assert "Sales watching is turned off in settings." in card["text"]


def test_sales_live_mode_agrees_with_rendered_card(tmp_path):
    workbook = tmp_path / "Q4-sales.xlsx"
    workbook.write_bytes(base_workbook())
    clock = FixedClock()
    adapters = ExcelAdapters(
        copy_shadow=lambda p: Path(p),
        parse_workbook=lambda p: parse_workbook_bytes(Path(p).read_bytes()),
        clock=clock,
    )
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False), adapters)
    booted = server_harness.Booted(excel=watch)
    try:
        auth = booted.exchange()
        status, _h, _b = booted.post_json(
            "/sources/excel-watch", {"path": str(workbook)}, auth)
        assert status == 200
        payload = get_payload(booted, auth)
        page = get_page(booted, auth)
        assert payload["sales"]["mode"] == "live"
        assert payload["sales"]["status"]["state"] == "first"
        card = widget_by_id(page, "sales-24h")
        assert card["status"] == "fresh"
        assert "First snapshot taken" in card["text"]

        # A changed file one poll later keeps mode and card fresh together.
        workbook.write_bytes(make_xlsx(CHANGED_ROWS))
        clock.advance(24 * 3600)
        booted.post_json("/sources/excel-watch/retest", {}, auth)
        payload = get_payload(booted, auth)
        page = get_page(booted, auth)
        assert payload["sales"]["mode"] == "live"
        assert payload["sales"]["status"]["state"] == "healthy"
        card = widget_by_id(page, "sales-24h")
        assert card["status"] == "fresh"
        assert "Rows changed, 24 h" in card["text"]
    finally:
        watch.stop_polling()
        booted.close()


# The base fixture's one sheet and three headers, mapped as a valid save.
SALES_MAPPING = {
    "sheet": "Data",
    "columns": {
        "deal": "Product line", "region": "Units", "stage": "Units",
        "amount": "Revenue", "close": "Product line",
    },
}

# One owner's workbook with a deals tab and a notes tab. The watch maps the
# deals tab; the tracker is confirmed on the same file and tab, so every
# surface below reads one workbook at one clock.
ONE_NUMBER_DEALS = [
    ["Product line", "Units", "Revenue", "Close"],
    ["Atlas ERP modules", 41, 164000, "2027-01-15"],
    ["Field services", 12, 58000, "2027-02-01"],
    ["Care plans", 7, 22500, "2027-03-01"],
]
ONE_NUMBER_CHANGED = [
    ["Product line", "Units", "Revenue", "Close"],
    ["Atlas ERP modules", 41, 177500, "2027-01-15"],
    ["Field services", 12, 58000, "2027-02-01"],
    ["Care plans", 7, 22500, "2027-03-01"],
]
ONE_NUMBER_NOTES = [["Note", "Amount"], ["Decoy", 999]]
ONE_NUMBER_MAPPING = {
    "sheet": "Declared first",
    "columns": {
        "deal": "Product line", "region": "Units", "stage": "Units",
        "amount": "Revenue", "close": "Close",
    },
}
ONE_NUMBER_TOTAL = 177500 + 58000 + 22500
ONE_NUMBER_NET = 177500 - 164000


def one_number_desk(tmp_path, *, tracker_sheet="Declared first", tracker_column="Revenue"):
    """A workspace holding one two-sheet workbook, a mapped watch and one
    confirmed tracker on the same file.

    The watch is polled once on the first deals snapshot, then the file is
    edited and polled again, so the status carries a real delta as well as a
    total. The tracker's setup preview names its own sheet, which is the
    sheet the card would read.
    """
    from nexuusbot.plugins import setup_flow
    from nexuusbot.plugins.config import MAX_INSTANCE_CAP
    from nexuusbot.plugins.runtime import PluginRuntime
    from excel_fixtures import make_xlsx_reversed_tabs

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    workbook = workspace / "owner.xlsx"
    workbook.write_bytes(make_xlsx_reversed_tabs(ONE_NUMBER_NOTES, ONE_NUMBER_DEALS))
    clock = FixedClock()
    adapters = ExcelAdapters(
        copy_shadow=lambda p: Path(p),
        parse_workbook=lambda p, sheet=None: parse_workbook_bytes(Path(p).read_bytes(), sheet),
        clock=clock,
    )
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False), adapters)
    watch.register(str(workbook))
    watch.set_mapping(ONE_NUMBER_MAPPING)
    watch.poll()

    runtime = PluginRuntime(
        plugins_dir=tmp_path / "plugins",
        data_dir=tmp_path / "plugin-data",
        workspace_dir=workspace,
    )
    runtime.install(ROOT / "registry" / "plugins" / "excel-report", source="dir")
    store = InstanceStore(runtime.data_dir, runtime.workspace_dir)
    store.create("excel-report", "main", "Pipeline")
    store.stage_file("excel-report", "main", workbook)
    setup_flow.preview(runtime, MAX_INSTANCE_CAP, "main", sheet=tracker_sheet,
                       plugin_id="excel-report")
    store.confirm("excel-report", "main", {
        "labelColumn": "Product line" if tracker_sheet == "Declared first" else "Note",
        "valueColumn": tracker_column,
        "aggregate": "sum",
    })

    workbook.write_bytes(make_xlsx_reversed_tabs(ONE_NUMBER_NOTES, ONE_NUMBER_CHANGED))
    clock.advance(60)
    watch.poll()
    return workbook, watch, runtime


def test_one_workbook_reads_one_total_and_one_read_time_on_every_surface(tmp_path):
    """#04: the home brief, the sales tile, the tracker card and the deck
    facts quote one total and one read time for one workbook.

    Totals are compared with totals; the hero's delta is compared with the
    watch delta it renders, never with a total. Any surface computing a
    different total or read time fails here.
    """
    from nexuusbot.presentations.pipeline import gather

    _workbook, watch, runtime = one_number_desk(tmp_path)
    booted = server_harness.Booted(excel=watch, plugins=runtime)
    try:
        auth = booted.exchange()
        payload = get_payload(booted, auth)
        page = get_page(booted, auth)
        sales = payload["sales"]["status"]
        card = next(item for item in payload["plugins"]["cards"]
                    if item["id"] == "excel-report~main")
        tracker = card["payload"]["tracker"]
        deck = gather([], watch.status(), None, {"excel-report"})[0]
    finally:
        watch.stop_polling()
        booted.close()

    # One total: the sales status, the tracker card and the deck facts.
    assert sales["total"] == ONE_NUMBER_TOTAL
    assert float(tracker["value"]) == ONE_NUMBER_TOTAL
    assert f"total Revenue {ONE_NUMBER_TOTAL}" in deck["text"], deck["text"]

    # The sales tile states the same total on the server-rendered page.
    tile = widget_by_id(page, "sales-24h")
    assert f"Total Revenue {ONE_NUMBER_TOTAL:,}" in tile["text"], tile["text"]

    # One read time: the payload clock, the tracker card and the deck's ISO.
    assert tracker["readAt"] == sales["last_ok_ts"]
    stamp = datetime.fromtimestamp(sales["last_ok_ts"], timezone.utc)
    assert deck["at"] == stamp.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert datetime.fromtimestamp(sales["last_ok_ts"]).strftime("%H:%M") in tile["text"]

    # Deltas are compared with deltas: the hero's net change is the watch
    # delta's amount arithmetic, not the workbook total.
    delta = sales["delta"]
    net = sum(float(row[3]) for row in delta["added"]) \
        - sum(float(row[3]) for row in delta["removed"])
    assert net == ONE_NUMBER_NET
    assert net != ONE_NUMBER_TOTAL
    assert delta == watch.status()["delta"]


def test_a_tracker_on_another_sheet_keeps_its_own_total(tmp_path):
    """#04: a tracker pointed at a different sheet is allowed to diverge;
    it reads its own sheet instead of borrowing the watch's total, and the
    watch still reports the deals total."""
    from nexuusbot.presentations.pipeline import gather

    _workbook, watch, runtime = one_number_desk(
        tmp_path, tracker_sheet="Archive first", tracker_column="Amount")
    booted = server_harness.Booted(excel=watch, plugins=runtime)
    try:
        auth = booted.exchange()
        payload = get_payload(booted, auth)
        sales = payload["sales"]["status"]
        card = next(item for item in payload["plugins"]["cards"]
                    if item["id"] == "excel-report~main")
        tracker = card["payload"]["tracker"]
        deck = gather([], watch.status(), None, {"excel-report"})[0]
    finally:
        watch.stop_polling()
        booted.close()

    # The divergence is expected and named: the tracker's own sheet totals
    # 999, and it does not claim to be the watch snapshot.
    assert float(tracker["value"]) == 999
    assert tracker["sheet"] == "Archive first"
    assert tracker["readAt"] != sales["last_ok_ts"]
    # The watch surfaces keep quoting the deals total they read.
    assert sales["total"] == ONE_NUMBER_TOTAL
    assert f"total Revenue {ONE_NUMBER_TOTAL}" in deck["text"]


def test_every_non_live_sales_state_carries_a_cause_and_the_last_good_read(tmp_path):
    """#03: the payload's sales status is one contract. Each non-live state
    names what is wrong in plain words and keeps the last good read's clock;
    the live state always carries that clock too."""
    workbook = tmp_path / "Q4-sales.xlsx"
    workbook.write_bytes(base_workbook())
    clock = FixedClock()
    failure = {"kind": ""}

    def copy_shadow(path):
        if failure["kind"] == "locked":
            raise WorkbookLocked("open in Excel")
        if failure["kind"] == "unreadable":
            raise WorkbookUnreadable("not a workbook")
        return Path(path)

    adapters = ExcelAdapters(
        copy_shadow=copy_shadow,
        parse_workbook=lambda p, sheet=None: parse_workbook_bytes(Path(p).read_bytes(), sheet),
        clock=clock,
    )
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False), adapters)
    booted = server_harness.Booted(excel=watch)
    try:
        auth = booted.exchange()
        assert booted.post_json(
            "/sources/excel-watch", {"path": str(workbook)}, auth)[0] == 200

        live = get_payload(booted, auth)["sales"]["status"]
        assert live["state"] == "first"
        assert live["last_ok_ts"] is not None
        good = live["last_ok_ts"]

        # Locked and unreadable keep the good read's clock and name the cause.
        failure["kind"] = "locked"
        assert booted.post_json("/sources/excel-watch/retest", {}, auth)[0] == 200
        locked = get_payload(booted, auth)["sales"]["status"]
        assert locked["state"] == "locked"
        assert "Excel" in locked["cause"]
        assert locked["last_ok_ts"] == good

        failure["kind"] = "unreadable"
        assert booted.post_json("/sources/excel-watch/retest", {}, auth)[0] == 200
        unreadable = get_payload(booted, auth)["sales"]["status"]
        assert unreadable["state"] == "unreadable"
        assert "not a workbook" in unreadable["cause"]
        assert unreadable["last_ok_ts"] == good

        # A stale read says why, not just "stale".
        failure["kind"] = ""
        assert booted.post_json("/sources/excel-watch/retest", {}, auth)[0] == 200
        good = get_payload(booted, auth)["sales"]["status"]["last_ok_ts"]
        clock.advance(watch.stale_after_s + 1)
        stale = get_payload(booted, auth)["sales"]["status"]
        assert stale["state"] == "stale"
        assert stale["cause"]
        assert stale["last_ok_ts"] == good

        # A saved mapping the next workbook cannot honour is needs-confirming.
        assert booted.post_json(
            "/sources/excel-watch/mapping", {"mapping": SALES_MAPPING}, auth)[0] == 200
        other = tmp_path / "other.xlsx"
        other.write_bytes(make_xlsx([["Name", "Count"], ["Acme", "many"]]))
        assert booted.post_json(
            "/sources/excel-watch", {"path": str(other)}, auth)[0] == 200
        confirming = get_payload(booted, auth)["sales"]["status"]
        assert confirming["state"] == "needs-confirming"
        assert 'no column named "Product line"' in confirming["cause"]
        assert confirming["mapping_state"] == "needs-confirming"
        assert "last_ok_ts" in confirming
    finally:
        watch.stop_polling()
        booted.close()


@contextmanager
def _booted_tracker(tmp_path):
    """A desk with excel-report installed and one confirmed workbook tracker."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    book = workspace / "q4.xlsx"
    book.write_bytes(make_xlsx([["Region", "Booked"], ["East", 10], ["West", 5]]))
    runtime = PluginRuntime(
        plugins_dir=tmp_path / "plugins",
        data_dir=tmp_path / "plugin-data",
        workspace_dir=workspace,
    )
    runtime.install(ROOT / "registry" / "plugins" / "excel-report", source="dir")
    store = InstanceStore(runtime.data_dir, runtime.workspace_dir)
    store.create("excel-report", "main", "Workbook tracker")
    store.stage_file("excel-report", "main", book)
    store.confirm("excel-report", "main", {
        "labelColumn": "Region", "valueColumn": "Booked", "aggregate": "sum"})
    booted = server_harness.Booted(plugins=runtime)
    try:
        yield booted, book
    finally:
        booted.close()


def _tracker_card(payload: dict) -> dict:
    """The dashboard payload's workbook tracker card."""
    return next(card for card in payload["plugins"]["cards"]
                if card["id"].startswith("excel-report"))


def test_a_corrupt_workbook_is_a_tile_state_not_a_failed_dashboard(tmp_path):
    """#03: a workbook that is not a workbook becomes an attention tile with
    its cause; GET /api/dashboard answers 200 instead of failing the page."""
    with _booted_tracker(tmp_path) as (booted, book):
        auth = booted.exchange()
        assert get_payload(booted, auth)["plugins"]["cards"]
        book.write_bytes(b"this is not a zip archive")

        payload = get_payload(booted, auth)
        card = _tracker_card(payload)
        assert card["freshness"] == "attention"
        assert "not a .xlsx workbook" in card["cause"]
        assert card["payload"] is None


@pytest.mark.skipif(os.name != "nt", reason="Windows byte-range locks are the locked-workbook case")
def test_a_locked_workbook_is_a_tile_state_not_a_failed_dashboard(tmp_path):
    """#03: a workbook open in another program becomes an attention tile;
    the dashboard request still succeeds."""
    import msvcrt

    with _booted_tracker(tmp_path) as (booted, book):
        auth = booted.exchange()
        size = book.stat().st_size
        with open(book, "rb") as handle:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, size)
            try:
                payload = get_payload(booted, auth)
            finally:
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, size)

        card = _tracker_card(payload)
        assert card["freshness"] == "attention"
        assert "open in another program" in card["cause"]


def test_commitments_modes_agree_between_payload_and_rendered_page(booted, auth):
    # Live but empty: the bridge is running and has no file yet.
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["commitments"]["mode"] == "live"
    assert payload["commitments"]["status"]["state"] == "empty"
    card = widget_by_id(page, "key-commitment")
    assert card["status"] == "attention"
    assert "No calendar data yet" in card["text"]

    # The settings toggle is the one cause of the disabled mode.
    status, _h, _b = booted.post_json(
        "/settings/toggle", {"key": "calendar_enabled"}, auth)
    assert status == 200
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["commitments"]["mode"] == "disabled"
    assert payload["commitments"]["status"] is None
    card = widget_by_id(page, "key-commitment")
    assert card["status"] == "attention"
    assert "Calendar reading is turned off in settings." in card["text"]

    # Re-enabled, and then the bridge itself is missing.
    booted.post_json("/settings/toggle", {"key": "calendar_enabled"}, auth)
    booted.server.calendar.stop_polling()
    booted.server.calendar = None
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["commitments"]["mode"] == "unavailable"
    assert payload["commitments"]["status"] is None
    card = widget_by_id(page, "key-commitment")
    assert card["status"] == "attention"
    assert "calendar bridge is not running" in card["text"]


def test_commitments_healthy_card_agrees_with_payload(tmp_path):
    watched = tmp_path / "calendar_sync.json"
    booted = server_harness.Booted(calendar=make_calendar(watched))
    try:
        auth = booted.exchange()
        watched.write_text(json.dumps(CALENDAR_DOC), encoding="utf-8")
        status, _h, _b = booted.post_json(
            "/sources/calendar-bridge/retest", {}, auth)
        assert status == 200
        payload = get_payload(booted, auth)
        page = get_page(booted, auth)
        assert payload["commitments"]["mode"] == "live"
        assert payload["commitments"]["status"]["state"] == "healthy"
        card = widget_by_id(page, "key-commitment")
        assert card["status"] == "fresh"
        assert "Q4 pipeline review" in card["text"]
    finally:
        booted.server.calendar.stop_polling()
        booted.close()


def test_research_enabled_and_disabled_agree_between_surfaces(booted, auth):
    # Enabled: the ask surface is drawn and the payload says so.
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["research"] == {"enabled": True, "lastAnsweredTs": None}
    card = widget_by_id(page, "research")
    assert card["status"] == "fresh"
    assert 'id="research-question"' in page

    # Disabled: the honest paused card on the page, the flag in the payload,
    # and no ask form offered anywhere on that surface.
    status, _h, _b = booted.post_json(
        "/settings/toggle", {"key": "endpoint_enabled"}, auth)
    assert status == 200
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    assert payload["flags"]["endpointEnabled"] is False
    assert payload["research"]["enabled"] is False
    card = widget_by_id(page, "research")
    assert card["status"] == "attention"
    assert "Research is turned off in settings." in card["text"]
    assert "Turn it back on" in card["text"]
    assert 'id="research-question"' not in page


def test_each_surface_reads_the_audit_once(booted, auth, monkeypatch):
    calls = {"count": 0}
    real = audit_store.last_ok_ts

    def counted(conn, action):
        calls["count"] += 1
        return real(conn, action)

    monkeypatch.setattr(dashboard_state.audit_store, "last_ok_ts", counted)
    get_page(booted, auth)
    assert calls["count"] == 1
    calls["count"] = 0
    get_payload(booted, auth)
    assert calls["count"] == 1


def test_plugin_cards_agree_between_payload_and_rendered_articles(
        booted, auth, tmp_path):
    install_plugin(booted, auth, tmp_path)
    payload = get_payload(booted, auth)
    page = get_page(booted, auth)
    cards = payload["plugins"]["cards"]
    assert [card["id"] for card in cards] == ["sales-delta-widget"]
    rendered = [w for w in scan_page(page) if str(w["id"]).startswith("plugin-")]
    assert [w["id"] for w in rendered] == [f"plugin-{card['id']}" for card in cards]
    assert [w["title"] for w in rendered] == [card["title"] for card in cards]
    expected = "fresh" if cards[0]["freshness"] == "fresh" else "attention"
    assert rendered[0]["status"] == expected


def test_gets_are_pure_and_the_view_report_spends(booted, auth, tmp_path):
    install_plugin(booted, auth, tmp_path)
    # The PRD's binding count: five runs carry the pilot badge (017-02 2h).
    assert pilot_views(booted) == {"sales-delta-widget": 5}

    # Both GET surfaces only read: the pilot count must not move.
    status, _h, _b = booted.request("GET", "/", auth)
    assert status == 200
    payload = get_payload(booted, auth)
    assert len(payload["plugins"]["cards"]) == 1
    assert pilot_views(booted) == {"sales-delta-widget": 5}

    # The explicit report spends one view per enabled plugin, then stops.
    for expected in (4, 3, 2, 1, 0):
        status, _h, body = booted.post_json("/api/dashboard/view", {}, auth)
        assert status == 200
        assert json.loads(body) == {"spent": 1}
        assert pilot_views(booted) == {"sales-delta-widget": expected}

    # Exhausted: a view still renders, but spends nothing and writes nothing.
    status, _h, body = booted.post_json("/api/dashboard/view", {}, auth)
    assert status == 200
    assert json.loads(body) == {"spent": 0}
    assert pilot_views(booted) == {"sales-delta-widget": 0}
