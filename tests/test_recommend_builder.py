"""The recommendation builder: candidates become waiting inbox cards.

The builder is the only part that touches the inbox and the ledger, so these
tests cover the promises around it: refresh is idempotent, the waiting cap
keeps the soonest deadlines, Not now is permanent even after the card row is
gone, and a deleted or superseded fact withdraws its card.
"""

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nexuusbot.agentloop.digest import DigestStore
from nexuusbot.inbox.core import KIND_SUGGESTION, STATUS_DISMISSED
from nexuusbot.inbox.service import evaluate
from nexuusbot.inbox.store import InboxStore, UnknownCard
from nexuusbot.ledger.store import Ledger
from nexuusbot.ledger.undo import undo
from nexuusbot.memory.store import MemoryStore
from nexuusbot.recommend.builder import MAX_PENDING, RecommendationBuilder
from nexuusbot.repetition.activity import ActivityLog
from nexuusbot.server import demo_data
from nexuusbot.settings import SettingsStore

NOV_20 = datetime(2026, 11, 20, 9, 0)


class Clock:
    """A settable clock, so one test can cross quiet hours."""

    def __init__(self, moment: datetime) -> None:
        self.ts = moment.timestamp()

    def __call__(self) -> float:
        return self.ts


class Desk:
    """The builder with the stores it reads, on one in-memory database."""

    def __init__(self, moment: datetime = NOV_20, settings: dict | None = None) -> None:
        self.clock = Clock(moment)
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.memory = MemoryStore(conn, self.clock)
        self.inbox = InboxStore(conn, self.clock)
        self.settings = SettingsStore(conn, self.clock)
        for key, value in (settings or {}).items():
            self.settings.set(key, value)
        self.ledger = Ledger(":memory:", clock=self.clock)
        self.activity = ActivityLog(conn, self.clock)
        self.digests = DigestStore(conn, self.clock)
        self.builder = RecommendationBuilder(
            inbox=self.inbox,
            memory=self.memory,
            calendar=None,
            settings=self.settings,
            ledger=self.ledger,
            clock=self.clock,
            activity=self.activity,
            digests=self.digests,
        )


def _recommendations(cards) -> list[dict]:
    """The recommendation metadata of each card, in card order."""
    return [card.meta["recommendation"] for card in cards]


def _decide(desk, card, decision: str, reason: str | None = None):
    """Decide one recommendation card, then record what the user chose."""
    if decision == "accept":
        desk.inbox.accept(card.id)
    elif decision == "edit":
        desk.inbox.edit_draft(card.id, "the edited words")
    else:
        desk.inbox.dismiss(card.id)
    return desk.builder.record_decision(desk.inbox.get(card.id), decision, reason)


def _add_recommendation(desk, *, rule: str, key: str, title: str, due: datetime):
    """A waiting recommendation card of a chosen reason and day."""
    return desk.inbox.add(
        KIND_SUGGESTION,
        "A reason line.",
        title,
        body="",
        action_label="Open Agents",
        meta={
            "recommendation": {
                "rule": rule,
                "key": key,
                "cites": [],
                "href": "/agents",
                "dueTs": due.timestamp(),
                "sample": False,
                "score": None,
                "whySource": "rule",
            }
        },
    )


def test_refresh_idempotent():
    desk = Desk()
    fact = desk.memory.add("Sign the Harborlight renewal before December 15.", source="page")

    assert desk.builder.refresh() == {"added": 1, "withdrawn": 0}
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}

    cards = desk.builder.waiting()
    assert len(cards) == 1
    assert "December 15" in cards[0].title
    assert cards[0].kind == "suggestion"
    assert _recommendations(cards)[0]["cites"] == [fact.id]
    added = [entry for entry in desk.ledger.entries(limit=20) if entry.action == "recommend.added"]
    assert len(added) == 1


def test_a_ranked_why_line_does_not_make_the_card_stale():
    desk = Desk()
    desk.memory.add("Sign the Harborlight renewal before December 15.")
    assert desk.builder.refresh() == {"added": 1, "withdrawn": 0}
    [card] = desk.builder.waiting()
    meta = dict(card.meta)
    recommendation = dict(meta["recommendation"])
    recommendation["score"] = 0.9
    recommendation["whySource"] = "model"
    meta["recommendation"] = recommendation
    desk.inbox.update_meta(card.id, meta, origin="The model's ranked why line.")

    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert [card.id for card in desk.builder.waiting()] == [card.id]


