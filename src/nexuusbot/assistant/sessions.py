"""The assistant chats store: the list of chats beside the turn log.

One row per chat, keyed by the id the turn log's chat column carries
(ticket 035-14). The store follows the existing run-store shape
(AgentRunStore): a shared sqlite connection touched only under its one
re-entrant lock, rows in, the same rows shaped for the page out. The
chats table itself rides the audit schema, so creating the store on a
desk whose log predates chats also runs the fold that gathers the old
single thread into one "Previous conversation" chat.
"""

import sqlite3
import threading
import time
from collections.abc import Callable

from nexuusbot.assistant import audit

# The history the page renders: newest first, capped, so the list stays
# readable without a pager.
RECENT_LIMIT = 50

# The bound an auto-title or a rename keeps: one line from the first
# message, or whatever the desk owner typed, cut to a list-friendly
# width.
AUTO_TITLE_MAX_CHARS = 60

_SELECT = "SELECT id, title, created_ts, updated_ts FROM assistant_chats"


class ChatStore:
    """Assistant chats in, the same rows out, most recently used first."""

    def __init__(self, conn: sqlite3.Connection,
                 clock: Callable[[], float] = time.time) -> None:
        """Open the store on an existing connection and prepare its schema.

        The schema call is idempotent (it is the audit store's own), so a
        hand-built connection is honest too. The connection is shared by
        request threads, so every read and write is serialized through the
        lock; it is re-entrant because a holder may call another method
        that takes it again.
        """
        self.conn = conn
        self.clock = clock
        self._lock = threading.RLock()
        audit.ensure_schema(conn)

    @staticmethod
    def _row(row) -> dict:
        """One selected chats row as the dict the page and routes read.

        Positions are fixed by _SELECT; the two change together.
        """
        return {
            "id": int(row[0]),
            "title": str(row[1]),
            "createdTs": float(row[2]),
            "updatedTs": float(row[3]),
        }

    def create(self, title: str = "") -> int:
        """Insert one chat and return its id.

        New chats start untitled: the page shows them as New chat until
        a first message names them or the desk owner renames them.
        """
        with self._lock, self.conn:
            now = self.clock()
            cursor = self.conn.execute(
                "INSERT INTO assistant_chats (title, created_ts, updated_ts)"
                " VALUES (?, ?, ?)",
                (str(title), now, now),
            )
            return int(cursor.lastrowid)

    def get(self, chat: int) -> dict | None:
        """One chat by id, or None when no row carries it."""
        with self._lock:
            row = self.conn.execute(
                _SELECT + " WHERE id = ?", (int(chat),)).fetchone()
        return self._row(row) if row else None

    def recent(self, limit: int = RECENT_LIMIT) -> list[dict]:
        """The chats, most recently used first.

        Order is by last activity (updated_ts), not creation, so the top
        chat is the one just talked in; a tie falls back to id, which is
        creation order.
        """
        with self._lock:
            rows = self.conn.execute(
                _SELECT + " ORDER BY updated_ts DESC, id DESC LIMIT ?",
                (limit,)).fetchall()
        return [self._row(r) for r in rows]

    def rename(self, chat: int, title: str) -> bool:
        """Give one chat a new title. False when no row carries the id,
        writing nothing. The title is trimmed to one line and cut to the
        same bound an auto-title keeps."""
        with self._lock, self.conn:
            cursor = self.conn.execute(
                "UPDATE assistant_chats SET title = ? WHERE id = ?",
                (" ".join(str(title).split())[:AUTO_TITLE_MAX_CHARS], int(chat)),
            )
            return cursor.rowcount > 0

    def delete(self, chat: int) -> bool:
        """Remove one chat and every turn it carried, in one transaction.

        False when no row carries the id, deleting nothing; no other
        chat's turns are ever touched.
        """
        with self._lock, self.conn:
            self.conn.execute(
                "DELETE FROM assistant_log WHERE chat = ?", (int(chat),))
            cursor = self.conn.execute(
                "DELETE FROM assistant_chats WHERE id = ?", (int(chat),))
            return cursor.rowcount > 0

    def touch(self, chat: int) -> None:
        """Mark one chat as just used, so it rises to the top of the list."""
        with self._lock, self.conn:
            self.conn.execute(
                "UPDATE assistant_chats SET updated_ts = ? WHERE id = ?",
                (self.clock(), int(chat)),
            )

    def auto_title(self, chat: int, message: str) -> str:
        """Title an untitled chat from its first message; return the
        title it now carries.

        A chat that already carries a title (a renamed one, or the
        folded previous conversation) keeps it. The message is folded to
        one line and cut, so a pasted wall of text never becomes a wall
        in the list.
        """
        chat_id = int(chat)
        with self._lock:
            row = self.conn.execute(
                "SELECT title FROM assistant_chats WHERE id = ?", (chat_id,)
            ).fetchone()
        if row is None:
            return ""
        title = str(row[0]).strip()
        if title:
            return title
        title = " ".join(str(message).split())[:AUTO_TITLE_MAX_CHARS].strip()
        if title:
            with self._lock, self.conn:
                self.conn.execute(
                    "UPDATE assistant_chats SET title = ? WHERE id = ?",
                    (title, chat_id),
                )
        return title

    def count(self) -> int:
        """Every chat in the store."""
        with self._lock:
            row = self.conn.execute(
                "SELECT COUNT(*) FROM assistant_chats").fetchone()
        return int(row[0]) if row else 0
