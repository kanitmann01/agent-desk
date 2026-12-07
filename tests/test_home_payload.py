"""The home payload is five blocks of loop output (038-12 / #627).

The home screen is one desk, not a grid: Ask bar, Today, Pipeline,
What changed, and the transient Get started strip. This test reads the
real GET /api/dashboard payload and pins that shape, so a plugin tile
cannot sneak back as a sixth block.

The block order follows the saved layout (Pipeline before Today on the
default layout, while spec #597 lists Today first); the set of blocks is
what is pinned here. The SPA's composition is proven in
frontend/src/test/home-blocks.test.tsx; this test pins the server contract
that composition reads.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.layout import BUILTIN_KEYS

# The block each builtin layout key feeds. Ask is one block fed by two keys
# (the question bar and the saved asks). Only a key the production layout
# calls a builtin can be a block, so a plugin id in the layout is never one.
BUILTIN_BLOCKS = {
    "sales": "pipeline",
    "commitments": "today",
    "research": "ask",
    "skills": "ask",
}


def home_blocks(payload: dict) -> set[str]:
    """The home blocks this payload renders, as a set.

    Membership comes from the production block key set (BUILTIN_KEYS), not
    a copy of it: a layout key that is not a builtin is a plugin card and
    adds no block, and a new block key fails here until this test names the
    block it feeds. The order is the saved layout's, so it is not pinned
    (spec #597 lists Today before Pipeline; the default layout yields
    Pipeline first). Get started is transient.
    """
    blocks = {"ask", "what-changed"}
    for entry in payload["layout"]["cards"]:
        key = entry["key"]
        if key in BUILTIN_KEYS:
            assert key in BUILTIN_BLOCKS, f"{key!r} is a block with no known block"
            blocks.add(BUILTIN_BLOCKS[key])
    if any(not step["done"] for step in payload["setup"]["steps"]):
        blocks.add("get-started")
    return blocks


def get_dashboard(booted, auth) -> dict:
    status, _headers, body = booted.request("GET", "/api/dashboard", auth)
    assert status == 200
    return json.loads(body)


def plugin_card(card_id: str, *, tracker: bool = False) -> dict:
    """One plugin card in the payload's data shape, with no tile HTML."""
    payload = {"elements": [{"kind": "metric", "value": "1", "label": card_id}]}
    if tracker:
        payload["tracker"] = {
            "name": "Open deals", "value": 10, "unit": "deals",
            "delta": 1, "direction": "up", "file": "pipeline.xlsx",
        }
    return {
        "id": card_id,
        "title": card_id,
        "version": "1.0.0",
        "pilot": False,
        "state": "enabled",
        "freshness": "fresh",
        "cause": "",
        "checkedAt": "2026-12-07T10:30:00",
        "payload": payload,
    }


class FakePlugins:
    """A plugin runtime whose cards are the ones this test pins."""

    def __init__(self, cards: list[dict]) -> None:
        self.cards = cards

    def widget_cards(self) -> list[dict]:
        return list(self.cards)

    def layout_keys(self) -> list[str]:
        return [card["id"] for card in self.cards]

    def list_records(self) -> list[dict]:
        return [{"id": card["id"], "state": "enabled"} for card in self.cards]


class FakeRecommender:
    """A loop that has two waiting cards, one with a prepared artifact."""

    def waiting(self) -> list[SimpleNamespace]:
        def card(card_id: str, *, draft: str = "", confidence=None, cites=()) -> SimpleNamespace:
            return SimpleNamespace(
                id=card_id,
                title=f"Card {card_id}",
                origin="The desk noticed this.",
                action_label="Open Inbox",
                draft=draft,
                meta={"recommendation": {
                    "rule": "deadline",
                    "key": card_id,
                    "cites": list(cites),
                    "href": "/inbox",
                    "dueTs": None,
                    "sample": False,
                    "score": None,
                    "whySource": "rule",
                    "confidence": confidence,
                }},
            )

        return [
            card("card-1", draft="Draft the reply.", confidence=0.8, cites=(7,)),
            card("card-2"),
        ]


