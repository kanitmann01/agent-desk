"""Ask for more info on a waiting card: the empty form and the follow-up draft.

An empty instruction from a plain form post lands back on the inbox with a
readable notice; the saved instruction produces a follow-up draft in the
card's draft box through the same composer the draft-reply press uses.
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

INSTRUCTION = "show the margin column too"


def _booted(tmp_path, llm=None):
    from tests.server_harness import Booted

    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add(
        "suggestion", "origin", "Overnight sales update",
        body="The update the agent finds each morning.",
    )
    booted = Booted(inbox_store=inbox, llm=llm, llm_endpoint="http://llm.test/v1")
    booted.server.settings.set("endpoint_enabled", True)
    return booted, card


def _more_info(booted, auth, card_id, instruction, form):
    if form:
        data = urllib.parse.urlencode({"instruction": instruction}).encode("utf-8")
        ctype = "application/x-www-form-urlencoded"
    else:
        data = json.dumps({"instruction": instruction}).encode("utf-8")
        ctype = "application/json"
    headers = {"Content-Type": ctype, "Content-Length": str(len(data))}
    headers.update(auth)
    return booted.request(
        "POST", f"/inbox/cards/{card_id}/more-info", headers=headers, body=data)


# -- the empty form post -----------------------------------------------------


def test_an_empty_instruction_from_a_form_lands_back_on_the_inbox(tmp_path):
    booted, card = _booted(tmp_path)
    try:
        auth = booted.exchange()
        status, headers, body = _more_info(booted, auth, card.id, "  ", form=True)
    finally:
        booted.close()
    assert status == 303
    location = headers.get("Location", "")
    assert location.startswith("/inbox?")
    assert "notice_kind=alert" in location
    assert "notice=" in location
    assert not body.lstrip().startswith(b"{")


# -- the follow-up draft -----------------------------------------------------


def test_the_instruction_produces_a_follow_up_draft_on_the_card(tmp_path):
    prompts: list[str] = []
    follow_up = "Before I reply, could you tell me: " + INSTRUCTION + "?"

    def llm(prompt):
        prompts.append(prompt)
        return follow_up

    booted, card = _booted(tmp_path, llm=llm)
    try:
        auth = booted.exchange()
        status, _h, _b = _more_info(booted, auth, card.id, INSTRUCTION, form=False)
        drafted = booted.server.inbox.get(card.id)
    finally:
        booted.close()
    assert status == 200
    assert drafted.meta["instruction"] == INSTRUCTION
    assert drafted.draft == follow_up
    assert any("Ask them: " + INSTRUCTION in p for p in prompts)


def test_a_typed_draft_is_kept_when_the_instruction_arrives(tmp_path):
    booted, _card = _booted(tmp_path, llm=lambda _p: "model follow-up")
    try:
        inbox = booted.server.inbox
        card = inbox.add(
            "suggestion", "origin", "Budget question",
            body="The finance thread asked for the revised numbers.",
            draft="My own words, typed by me.",
        )
        auth = booted.exchange()
        status, _h, _b = _more_info(booted, auth, card.id, INSTRUCTION, form=False)
        kept = inbox.get(card.id)
    finally:
        booted.close()
    assert status == 200
    assert kept.meta["instruction"] == INSTRUCTION
    assert kept.draft == "My own words, typed by me."


def test_a_sample_card_keeps_its_draft_when_the_instruction_arrives(tmp_path):
    booted, _card = _booted(tmp_path, llm=lambda _p: "model follow-up")
    try:
        inbox = booted.server.inbox
        sample = inbox.add(
            "suggestion", "Sample data: an overnight change.", "Overnight sales update",
            body="The update the agent finds each morning.",
            card_id="sample-update",
            draft="Walk me through last night's changes.",
        )
        auth = booted.exchange()
        status, _h, _b = _more_info(booted, auth, sample.id, INSTRUCTION, form=False)
        kept = inbox.get(sample.id)
    finally:
        booted.close()
    assert status == 200
    assert kept.draft == "Walk me through last night's changes."


def test_without_a_model_the_instruction_is_saved_and_the_card_still_answers(tmp_path):
    from tests.server_harness import Booted

    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add(
        "suggestion", "origin", "Overnight sales update",
        body="The update the agent finds each morning.",
    )
    booted = Booted(inbox_store=inbox)
    try:
        auth = booted.exchange()
        status, _h, body = _more_info(booted, auth, card.id, INSTRUCTION, form=False)
        saved = inbox.get(card.id)
    finally:
        booted.close()
    assert status == 200
    assert json.loads(body)["meta"]["instruction"] == INSTRUCTION
    assert saved.draft == ""


def test_a_form_post_without_a_model_saves_and_confirms_the_instruction(tmp_path):
    from tests.server_harness import Booted

    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    card = inbox.add(
        "suggestion", "origin", "Overnight sales update",
        body="The update the agent finds each morning.",
    )
    booted = Booted(inbox_store=inbox)
    try:
        auth = booted.exchange()
        status, headers, _b = _more_info(booted, auth, card.id, INSTRUCTION, form=True)
        saved = inbox.get(card.id)
    finally:
        booted.close()
    assert status == 303
    # Main's confirmation (spec 037, #506) answers when nothing could be drafted.
    assert ("The card now asks for more info; your instruction is on the card."
            in urllib.parse.unquote(headers.get("Location", "")))
    assert saved.meta["instruction"] == INSTRUCTION
    assert saved.draft == ""