def test_cap_five_soonest_first():
    desk = Desk()
    for day in range(1, 8):
        desk.memory.add(f"Renewal number {day} is due December {day}.")

    assert desk.builder.refresh() == {"added": MAX_PENDING, "withdrawn": 0}
    cards = desk.builder.waiting()
    assert len(cards) == MAX_PENDING
    dues = [rec["dueTs"] for rec in _recommendations(cards)]
    assert dues == sorted(dues)
    assert [card.title.split(": ", 1)[1] for card in cards] == [
        f"December {day} (in {day + 10} days)" for day in range(1, 6)
    ]


def test_not_now_is_permanent_even_if_row_deleted():
    desk = Desk()
    desk.memory.add("Sign the renewal before December 15.")
    desk.builder.refresh()
    card = desk.builder.waiting()[0]

    desk.inbox.dismiss(card.id)
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert desk.builder.waiting() == []

    # The demo clear can remove the row outright; the latch still holds.
    desk.inbox.delete(card.id)
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert desk.builder.waiting() == []


def test_a_dismissal_latch_is_released_by_content_not_by_the_clock():
    """The documented expiry rule: the latch has no time expiry.

    A week after Not now the same candidate stays gone. Only a change to
    its grounding (an edited fact) withdraws the stale card, releases the
    latch and lets the new content make its own card.
    """
    desk = Desk()
    fact = desk.memory.add("Sign the renewal before December 15.")
    desk.builder.refresh()
    card = desk.builder.waiting()[0]
    desk.inbox.dismiss(card.id)

    desk.clock.ts = datetime(2026, 11, 27, 9, 0).timestamp()
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert desk.builder.waiting() == []

    desk.memory.edit(fact.id, "Sign the renewal before December 12.")
    assert desk.builder.refresh() == {"added": 1, "withdrawn": 1}
    [fresh] = desk.builder.waiting()
    assert fresh.id != card.id
    assert "December 12" in fresh.title


def test_withdraw_on_delete_and_supersede():
    desk = Desk()
    deleted = desk.memory.add("Renewal one is due December 1.")
    superseded = desk.memory.add("Renewal two is due December 2.")
    assert desk.builder.refresh() == {"added": 2, "withdrawn": 0}
    by_cite = {
        rec["cites"][0]: card for card, rec in zip(desk.builder.waiting(), _recommendations(desk.builder.waiting()))
    }

    desk.memory.remove_facts([deleted.id])
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 1}
    with pytest.raises(UnknownCard):
        desk.inbox.get(by_cite[deleted.id].id)
    assert len(desk.builder.waiting()) == 1
    assert not [card for card in desk.inbox.dismissed() if card.meta.get("recommendation")]

    replacement = desk.memory.add("The second renewal moved.")
    desk.memory.mark_superseded(superseded.id, replacement.id)
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 1}
    assert desk.builder.waiting() == []
    withdrawn = [
        entry for entry in desk.ledger.entries(limit=20) if entry.action == "recommend.withdrawn"
    ]
    assert len(withdrawn) == 2
    assert withdrawn[0].undo_kind == "none"


def test_budget_applied():
    desk = Desk(moment=datetime(2026, 11, 20, 22, 0))
    desk.memory.add("Sign the renewal before December 15.")
    desk.builder.refresh()

    tally = evaluate(desk.inbox, datetime(2026, 11, 20, 22, 0), quiet_hours=True, cap=3)
    assert tally["queued"] == 1
    assert desk.inbox.waiting()[0].notified_ts is None

    desk.clock.ts = datetime(2026, 11, 21, 9, 0).timestamp()
    tally = evaluate(desk.inbox, datetime(2026, 11, 21, 9, 0), quiet_hours=True, cap=3)
    assert tally["notified"] == 1
    assert desk.inbox.waiting()[0].notified_ts is not None


def test_sample_flag():
    desk = Desk()
    demo_data.seed_memory(desk.memory)
    desk.memory.add("A page fact due on December 20.", source="page")
    desk.builder.refresh()

    by_title = {card.title: rec for card, rec in zip(
        desk.builder.waiting(), _recommendations(desk.builder.waiting())
    )}
    harborlight = next(
        (rec for title, rec in by_title.items() if "December 15" in title), None,
    )
    assert harborlight is not None and harborlight["sample"] is True
    page = next(rec for title, rec in by_title.items() if "A page fact" in title)
    assert page["sample"] is False


