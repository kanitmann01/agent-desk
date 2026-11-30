"""Skill runs, insight presses, memory edits and deletes join the loop.

Ticket H1 (#439) covers skill runs and insight presses; ticket H2 (#440)
adds memory edits and deletes. The real server routes write the rows,
the real repetition service reads them, and the ask-only surfaces keep
their existing filtered windows.
"""

import html
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.inbox.store import InboxStore
from nexuusbot.repetition.activity import (
    ASK_KINDS,
    INTERACTION_KINDS,
    ActivityLog,
)
from nexuusbot.repetition.service import Consolidator
from nexuusbot.repetition.skills import SkillStore

NOW = datetime(2026, 11, 29, 9, 0, 0).astimezone()
SKILL_NAME = "revenue-note"
SKILL_PROMPT = "What changed in revenue this week?"
PRESS_TEXT = "Revenue falls while margin rises."


class ReplyStub:
    """A completed research turn and a completed insight answer.

    Every prompt it was handed is kept, so a test can compare the text
    stored on the audit row with the text the model actually received.
    """

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if prompt.startswith("Explain one pattern"):
            return "Revenue fell while margin rose."
        return json.dumps({"summary": "Revenue rose by five percent.", "sources": []})


@pytest.fixture()
def env():
    stub = ReplyStub()
    booted = server_harness.Booted(
        llm=stub, llm_endpoint="http://llm.test/v1")
    booted.stub = stub
    booted.server.settings.set("endpoint_enabled", True)
    booted.server.settings.set("skills_auto_create", False)
    booted.server.settings.set("plugins_auto_create", False)
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _activate_skill(env):
    return env.server.skills.activate(
        SKILL_NAME, "Summarizes the weekly revenue change.", SKILL_PROMPT)


def _activity(env):
    return [(row["kind"], row["text"]) for row in env.server.activity_log.entries()]


def _post_press_form(env, auth, fields):
    data = urlencode(fields).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(data)),
    }
    headers.update(auth)
    return env.request("POST", "/insight/press", headers=headers, body=data)


def _add_fact(env, auth, text):
    status, _headers, body = env.post_json("/memory/add", {"text": text}, auth)
    assert status == 201
    return json.loads(body)


def test_each_completed_skill_run_writes_one_row_naming_the_skill(env, auth):
    skill = _activate_skill(env)
    route = f"/skills/{skill['id']}/run"

    assert env.post_json(route, {}, auth)[0] == 200
    assert _activity(env) == [("skill.run", SKILL_NAME)]

    assert env.post_json(route, {}, auth)[0] == 200
    assert _activity(env) == [
        ("skill.run", SKILL_NAME),
        ("skill.run", SKILL_NAME),
    ]


def test_refused_or_degraded_skill_runs_write_no_activity(env, auth):
    skill = _activate_skill(env)

    assert env.post_json("/skills/999/run", {}, auth)[0] == 409
    env.server.skills.deactivate(skill["id"])
    assert env.post_json(f"/skills/{skill['id']}/run", {}, auth)[0] == 409
    env.server.settings.set("endpoint_enabled", False)
    status, _headers, body = env.post_json(f"/skills/{skill['id']}/run", {}, auth)
    assert status == 200
    assert json.loads(body)["status"] == "degraded"
    assert _activity(env) == []


def test_a_completed_insight_press_writes_one_row_naming_the_action(env, auth):
    status, _headers, body = env.post_json(
        "/api/insight/draft",
        {"kind": "explain-range", "text": PRESS_TEXT},
        auth,
    )
    assert status == 200
    assert json.loads(body)["text"] == "Revenue fell while margin rose."
    assert _activity(env) == [("insight.press", "Explain this range")]


def test_a_refused_or_empty_insight_press_writes_no_activity(env, auth):
    status, _headers, _body = env.post_json(
        "/api/insight/draft", {"kind": "write-a-poem"}, auth)
    assert status == 400
    status, _headers, body = env.post_json(
        "/api/insight/draft",
        {"kind": "reply-draft", "thread": {"subject": "Pricing review"}},
        auth,
    )
    assert status == 200
    assert json.loads(body)["status"] == "empty"
    assert _activity(env) == []


def test_the_no_script_insight_press_uses_the_same_activity_seam(env, auth):
    status, _headers, body = _post_press_form(
        env, auth, {"kind": "explain-range", "text": PRESS_TEXT})
    assert status == 200
    assert b"Revenue fell while margin rose." in body
    assert _activity(env) == [("insight.press", "Explain this range")]


