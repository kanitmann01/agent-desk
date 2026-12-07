"""Recommendations on the two dashboard surfaces and their inbox cards
(spec 016 §7, §9.1, §9.2, §13).

The whole stack runs on one frozen clock: the settings, inbox and memory
stores and the ledger all read it, so "December 15" is a fixed number of
days out and the assertions do not drift with the wall clock.
"""

import datetime
import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.inbox.core import KIND_SUGGESTION
from nexuusbot.inbox.store import InboxStore, UnknownCard
from nexuusbot.ledger.store import Ledger
from nexuusbot.memory.store import MemoryStore
from nexuusbot.settings import SettingsStore
from nexuusbot.server import demo_data

MORNING = datetime.datetime(2026, 11, 20, 9, 0, 0)


class FakeClock:
    """A clock the whole desk shares, frozen one November morning."""

    def __init__(self, start: datetime.datetime) -> None:
        """Hold one timestamp and hand it back on every call."""
        self.now = start.astimezone().timestamp()

    def __call__(self) -> float:
        """Return the frozen timestamp."""
        return self.now


def _stores():
    """Build the desk stores this test needs, all on one frozen clock."""
    clock = FakeClock(MORNING)
    settings = SettingsStore(
        sqlite3.connect(":memory:", check_same_thread=False), clock
    )
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    memory = MemoryStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    ledger = Ledger(":memory:", clock=clock)
    return settings, inbox, memory, ledger


def _boot(stores, data_dir):
    """Boot a desk on the given stores, with sample files under the test's dir."""
    settings, inbox, memory, ledger = stores
    return server_harness.Booted(
        settings_store=settings,
        inbox_store=inbox,
        memory_store=memory,
        ledger=ledger,
    )


@pytest.fixture()
def desk(tmp_path, monkeypatch):
    """A booted desk over a throwaway data folder, and its stores."""
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "desk-data"))
    stores = _stores()
    booted = _boot(stores, tmp_path)
    booted.stores = stores
    booted.data_dir = tmp_path / "desk-data"
    try:
        yield booted
    finally:
        booted.close()


def _auth(desk):
    return desk.exchange()


def _toggle(desk, auth, key):
    """Flip one settings toggle through the JSON route."""
    status, _headers, body = desk.post_json("/settings/toggle", {"key": key}, auth)
    assert status == 200, body
    return json.loads(body)["value"]


def _recommendations(desk, auth):
    """Read the recommendations[] of the dashboard payload."""
    status, _headers, body = desk.request("GET", "/api/dashboard", auth)
    assert status == 200
    return json.loads(body)["recommendations"]


def _harborlight(desk, auth):
    """The Harborlight Freight recommendation, or a failure naming what was served."""
    recs = _recommendations(desk, auth)
    return next(r for r in recs if r["title"].startswith("Harborlight Freight")), recs


def _dismiss(desk, auth, card_id, reason=None):
    """Post the no-JS Not now form the rendered dashboard shows."""
    fields = {"card": card_id}
    if reason is not None:
        fields["reason"] = reason
    body = urlencode(fields).encode()
    headers = dict(auth)
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    headers["Content-Length"] = str(len(body))
    return desk.request("POST", f"/inbox/cards/{card_id}/dismiss", headers, body)


def test_dashboard_api_serves_the_sample_recommendation(desk):
    auth = _auth(desk)
    assert _toggle(desk, auth, "sample_data") is True
    rec, recs = _harborlight(desk, auth)
    assert rec["sample"] is True
    assert rec["title"] == "Harborlight Freight: December 15 (in 25 days)"
    assert "Harold" not in json.dumps(rec)
    assert "wants the renewal signed" not in json.dumps(recs)
    assert rec["why"] == "You told the desk this deadline; it is 25 days away."
    assert rec["whySource"] == "rule"
    assert rec["score"] is None
    assert rec["due"] == "2026-12-15"
    # Spec proactive-first-run (#523): the card opens a prepared Assistant question.
    assert rec["href"].startswith("/assistant?question=")
    question = parse_qs(rec["href"].partition("?")[2])["question"][0]
    assert question.startswith("Help me prepare for: Harborlight Freight, due December 15.")
    assert rec["actionLabel"] == "Prep in Assistant"
    assert isinstance(rec["cites"], list) and all(isinstance(i, int) for i in rec["cites"])
    # The card contract is always present; this card has no prepared artifact
    # and no recorded confidence, so both are absent honestly, and the
    # evidence is exactly the citations it already carries.
    assert rec["artifact"] is None
    assert rec["confidence"] is None
    assert rec["evidence"] == rec["cites"]
    assert len(recs) <= 5
    assert rec["cardId"]


