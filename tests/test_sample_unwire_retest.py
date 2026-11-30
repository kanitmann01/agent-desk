"""Hide sample data detaches the sample calendar and makes it re-read.

Red first: unwire_sample_sources cleared the calendar path but never asked
the calendar to re-read, so the feeder kept its cached sample path.
"""

import sqlite3
import time
from pathlib import Path

import pytest

import server_harness
from nexuusbot.calendar.watcher import Adapters as CalendarAdapters
from nexuusbot.calendar.watcher import CalendarBridge
from nexuusbot.excel.watcher import Adapters as ExcelAdapters
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.server import demo_data


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """The same in-memory excel and calendar fakes tests/test_sample_wiring.py uses."""
    data_dir = tmp_path / "desk-data"
    monkeypatch.setenv("AGENTDESK_DATA", str(data_dir))
    excel = ExcelWatch(
        sqlite3.connect(":memory:", check_same_thread=False),
        ExcelAdapters(copy_shadow=lambda path: Path(path),
                      parse_workbook=lambda path: [], clock=time.time),
    )
    calendar = CalendarBridge(
        sqlite3.connect(":memory:", check_same_thread=False),
        CalendarAdapters(read_calendar=lambda: None, clock=time.time),
    )
    booted = server_harness.Booted(excel=excel, calendar=calendar)
    booted.data_dir = data_dir
    try:
        yield booted
    finally:
        booted.close()


def _count_retests(monkeypatch, calendar):
    calls = []
    original = calendar.retest

    def counting():
        calls.append(1)
        return original()

    monkeypatch.setattr(calendar, "retest", counting)
    return calls


def test_unwire_sample_clears_sample_calendar_and_retests_once(env, monkeypatch):
    """After Hide sample data, the calendar drops the sample path and re-reads once."""
    auth = env.exchange()
    status, _headers, _body = env.post_json("/settings/toggle", {"key": "sample_data"}, auth)
    assert status == 200
    sample_calendar = env.data_dir / "sample" / "sample-calendar.json"
    assert env.server.calendar.explicit_path() == str(sample_calendar)

    calls = _count_retests(monkeypatch, env.server.calendar)
    demo_data.unwire_sample_sources(env.server, env.data_dir)

    assert env.server.calendar.explicit_path() is None
    assert len(calls) == 1


def test_unwire_leaves_real_calendar_and_does_not_retest(env, monkeypatch):
    """A real calendar file is never cleared, and nothing re-reads for it."""
    real_calendar = env.data_dir / "real-calendar.json"
    real_calendar.parent.mkdir(parents=True, exist_ok=True)
    real_calendar.write_text('{"events": []}', encoding="utf-8")
    env.server.calendar.set_explicit_path(str(real_calendar))

    calls = _count_retests(monkeypatch, env.server.calendar)
    result = demo_data.unwire_sample_sources(env.server, env.data_dir)

    assert result is None
    assert env.server.calendar.explicit_path() == str(real_calendar)
    assert calls == []
