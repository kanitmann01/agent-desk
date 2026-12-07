"""The inbox card's action data (spec 020).

A card whose recommendation meta carries a local href is a link to that
page, not the accept button: accepting consumes the card and lands
nowhere, while the label promised a page. The SPA decides that from the
document, so these tests pin the fields it reads; the rendered control
itself is covered by frontend/src/test/inbox-surface.test.tsx.

The server-rendered inbox view was deleted in 037-16; the JSON document
is the surface's contract.
"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.inbox.core import KIND_SUGGESTION
from nexuusbot.inbox.store import InboxStore

import server_harness

NOW = 1763650000.0


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def _card(href, label, *, kind=KIND_SUGGESTION, meta=None):
    inbox = InboxStore(
        sqlite3.connect(":memory:", check_same_thread=False), lambda: NOW)
    details = dict(meta or {})
    if href:
        details["recommendation"] = {"href": href}
    return inbox.add(
        kind,
        "A meeting is coming.",
        "Prep the Q3 review",
        action_label=label,
        meta=details,
    )


def test_a_recommendation_with_a_page_carries_the_href_the_spa_links_to():
    card = _card("/assistant", "Prep in Assistant")
    payload = card.to_json(NOW)
    assert payload["meta"]["recommendation"]["href"] == "/assistant"
    assert payload["actionLabel"] == "Prep in Assistant"


def test_a_card_without_a_page_carries_no_recommendation():
    payload = _card(None, "Accept").to_json(NOW)
    assert "recommendation" not in payload["meta"]
    assert payload["actionLabel"] == "Accept"


def test_a_mail_card_carries_its_kind_and_message_id():
    payload = _card(
        None, "Handled", kind="mail_follow_up", meta={"messageId": "message-1"},
    ).to_json(NOW)
    assert payload["kind"] == "mail_follow_up"
    assert payload["meta"]["messageId"] == "message-1"


def test_the_card_carries_the_stored_more_info_instruction():
    payload = _card(
        None, "Accept",
        meta={"instruction": "Which numbers should the reply cite?"},
    ).to_json(NOW)
    assert payload["meta"]["instruction"] == "Which numbers should the reply cite?"


def test_card_time_is_the_epoch_the_browser_formats():
    payload = _card(None, "Accept").to_json(NOW)
    assert payload["createdTs"] == NOW
    assert payload["createdIso"]


def test_the_document_counts_waiting_and_dismissed_cards(booted):
    inbox = booted.server.inbox
    waiting = inbox.add(KIND_SUGGESTION, "A reason.", "Waiting card")
    dismissed = inbox.add(KIND_SUGGESTION, "A reason.", "Dismissed card")
    inbox.dismiss(dismissed.id)
    headers = booted.exchange()
    status, _h, body = booted.request(
        "GET", "/inbox", {**headers, "Accept": "application/json"})
    assert status == 200
    document = json.loads(body)
    counts = document["counts"]
    assert counts["waiting"] == 1
    assert counts["dismissed"] == 1
    assert 0 <= counts["notified"] <= counts["waiting"]
    assert [card["id"] for card in document["waiting"]] == [waiting.id]
