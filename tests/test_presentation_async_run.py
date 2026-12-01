"""A presentation run returns at once and its worker settles the same row."""

import json
import sqlite3
import threading
import time
from types import SimpleNamespace

import server_harness
from nexuusbot.agents.store import AgentRunStore
from nexuusbot.llm import REQUEST_TIMEOUT_S, LlmUnavailable
from nexuusbot.server import app as app_module

TIMEOUT_SENTENCE = "the AI provider did not answer within 120 seconds (timeout)"


def _plan_and_fill(prompt, timeout=REQUEST_TIMEOUT_S):
    if "Presentation plan" in prompt:
        return json.dumps({"sections": [
            {"id": "context", "title": "Context"},
            {"id": "findings", "title": "Findings"},
            {"id": "next", "title": "What we do next"},
        ]})
    return json.dumps({"title": "Noted", "bullets": ["No figure was supplied."], "citations": []})


def _post(booted, auth, **extra):
    booted.server.presentation_runner = lambda _argv, _timeout: SimpleNamespace(returncode=1)
    payload = {"agent": "presentation", "brief": "the Q3 review", "template": "starter",
               "variant": "dark", "recipe": "briefing", "use_memory": "0"}
    payload.update(extra)
    return booted.post_json("/agents/run", payload, auth)


def _wait_for(read, done, seconds=10.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = read()
        if done(value):
            return value
        time.sleep(0.02)
    raise AssertionError("the run did not settle in time")


def test_the_post_returns_before_the_model_finishes_and_the_row_is_ok_after():
    gate = threading.Event()

    def llm(prompt, timeout=REQUEST_TIMEOUT_S):
        gate.wait(5)
        return _plan_and_fill(prompt, timeout)

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_run_runner = app_module._background_runner  # the real thread
    try:
        auth = booted.exchange()
        status, _h, body = _post(booted, auth)
        payload = json.loads(body)
        assert status == 200
        assert payload["status"] == "running"
        run_id = payload["id"]
        assert booted.server.agents.get(run_id)["status"] == "running"
        gate.set()
        # The worker moves the row through the building phases on its way
        # out, so settle on the outcome, not the first non-running phase.
        row = _wait_for(lambda: booted.server.agents.get(run_id),
                        lambda row: row["status"] in {"ok", "degraded"})
        assert row["status"] == "ok", row
        assert row["artifact"]["file"].endswith("/deck.pptx")
    finally:
        gate.set()
        booted.close()


def test_a_simulated_timeout_degrades_the_same_id_with_the_timeout_sentence():
    def llm(prompt, timeout=REQUEST_TIMEOUT_S):
        raise LlmUnavailable(TIMEOUT_SENTENCE)

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_run_runner = lambda job: job()
    try:
        auth = booted.exchange()
        _status, _h, body = _post(booted, auth)
        assert json.loads(body)["status"] == "degraded"
        run_id = json.loads(body)["id"]
        row = booted.server.agents.get(run_id)
        assert row["status"] == "degraded"
        assert row["cause"] == TIMEOUT_SENTENCE
        assert row["artifact"] is None
    finally:
        booted.close()


def test_the_run_site_hands_the_presentation_timeout_to_the_model(monkeypatch):
    monkeypatch.delenv("AGENTDESK_PRESENTATION_TIMEOUT_S", raising=False)
    seen = []

    def llm(prompt, timeout=REQUEST_TIMEOUT_S):
        seen.append(timeout)
        return _plan_and_fill(prompt, timeout)

    booted = server_harness.Booted(llm=llm)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.presentation_run_runner = lambda job: job()
    try:
        auth = booted.exchange()
        _post(booted, auth)
        assert seen and set(seen) == {120.0}
        booted.server.settings.set("presentation_timeout_s", "45")
        seen.clear()
        _post(booted, auth)
        assert set(seen) == {45.0}
    finally:
        booted.close()


def test_a_running_row_left_by_a_closed_app_is_degraded_at_start():
    store = AgentRunStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    run_id = store.record("presentation", "the Q3 review", "running",
                          artifact={"kind": "presentation", "phase": "filling"})
    other = store.record("worksheet-brief", "a brief", "running")
    app_module._recover_interrupted_decks(store)
    row = store.get(run_id)
    assert row["status"] == "degraded"
    assert row["cause"] == "the app was closed before the deck finished."
    assert row["artifact"]["phase"] == "filling"
    assert store.get(other)["status"] == "running"


def test_update_outcome_writes_facts_only_when_given():
    store = AgentRunStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)
    run_id = store.record("presentation", "brief", "running")
    store.update_outcome(run_id, "ok", {"kind": "presentation"}, "")
    assert store.get(run_id)["facts"] == []
    store.update_outcome(run_id, "ok", {"kind": "presentation"}, "", [{"id": 1, "text": "x"}])
    assert store.get(run_id)["facts"] == [{"id": 1, "text": "x"}]


def test_a_research_run_waits_for_review_on_the_worker_and_writes_the_row():
    booted = server_harness.Booted(llm=_plan_and_fill)
    booted.server.llm_endpoint = "http://127.0.0.1:9/v1"
    booted.server.research_fetch = lambda topic, titles: [
        {"title": "Q3 note", "url": "https://example.test/q3", "snippet": "Revenue held."}]
    booted.server.presentation_run_runner = lambda job: job()
    try:
        auth = booted.exchange()
        payload = json.loads(_post(booted, auth, use_research="1")[2])
        row = booted.server.agents.get(payload["id"])
        assert row["status"] == "awaiting-review"
        assert row["artifact"]["phase"] == "awaiting-review"
        assert row["artifact"]["webSources"][0]["url"] == "https://example.test/q3"
    finally:
        booted.close()