def test_dashboard_card_contract_carries_artifact_confidence_and_evidence(desk):
    auth = _auth(desk)
    card = desk.server.inbox.add(
        kind=KIND_SUGGESTION,
        origin="You saved a renewal date.",
        title="Harborlight renewal",
        body='"Renewal due December 15."',
        action_label="Prep in Assistant",
        draft="Draft the renewal reply to Harold.",
        meta={"recommendation": {
            "rule": "deadline",
            "key": "deadline:1:2026-12-15",
            "cites": [7],
            "href": "/assistant",
            "dueTs": None,
            "sample": False,
            "score": None,
            "whySource": "rule",
            "confidence": 0.8,
        }},
    )
    rec = next(r for r in _recommendations(desk, auth) if r["cardId"] == card.id)
    assert rec["artifact"] == "Draft the renewal reply to Harold."
    assert rec["confidence"] == 0.8
    assert rec["evidence"] == [7]
    assert rec["cites"] == rec["evidence"]


def test_server_rendered_dashboard_shows_the_decisions_widget(desk):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, _recs = _harborlight(desk, auth)
    page = desk.request("GET", "/", auth)[2].decode("utf-8")
    assert ">Decisions</h2>" in page
    assert "Harborlight Freight: December 15 (in 25 days)" in page
    assert "Not now" in page
    assert f'action="/inbox/cards/{rec["cardId"]}/dismiss"' in page
    assert ">Prep in Assistant</a>" in page
    assert "sample-tag" in page or "SAMPLE" in page


def test_server_rendered_dashboard_shows_setup_decisions_when_nothing_is_saved(desk):
    auth = _auth(desk)
    page = desk.request("GET", "/", auth)[2].decode("utf-8")
    assert ">Decisions</h2>" in page
    assert "Nothing needs a decision." not in page
    assert "Connect a workbook" in page
    assert "The pipeline figure and the moves come from it." in page
    assert "Connect your calendar" in page
    assert "The digest reads today" in page
    assert "meetings from it." in page
    assert "Ask your first question" in page
    assert "Answers come from your AI and are logged." in page
    assert page.count('class="decision-title"') == 3


class _LiveCalendar:
    """A calendar bridge whose status is a connected, non-empty source."""

    def status(self):
        """Report one connected calendar with a key event."""
        return {"state": "clear", "configured": True}


class _LiveWorkbook:
    """A workbook watch whose status is a configured source."""

    registered_path = "sample-sales.xlsx"

    def status(self):
        """Report the first snapshot of a connected workbook."""
        return {
            "state": "first",
            "configured": True,
            "path": "sample-sales.xlsx",
            "last_ok_ts": MORNING.astimezone().timestamp(),
        }


def test_server_rendered_dashboard_says_nothing_needs_a_decision_once_set_up(desk):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    _harborlight(desk, auth)
    desk.server.calendar = _LiveCalendar()
    desk.server.excel = _LiveWorkbook()
    audit_store.record(desk.server.audit_conn, "llm.research", status="ok")
    for rec in _recommendations(desk, auth):
        status, _headers, _body = _dismiss(desk, auth, rec["cardId"])
        assert status == 303
    page = desk.request("GET", "/", auth)[2].decode("utf-8")
    assert ">Decisions</h2>" in page
    assert "Nothing needs a decision." in page
    assert "Connect a workbook" not in page
    assert "Connect your calendar" not in page
    assert "Ask your first question" not in page
    assert "/inbox/cards/" not in page


def test_not_now_removes_the_card_and_it_stays_gone_across_a_restart(desk, tmp_path):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, _recs = _harborlight(desk, auth)
    status, headers, _body = _dismiss(desk, auth, rec["cardId"])
    assert status == 303
    assert headers.get("Location").split("?", 1)[0] == "/inbox"
    assert all(r["cardId"] != rec["cardId"] for r in _recommendations(desk, auth))
    card = desk.server.inbox.get(rec["cardId"])
    assert card.status == "dismissed"
    booted = _boot(desk.stores, tmp_path)
    try:
        again = booted.exchange()
        recs = _recommendations(booted, again)
        assert all(r["cardId"] != rec["cardId"] for r in recs)
        assert any(r["title"].startswith("Prep for ") for r in recs)
    finally:
        booted.close()


def test_memory_add_builds_a_recommendation_from_the_saved_fact(desk):
    auth = _auth(desk)
    status, _headers, _body = desk.post_json(
        "/memory/add", {"text": "Quarterly pricing review due December 1."}, auth
    )
    assert status == 201
    recs = _recommendations(desk, auth)
    assert [r["title"] for r in recs] == [
        "Quarterly: December 1 (in 11 days)"
    ]
    assert recs[0]["sample"] is False


def test_deleting_the_fact_withdraws_its_recommendation_without_orphan_cards(desk):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, recs = _harborlight(desk, auth)
    old_ids = {item["cardId"] for item in recs}
    fact_id = rec["cites"][0]
    status, _headers, _body = desk.post_json(f"/memory/{fact_id}/delete", {}, auth)
    assert status == 200
    assert all(r["cardId"] not in old_ids for r in _recommendations(desk, auth))
    for card_id in old_ids:
        with pytest.raises(UnknownCard):
            desk.server.inbox.get(card_id)
    assert not [card for card in desk.server.inbox.dismissed()
                if (card.meta or {}).get("recommendation")]
    actions = [entry.action for entry in desk.server.ledger.entries(limit=50)]
    assert "recommend.withdrawn" in actions