def test_settings_off_stops_creating_but_keeps_cards():
    desk = Desk()
    desk.memory.add("Sign the renewal before December 15.")

    desk.settings.set("recommendations", False)
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert desk.builder.waiting() == []

    desk.settings.set("recommendations", True)
    desk.settings.set("recommend_deadlines", False)
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}

    desk.settings.set("recommend_deadlines", True)
    assert desk.builder.refresh()["added"] == 1
    desk.settings.set("recommendations", False)
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert len(desk.builder.waiting()) == 1


def test_ledger_detail_holds_fact_ids_only_and_undo_dismisses():
    desk = Desk()
    fact = desk.memory.add("Sign the Harborlight renewal before December 15.")
    desk.builder.refresh()

    entry = next(entry for entry in desk.ledger.entries(limit=20) if entry.action == "recommend.added")
    assert entry.actor == "agent"
    assert entry.detail == {"rule": "deadline", "cites": [fact.id]}
    assert entry.undo_kind == "card-added"
    assert entry.undoable
    assert "Harborlight" not in json.dumps(entry.detail)
    assert "Harborlight" not in entry.subject and "Harborlight" not in entry.why

    card = desk.builder.waiting()[0]
    server = SimpleNamespace(inbox=desk.inbox, ledger=desk.ledger)
    undo(server, desk.ledger, entry.id)
    assert desk.inbox.get(card.id).status == STATUS_DISMISSED


def test_an_engine_card_is_refused_while_recommendations_are_off():
    """The engine's card checks the same switch the rule candidates do."""
    desk = Desk(settings={"recommendations": False})
    assert desk.builder.add_engine_card(title="T", body="B") is None
    assert desk.builder.waiting() == []
    assert [entry for entry in desk.ledger.entries(limit=10)
            if entry.action == "recommend.added"] == []


def test_an_engine_card_is_refused_at_the_waiting_cap():
    """The engine cannot flood the desk past MAX_PENDING waiting cards."""
    desk = Desk()
    for index in range(MAX_PENDING):
        made = desk.builder.add_engine_card(title=f"T{index}", body="B")
        assert made is not None
    assert len(desk.builder.waiting()) == MAX_PENDING
    before = [entry.id for entry in desk.ledger.entries(limit=20)]
    assert desk.builder.add_engine_card(title="One too many", body="B") is None
    assert len(desk.builder.waiting()) == MAX_PENDING
    assert [entry.id for entry in desk.ledger.entries(limit=20)] == before


def test_an_engine_card_rolls_back_when_its_record_fails():
    """A failed ledger record removes the card and the latch it wrote."""
    desk = Desk()

    def broken_record(**kwargs):
        """One record that fails before it can promise an undo."""
        raise RuntimeError("the ledger is unwritable")

    desk.ledger.record = broken_record
    with pytest.raises(RuntimeError):
        desk.builder.add_engine_card(title="T", body="B")
    assert desk.builder.waiting() == []
    assert desk.inbox.waiting(include_snoozed=True) == []
    assert desk.ledger.latched("rec:") is False
    # The latch key starts with rec: and this card's own key; no latch
    # exists at all, so a retry is possible once the ledger recovers.
    rows = desk.ledger.conn.execute("SELECT key FROM latches").fetchall()
    assert rows == []


def test_two_dismissals_of_one_reason_rank_its_next_card_below_an_untouched_one():
    """Row 30, #546: two dismissals of a reason demote its next card.

    The model ranker is off, so the order can only come from the recorded
    decisions: deadline is dismissed twice, engine is untouched.
    """
    desk = Desk(settings={"recommend_model_rank": False})
    for day in (1, 2):
        desk.memory.add(f"Renewal number {day} is due December {day}.")
        desk.builder.refresh()
        [card] = desk.builder.waiting()
        _decide(desk, card, "dismiss")
    desk.memory.add("Renewal number 3 is due December 3.")
    desk.builder.refresh()
    assert desk.builder.add_engine_card(title="Review the pricing sheet", body="B") is not None

    rules = [(card.meta["recommendation"])["rule"] for card in desk.builder.waiting()]
    assert rules == ["engine", "deadline"]
    dismissed = [
        entry for entry in desk.ledger.entries(limit=50)
        if entry.action == "recommend.dismissed"
    ]
    assert len(dismissed) == 2
    assert all(entry.detail["rule"] == "deadline" for entry in dismissed)


