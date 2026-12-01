"""The activity log: what the manager did, through the app only.

Entries come from app surfaces: research and assistant asks, skill runs,
insight presses, memory edits and deletes, and plugin runs and source
refreshes. The log never sees
keystrokes or the screen. It is readable by the user on the settings
page, because a log kept about you belongs to you.
"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import time
from collections.abc import Callable

from nexuusbot.locking import serialized as _serialized, store_lock

ASK_KINDS = ("research", "assistant")
INTERACTION_KINDS = ASK_KINDS + (
    "skill.run", "insight.press", "memory.edit", "memory.delete",
    "plugin.run", "plugin.refresh",
)
# Plugin work is counted and explained, but a repeated run or refresh is
# never a proposal: the person is doing the work, not asking for a skill.
PLUGIN_KINDS = ("plugin.run", "plugin.refresh")

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY,
  ts REAL NOT NULL,
  kind TEXT NOT NULL,
  text TEXT NOT NULL
);
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the activity table if missing; commits, so it is safe to call again."""
    conn.executescript(SCHEMA)
    conn.commit()


class ActivityLog:
    """Interaction text, thread-safe: every method serializes on one lock
    (see _serialized). Stores sharing a connection with the skills store
    (the default boot's repetition.sqlite3) share its lock too."""

    def __init__(self, conn: sqlite3.Connection, clock: Callable[[], float] = time.time,
                 lock: threading.RLock | None = None) -> None:
        """Bind the log to a connection and make sure its table exists.

        lock is injectable so stores sharing a connection can share its
        one lock.
        """
        self.conn = conn
        self.clock = clock
        self._lock = store_lock(lock)
        with self._lock:
            ensure_schema(conn)

    @contextlib.contextmanager
    def locked(self):
        """Hold the log's lock for compound statements a caller runs
        straight on the connection (the consolidator's cooldown table,
        which lives on this connection but not in this store)."""
        with self._lock:
            yield self.conn

    @_serialized
    def record(self, kind: str, text: str) -> None:
        """Append one entry stamped with the injected clock and commit it."""
        with self.conn:
            self.conn.execute(
                "INSERT INTO activity (ts, kind, text) VALUES (?, ?, ?)",
                (self.clock(), kind, text),
            )

    @_serialized
    def count(self) -> int:
        """How many interactions the desk has recorded."""
        row = self.conn.execute("SELECT COUNT(*) FROM activity").fetchone()
        return int(row[0]) if row else 0

    @_serialized
    def tally(self, kinds: tuple[str, ...]) -> dict[str, int]:
        """How many rows each text has among these kinds.

        The memory page reads its per-fact edit count here: the activity
        rows are the record, so the row's number and the log can never
        disagree.
        """
        if not kinds:
            return {}
        placeholders = ", ".join("?" for _ in kinds)
        rows = self.conn.execute(
            "SELECT text, COUNT(*) FROM activity"
            f" WHERE kind IN ({placeholders}) GROUP BY text",
            list(kinds),
        ).fetchall()
        return {row[0]: int(row[1]) for row in rows}

    @_serialized
    def count_since(self, kind: str, text: str, since: float,
                    until: float | None = None) -> int:
        """How many rows of one kind named `text` in a time window.

        The window is inclusive at both ends when `until` is given; an
        absent upper bound counts everything since `since`. The comparison
        is exact on text, so a caller counts one subject's rows without
        reading the trail.
        """
        sql = "SELECT COUNT(*) FROM activity WHERE kind = ? AND text = ? AND ts >= ?"
        params: list = [kind, text, since]
        if until is not None:
            sql += " AND ts <= ?"
            params.append(until)
        row = self.conn.execute(sql, params).fetchone()
        return int(row[0]) if row else 0

    @_serialized
    def count_kinds_between(self, kinds: tuple[str, ...], since: float,
                            until: float) -> int:
        """How many rows of these kinds in [since, until), the week window
        the dashboard's ask count reads."""
        if not kinds:
            return 0
        placeholders = ", ".join("?" for _ in kinds)
        row = self.conn.execute(
            f"SELECT COUNT(*) FROM activity WHERE kind IN ({placeholders})"
            " AND ts >= ? AND ts < ?",
            (*kinds, since, until),
        ).fetchone()
        return int(row[0]) if row else 0

    @_serialized
    def entries(self, limit: int = 200,
                kinds: tuple[str, ...] | None = None) -> list[dict]:
        """The newest `limit` entries, oldest first, each with its row id.

        When `kinds` is given, the filter runs before the limit so ask-only
        readers keep their full window even after many other interactions.
        """
        where = ""
        params: list = [limit]
        if kinds is not None:
            placeholders = ", ".join("?" for _ in kinds)
            where = f" WHERE kind IN ({placeholders})"
            params[0:0] = list(kinds)
        rows = self.conn.execute(
            "SELECT id, ts, kind, text FROM (SELECT * FROM activity"
            f"{where} ORDER BY id DESC LIMIT ?) ORDER BY id ASC",
            params,
        ).fetchall()
        return [{"id": r[0], "ts": r[1], "kind": r[2], "text": r[3]} for r in rows]
