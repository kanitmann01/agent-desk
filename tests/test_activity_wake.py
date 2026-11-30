"""The debounced local learner wake (ticket H4, #442).

An activity write asks the desk to learn soon; a burst of writes inside
the debounce window asks once. The woke pass is the repetition
consolidator and the learn-topics step only, so it never resolves a
model client however many rows an interaction wrote. The learned line
counts every interaction kind, the learned state survives a restart on
the same data folder, and the hourly agent loop stays the floor: a wake
neither claims its run slot nor moves its interval latch.
"""

import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.repetition.activity import INTERACTION_KINDS
from nexuusbot.repetition.wake import LearnerWake
from nexuusbot.server import app as server_app

ASK = "summarise the Kestrel Foods order history"


def _wait_until(predicate, timeout: float = 5.0, step: float = 0.02) -> bool:
    """Poll a predicate with short sleeps until it holds or the deadline passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return False


def _seed_entity(server) -> None:
    """One standing fact that gives Kestrel Foods a memory entity."""
    fact = server.memory.add("Kestrel Foods supplies the staff canteen.",
                             source="seed")
    server.memory.resolve_and_link(fact.id, [("Kestrel Foods", "org")])


def _edit(env, auth, fact_id: int, text: str) -> None:
    """One completed memory edit: the local write every route test uses."""
    status, _headers, body = env.post_json(
        f"/memory/{fact_id}/edit", {"text": text}, auth)
    assert status == 200, body


def _counting_wake(server) -> tuple[LearnerWake, list]:
    """A short-delay wake over the real local pass that records each pass."""
    passes: list = []
    wake = LearnerWake(
        lambda: (passes.append(time.monotonic()),
                 server_app.run_local_learners(server)),
        delay=0.2)
    server.learner_wake = wake
    return wake, passes


def _real_boot(delay: float) -> server_harness.Booted:
    """A boot over the real data folder: the persistent stores, no inert defaults."""
    return server_harness.Booted(
        activity_log=None, skill_store=None, inbox_store=None,
        settings_store=None, memory_store=None, learned_profile=None,
        ledger=None, audit_conn=None, learner_wake_delay=delay)


class CountingModel:
    """A model client that records any call and never answers one."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        """Record the prompt; the wake must never get here."""
        self.prompts.append(prompt)
        raise AssertionError("the local wake must not call the model")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    booted = server_harness.Booted()
    try:
        yield booted
    finally:
        booted.close()


# -- the debouncer itself ----------------------------------------------------


def test_the_debouncer_coalesces_a_burst_into_one_pass():
    passes: list = []
    wake = LearnerWake(lambda: passes.append(time.monotonic()), delay=0.1)
    try:
        for _ in range(8):
            wake.notify()
        assert _wait_until(lambda: len(passes) == 1, timeout=3)
        time.sleep(0.2)
        assert len(passes) == 1
        # A later write after the pass settles opens exactly one more.
        wake.notify()
        assert _wait_until(lambda: len(passes) == 2, timeout=3)
        time.sleep(0.2)
        assert len(passes) == 2
    finally:
        wake.stop()


def test_stopping_the_debouncer_drops_a_pending_pass():
    passes: list = []
    wake = LearnerWake(lambda: passes.append(time.monotonic()), delay=0.1)
    wake.notify()
    wake.stop()
    time.sleep(0.2)
    assert passes == []


# -- the write seam ----------------------------------------------------------


def test_a_single_write_wakes_the_learners_once(env):
    auth = env.exchange()
    fact = env.server.memory.add("revenue is 220", source="seed")
    _wake, passes = _counting_wake(env.server)

    _edit(env, auth, fact.id, "revenue is 480")

    assert _wait_until(lambda: len(passes) == 1)
    time.sleep(0.3)
    assert len(passes) == 1


def test_a_burst_of_activity_writes_runs_one_learner_pass(env):
    auth = env.exchange()
    fact = env.server.memory.add("revenue is 220", source="seed")
    _wake, passes = _counting_wake(env.server)

    for number in range(6):
        _edit(env, auth, fact.id, f"revenue is {480 + number}")

    assert _wait_until(lambda: len(passes) == 1)
    time.sleep(0.3)
    assert len(passes) == 1

    # A later burst is one more pass, never one per row.
    for number in range(3):
        _edit(env, auth, fact.id, f"revenue is {600 + number}")

    assert _wait_until(lambda: len(passes) == 2)
    time.sleep(0.3)
    assert len(passes) == 2


# -- no model call, every kind counted ---------------------------------------


def test_the_wake_makes_no_model_call(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    model = CountingModel()
    booted = server_harness.Booted(
        llm=model, llm_endpoint="http://llm.test/v1", learner_wake_delay=0.05)
    try:
        auth = booted.exchange()
        server = booted.server
        server.settings.set("skills_auto_create", False)
        server.settings.set("plugins_auto_create", False)
        _seed_entity(server)
        for _ in range(5):
            server.activity_log.record("research", ASK)
        fact = server.memory.add("revenue is 220", source="seed")

        _edit(booted, auth, fact.id, "revenue is 480")

        # The pass really ran: the five similar asks taught a focus topic.
        assert _wait_until(
            lambda: bool(server.learned_profile.document()["focusTopics"]))
        [topic] = server.learned_profile.document()["focusTopics"]
        assert topic["topic"] == "Kestrel Foods"
        assert model.prompts == []
    finally:
        booted.close()


def test_the_learned_line_counts_every_interaction_kind(env):
    auth = env.exchange()
    server = env.server

    def learned() -> int:
        payload = json.loads(env.request("GET", "/api/dashboard", auth)[2])
        return payload["learned"]["interactions"]

    assert learned() == 0
    for kind in INTERACTION_KINDS:
        server.activity_log.record(kind, f"{kind} subject")
    assert learned() == len(INTERACTION_KINDS)
    # A real write seam moves the same number.
    fact = server.memory.add("revenue is 220", source="seed")
    _edit(env, auth, fact.id, "revenue is 480")
    assert learned() == len(INTERACTION_KINDS) + 1


# -- the floor stays the floor ------------------------------------------------


def test_a_wake_leaves_the_hourly_interval_as_the_floor(env):
    auth = env.exchange()
    fact = env.server.memory.add("revenue is 220", source="seed")
    _wake, passes = _counting_wake(env.server)

    _edit(env, auth, fact.id, "revenue is 480")

    assert _wait_until(lambda: len(passes) == 1)
    # The wake runs its learners itself: the loop's run claim and its
    # interval latch are untouched, so the hourly pass still comes due.
    assert env.server.ledger.latch_value("loop:last_run_at") is None
    status = env.server.agent_loop.status()
    assert status["enabled"] is True
    assert status["intervalMinutes"] == 60
    assert status["running"] is False


# -- restart ------------------------------------------------------------------


def test_the_learned_state_is_identical_after_a_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    first = _real_boot(0.05)
    try:
        server = first.server
        server.settings.set("skills_auto_create", False)
        server.settings.set("plugins_auto_create", False)
        _seed_entity(server)
        for _ in range(5):
            server.activity_log.record("research", ASK)
        server.learner_wake.notify()
        assert _wait_until(
            lambda: bool(server.learned_profile.document()["focusTopics"]))
        count = server.activity_log.count()
        document = server.learned_profile.document()
        assert [topic["topic"] for topic in document["focusTopics"]] == [
            "Kestrel Foods"]
    finally:
        first.close()

    second = _real_boot(0.05)
    try:
        server = second.server
        assert server.activity_log.count() == count
        assert server.learned_profile.document() == document
        # A wake after the restart learns nothing twice: the topic, the
        # asks and the latch all ride the data folder, not the process.
        _wake, passes = _counting_wake(server)
        server.learner_wake.notify()
        assert _wait_until(lambda: len(passes) == 1)
        assert server.learned_profile.document() == document
        assert server.activity_log.count() == count
    finally:
        second.close()


# -- what the desk noticed from the log (rows 50, 52, #548) -------------------


def test_a_source_retest_leaves_a_notice_naming_what_the_person_did(env):
    """Row 52, #548: a real action through the app becomes one notice.

    The retest route writes the activity row; the recommendation refresh
    turns the newest action into a card carrying its reason and its source,
    and the dashboard serves it with the inbox review link.
    """
    auth = env.exchange()
    status, _headers, _body = env.post_json("/sources/calendar-bridge/retest", {}, auth)
    assert status == 200

    env.server.recommender.refresh()

    [card] = [
        card for card in env.server.inbox.waiting()
        if (card.meta.get("recommendation") or {}).get("rule") == "noticed"
    ]
    assert card.title == "You refreshed the calendar"
    assert "From your activity log: a source refresh" in card.body

    payload = json.loads(env.request("GET", "/api/dashboard", auth)[2])
    [row] = [item for item in payload["recommendations"] if item["cardId"] == card.id]
    assert row["href"] == "/inbox"
    assert row["actionLabel"] == "Got it"