def test_a_refused_no_script_insight_press_writes_no_activity(env, auth):
    env.server.settings.set("endpoint_enabled", False)
    status, _headers, body = _post_press_form(
        env, auth, {"kind": "explain-range", "text": PRESS_TEXT})
    assert status == 200
    assert b"your AI is turned off" in body
    assert _activity(env) == []


def test_an_inbox_reply_draft_writes_one_insight_press_row(env, auth):
    card = env.server.inbox.add(
        "suggestion", "origin", "Pricing review", "The current tier comparison.")
    status, _headers, body = env.post_json(
        f"/inbox/cards/{card.id}/draft-reply", {}, auth)
    assert status == 200
    assert json.loads(body)["staged"] is True
    assert _activity(env) == [("insight.press", "Draft a reply")]


# -- memory edits and deletes (ticket H2, #440) ------------------------------


def test_each_completed_edit_and_delete_writes_one_row_naming_the_fact(env, auth):
    fact = _add_fact(env, auth, "revenue is 220")
    fact_name = f"fact {fact['id']}"
    route = f"/memory/{fact['id']}/edit"

    assert env.post_json(route, {"text": "revenue is 480"}, auth)[0] == 200
    assert _activity(env) == [("memory.edit", fact_name)]

    assert env.post_json(route, {"text": "revenue is 500"}, auth)[0] == 200
    assert _activity(env) == [
        ("memory.edit", fact_name),
        ("memory.edit", fact_name),
    ]

    assert env.post_json(f"/memory/{fact['id']}/delete", {}, auth)[0] == 200
    assert _activity(env) == [
        ("memory.edit", fact_name),
        ("memory.edit", fact_name),
        ("memory.delete", fact_name),
    ]


def test_refused_memory_edits_and_deletes_write_no_activity(env, auth):
    fact = _add_fact(env, auth, "revenue is 220")

    assert env.post_json("/memory/999/edit", {"text": "x"}, auth)[0] == 404
    assert env.post_json(
        f"/memory/{fact['id']}/edit", {"text": "   "}, auth)[0] == 400
    assert env.post_json("/memory/999/delete", {}, auth)[0] == 404
    assert _activity(env) == []


def test_a_memory_row_carries_the_fact_name_never_the_fact_text(env, auth):
    secret = "Kestrel Foods renewal is at risk from the Harborlight merger"
    fact = _add_fact(env, auth, secret)
    fact_name = f"fact {fact['id']}"

    assert env.post_json(
        f"/memory/{fact['id']}/edit", {"text": secret + " now"}, auth)[0] == 200
    assert env.post_json(f"/memory/{fact['id']}/delete", {}, auth)[0] == 200

    rows = _activity(env)
    assert rows == [
        ("memory.edit", fact_name),
        ("memory.delete", fact_name),
    ]
    assert all(text == fact_name for _kind, text in rows)
    assert all(secret not in text for _kind, text in rows)


def test_editing_the_same_fact_twice_shows_the_repeat_count_on_the_page(env, auth):
    fact = _add_fact(env, auth, "revenue is 220")
    route = f"/memory/{fact['id']}/edit"
    assert env.post_json(route, {"text": "revenue is 480"}, auth)[0] == 200
    assert env.post_json(route, {"text": "revenue is 500"}, auth)[0] == 200

    page = env.request("GET", "/memory", auth)[2].decode("utf-8")
    marker = f"id='fact-{fact['id']}'"
    assert marker in page
    start = page.index(marker)
    row = page[start:page.index("</div>", start)]

    assert "edited 2 times" in row


# -- 038-11: an outbound call shows exactly what was sent -------------------


def test_an_outbound_call_stores_and_reveals_exactly_what_was_sent(env, auth):
    question = "What changed in the margin?"
    status, _headers, body = env.post_json(
        "/assistant/ask", {"question": question}, auth)
    assert status == 200
    assert json.loads(body)["status"] == "ok"
    # The assistant prompt is the one that carries the ask; memory capture
    # may make its own call afterwards, so the last prompt is not the one.
    prompt = next(p for p in env.stub.prompts if "The user asks" in p)
    assert question in prompt

    rows = audit_store.entries(env.server.audit_conn, with_sent=True)
    call = next(row for row in rows if row["action"] == "llm.assistant")
    assert call["sent"] == prompt

    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "What was sent" in page
    # The reveal carries the exact prompt, escaped but otherwise untouched.
    assert html.escape(prompt) in page


