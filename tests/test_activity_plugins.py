"""Plugin runs and source refreshes join the activity loop (ticket H3, #441).

The real server routes write the rows, the real repetition service reads
them, and the dashboard's own source card explains itself by the person's
refreshes. A refresh that changes nothing still records the work and never
becomes a proposal.
"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from excel_fixtures import base_workbook
from nexuusbot.calendar.watcher import Adapters as CalendarAdapters
from nexuusbot.calendar.watcher import CalendarBridge
from nexuusbot.excel.core import WorkbookLocked
from nexuusbot.excel.watcher import Adapters as ExcelAdapters
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.excel.xlsx import parse_workbook_bytes
from nexuusbot.plugins.runtime import PluginRuntime
from nexuusbot.repetition.activity import INTERACTION_KINDS
from plugins_fixtures import valid_zip  # noqa: E402

PLUGIN_ID = "sales-delta-widget"
WHY_SENTENCE = "You refreshed this 3 times this week."


def _locked(_path):
    raise WorkbookLocked("Q4-sales.xlsx is open in Excel right now")


class FakeClock:
    """A frozen watch clock; the activity log keeps the real one."""

    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _activity(env):
    return [(row["kind"], row["text"]) for row in env.server.activity_log.entries()]


@pytest.fixture()
def plugin_env(tmp_path):
    runtime = PluginRuntime(
        plugins_dir=tmp_path / "plugins",
        data_dir=tmp_path / "data",
        workspace_dir=tmp_path / "workspace",
        now="2026-11-11T16:00:00",
    )
    booted = server_harness.Booted(plugins=runtime)
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def plugin_zip(tmp_path):
    return valid_zip(tmp_path / "plugin.zip")


@pytest.fixture()
def excel_env(tmp_path):
    workbook = tmp_path / "Q4-sales.xlsx"
    workbook.write_bytes(base_workbook())
    adapters = ExcelAdapters(
        copy_shadow=lambda path: Path(path),
        parse_workbook=lambda path: parse_workbook_bytes(Path(path).read_bytes()),
        clock=FakeClock(),
    )
    watch = ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False), adapters)
    booted = server_harness.Booted(excel=watch)
    booted.watch = watch
    booted.workbook = workbook
    try:
        yield booted
    finally:
        watch.stop_polling()
        booted.close()


@pytest.fixture()
def calendar_env(tmp_path):
    adapters = CalendarAdapters(read_calendar=lambda: None, clock=lambda: 1_000_000.0)
    bridge = CalendarBridge(
        sqlite3.connect(tmp_path / "calendar.sqlite3", check_same_thread=False),
        adapters,
    )
    booted = server_harness.Booted(calendar=bridge)
    try:
        yield booted
    finally:
        bridge.stop_polling()
        booted.close()


class FeederStub:
    """The Outlook alert pass the Settings card's button runs."""

    def __init__(self) -> None:
        self.runs = 0
        self.feeder = self._run

    def _run(self) -> dict:
        self.runs += 1
        return {"lastResult": "ok"}

    def fetch_now(self) -> dict:
        return self._run()


@pytest.fixture()
def mail_env():
    stub = FeederStub()
    booted = server_harness.Booted(mail=stub)
    booted.feeder = stub
    try:
        yield booted
    finally:
        booted.close()


def test_a_completed_plugin_run_writes_one_row_naming_the_plugin(plugin_env, plugin_zip):
    auth = plugin_env.exchange()
    status, _h, _b = plugin_env.post_json(
        "/api/plugins/install", {"zip_path": str(plugin_zip), "source": "zip"}, auth)
    assert status == 200
    before = _activity(plugin_env)

    assert plugin_env.post_json(
        f"/api/plugins/{PLUGIN_ID}/retest", {}, auth)[0] == 200
    assert _activity(plugin_env)[len(before):] == [("plugin.run", PLUGIN_ID)]

    assert plugin_env.post_json(
        f"/api/plugins/{PLUGIN_ID}/retest", {}, auth)[0] == 200
    assert _activity(plugin_env)[len(before):] == [
        ("plugin.run", PLUGIN_ID),
        ("plugin.run", PLUGIN_ID),
    ]


