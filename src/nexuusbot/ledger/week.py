"""The week line: what the desk did for its owner in the last seven days.

The action ledger records each change the desk makes by itself, but the
everyday counts live where each event is already recorded: inbox decisions
and workbook reads in the audit trail, asks in the activity log, decks in
the agents run store, and undos in the audit trail the undo route writes.
This module reads those existing stores once and turns the window into one
plain sentence. Nothing is written, and no new store is introduced.
"""

from __future__ import annotations

from datetime import datetime

from nexuusbot.repetition.activity import ASK_KINDS

# The audit actions behind the counts. The workbook watch also records a
# blocked or failed poll, so only its ok rows are reads.
_CARD_ACCEPTED = "inbox.approved"
_CARD_DISMISSED = "inbox.denied"
_WORKBOOK_READ = "excel.poll"
_UNDO = "ledger.undo"


def _audit_counts(conn, since: float, until: float) -> dict[str, int]:
    """Count card decisions, successful workbook reads and undos in the
    window, straight from the audit rows that recorded them."""
    if conn is None:
        return {}
    rows = conn.execute(
        "SELECT action, COUNT(*) FROM audit WHERE ts >= ? AND ts < ?"
        " AND (action IN (?, ?, ?) OR (action = ? AND status = 'ok'))"
        " GROUP BY action",
        (since, until, _CARD_ACCEPTED, _CARD_DISMISSED, _UNDO, _WORKBOOK_READ),
    ).fetchall()
    return {row[0]: int(row[1]) for row in rows}


def _plural(count: int, one: str, many: str) -> str:
    """The noun that agrees with the count."""
    return one if count == 1 else many


def _window_text(since: float, until: float) -> str:
    """The window's dates as a person reads them, e.g. Nov 24 to Nov 30."""
    start = datetime.fromtimestamp(since)
    end = datetime.fromtimestamp(until)
    return f"{start:%b} {start.day} to {end:%b} {end.day}"


def week_text(counts: dict[str, int], since: float, until: float) -> str:
    """The paste-ready sentence for one window, naming only what happened.

    A kind with no rows is left out, and a week with no rows at all says
    nothing happened rather than listing invented zeros.
    """
    clauses: list[str] = []
    accepted = counts["accepted"]
    dismissed = counts["dismissed"]
    cards = _plural(accepted or dismissed, "card", "cards")
    if accepted and dismissed:
        clauses.append(f"accepted {accepted} {cards} and dismissed {dismissed}")
    elif accepted:
        clauses.append(f"accepted {accepted} {cards}")
    elif dismissed:
        clauses.append(f"dismissed {dismissed} {_plural(dismissed, 'card', 'cards')}")
    if counts["decks"]:
        count = counts["decks"]
        clauses.append(f"built {count} {_plural(count, 'deck', 'decks')}")
    if counts["reads"]:
        count = counts["reads"]
        clauses.append(f"read my workbook {count} {_plural(count, 'time', 'times')}")
    if counts["asks"]:
        count = counts["asks"]
        clauses.append(f"asked {count} {_plural(count, 'question', 'questions')}")
    if counts["undos"]:
        count = counts["undos"]
        clauses.append(f"undid {count} {_plural(count, 'change', 'changes')}")
    window = _window_text(since, until)
    if not clauses:
        return f"Nothing happened this week. ({window})"
    if len(clauses) == 1:
        body = clauses[0]
    elif len(clauses) == 2:
        body = f"{clauses[0]} and {clauses[1]}"
    else:
        body = ", ".join(clauses[:-1]) + ", and " + clauses[-1]
    return f"This week I {body}. ({window})"


def week_rollup(*, audit_conn, activity, agents, now: float,
                days: int = 7) -> dict:
    """Count what happened in the last `days` and say it in one line.

    The window is [now - days, now): the first instant counts and the
    build time itself does not. A missing store contributes zero, so the
    dashboard never fails for want of a count.
    """
    since = float(now) - days * 86400
    until = float(now)
    found = _audit_counts(audit_conn, since, until)
    counts = {
        "accepted": found.get(_CARD_ACCEPTED, 0),
        "dismissed": found.get(_CARD_DISMISSED, 0),
        "decks": agents.decks_between(since, until) if agents is not None else 0,
        "reads": found.get(_WORKBOOK_READ, 0),
        "asks": (activity.count_kinds_between(ASK_KINDS, since, until)
                 if activity is not None else 0),
        "undos": found.get(_UNDO, 0),
    }
    return {
        "days": days,
        "since": since,
        "until": until,
        "counts": counts,
        "empty": not any(counts.values()),
        "text": week_text(counts, since, until),
    }
