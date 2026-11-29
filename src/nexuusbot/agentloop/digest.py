"""The pass's digest store (ticket 035-16): one row holding the latest
daily summary.

The digest step (a deterministic build, no model call) writes one row
per day; a same-day rerun replaces the row rather than duplicating it,
so the store always answers with exactly the latest digest and nothing
else. The table rides the audit connection the way the assistant's chats
table does (ticket 035-14): one shared sqlite connection, every touch
under the store's own re-entrant lock, and a create-if-absent schema so
opening the store on an old desk prepares its table without a
migration.
"""

import sqlite3
import threading
import time
from collections.abc import Callable

SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_digest (
  id INTEGER PRIMARY KEY,
  day TEXT NOT NULL,
  ts REAL NOT NULL,
  text TEXT NOT NULL
);
"""

_SELECT = "SELECT day, ts, text FROM agent_digest"


class DigestStore:
    """The latest daily digest in, the same row out."""

    def __init__(self, conn: sqlite3.Connection,
                 clock: Callable[[], float] = time.time) -> None:
        """Open the store on an existing connection and prepare its table.

        The connection is shared with the audit log and the other stores
        riding it, so every read and write is serialized through the
        lock; it is re-entrant because a holder may call another method
        that takes it again.
        """
        self.conn = conn
        self.clock = clock
        self._lock = threading.RLock()
        with self._lock, self.conn:
            self.conn.execute(SCHEMA)

    def latest(self) -> dict | None:
        """The one digest the store holds, or None before the first one."""
        with self._lock:
            row = self.conn.execute(
                f"{_SELECT} ORDER BY id DESC LIMIT 1").fetchone()
        if row is None:
            return None
        return {"day": str(row[0]), "ts": float(row[1]), "text": str(row[2])}

    def day(self) -> str | None:
        """The stored digest's day, or None without one."""
        latest = self.latest()
        return None if latest is None else latest["day"]

    def save(self, day: str, text: str) -> dict:
        """Replace whatever the store holds with one row for `day`.

        The single-row rule is the whole store: one DELETE clears the
        previous row (yesterday's, or this morning's rerun) and the
        INSERT lands the new one in the same transaction, so a reader
        between the two never sees an empty desk that has digested
        before.
        """
        with self._lock, self.conn:
            self.conn.execute("DELETE FROM agent_digest")
            self.conn.execute(
                "INSERT INTO agent_digest (day, ts, text) VALUES (?, ?, ?)",
                (str(day), self.clock(), str(text)),
            )
        return self.latest() or {}