def test_an_accept_raises_its_reason_above_an_untouched_one():
    """Row 30, #546: one accept lifts a reason over an untouched one.

    The deadline card is due later than the meeting card, so only the
    accept's lift can put it first, with the model ranker off.
    """
    desk = Desk(settings={"recommend_model_rank": False})
    desk.memory.add("Renewal number 1 is due December 1.")
    desk.builder.refresh()
    [accepted] = desk.builder.waiting()
    assert _decide(desk, accepted, "accept").action == "recommend.accepted"

    desk.memory.add("Renewal number 2 is due December 20.")
    desk.builder.refresh()
    _add_recommendation(
        desk,
        rule="meeting-prep",
        key="meeting-prep:evt-1:2026-12-05",
        title="Prep for Harborlight Freight: December 5",
        due=datetime(2026, 12, 5),
    )

    rules = [(card.meta["recommendation"])["rule"] for card in desk.builder.waiting()]
    assert rules == ["deadline", "meeting-prep"]


def test_a_decision_is_recorded_with_its_reason_and_source():
    """The ledger entry names the rule and fact ids, never the fact text."""
    desk = Desk()
    fact = desk.memory.add("Sign the renewal before December 15.")
    desk.builder.refresh()
    [card] = desk.builder.waiting()

    entry = _decide(desk, card, "dismiss")

    assert entry.action == "recommend.dismissed"
    assert entry.actor == "user"
    assert entry.undo_kind == "none"
    assert entry.subject == f"recommendation/deadline:{fact.id}:2026-12-15"
    assert entry.detail == {"rule": "deadline", "cites": [fact.id]}
    assert "December 15" not in entry.why
    plain = desk.inbox.add("suggestion", "A plain reason.", "A plain title.")
    assert desk.builder.record_decision(plain, "dismiss") is None


def test_a_dismissal_reason_is_recorded_and_an_unknown_one_is_not():
    """038-11: the reason the interface offered is kept, a made-up one is not."""
    desk = Desk()
    desk.memory.add("Sign the renewal before December 15.")
    desk.builder.refresh()
    [card] = desk.builder.waiting()

    entry = _decide(desk, card, "dismiss", "not-relevant")

    assert entry.action == "recommend.dismissed"
    assert entry.detail["reason"] == "not-relevant"

    desk.memory.add("Send the pricing sheet before December 18.")
    desk.builder.refresh()
    [second] = desk.builder.waiting()
    unknown = _decide(desk, second, "dismiss", "because i said so")
    assert unknown.action == "recommend.dismissed"
    assert "reason" not in unknown.detail


def test_an_edit_is_recorded_as_its_own_signal_not_an_accept():
    """038-11: editing keeps the card waiting and is never stamped an accept."""
    desk = Desk()
    desk.memory.add("Sign the renewal before December 15.")
    desk.builder.refresh()
    [card] = desk.builder.waiting()

    entry = _decide(desk, card, "edit")

    assert entry.action == "recommend.edited"
    assert entry.detail == {"rule": "deadline", "cites": card.meta["recommendation"]["cites"]}
    assert desk.inbox.get(card.id).status == "waiting"
    actions = [row.action for row in desk.ledger.entries(limit=50)]
    assert "recommend.accepted" not in actions
    assert "recommend.dismissed" not in actions


def _order_after_two_dismissals(reason: str) -> list[str]:
    """Two dismissals of one rule with a reason, then that rule and a new one."""
    desk = Desk(settings={"recommend_model_rank": False})
    for day in (1, 2):
        desk.memory.add(f"Renewal number {day} is due December {day}.")
        desk.builder.refresh()
        [card] = desk.builder.waiting()
        _decide(desk, card, "dismiss", reason)
    desk.memory.add("Renewal number 3 is due December 3.")
    desk.builder.refresh()
    _add_recommendation(
        desk,
        rule="meeting-prep",
        key="meeting-prep:evt-1:2026-12-20",
        title="Prep for Harborlight Freight: December 20",
        due=datetime(2026, 12, 20),
    )
    return [(card.meta["recommendation"])["rule"] for card in desk.builder.waiting()]


def test_a_dismissal_reason_changes_the_next_ordering():
    """038-11: the same two dismissals order differently by their reason.

    "Not relevant" twice puts the rule below an untouched one; "already
    done" twice is not a verdict on the suggestion, so the sooner card keeps
    first place. The model ranker is off, so only the reasons can do this.
    """
    assert _order_after_two_dismissals("not-relevant") == ["meeting-prep", "deadline"]
    assert _order_after_two_dismissals("already-done") == ["deadline", "meeting-prep"]


# -- the notice of what the person did (rows 50, 52, 55, #548) ----------------


