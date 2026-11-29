"""The pass's digest store (ticket 035-16).

One row, one day, the latest digest. A same-day rerun replaces the row
rather than duplicating it, and the reader gets the day, the time and
the text back shaped for the surfaces that show the line. Red first:
every assertion here failed before the store existed.
"""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.agentloop.digest import DigestStore


def test_a_fresh_store_has_no_digest():
    store = DigestStore(sqlite3.connect(":memory:", check_same_thread=False))
    assert store.latest() is None
    assert store.day() is None


def test_save_holds_one_row_and_reads_back_shaped():
    store = DigestStore(sqlite3.connect(":memory:", check_same_thread=False),
                        clock=lambda: 1_700_000_000.0)
    saved = store.save("2026-11-29", "Desk digest for 2026-11-29. Inbox: 2 waiting.")
    assert saved == {
        "day": "2026-11-29",
        "ts": 1_700_000_000.0,
        "text": "Desk digest for 2026-11-29. Inbox: 2 waiting.",
    }
    assert store.latest() == saved
    assert store.day() == "2026-11-29"


def test_a_same_day_rerun_replaces_rather_than_duplicates():
    store = DigestStore(sqlite3.connect(":memory:", check_same_thread=False),
                        clock=lambda: 1_700_000_000.0)
    store.save("2026-11-29", "first pass of the day")
    replaced = store.save("2026-11-29", "second pass of the day")
    assert replaced["text"] == "second pass of the day"
    assert replaced["ts"] == 1_700_000_000.0
    latest = store.latest()
    assert latest is not None and latest["text"] == "second pass of the day"
    # Exactly one row sits in the table: count the rows directly.
    count = store.conn.execute("SELECT COUNT(*) FROM agent_digest").fetchone()[0]
    assert count == 1


def test_a_new_day_replaces_the_old_row_too():
    ticks = iter([1_700_000_000.0, 1_700_086_400.0])
    store = DigestStore(sqlite3.connect(":memory:", check_same_thread=False),
                        clock=lambda: next(ticks))
    store.save("2026-11-29", "yesterday's summary")
    saved = store.save("2026-11-30", "today's summary")
    assert saved["day"] == "2026-11-30"
    assert store.day() == "2026-11-30"
    count = store.conn.execute("SELECT COUNT(*) FROM agent_digest").fetchone()[0]
    assert count == 1


def test_the_table_rides_an_existing_audit_connection():
    """The store prepares its own table on a shared audit connection,
    the same way the chats store rides the audit schema."""
    from nexuusbot.assistant import audit

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    audit.ensure_schema(conn)
    store = DigestStore(conn)
    store.save("2026-11-29", "summary")
    assert store.latest() is not None
