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