def booted_desk(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    return server_harness.Booted()


def test_a_fresh_home_is_the_five_blocks(tmp_path, monkeypatch):
    booted = booted_desk(tmp_path, monkeypatch)
    try:
        auth = booted.exchange()
        payload = get_dashboard(booted, auth)
        assert home_blocks(payload) == {
            "ask", "pipeline", "today", "what-changed", "get-started"}
        # The layout is the four builtins: no plugin key exists yet.
        assert [card["key"] for card in payload["layout"]["cards"]] == list(BUILTIN_KEYS)
    finally:
        booted.close()


def test_many_plugin_cards_still_make_five_blocks(tmp_path, monkeypatch):
    booted = booted_desk(tmp_path, monkeypatch)
    try:
        # Sixteen cards across every family: trackers, mail digests, page
        # watches and generic outputs. If a plugin tile can sneak back,
        # this is the payload that shows it.
        cards = [
            plugin_card("excel-report~q4", tracker=True),
            plugin_card("excel-report~emea", tracker=True),
            plugin_card("outlook-digest"),
            plugin_card("waiting-on-you"),
            *[plugin_card(f"page-watch~{n}") for n in range(4)],
            *[plugin_card(f"generic-plugin-{n}") for n in range(8)],
        ]
        booted.server.plugins = FakePlugins(cards)
        booted.server.recommender = FakeRecommender()
        auth = booted.exchange()
        payload = get_dashboard(booted, auth)

        # The plugin keys are in the layout (What changed reads visibility
        # from it) but they add no block.
        layout_keys = [card["key"] for card in payload["layout"]["cards"]]
        assert [card["id"] for card in cards][0] in layout_keys
        assert home_blocks(payload) == {
            "ask", "pipeline", "today", "what-changed", "get-started"}

        # The layout is the builtins plus exactly the plugin cards: a plugin
        # is a card, never a block key. The host mapping (tracker ->
        # Pipeline, mail -> Today, the rest -> What changed) is the SPA's
        # composition and is proven by frontend/src/test/home-blocks.test.tsx.
        plugin_ids = {card["id"] for card in payload["plugins"]["cards"]}
        assert {key for key in layout_keys if key not in BUILTIN_KEYS} == plugin_ids

        # A plugin card is data, never a tile document.
        for card in payload["plugins"]["cards"]:
            assert "html" not in card
            assert "body_html" not in card
            assert "<" not in json.dumps(card)
    finally:
        booted.close()


def test_every_home_card_carries_the_loop_contract(tmp_path, monkeypatch):
    booted = booted_desk(tmp_path, monkeypatch)
    try:
        booted.server.recommender = FakeRecommender()
        auth = booted.exchange()
        payload = get_dashboard(booted, auth)
        recommendations = payload["recommendations"]
        assert len(recommendations) == 2
        for card in recommendations:
            # The card contract (#624): the prepared artifact or an honest
            # empty state, a recorded confidence or none, and the evidence
            # it cites under the contract's name.
            assert "artifact" in card
            assert card["artifact"] is None or isinstance(card["artifact"], str)
            assert "confidence" in card
            assert card["confidence"] is None or 0 <= card["confidence"] <= 1
            assert "evidence" in card
            assert card["evidence"] == [
                fact for fact in card["cites"]
                if isinstance(fact, int) and not isinstance(fact, bool)
            ]
        prepared = next(card for card in recommendations if card["cardId"] == "card-1")
        assert prepared["artifact"] == "Draft the reply."
        assert prepared["confidence"] == 0.8
        assert prepared["evidence"] == [7]
    finally:
        booted.close()


def test_get_started_is_transient(tmp_path, monkeypatch):
    booted = booted_desk(tmp_path, monkeypatch)
    try:
        auth = booted.exchange()
        payload = get_dashboard(booted, auth)
        assert "get-started" in home_blocks(payload)
        # Once every step is done the strip is gone; the other four blocks stay.
        done = copy.deepcopy(payload)
        for step in done["setup"]["steps"]:
            step["done"] = True
        assert home_blocks(done) == {"ask", "pipeline", "today", "what-changed"}
    finally:
        booted.close()
