"""The assistant turn log: one chat's turns, newest last.

Every turn names the chat it belongs to (ticket 035-14) and the cap is
kept per chat, so a long conversation never pushes another chat's
history out. Kept in the local store next to the audit log, under the
same connection; the page renders one chat's turns. Nothing here talks
to the network.
"""

import sqlite3
import time
from collections.abc import Callable

MAX_TURNS = 50


def append(conn: sqlite3.Connection, role: str, text: str, *,
           chat: int, clock: Callable[[], float] = time.time) -> None:
    """Append one turn to a chat, then trim that chat to the newest
    MAX_TURNS turns.

    Both statements run in one transaction, so the chat is never observed
    over the cap; trimming is by row id within the chat, which is
    insertion order. Other chats keep every turn they ever had.
    """
    chat_id = int(chat)
    with conn:
        conn.execute(
            "INSERT INTO assistant_log (ts, role, text, chat) VALUES (?, ?, ?, ?)",
            (clock(), role, text, chat_id),
        )
        # Bound the chat: keep the newest MAX_TURNS turns of this chat.
        conn.execute(
            "DELETE FROM assistant_log WHERE chat = ? AND id NOT IN"
            " (SELECT id FROM assistant_log WHERE chat = ? ORDER BY id DESC LIMIT ?)",
            (chat_id, chat_id, MAX_TURNS),
        )


def turns(conn: sqlite3.Connection, *, chat: int,
          limit: int = MAX_TURNS) -> list[dict]:
    """One chat's newest turns, oldest first so the page reads top-down.

    limit caps how far back the chat is read; the default matches the
    cap append enforces per chat.
    """
    chat_id = int(chat)
    rows = conn.execute(
        "SELECT ts, role, text FROM"
        " (SELECT * FROM assistant_log WHERE chat = ? ORDER BY id DESC LIMIT ?)"
        " ORDER BY id ASC",
        (chat_id, limit),
    ).fetchall()
    return [{"ts": r[0], "role": r[1], "text": r[2]} for r in rows]
