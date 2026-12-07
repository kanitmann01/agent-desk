"""Prepared decks: a meeting near is an offer, one click is the deck.

The offer rides the brief pass, so these tests drive the same bridge, inbox
and activity log the brief tests do. No scheduler runs: the pass is called
by a read, as in the app.
"""

import json
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.briefs import brief_lines
from nexuusbot.calendar.store import save_breakdown
from nexuusbot.calendar.watcher import Adapters, CalendarBridge
from nexuusbot.inbox.store import InboxStore
from nexuusbot.presentations.prepared import (
    KIND_DECK_OFFER,
    generate_deck_offers,
    prepare_deck,
)
from nexuusbot.presentations.tools import inspect_file
from nexuusbot.repetition.activity import ActivityLog

NOW = datetime(2026, 11, 11, 9, 0, 0).astimezone()
MEETING = NOW + timedelta(hours=1)


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start.timestamp()

    def __call__(self) -> float:
        return self.now


def calendar_doc(hours: float = 1) -> dict:
    start = NOW + timedelta(hours=hours)
    return {
        "generatedAt": NOW.isoformat(),
        "events": [{
            "id": "evt-review",
            "subject": "Q4 pipeline review",
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
            "location": "Room Beaufort",
            "attendees": ["Meridian", "Marco"],
        }],
    }


def make_env(meeting_doc: dict | None = None):
    clock = FakeClock(NOW)
    document = meeting_doc or calendar_doc()

    def read_calendar():
        return "onedrive/calendar_sync.json", json.dumps(document).encode("utf-8")

    bridge = CalendarBridge(
        sqlite3.connect(":memory:", check_same_thread=False),
        Adapters(read_calendar=read_calendar, clock=clock),
        llm=lambda prompt: '{"subtasks": [], "followups": []}',
    )
    bridge.poll()
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    return clock, bridge, inbox, activity


def _offers(clock, bridge, inbox, activity) -> int:
    return generate_deck_offers(
        bridge, inbox,
        lambda conn, event: brief_lines(conn, activity, event),
        clock,
    )


def test_a_meeting_in_the_window_is_offered_not_prepared():
    clock, bridge, inbox, activity = make_env()
    assert _offers(clock, bridge, inbox, activity) == 1
    cards = [card for card in inbox.waiting() if card.kind == KIND_DECK_OFFER]
    assert len(cards) == 1
    offer = cards[0]
    assert offer.meta["meetingId"] == "evt-review"
    assert offer.action_label == "Prepare deck"
    assert offer.window_hours is not None  # time-bound: nothing expires silently
    plan = offer.meta["deck"]["outline"]
    assert plan["title"] == "Q4 pipeline review"
    claims = [slide["claim"] for section in plan["sections"]
              for slide in section["slides"]]
    assert any("Q4 pipeline review" in claim for claim in claims)
    # The pass offers; the deck is written only by the click.
    assert "file" not in offer.meta["deck"]
    assert offer.status == "waiting"
    # One offer per meeting, ever.
    assert _offers(clock, bridge, inbox, activity) == 0


def test_a_meeting_outside_the_window_is_not_offered():
    clock, bridge, inbox, activity = make_env(calendar_doc(hours=30))
    assert _offers(clock, bridge, inbox, activity) == 0
    assert [card for card in inbox.waiting() if card.kind == KIND_DECK_OFFER] == []
    # The window is the only thing that kept it out: half a day later it is in.
    clock.now = (NOW + timedelta(hours=7)).timestamp()
    assert _offers(clock, bridge, inbox, activity) == 1


def test_the_offer_carries_the_brief_lines_and_the_calendar_receipt():
    clock, bridge, inbox, activity = make_env()
    save_breakdown(bridge.conn, "evt-review:2026", {
        "subtasks": ["Pull the regional numbers Marco asked for"],
        "followups": [],
    })
    assert _offers(clock, bridge, inbox, activity) == 1
    offer = next(card for card in inbox.waiting() if card.kind == KIND_DECK_OFFER)
    assert "Pull the regional numbers Marco asked for" in offer.body
    claims = [slide for section in offer.meta["deck"]["outline"]["sections"]
              for slide in section["slides"]]
    assert any("Marco" in slide["claim"] for slide in claims)
    assert any(receipt.get("source") == "calendar"
               for slide in claims for receipt in slide.get("receipts") or [])


def test_dismissing_the_offer_keeps_it_dismissed_for_that_meeting():
    clock, bridge, inbox, activity = make_env()
    assert _offers(clock, bridge, inbox, activity) == 1
    offer = next(card for card in inbox.waiting() if card.kind == KIND_DECK_OFFER)
    inbox.dismiss(offer.id)
    assert _offers(clock, bridge, inbox, activity) == 0
    kept = [card for card in inbox.all_cards() if card.kind == KIND_DECK_OFFER]
    assert [card.id for card in kept] == [offer.id]
    assert kept[0].status == "dismissed"


def test_one_click_on_the_offer_writes_the_deck(tmp_path):
    clock, bridge, inbox, activity = make_env()
    booted = server_harness.Booted(
        calendar=bridge, inbox_store=inbox, activity_log=activity)
    booted.server.presentation_dir = tmp_path / "decks"
    try:
        auth = booted.exchange()
        # A read runs the existing pass; the offer is waiting after it.
        booted.request("GET", "/inbox", auth)
        offer = next(card for card in inbox.waiting() if card.kind == KIND_DECK_OFFER)
        status, _headers, body = booted.post_json(
            f"/inbox/cards/{offer.id}/accept", {}, auth)
        assert status == 200, body
        answer = json.loads(body)
        artifact = answer["deck"]
        assert artifact["kind"] == "presentation"
        assert artifact["file"].endswith("deck.pptx")
        written = tmp_path / "decks" / artifact["file"]
        assert written.is_file()
        read_back = inspect_file(written)
        assert read_back["ok"], read_back["problems"]
        text = json.dumps(read_back["slides"])
        assert "Q4 pipeline review" in text
        assert "Room Beaufort" in text
        # The click is one run in the history every deck surface reads.
        runs = [run for run in booted.server.agents.recent()
                if run["agentId"] == "presentation"]
        assert len(runs) == 1
        assert runs[0]["artifact"]["file"] == artifact["file"]
        # The card was decided once, and no second offer comes for it.
        assert offer.id not in [card.id for card in inbox.waiting()]
        assert _offers(clock, bridge, inbox, activity) == 0
    finally:
        bridge.stop_polling()
        booted.close()


def test_prepare_deck_refuses_an_offer_without_an_outline(tmp_path):
    with pytest.raises(ValueError, match="no prepared outline"):
        prepare_deck({}, tmp_path)
