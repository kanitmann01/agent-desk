"""A skill proposal's Accept makes a skill, and a refusal stays visible.

The card promises one click: accepting must create the skill in "Your
skills" and consume the card. When the skill cannot be created, the reason
must be shown and the card must keep waiting so it can be retried.
"""

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.repetition.skills import SkillError

NOW = 1763650000.0
PROMPT = "what changed at acme this week"
CARD = {
    "kind": "skill_proposal",
    "origin": "Pattern noticed, 3rd time: you keep asking to what changed at acme this week",
    "title": "Turn this into one click? (3 times)",
    "body": "The skill would re-run this exact ask: what changed at acme this week.",
    "actionLabel": "Accept skill",
    "meta": {
        "patternHash": "4bed42ab094eaf88",
        "count": 3,
        "skillName": "what changed at acme this",
        "prompt": PROMPT,
    },
}


class RefusingSkills:
    """A skill store that answers every activation with the store's own refusal."""

    def activate(self, **_kwargs):
        raise SkillError("a skill without a description is not a skill")


def _seed(env, auth, **overrides):
    payload = dict(CARD)
    payload.update(overrides)
    status, _headers, body = env.post_json("/inbox/cards", payload, auth)
    assert status == 201
    return json.loads(body)


def test_accepting_creates_the_skill_and_consumes_the_card():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        card = _seed(booted, auth)

        status, _headers, body = booted.post_json(
            f"/inbox/cards/{card['id']}/accept", {}, auth)

        assert status == 200
        assert json.loads(body)["status"] == "accepted"
        [skill] = booted.server.skills.active()
        assert skill["name"] == "what-changed-at-acme-this"
        assert skill["prompt"] == PROMPT
        assert booted.server.inbox.waiting() == []
        # The home payload reads the same store, so the card's promise is
        # visible in "Your skills" on the next dashboard read.
        dashboard = json.loads(booted.request("GET", "/api/dashboard", auth)[2])
        assert [item["name"] for item in dashboard["skills"]] == [
            "what-changed-at-acme-this"]
    finally:
        booted.close()


def test_a_refusal_is_visible_and_keeps_the_card_waiting():
    booted = server_harness.Booted(skill_store=RefusingSkills())
    try:
        auth = booted.exchange()
        card = _seed(booted, auth)

        status, _headers, body = booted.post_json(
            f"/inbox/cards/{card['id']}/accept", {}, auth)

        assert status == 409
        error = json.loads(body)["error"]
        assert "The skill was not created: a skill without a description" in error
        assert "still waiting" in error
        assert booted.server.inbox.get(card["id"]).status == "waiting"

        # Without script the same refusal rides the redirect as an alert.
        status, headers, _body = booted.request(
            "POST", f"/inbox/cards/{card['id']}/accept",
            {**auth,
             "Content-Type": "application/x-www-form-urlencoded",
             "Content-Length": "0"})
        assert status == 303
        assert "notice_kind=alert" in headers["Location"]
        assert booted.server.inbox.get(card["id"]).status == "waiting"
    finally:
        booted.close()


def test_a_skill_proposal_with_a_page_carries_both_the_page_and_the_accept_label():
    # A proposal that also carries a recommendation page must not become
    # an inert link: "Accept skill" promises acceptance, not a page. The
    # SPA keeps both fields and picks the accept control for this kind;
    # frontend/src/test/inbox-surface.test.tsx pins the rendered choice.
    from nexuusbot.inbox.core import KIND_SKILL_PROPOSAL
    from nexuusbot.inbox.store import InboxStore

    inbox = InboxStore(
        sqlite3.connect(":memory:", check_same_thread=False), lambda: NOW)
    card = inbox.add(
        KIND_SKILL_PROPOSAL,
        CARD["origin"],
        CARD["title"],
        action_label="Accept skill",
        meta={**CARD["meta"], "recommendation": {"href": "/inbox"}},
    )
    payload = card.to_json(NOW)
    assert payload["kind"] == KIND_SKILL_PROPOSAL
    assert payload["actionLabel"] == "Accept skill"
    assert payload["meta"]["recommendation"]["href"] == "/inbox"
