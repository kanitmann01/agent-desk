"""The deck run's memory facts earn their place: only facts the brief's
own words reach are eligible, so an unrelated bank contributes nothing
instead of five strangers, and the receipt lists exactly what stayed.

The seam is the booted server: facts are added over the memory route,
the deck runs over the presentation run route with a scripted endpoint,
and every assertion reads the wire, the captured prompts, the stored
run row and the served page.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness

# The plan reply must name the briefing recipe's own section ids, and the
# fill reply stays plain: no digits and no citations, so the number guard
# and the citation keeper have nothing to argue about.
PLAN_REPLY = json.dumps({"title": "The Weekly Board Deck", "sections": [
    {"id": "context", "title": "Context"},
    {"id": "findings", "title": "Findings"},
    {"id": "next", "title": "What we do next"},
]})
FILL_REPLY = json.dumps({
    "title": "The quarter",
    "bullets": ["A plain sentence without digits."],
    "citations": [],
})


class ScriptedDeck:
    """The plan and fill replies one deck run needs, prompts kept."""

    def __init__(self) -> None:
        self.prompts = []

    def __call__(self, prompt: str, timeout: int = 30) -> str:
        self.prompts.append(prompt)
        if "Presentation plan" in prompt:
            return PLAN_REPLY
        return FILL_REPLY


class RecordingMemory:
    """The real store behind a thin recorder of the recall queries."""

    def __init__(self, store) -> None:
        self._store = store
        self.queries = []

    @property
    def locked_cause(self):
        return self._store.locked_cause

    def recall(self, query):
        self.queries.append(query)
        return self._store.recall(query)

    def __getattr__(self, name):
        return getattr(self._store, name)


def _booted(llm, memory=None):
    # The harness's setdefault only fires on an absent key: an explicit
    # None would fall through to the real persistent bank, so the kwarg
    # is only passed when a store is actually injected.
    if memory is None:
        booted = server_harness.Booted(llm=llm)
    else:
        booted = server_harness.Booted(llm=llm, memory_store=memory)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    return booted


def _add_fact(env, auth, text):
    status, _h, body = env.post_json("/memory/add", {"text": text}, auth)
    assert status == 201


def _run_deck(env, auth, brief):
    return env.post_json("/agents/run", {
        "agent": "presentation", "brief": brief,
        "template": "starter", "variant": "dark", "recipe": "briefing",
        "use_memory": "1", "use_workbook": "0", "use_watch": "0",
    }, auth)


def _fill_prompts(prompts):
    return [p for p in prompts if "Presentation fill" in p]


def _memory_lines(prompt):
    return [line for line in prompt.splitlines() if "(memory)" in line]


def test_an_unrelated_bank_yields_no_facts_and_an_empty_receipt():
    """Facts that share no word with the brief stay out of the deck and
    off the receipt: the page says the run used nothing from memory."""
    deck = ScriptedDeck()
    booted = _booted(deck)
    try:
        auth = booted.exchange()
        _add_fact(booted, auth, "the meeting room is booked")
        _add_fact(booted, auth, "alice prefers plain coffee")
        status, _h, body = _run_deck(
            booted, auth, "the board deck for the launch review this week")
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        assert payload["facts"] == []
        fills = _fill_prompts(deck.prompts)
        assert fills
        for prompt in fills:
            assert _memory_lines(prompt) == []
            assert "(no sources)" in prompt
        stored = booted.server.agents.recent()
        assert stored[0]["facts"] == []
        status, _h, page = booted.request("GET", "/agents", auth)
        assert b"used nothing" in page
    finally:
        booted.close()


def test_a_fact_sharing_a_meaningful_token_survives_and_the_rest_stay_out():
    """One fact the brief's own words reach stays, the strangers drop,
    the receipt rows equal the injected sources one to one, and the
    recall query is the brief alone."""
    deck = ScriptedDeck()
    booted = _booted(deck, memory=RecordingMemory(server_harness._inert_memory()))
    try:
        auth = booted.exchange()
        _add_fact(booted, auth, "the meeting room is booked")
        _add_fact(booted, auth, "the launch date moved to Monday")
        status, _h, body = _run_deck(
            booted, auth, "the board deck for the launch review this week")
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        kept = [{"id": row["id"], "text": row["text"]} for row in payload["facts"]]
        assert [row["text"] for row in kept] == ["the launch date moved to Monday"]
        fills = _fill_prompts(deck.prompts)
        assert fills
        for prompt in fills:
            assert _memory_lines(prompt) == [
                "1. (memory) the launch date moved to Monday"]
        stored = booted.server.agents.recent()
        assert stored[0]["facts"] == kept
        status, _h, page = booted.request("GET", "/agents", auth)
        assert b"the launch date moved to Monday" in page
        assert booted.server.memory.queries == [
            "the board deck for the launch review this week"]
    finally:
        booted.close()


def test_a_deadline_brief_keeps_deadline_facts_that_name_the_same_topic():
    """A brief about one topic's deadline keeps the fact that names that
    topic and its deadline, and drops the rest of the bank."""
    deck = ScriptedDeck()
    booted = _booted(deck)
    try:
        auth = booted.exchange()
        _add_fact(booted, auth, "the Acme deadline is Friday")
        _add_fact(booted, auth, "the team offsite is in Lisbon")
        status, _h, body = _run_deck(
            booted, auth, "the Acme deadline deck for this week")
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        assert [row["text"] for row in payload["facts"]] == [
            "the Acme deadline is Friday"]
    finally:
        booted.close()


def test_the_cap_of_five_still_applies_when_more_than_five_facts_match():
    """Six facts the brief reaches rank in, five ride: the eligibility
    floor sits before the existing cap and never above it."""
    deck = ScriptedDeck()
    booted = _booted(deck)
    try:
        auth = booted.exchange()
        for text in ("revenue rose in the north", "revenue fell in the south",
                     "revenue held in the east", "revenue grew in the west",
                     "revenue dipped in the harbour", "revenue stalled in the hills"):
            _add_fact(booted, auth, text)
        status, _h, body = _run_deck(booted, auth, "the revenue review")
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok", payload
        facts = payload["facts"]
        assert len(facts) == 5
        assert all("revenue" in row["text"] for row in facts)
        stored = booted.server.agents.recent()
        assert stored[0]["facts"] == facts
    finally:
        booted.close()