def test_interaction_kinds_carry_memory_edits_and_asks_stay_ask_only():
    assert ASK_KINDS == ("research", "assistant")
    assert INTERACTION_KINDS == (
        "research", "assistant", "skill.run", "insight.press",
        "memory.edit", "memory.delete", "plugin.run", "plugin.refresh",
    )


def test_repeated_edits_of_one_fact_count_toward_a_proposal():
    clock = lambda: NOW.timestamp()
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    consolidator = Consolidator(activity, inbox, skills, clock)
    for _ in range(5):
        activity.record("memory.edit", "fact 7")

    result = consolidator.consolidate(NOW)

    assert result["proposed"] is True
    assert result["count"] == 5
    [card] = [card for card in inbox.waiting() if card.kind == "skill_proposal"]
    assert "You edited this 5 times." in card.body


def test_three_runs_of_one_skill_propose_once_and_cite_the_count(env, auth):
    skill = _activate_skill(env)
    before = json.loads(env.request("GET", "/api/dashboard", auth)[2])

    for _ in range(3):
        assert env.post_json(f"/skills/{skill['id']}/run", {}, auth)[0] == 200

    result = json.loads(env.post_json("/inbox/consolidate", {}, auth)[2])
    assert result["proposed"] is True
    assert result["count"] == 3
    cards = [card for card in env.server.inbox.waiting()
             if card.kind == "skill_proposal"]
    assert len(cards) == 1
    assert "You ran this 3 times." in cards[0].body
    assert SKILL_NAME in cards[0].body
    assert json.loads(env.post_json("/inbox/consolidate", {}, auth)[2]) == {
        "proposed": False}
    assert len([card for card in env.server.inbox.waiting()
                if card.kind == "skill_proposal"]) == 1
    after = json.loads(env.request("GET", "/api/dashboard", auth)[2])
    assert after["learned"]["interactions"] == before["learned"]["interactions"] + 3


def test_accepting_a_skill_run_proposal_preserves_the_working_prompt(env, auth):
    skill = _activate_skill(env)
    for _ in range(5):
        assert env.post_json(f"/skills/{skill['id']}/run", {}, auth)[0] == 200
    result = json.loads(env.post_json("/inbox/consolidate", {}, auth)[2])
    card = env.server.inbox.get(result["cardId"])

    assert card.meta["prompt"] == SKILL_PROMPT
    assert env.post_json(f"/inbox/cards/{card.id}/accept", {}, auth)[0] == 200
    assert env.server.skills.get(skill["id"])["prompt"] == SKILL_PROMPT
    assert len(env.server.skills.active()) == 1
    assert json.loads(env.post_json("/inbox/consolidate", {}, auth)[2]) == {
        "proposed": False}


def test_repeated_skill_runs_propose_even_when_ask_auto_create_is_on(env, auth):
    env.server.settings.set("skills_auto_create", True)
    env.server.settings.set("plugins_auto_create", True)
    skill = _activate_skill(env)
    for _ in range(5):
        assert env.post_json(f"/skills/{skill['id']}/run", {}, auth)[0] == 200

    result = json.loads(env.post_json("/inbox/consolidate", {}, auth)[2])

    assert result["proposed"] is True
    assert result["count"] == 5
    [card] = [card for card in env.server.inbox.waiting()
              if card.kind == "skill_proposal"]
    assert "You ran this 5 times." in card.body
    assert len(env.server.skills.active()) == 1


def test_a_pattern_crossing_asks_skill_runs_and_presses_counts_once():
    clock = lambda: NOW.timestamp()
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    consolidator = Consolidator(activity, inbox, skills, clock)
    for kind in ("research", "skill.run", "assistant", "insight.press", "skill.run"):
        activity.record(kind, "Explain this range")

    result = consolidator.consolidate(NOW)

    assert result["proposed"] is True
    assert result["count"] == 5
    assert len([card for card in inbox.waiting()
                if card.kind == "skill_proposal"]) == 1
    assert consolidator.consolidate(NOW) == {"proposed": False}


def test_repetition_filters_interaction_kinds_before_its_sql_limit():
    clock = lambda: NOW.timestamp()
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    consolidator = Consolidator(activity, inbox, skills, clock)
    for number in range(500):
        activity.record("inbox.snoozed", f"Unrelated card {number}")
    for _ in range(5):
        activity.record("skill.run", SKILL_NAME)

    result = consolidator.consolidate(NOW)

    assert result["proposed"] is True
    assert result["count"] == 5
    [card] = [card for card in inbox.waiting() if card.kind == "skill_proposal"]
    assert "You ran this 5 times." in card.body
