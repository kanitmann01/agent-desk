"""The week line: the last seven days of desk activity in one paste-ready line.

The rollup reads the stores that already record what happened (the audit
trail for cards, workbook reads and undos; the activity log for asks; the
agents store for decks) and counts only the given window. It never invents
an activity: a quiet week says nothing happened, and a kind with no rows is
left out of the sentence.
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from nexuusbot.agents.store import AgentRunStore
from nexuusbot.assistant import audit as audit_store
from nexuusbot.ledger.week import week_rollup
from nexuusbot.repetition.activity import ActivityLog

NOW = datetime(2026, 11, 30, 9, 0, 0).timestamp()
SINCE = NOW - 7 * 86400


class Clock:
    """A clock the test moves, so each row is stamped exactly."""

    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def _audit(conn: sqlite3.Connection, action: str, ts: float, *,
           status: str = "ok", target: str = "") -> None:
    audit_store.record(conn, action, target=target, status=status,
                       clock=lambda: ts)


def _stores():
    audit_conn = sqlite3.connect(":memory:", check_same_thread=False)
    audit_store.ensure_schema(audit_conn)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False))
    agents = AgentRunStore(sqlite3.connect(":memory:", check_same_thread=False))
    return audit_conn, activity, agents


def test_counts_each_kind_and_names_only_what_happened():
    audit_conn, activity, agents = _stores()
    clock = Clock(0.0)
    activity.clock = clock
    agents.clock = clock

    for offset in (3600, 7200):
        _audit(audit_conn, "inbox.approved", NOW - offset)
    _audit(audit_conn, "inbox.denied", NOW - 3 * 3600)
    _audit(audit_conn, "excel.poll", NOW - 4 * 3600)
    _audit(audit_conn, "excel.poll", NOW - 5 * 3600)
    _audit(audit_conn, "excel.poll", NOW - 6 * 3600, status="error")
    _audit(audit_conn, "ledger.undo", NOW - 7 * 3600)

    clock.now = NOW - 8 * 3600
    activity.record("assistant", "What changed in revenue?")
    clock.now = NOW - 9 * 3600
    activity.record("research", "Who is the buyer?")

    clock.now = NOW - 86400
    agents.record("presentation", "Q4 review", "ok",
                  artifact={"file": "decks/1/deck.pptx"})
    agents.record("presentation", "Q4 redo", "running", artifact={})
    agents.record("other", "Not a deck", "ok",
                  artifact={"file": "other/1.pptx"})

    rollup = week_rollup(audit_conn=audit_conn, activity=activity,
                         agents=agents, now=NOW)

    assert rollup["counts"] == {
        "accepted": 2,
        "dismissed": 1,
        "decks": 1,
        "reads": 2,
        "asks": 2,
        "undos": 1,
    }
    assert rollup["empty"] is False
    assert rollup["text"] == (
        "This week I accepted 2 cards and dismissed 1, built 1 deck, read my "
        "workbook 2 times, asked 2 questions, and undid 1 change. "
        "(Nov 23 to Nov 30)"
    )


def test_a_kind_with_no_rows_is_left_out_of_the_line():
    audit_conn, activity, agents = _stores()
    _audit(audit_conn, "inbox.approved", NOW - 60)

    rollup = week_rollup(audit_conn=audit_conn, activity=activity,
                         agents=agents, now=NOW)

    assert rollup["text"] == "This week I accepted 1 card. (Nov 23 to Nov 30)"
    assert "deck" not in rollup["text"]
    assert "workbook" not in rollup["text"]
    assert "question" not in rollup["text"]


def test_two_kinds_read_as_one_sentence_without_a_list_comma():
    audit_conn, activity, agents = _stores()
    _audit(audit_conn, "inbox.approved", NOW - 60)
    _audit(audit_conn, "excel.poll", NOW - 30)

    rollup = week_rollup(audit_conn=audit_conn, activity=activity,
                         agents=agents, now=NOW)

    assert rollup["text"] == (
        "This week I accepted 1 card and read my workbook 1 time. "
        "(Nov 23 to Nov 30)"
    )


def test_window_starts_at_since_inclusive_and_ends_at_now_exclusive():
    audit_conn, activity, agents = _stores()
    _audit(audit_conn, "inbox.approved", SINCE)          # first instant: counts
    _audit(audit_conn, "inbox.approved", SINCE - 1)      # just before: no
    _audit(audit_conn, "inbox.approved", NOW - 1)        # just before now: counts
    _audit(audit_conn, "inbox.approved", NOW)            # now itself: no

    rollup = week_rollup(audit_conn=audit_conn, activity=activity,
                         agents=agents, now=NOW)

    assert rollup["since"] == SINCE
    assert rollup["until"] == NOW
    assert rollup["counts"]["accepted"] == 2


def test_an_empty_week_says_nothing_happened():
    audit_conn, activity, agents = _stores()

    rollup = week_rollup(audit_conn=audit_conn, activity=activity,
                         agents=agents, now=NOW)

    assert set(rollup["counts"].values()) == {0}
    assert rollup["empty"] is True
    assert rollup["text"] == (
        "Nothing happened this week. (Nov 23 to Nov 30)"
    )