def test_editing_a_dated_fact_replaces_its_deadline_and_meeting_cards(desk):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, recs = _harborlight(desk, auth)
    old_ids = {item["cardId"] for item in recs}
    fact_id = rec["cites"][0]
    status, _headers, _body = desk.post_json(
        f"/memory/{fact_id}/edit", {"text": "Harborlight Freight renewal is due December 12."}, auth
    )
    assert status == 200
    current = _recommendations(desk, auth)
    assert all(item["cardId"] not in old_ids for item in current)
    assert any("December 12" in item["title"] for item in current)
    meeting = next(item for item in current if item["title"].startswith("Prep for "))
    meeting_card = desk.server.inbox.get(meeting["cardId"])
    assert "December 12" in meeting_card.body
    assert "December 15" not in meeting_card.body
    assert not [card for card in desk.server.inbox.dismissed()
                if (card.meta or {}).get("recommendation")]


def test_editing_a_fact_removes_an_already_dismissed_derived_card(desk):
    auth = _auth(desk)
    status, _headers, body = desk.post_json(
        "/memory/add", {"text": "Quarterly pricing review due December 15."}, auth
    )
    assert status == 201
    fact_id = json.loads(body)["id"]
    [old] = _recommendations(desk, auth)
    assert _dismiss(desk, auth, old["cardId"])[0] == 303
    status, _headers, _body = desk.post_json(
        f"/memory/{fact_id}/edit", {"text": "Quarterly pricing review due December 12."}, auth
    )
    assert status == 200
    with pytest.raises(UnknownCard):
        desk.server.inbox.get(old["cardId"])
    assert not [card for card in desk.server.inbox.dismissed()
                if (card.meta or {}).get("recommendation")]
    assert [item["title"] for item in _recommendations(desk, auth)] == [
        "Quarterly: December 12 (in 22 days)"
    ]


def test_recommendations_off_creates_no_new_cards_but_keeps_the_waiting_one(desk):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, _recs = _harborlight(desk, auth)
    assert _toggle(desk, auth, "recommendations") is False
    status, _headers, _body = desk.post_json(
        "/memory/add", {"text": "Quarterly pricing review due December 1."}, auth
    )
    assert status == 201
    recs = _recommendations(desk, auth)
    assert all(not r["title"].startswith("Quarterly") for r in recs)
    recommendation_cards = [
        card for card in desk.server.inbox.waiting()
        if (card.meta or {}).get("recommendation")
    ]
    assert len(recommendation_cards) == 2


def test_ledger_recommend_rows_hold_fact_ids_only(desk):
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    _harborlight(desk, auth)
    added = [
        entry for entry in desk.server.ledger.entries(limit=50)
        if entry.action == "recommend.added"
    ]
    assert {entry.detail["rule"] for entry in added} == {"deadline", "meeting-prep"}
    for entry in added:
        detail = entry.detail
        assert set(detail) == {"rule", "cites"}
        assert all(isinstance(i, int) for i in detail["cites"])
        assert "Harborlight" not in json.dumps(detail)
        assert "December 15" not in json.dumps(detail)


def test_not_now_records_its_reason_and_source_for_the_ranker(desk):
    """Row 30, #546: a dismissed card leaves one ledger row for later ranking."""
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, _recs = _harborlight(desk, auth)
    assert _dismiss(desk, auth, rec["cardId"])[0] == 303
    entries = [
        entry for entry in desk.server.ledger.entries(limit=50)
        if entry.action == "recommend.dismissed"
    ]
    assert len(entries) == 1
    assert entries[0].detail == {"rule": "deadline", "cites": rec["cites"]}
    assert entries[0].actor == "user"


def test_not_now_keeps_the_reason_the_interface_sent(desk):
    """038-11: a dismissal reason from the form reaches the ledger."""
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, _recs = _harborlight(desk, auth)

    assert _dismiss(desk, auth, rec["cardId"], "not-relevant")[0] == 303

    [entry] = [
        row for row in desk.server.ledger.entries(limit=50)
        if row.action == "recommend.dismissed"
    ]
    assert entry.detail["reason"] == "not-relevant"


def test_editing_a_recommendation_is_recorded_separately_from_accepting(desk):
    """038-11: the edit endpoint writes its own signal and keeps the card."""
    auth = _auth(desk)
    _toggle(desk, auth, "sample_data")
    rec, _recs = _harborlight(desk, auth)

    status, _headers, _body = desk.post_json(
        f"/inbox/cards/{rec['cardId']}/edit", {"draft": "the edited words"}, auth
    )
    assert status == 200

    actions = [row.action for row in desk.server.ledger.entries(limit=50)]
    assert "recommend.edited" in actions
    assert "recommend.accepted" not in actions
    assert desk.server.inbox.get(rec["cardId"]).status == "waiting"