def test_a_refused_plugin_run_writes_no_activity(plugin_env):
    auth = plugin_env.exchange()

    status, _h, _b = plugin_env.post_json("/api/plugins/ghost/retest", {}, auth)

    assert status in (404, 409)
    assert _activity(plugin_env) == []


def test_each_excel_refresh_writes_one_row_naming_the_source(excel_env):
    auth = excel_env.exchange()
    assert excel_env.post_json(
        "/sources/excel-watch", {"path": str(excel_env.workbook)}, auth)[0] == 200
    before = _activity(excel_env)

    assert excel_env.post_json("/sources/excel-watch/retest", {}, auth)[0] == 200
    assert _activity(excel_env)[len(before):] == [("plugin.refresh", "excel-watch")]

    assert excel_env.post_json("/sources/excel-watch/retest", {}, auth)[0] == 200
    assert _activity(excel_env)[len(before):] == [
        ("plugin.refresh", "excel-watch"),
        ("plugin.refresh", "excel-watch"),
    ]


def test_a_calendar_refresh_writes_one_row_naming_the_source(calendar_env):
    auth = calendar_env.exchange()

    assert calendar_env.post_json(
        "/sources/calendar-bridge/retest", {}, auth)[0] == 200

    assert _activity(calendar_env) == [("plugin.refresh", "calendar-bridge")]


def test_a_mail_feeder_run_writes_one_row_naming_the_source(mail_env):
    auth = mail_env.exchange()

    status, _h, body = mail_env.post_json("/settings/mail/fetch-now", {}, auth)

    assert status == 200
    assert json.loads(body)["ran"] is True
    assert mail_env.feeder.runs == 1
    assert _activity(mail_env) == [("plugin.refresh", "mail-feeder")]


def test_a_refresh_that_changes_nothing_records_and_never_proposes(excel_env):
    auth = excel_env.exchange()
    excel_env.post_json(
        "/sources/excel-watch", {"path": str(excel_env.workbook)}, auth)
    before = json.loads(excel_env.request("GET", "/api/dashboard", auth)[2])

    excel_env.watch.adapters.copy_shadow = _locked
    for _ in range(5):
        status, _h, body = excel_env.post_json(
            "/sources/excel-watch/retest", {}, auth)
        assert status == 200
        assert json.loads(body)["state"] == "locked"

    assert _activity(excel_env) == [("plugin.refresh", "excel-watch")] * 5
    result = json.loads(excel_env.post_json("/inbox/consolidate", {}, auth)[2])
    assert result == {"proposed": False}
    assert [card for card in excel_env.server.inbox.waiting()
            if card.kind == "skill_proposal"] == []
    after = json.loads(excel_env.request("GET", "/api/dashboard", auth)[2])
    assert after["learned"]["interactions"] == before["learned"]["interactions"] + 5


def test_the_dashboard_why_line_cites_the_refresh_count(excel_env):
    auth = excel_env.exchange()
    excel_env.post_json(
        "/sources/excel-watch", {"path": str(excel_env.workbook)}, auth)
    excel_env.watch.adapters.copy_shadow = _locked
    for _ in range(3):
        assert excel_env.post_json(
            "/sources/excel-watch/retest", {}, auth)[0] == 200

    payload = json.loads(excel_env.request("GET", "/api/dashboard", auth)[2])
    assert WHY_SENTENCE in payload["sales"]["status"]["cause"]

    page = excel_env.request("GET", "/", auth)[2].decode("utf-8")
    assert WHY_SENTENCE in page


def test_the_dashboard_why_line_stays_quiet_below_the_threshold(excel_env):
    auth = excel_env.exchange()
    excel_env.post_json(
        "/sources/excel-watch", {"path": str(excel_env.workbook)}, auth)
    excel_env.watch.adapters.copy_shadow = _locked
    for _ in range(2):
        excel_env.post_json("/sources/excel-watch/retest", {}, auth)

    payload = json.loads(excel_env.request("GET", "/api/dashboard", auth)[2])
    assert "You refreshed this" not in payload["sales"]["status"]["cause"]


def test_interaction_kinds_include_the_plugin_kinds():
    assert "plugin.run" in INTERACTION_KINDS
    assert "plugin.refresh" in INTERACTION_KINDS