def _notices(desk) -> list:
    """The waiting cards whose reason is a noticed action."""
    return [
        card for card in desk.builder.waiting()
        if (card.meta.get("recommendation") or {}).get("rule") == "noticed"
    ]


def test_the_notice_names_the_last_action_with_its_reason_and_source():
    """Row 52, #548: the card quotes the action the person really did.

    The action comes from the activity log; the card carries the reason the
    desk offers it and the log line that proves it, and a same-day refresh
    never stacks a second notice.
    """
    desk = Desk()
    desk.activity.record("research", "summarise the Kestrel Foods order history")

    assert desk.builder.refresh() == {"added": 1, "withdrawn": 0}
    [card] = _notices(desk)
    meta = card.meta["recommendation"]
    assert meta["rule"] == "noticed"
    assert meta["key"] == "noticed:2026-11-20"
    assert meta["cites"] == []
    assert card.title == "You asked the desk: summarise the Kestrel Foods order history"
    assert card.origin == "The desk noticed what you did; this comes from your activity log."
    assert "From your activity log: an ask on Nov 20 at 09:00." in card.body

    desk.activity.record("assistant", "draft the Q4 update for Harborlight")
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert [notice.title for notice in _notices(desk)] == [card.title]


def test_the_second_day_names_yesterdays_action_and_shows_yesterdays_digest():
    """Row 55, #548: the next day's card names a day-1 action.

    The action comes from the activity log, and the previous digest row is
    what the card quotes beside it, so both stores behind the audit's
    finding are shown.
    """
    desk = Desk()
    desk.activity.record("research", "summarise the Kestrel Foods order history")
    desk.digests.save("2026-11-20", "Desk digest for 2026-11-20. Inbox: 1 waiting.")
    desk.builder.refresh()
    [day_one] = _notices(desk)

    desk.clock.ts += 86400
    assert desk.builder.refresh() == {"added": 1, "withdrawn": 1}

    [card] = desk.builder.waiting()
    assert card.id != day_one.id
    assert card.title == (
        "Yesterday you asked the desk: summarise the Kestrel Foods order history"
    )
    assert "Your digest for that day: Desk digest for 2026-11-20." in card.body
    with pytest.raises(UnknownCard):
        desk.inbox.get(day_one.id)


def test_a_notice_older_than_yesterday_is_not_offered():
    """A desk left closed does not nag with an old action when it opens."""
    desk = Desk()
    desk.activity.record("research", "summarise the Kestrel Foods order history")

    desk.clock.ts += 2 * 86400
    assert desk.builder.refresh() == {"added": 0, "withdrawn": 0}
    assert desk.builder.waiting() == []


def test_an_accepted_notice_raises_its_reason_above_an_untouched_one():
    """Row 30 through the notice, #548: an accept lifts the notice's reason."""
    desk = Desk(settings={"recommend_model_rank": False})
    desk.activity.record("research", "summarise the Kestrel Foods order history")
    desk.builder.refresh()
    [first] = _notices(desk)
    assert _decide(desk, first, "accept").action == "recommend.accepted"

    desk.clock.ts += 86400
    desk.builder.refresh()
    assert desk.builder.add_engine_card(title="Review the pricing sheet", body="B") is not None

    rules = [(card.meta["recommendation"])["rule"] for card in desk.builder.waiting()]
    assert rules == ["noticed", "engine"]


def test_two_dismissed_notices_lower_the_next_one_below_an_untouched_one():
    """Row 30 through the notice, #548: two dismissals demote its reason."""
    desk = Desk(settings={"recommend_model_rank": False})
    desk.activity.record("research", "summarise the Kestrel Foods order history")
    desk.builder.refresh()
    [first] = _notices(desk)
    _decide(desk, first, "dismiss")

    desk.clock.ts += 86400
    desk.builder.refresh()
    [second] = _notices(desk)
    _decide(desk, second, "dismiss")

    desk.clock.ts += 86400
    desk.activity.record("assistant", "draft the Q4 update for Harborlight")
    desk.builder.refresh()
    assert desk.builder.add_engine_card(title="Review the pricing sheet", body="B") is not None

    rules = [(card.meta["recommendation"])["rule"] for card in desk.builder.waiting()]
    assert rules == ["engine", "noticed"]
    dismissed = [
        entry for entry in desk.ledger.entries(limit=50)
        if entry.action == "recommend.dismissed"
    ]
    assert [entry.detail["rule"] for entry in dismissed] == ["noticed", "noticed"]
