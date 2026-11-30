"""The assistant turn log: one chat's turns, newest last.

Every turn names the chat it belongs to (ticket 035-14) and the cap is
kept per chat, so a long conversation never pushes another chat's
history out. An assistant turn also keeps the sources under its reply
(038-1, ticket #529) and the facts those sources name, with their ids
(038-5, ticket #547), so the line and its Correct and Forget actions
survive a reload. Kept in the local store next to the audit log, under
the same connection; the page renders one chat's turns. Nothing here
talks to the network.
"""

import json
import sqlite3
import time
from collections.abc import Callable

MAX_TURNS = 50


def _sources(raw) -> list[str]:
    """One stored sources value as the list the surface reads."""
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return [str(item) for item in value] if isinstance(value, list) else []


def _source_facts(raw) -> list[dict]:
    """One stored source-facts value as the [{id, text}] list the
    surface reads; a malformed entry is dropped whole."""
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(value, list):
        return []
    facts = []
    for item in value:
        if not isinstance(item, dict):
            continue
        fact_id = item.get("id")
        text = item.get("text")
        if isinstance(fact_id, bool) or not isinstance(fact_id, int):
            continue
        if not isinstance(text, str) or not text:
            continue
        facts.append({"id": fact_id, "text": text})
    return facts


def append(conn: sqlite3.Connection, role: str, text: str, *,
           chat: int, sources: list[str] | None = None,
           source_facts: list[dict] | None = None,
           clock: Callable[[], float] = time.time,
           used: list | None = None) -> None:
    """Append one turn to a chat, then trim that chat to the newest
    MAX_TURNS turns.

    `sources` is the Sources line under an assistant reply, and
    `source_facts` the recalled facts it names with their ids, stored with
    the turn so a reload keeps both. A user turn, or an answer that used
    nothing, stores empty lists. Both statements run in one transaction,
    so the chat is never observed over the cap; trimming is by row id
    within the chat, which is insertion order. Other chats keep every turn
    they ever had.
    """
    chat_id = int(chat)
    stored = json.dumps(list(sources or []), ensure_ascii=False)
    stored_facts = json.dumps(list(source_facts or []), ensure_ascii=False)
    with conn:
        conn.execute(
            "INSERT INTO assistant_log (ts, role, text, chat, sources,"
            " source_facts, used) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (clock(), role, text, chat_id, stored, stored_facts,
             json.dumps(list(used)) if used else ""),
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
        "SELECT ts, role, text, sources, source_facts, used FROM"
        " (SELECT * FROM assistant_log WHERE chat = ? ORDER BY id DESC LIMIT ?)"
        " ORDER BY id ASC",
        (chat_id, limit),
    ).fetchall()
    out = []
    for ts, role, text, stored_sources, stored_source_facts, used in rows:
        turn = {
            "ts": ts, "role": role, "text": text,
            "sources": _sources(stored_sources),
            "sourceFacts": _source_facts(stored_source_facts),
        }
        if used:
            # The recalled facts an answer drew on; absent for every other turn.
            turn["used"] = json.loads(used)
        out.append(turn)
    return out
