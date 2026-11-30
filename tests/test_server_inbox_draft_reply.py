"""The waiting card's reply draft: a model-backed action in the card's own flow.

A waiting card offers "Draft a reply"; the press runs the one composer the
dashboard press uses (the insights job's model), and the produced draft
stages into the card's own draft box, so acceptance travels the card flow
the desk already has. The card's markup, the route's answers and the audit
row are the seams these tests pin.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.inbox.store import InboxStore
from nexuusbot.server.inbox_view import card_html

MODEL_REPLY = "Hi Ada, the numbers land on Thursday; I will flag the two risks."


def _booted(tmp_path, **kwargs):
    from tests.server_harness import Booted

    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add(
        "suggestion",
        "Sample data: an overnight change the agent noticed.",
        "Overnight sales update, ready to walk through",
        body="This card stands in for the update the agent finds each morning.",
        action_label="Accept update",
        card_id="sample-update",
        draft="Walk me through last night's changes in the sales workbook.",
    )
    booted = Booted(
        inbox_store=inbox,
        llm=lambda _prompt: MODEL_REPLY,
        llm_endpoint="http://llm.test/v1",
        **kwargs,
    )
    booted.server.settings.set("endpoint_enabled", True)
    return booted, card


def _post(booted, auth, card_id, form=False):
    if form:
        data = urllib.parse.urlencode({}).encode("utf-8")
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Content-Length": str(len(data)),
        }
    else:
        data = json.dumps({}).encode("utf-8")
        headers = {"Content-Type": "application/json", "Content-Length": str(len(data))}
    headers.update(auth)
    return booted.request(
        "POST", f"/inbox/cards/{card_id}/draft-reply", headers=headers, body=data)


# -- the card's markup ------------------------------------------------------


def test_a_waiting_card_draws_the_draft_reply_control():
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add("mail_follow_up", "origin", "Overnight sales update")
    markup = card_html(card, time.time())
    assert "Draft a reply" in markup
    assert "action='/inbox/cards/" in markup
    assert "/draft-reply'" in markup


def test_the_draft_control_carries_the_wait_the_walk_reads():
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add("mail_follow_up", "origin", "Overnight sales update")
    markup = card_html(card, time.time())
    assert "data-wait='#card-" in markup
    assert "data-wait-shape='answer'" in markup
    assert "data-wait-label='Drafting the reply...'" in markup
    assert "data-busy='Drafting...'" in markup
    assert "data-draft-reply='" in markup


# -- the route: the mock-model wiring ---------------------------------------


def test_the_press_answers_with_the_model_draft_and_stages_it(tmp_path):
    booted, card = _booted(tmp_path)
    try:
        auth = booted.exchange()
        status, _headers, body = _post(booted, auth, card.id)
        payload = json.loads(body.decode("utf-8"))
    finally:
        booted.close()
    assert status == 200
    assert payload["text"] == MODEL_REPLY
    assert payload["source"] == "model"
    assert payload["staged"] is True
    waiting = booted.server.inbox.waiting()
    assert len(waiting) == 1
    assert waiting[0].draft == MODEL_REPLY


def test_a_sample_seed_draft_is_replaced_not_duplicated(tmp_path):
    booted, card = _booted(tmp_path)
    try:
        auth = booted.exchange()
        status, _headers, _body = _post(booted, auth, card.id)
        assert status == 200
        waiting = booted.server.inbox.waiting()
    finally:
        booted.close()
    # Staging replaces the card's draft in place: pressing twice can never
    # mint a second card, and no new card appears at all.
    assert len(waiting) == 1
    assert waiting[0].id == card.id


def test_a_typed_draft_is_kept_and_the_model_text_is_still_answered(tmp_path):
    booted, _card = _booted(tmp_path)
    try:
        inbox = booted.server.inbox
        card = inbox.add(
            "suggestion", "origin", "Budget question",
            body="The finance thread asked for the revised numbers.",
            draft="My own words, typed by me.",
        )
        auth = booted.exchange()
        status, _headers, body = _post(booted, auth, card.id)
        payload = json.loads(body.decode("utf-8"))
        kept = inbox.get(card.id)
    finally:
        booted.close()
    assert status == 200
    assert payload["text"] == MODEL_REPLY
    assert payload["staged"] is False
    assert kept.draft == "My own words, typed by me."


def test_model_off_refuses_by_name_and_records_the_error_row(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    from tests.server_harness import Booted

    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add(
        "suggestion", "origin", "Overnight sales update",
        body="The update the agent finds each morning.",
    )
    booted = Booted(inbox_store=inbox)
    try:
        auth = booted.exchange()
        status, _headers, body = _post(booted, auth, card.id)
        payload = json.loads(body.decode("utf-8"))
        from nexuusbot.assistant import audit as audit_store
        rows = [e for e in audit_store.entries(booted.server.audit_conn)
                if e["action"] == "insight.press"]
    finally:
        booted.close()
    assert status == 409
    assert "your AI is turned off on this desk" in payload["error"]
    assert len(rows) == 1
    assert rows[0]["status"] == "error"


def test_a_card_with_no_context_refuses_rather_than_drafting_air(tmp_path):
    booted, _card = _booted(tmp_path)
    try:
        card = booted.server.inbox.add("suggestion", "origin", "Untitled")
        auth = booted.exchange()
        status, _headers, body = _post(booted, auth, card.id)
        payload = json.loads(body.decode("utf-8"))
    finally:
        booted.close()
    assert status == 200
    assert payload["text"] == ""
    assert "Nothing was drafted" in payload["error"]


# -- the no-JS half ----------------------------------------------------------


def test_a_form_post_redirects_to_the_inbox_with_the_outcome(tmp_path):
    booted, card = _booted(tmp_path)
    try:
        auth = booted.exchange()
        status, headers, _body = _post(booted, auth, card.id, form=True)
    finally:
        booted.close()
    assert status == 303
    location = headers.get("Location", "")
    assert location.startswith("/inbox?")
    assert "notice=" in location


def test_an_already_decided_card_is_refused(tmp_path):
    booted, card = _booted(tmp_path)
    try:
        booted.server.inbox.accept(card.id)
        auth = booted.exchange()
        status, _headers, body = _post(booted, auth, card.id)
        payload = json.loads(body.decode("utf-8"))
    finally:
        booted.close()
    assert status == 409
    assert "already decided" in payload["error"]


def test_an_unknown_card_redirects_the_form_and_answers_404_to_json(tmp_path):
    booted, _card = _booted(tmp_path)
    try:
        auth = booted.exchange()
        status, headers, _body = _post(booted, auth, "no-such-card", form=True)
        assert status == 303
        location = headers.get("Location", "")
        assert location.startswith("/inbox?notice_kind=alert&notice=")
        assert "no card no-such-card" in urllib.parse.unquote(location)
        status, _headers, _body = _post(booted, auth, "no-such-card")
    finally:
        booted.close()
    assert status == 404


# -- the audit trail ---------------------------------------------------------


def test_the_press_writes_one_insight_press_row_with_the_staging(tmp_path):
    booted, card = _booted(tmp_path)
    try:
        auth = booted.exchange()
        _status, _headers, _body = _post(booted, auth, card.id)
        from nexuusbot.assistant import audit as audit_store
        rows = [e for e in audit_store.entries(booted.server.audit_conn)
                if e["action"] == "insight.press"]
    finally:
        booted.close()
    assert len(rows) == 1
    assert rows[0]["status"] == "ok"
    assert rows[0]["target"] == card.id
    assert rows[0]["detail"] == f"reply-draft:model: staged {card.id}"
