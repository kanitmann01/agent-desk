"""The week line: the last seven days in one paste-ready sentence.

The rollup reads the stores that already record what happened and names
only what happened. A quiet week says nothing happened; a kind with no
rows is left out rather than printed as a zero.
"""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from nexuusbot.agents.store import AgentRunStore
from nexuusbot.assistant import audit as audit_store
from nexuusbot.repetition.activity import ActivityLog
from nexuusbot.server.dashboard_state import week_line

NOW = 1_800_000_000.0
SINCE = NOW - 7 * 24 * 60 * 60


class Clock:
    """A clock the test moves, so each row lands on an exact instant."""

    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture()
def stores():
    with closing(sqlite3.connect(":memory:")) as audit_conn, \
            closing(sqlite3.connect(":memory:")) as activity_conn, \
            closing(sqlite3.connect(":memory:")) as agents_conn:
        audit_store.ensure_schema(audit_conn)
        yield audit_conn, ActivityLog(activity_conn), AgentRunStore(agents_conn)


def _audit(conn, action: str, ts: float, *, status: str = "ok") -> None:
    audit_store.record(conn, action, target="target", status=status,
                       clock=lambda: ts)


def test_counts_each_kind_and_names_only_what_happened(stores):
    audit_conn, activity, agents = stores
    activity.clock = Clock(0.0)
    agents.clock = Clock(0.0)

    _audit(audit_conn, "inbox.approved", NOW - 3600)
    _audit(audit_conn, "inbox.approved", NOW - 7200)
    _audit(audit_conn, "inbox.denied", NOW - 3 * 3600)
    _audit(audit_conn, "excel.poll", NOW - 4 * 3600)
    _audit(audit_conn, "excel.poll", NOW - 5 * 3600)
    _audit(audit_conn, "excel.poll", NOW - 6 * 3600, status="error")
    _audit(audit_conn, "ledger.undo", NOW - 7 * 3600)

    activity.clock.now = NOW - 8 * 3600
    activity.record("assistant", "What changed in revenue?")
    activity.clock.now = NOW - 9 * 3600
    activity.record("research", "Who is the buyer?")
    activity.record("plugin.refresh", "excel-watch")

    agents.clock.now = NOW - 86400
    agents.record("presentation", "Q4 review", "ok",
                  artifact={"file": "decks/1/deck.pptx"})
    agents.record("presentation", "Q4 redo", "running", artifact={})
    agents.record("other", "Not a deck", "ok",
                  artifact={"file": "other/1.pptx"})

    assert week_line(audit_conn=audit_conn, activity=activity,
                     agents=agents, now_ts=NOW) == (
        "This week: 2 cards accepted, 1 card dismissed, 1 deck built, "
        "2 workbook reads, 2 questions, and 1 undo."
    )


def test_a_kind_with_no_rows_is_left_out_of_the_line(stores):
    audit_conn, activity, agents = stores
    _audit(audit_conn, "inbox.approved", NOW - 60)

    line = week_line(audit_conn=audit_conn, activity=activity,
                     agents=agents, now_ts=NOW)

    assert line == "This week: 1 card accepted."
    assert "deck" not in line
    assert "workbook" not in line
    assert "question" not in line
    assert "undo" not in line


def test_window_starts_at_since_inclusive_and_ends_at_now_exclusive(stores):
    audit_conn, activity, agents = stores
    _audit(audit_conn, "inbox.approved", SINCE)
    _audit(audit_conn, "inbox.approved", SINCE - 1)
    _audit(audit_conn, "inbox.approved", NOW - 1)
    _audit(audit_conn, "inbox.approved", NOW)

    assert week_line(audit_conn=audit_conn, activity=activity,
                     agents=agents, now_ts=NOW) == "This week: 2 cards accepted."


def test_an_empty_week_says_nothing_happened(stores):
    audit_conn, activity, agents = stores

    assert week_line(audit_conn=audit_conn, activity=activity,
                     agents=agents, now_ts=NOW) == "Nothing happened this week."


def test_missing_stores_read_as_an_empty_week():
    assert week_line(audit_conn=None, activity=None, agents=None,
                     now_ts=NOW) == "Nothing happened this week."


def test_a_running_deck_counts_only_once_it_wrote_a_file(stores):
    audit_conn, activity, agents = stores
    agents.clock = Clock(NOW - 60)
    agents.record("presentation", "Still working", "running", artifact={})

    assert week_line(audit_conn=audit_conn, activity=activity,
                     agents=agents, now_ts=NOW) == "Nothing happened this week."
