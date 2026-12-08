"""Repetition detector and skills tests.

Clustering and the consolidation run run on fakes and a frozen clock;
the HTTP-seam tests walk ask-log-consolidate-accept-run-undo end to end.
"""

import json
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.inbox.store import InboxStore
from nexuusbot.ledger.store import LedgerError
from nexuusbot.plugins.runtime import PluginRuntime
from nexuusbot.repetition.activity import ActivityLog
from nexuusbot.repetition.cluster import cluster_requests, pattern_hash, similarity
from nexuusbot.repetition.service import Consolidator
from nexuusbot.repetition.skills import SkillStore, render_skill_md
from nexuusbot.server.app import DeskPluginMaker

NOW = datetime(2026, 11, 11, 9, 0, 0).astimezone()

SIMILAR_ASKS = [
    "What changed in the EU channel this week?",
    "what changed in the EU channel?",
    "What changed in the EU channel since Monday?",
    "Tell me what changed in the EU channel",
    "What changed in the EU channel today?",
]
DIFFERENT_ASK = "Prepare my meeting notes for the board"


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start.timestamp()

    def __call__(self) -> float:
        return self.now

    def advance_to(self, when: datetime) -> None:
        self.now = when.timestamp()


class ReplyStub:
    """An llm double whose canned reply keeps research turns 'ok'."""

    def __call__(self, prompt: str) -> str:
        return json.dumps({"summary": "Five of nine partners updated.", "sources": ["memo.pdf"]})


def make_setup(start: datetime = NOW):
    clock = FakeClock(start)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    consolidator = Consolidator(activity, inbox, skills, clock)
    return clock, activity, inbox, skills, consolidator


def test_clustering_groups_similar_shapes_and_separates_different():
    texts = SIMILAR_ASKS + [DIFFERENT_ASK]
    clusters = cluster_requests(texts)
    big = max(clusters, key=len)
    assert len(big) == 5
    different_index = texts.index(DIFFERENT_ASK)
    assert different_index not in big


def test_similarity_is_broad_enough_for_wording_variance():
    assert similarity(SIMILAR_ASKS[0], SIMILAR_ASKS[1]) >= 0.6
    assert similarity(SIMILAR_ASKS[0], DIFFERENT_ASK) < 0.6


def test_three_similar_asks_propose_exactly_once(tmp_path):
    clock, activity, inbox, skills, consolidator = make_setup()
    for text in SIMILAR_ASKS[:3]:
        activity.record("research", text)
    result = consolidator.consolidate(NOW)
    assert result["proposed"] is True
    assert result["count"] == 3
    cards = [c for c in inbox.waiting() if c.kind == "skill_proposal"]
    assert len(cards) == 1
    assert cards[0].title == "Turn this into one click? (3 times)"
    assert SIMILAR_ASKS[0] in cards[0].body
    # A second run does not double-propose the same pattern.
    assert consolidator.consolidate(NOW)["proposed"] is False


def test_three_similar_asks_propose_from_normal_use_without_the_endpoint(tmp_path):
    # The detector rides the inbox's catch-up-on-read: the asks go through
    # the real research surface, one ordinary page read proposes, and
    # nothing calls POST /inbox/consolidate. The card path needs the
    # auto-create switch off: with the defaults the desk would make the
    # skill itself (that behaviour has its own test below).
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    booted.server.settings.set("skills_auto_create", False)
    try:
        auth = booted.exchange()
        for text in SIMILAR_ASKS[:3]:
            booted.post_json("/research", {"question": text}, auth)
        # No read has happened yet, so no consolidation has run either.
        assert [c for c in inbox.waiting() if c.kind == "skill_proposal"] == []
        status, _h, body = booted.request(
            "GET", "/inbox", {**auth, "Accept": "application/json"})
        assert status == 200
        cards = [c for c in inbox.waiting() if c.kind == "skill_proposal"]
        assert len(cards) == 1
        [row] = [c for c in json.loads(body)["waiting"]
                 if c["kind"] == "skill_proposal"]
        assert row["title"] == "Turn this into one click? (3 times)"
        assert "3rd time" in row["origin"]
        assert SIMILAR_ASKS[0] in row["body"] or SIMILAR_ASKS[0] in row["origin"]
    finally:
        booted.close()


def test_two_similar_asks_do_not_propose(tmp_path):
    clock, activity, inbox, skills, consolidator = make_setup()
    for text in SIMILAR_ASKS[:2]:
        activity.record("research", text)
    assert consolidator.consolidate(NOW)["proposed"] is False
    assert inbox.waiting() == []


def test_proposal_carries_pattern_count_and_honest_body(tmp_path):
    clock, activity, inbox, skills, consolidator = make_setup()
    for text in SIMILAR_ASKS[:3]:
        activity.record("research", text)
    consolidator.consolidate(NOW)
    card = next(c for c in inbox.waiting() if c.kind == "skill_proposal")
    assert "3rd time" in card.origin
    assert pattern_hash(SIMILAR_ASKS[0]) == card.meta["patternHash"]
    assert "would" in card.body and "will not" in card.body


def test_dismissed_pattern_cools_down_but_new_pattern_can_propose(tmp_path):
    clock, activity, inbox, skills, consolidator = make_setup()
    for text in SIMILAR_ASKS[:3]:
        activity.record("research", text)
    result = consolidator.consolidate(NOW)
    card = inbox.get(result["cardId"])
    inbox.dismiss(card.id)
    consolidator.dismiss_cooldown(card.meta["patternHash"])

    clock.advance_to(NOW + timedelta(days=1))
    assert consolidator.consolidate(NOW + timedelta(days=1))["proposed"] is False

    # A genuinely different pattern is not suppressed by the cooldown.
    for text in [DIFFERENT_ASK] * 5:
        activity.record("assistant", text)
    later = NOW + timedelta(days=2)
    result = consolidator.consolidate(later)
    assert result["proposed"] is True and result["pattern"] != card.meta["patternHash"]


def test_cooldown_expires_after_fourteen_days(tmp_path):
    clock, activity, inbox, skills, consolidator = make_setup()
    for text in SIMILAR_ASKS[:3]:
        activity.record("research", text)
    result = consolidator.consolidate(NOW)
    card = inbox.get(result["cardId"])
    inbox.dismiss(card.id)
    consolidator.dismiss_cooldown(card.meta["patternHash"])
    # Accept removes the card from waiting+dismissed, so the cooldown is
    # what keeps it quiet; after 14 days the same pattern may propose again.
    inbox.accept(card.id)
    clock.advance_to(NOW + timedelta(days=15))
    again = consolidator.consolidate(NOW + timedelta(days=15))
    assert again["proposed"] is True


def test_skill_md_matches_agentskills_shape_and_limits():
    markdown = render_skill_md("EU Channel Delta", "Summarizes the EU channel changes.", "What changed in the EU channel?")
    assert markdown.startswith("---\nname: eu-channel-delta\n")
    assert "description: Summarizes the EU channel changes." in markdown
    frontmatter = markdown.split("---")[1]
    for line in frontmatter.strip().splitlines():
        if line.startswith("name:"):
            assert len(line) - len("name: ") <= 64
        if line.startswith("description:"):
            assert len(line) - len("description: ") <= 1024


def test_accept_activate_run_undo_over_http(tmp_path):
    stub_reply = json.dumps({"summary": "Five of nine partners updated.", "sources": ["memo.pdf"]})

    class Stub:
        last_prompt = ""

        def __call__(self, prompt):
            Stub.last_prompt = prompt
            return stub_reply

    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=Stub()
    )
    # The accept-a-card flow is the switch-off path since ticket 10.
    booted.server.settings.set("skills_auto_create", False)
    try:
        auth = booted.exchange()
        for text in SIMILAR_ASKS[:3]:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is True
        card = inbox.get(result["cardId"])
        assert card.title == "Turn this into one click? (3 times)"
        assert SIMILAR_ASKS[0] in card.body

        # Accepting the proposal activates the skill.
        status, _h, _b = booted.post_json(f"/inbox/cards/{card.id}/accept", {}, auth)
        assert status == 200
        active = skills.active()
        assert len(active) == 1 and active[0]["prompt"] == SIMILAR_ASKS[0]

        # The one-click action produces the expected result from the stub.
        status, _h, body = booted.post_json(f"/skills/{active[0]['id']}/run", {}, auth)
        payload = json.loads(body)
        assert status == 200 and payload["status"] == "ok"
        assert "Five of nine" in payload["summary"]

        # Undo restores the prior state: inactive, and running is refused.
        status, _h, _b = booted.post_json(f"/skills/{active[0]['id']}/undo", {}, auth)
        assert status == 200
        assert skills.active() == []
        assert booted.post_json(f"/skills/{active[0]['id']}/run", {}, auth)[0] == 409
        history = skills.history(active[0]["id"])
        assert [h["active"] for h in history] == [True, False]
    finally:
        booted.close()


def test_dismissing_the_offer_does_not_reoffer_immediately(tmp_path):
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    booted.server.settings.set("skills_auto_create", False)
    try:
        auth = booted.exchange()
        for text in SIMILAR_ASKS[:3]:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is True
        status, _h, _b = booted.post_json(
            f"/inbox/cards/{result['cardId']}/dismiss", {}, auth)
        assert status == 200
        # The next pass stays quiet: the dismissal started the pattern's
        # cooldown, so the three repeated asks do not offer again at once.
        again = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert again["proposed"] is False
        assert [c for c in inbox.waiting() if c.kind == "skill_proposal"] == []
    finally:
        booted.close()


def test_undo_starts_the_cooldown_so_consolidation_does_not_repropose(tmp_path):
    # Accept then undo is a declined proposal: undo must start the dismiss
    # cooldown, or the next consolidation run re-proposes the identical
    # skill and asks all over again. The card path needs the switch off.
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    booted.server.settings.set("skills_auto_create", False)
    try:
        auth = booted.exchange()
        for text in SIMILAR_ASKS[:3]:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is True
        status, _h, _b = booted.post_json(f"/inbox/cards/{result['cardId']}/accept", {}, auth)
        assert status == 200
        skill_id = skills.active()[0]["id"]
        status, _h, _b = booted.post_json(f"/skills/{skill_id}/undo", {}, auth)
        assert status == 200
        assert skills.active() == []
        # The pattern is cooled down: the next consolidation run proposes
        # nothing, although the five asks are still in the log.
        again = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert again["proposed"] is False
    finally:
        booted.close()


def test_activity_log_is_visible_in_settings(env_fixture=None):
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(activity_log=activity, inbox_store=inbox, skill_store=skills)
    try:
        auth = booted.exchange()
        booted.post_json("/research", {"question": "What changed in the EU channel?"}, auth)
        status, _h, body = booted.request("GET", "/settings", auth)
        page = body.decode("utf-8")
        assert status == 200
        assert "Activity log" in page
        assert "What changed in the EU channel?" in page
        # The SKILL.md endpoint serves the agentskills-shaped document.
        skills.activate("test skill", "A test.", "a prompt")
        skill_id = skills.active()[0]["id"]
        status, _h, body = booted.request("GET", f"/skills/{skill_id}/skill.md", auth)
        assert status == 200
        assert body.decode("utf-8").startswith("---\nname: test-skill\n")
    finally:
        booted.close()


def test_a_malformed_id_in_the_skill_md_address_answers_404():
    """/skills/abc/skill.md names no skill: the honest 404 page, never
    the 500 a stale link used to crash into (spec 017, 7a)."""
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, headers, body = booted.request("GET", "/skills/abc/skill.md", auth)
        assert status == 404
        assert headers["Content-Type"].startswith("text/html")
        assert b"No skill lives at this address" in body
    finally:
        booted.close()


def test_a_malformed_id_in_the_skill_run_address_answers_404():
    """POST /skills/abc/run is a client error: 404, not 500."""
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json("/skills/abc/run", {}, auth)
        assert status == 404
        assert b"No skill lives at this address" in body
    finally:
        booted.close()


def test_a_malformed_id_in_the_skill_undo_address_answers_404():
    """POST /skills/abc/undo is a client error: 404, not 500."""
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json("/skills/abc/undo", {}, auth)
        assert status == 404
        assert b"No skill lives at this address" in body
    finally:
        booted.close()


# ---- autonomy: the desk creates the skill itself (ticket 10) ---------------


def test_autonomy_creates_skill_directly_with_undo(tmp_path):
    """Five similar asks with autonomy on: an active agent skill, no card,
    a ledger entry whose Undo deactivates it, and undoing that undo
    reactivates it."""
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    try:
        auth = booted.exchange()
        for text in SIMILAR_ASKS:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["created"] is True and result["proposed"] is False
        assert [c for c in inbox.waiting() if c.kind == "skill_proposal"] == []
        active = skills.active()
        assert len(active) == 1
        skill = skills.get(active[0]["id"])
        assert skill["created_by"] == "agent"

        # The creation is in the ledger with an Undo that deactivates.
        entry = next(e for e in booted.server.ledger.entries(10)
                     if e.action == "skill.created")
        assert entry.undo_kind == "skill-version"
        status, _h, _b = booted.post_json("/api/ledger/undo", {"id": entry.id}, auth)
        assert status == 200
        assert skills.active() == []
        # The undo also starts the pattern's cooldown, so the next
        # consolidation run does not re-create the identical skill.
        again = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert again["proposed"] is False and again.get("created") is not True
        # Undoing the undo reactivates it.
        redo = next(e for e in booted.server.ledger.entries(10) if e.undoes == entry.id)
        status, _h, _b = booted.post_json("/api/ledger/undo", {"id": redo.id}, auth)
        assert status == 200
        assert len(skills.active()) == 1
    finally:
        booted.close()


def test_autonomy_off_keeps_proposal_card(tmp_path):
    """skills_auto_create off: today's proposal card, byte for byte."""
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    try:
        auth = booted.exchange()
        booted.server.settings.set("skills_auto_create", False)
        for text in SIMILAR_ASKS:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is True and "cardId" in result
        card = inbox.get(result["cardId"])
        assert "5th time" in card.origin
        assert "Turn this into one click?" in card.title
        assert "will not" in card.body
        assert skills.active() == []
    finally:
        booted.close()


# ---- the desk's own plugin (spec 034, ticket 034-5) ------------------------


# A repeated tile ask whose words the deterministic fill can build: a
# workbook named, a change asked for, a morning schedule named. The
# compile runs with no model (034-2's fill decides every choice).
TILE_ASKS = [
    "How has my sales workbook changed? check it every morning",
    "how has my sales workbook changed this week, check it every morning",
    "Has my sales workbook changed today? check it every morning",
    "tell me how my sales workbook changed, check it every morning",
    "my sales workbook: how has it changed, check it every morning",
]

# A repeated ask outside the tile vocabulary: the desk's compile must
# refuse it and today's card must stand.
SCRIPT_ASKS = [
    "Run my nightly numbers script",
    "run my nightly numbers script now",
    "please run my nightly numbers script",
    "run my nightly numbers script again",
    "run my nightly numbers script for me",
]

# The card today builds for SIMILAR_ASKS, word for word: the plugin
# branch must never change a byte of it.
TODAYS_CARD = {
    "kind": "skill_proposal",
    "origin": "Pattern noticed, 5th time: you keep asking to"
              " What changed in the EU channel this week?",
    "title": "Turn this into one click? (5 times)",
    "body": (
        "The skill would re-run this exact ask: What changed in the EU"
        " channel this week?. It will use your connected widgets' context"
        " and the company endpoint, and it will be logged like every other"
        " call. It will not read anything the dashboard cannot already"
        " see, and it will not send anything new anywhere."
    ),
    "action_label": "Accept skill",
    "skillName": "What changed in the EU",
}


def _assert_todays_card(card) -> None:
    """Pin the proposal card byte for byte against today's shapes."""
    assert card.kind == TODAYS_CARD["kind"]
    assert card.origin == TODAYS_CARD["origin"]
    assert card.title == TODAYS_CARD["title"]
    assert card.body == TODAYS_CARD["body"]
    assert card.action_label == TODAYS_CARD["action_label"]
    assert card.meta["count"] == 5
    assert card.meta["skillName"] == TODAYS_CARD["skillName"]
    assert card.meta["prompt"] == SIMILAR_ASKS[0]
    assert card.meta["patternHash"] == pattern_hash(SIMILAR_ASKS[0])


def test_the_desk_installs_its_own_plugin_for_a_repeated_tile_ask(tmp_path):
    """Five similar tile asks with the switches on: an installed desk-made
    plugin in pilot mode (no card, no skill), maker recorded on the
    install record, one undoable ledger entry, one audit row; the undo
    uninstalls, the ledger marks it undone, and the declined pattern
    stays quiet."""
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    try:
        auth = booted.exchange()
        for text in TILE_ASKS:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is False
        assert result["createdPlugin"] is True
        plugin_id = result["pluginId"]

        record = booted.server.plugins.record(plugin_id)
        assert record["source"] == "desk"
        assert record["maker"] == "desk"
        assert record["pilot_views_left"] > 0
        assert [c for c in inbox.waiting() if c.kind == "skill_proposal"] == []
        assert skills.active() == []

        created = [e for e in booted.server.ledger.entries(20)
                   if e.action == "plugin.created"]
        assert len(created) == 1
        entry = created[0]
        assert entry.undoable is True
        assert entry.undo_kind == "plugin-install"

        rows = [row for row in audit_store.entries(booted.server.audit_conn)
                if row["action"] == "plugin.created"]
        assert len(rows) == 1

        # The undo uninstalls, the ledger marks it undone, and the next
        # pass does not re-create the tile the manager declined.
        status, _h, _b = booted.post_json("/api/ledger/undo", {"id": entry.id}, auth)
        assert status == 200
        assert booted.server.plugins.record(plugin_id)["state"] == "uninstalled"
        undone = next(e for e in booted.server.ledger.entries(20) if e.id == entry.id)
        assert undone.undoable is False
        # Undo of the undo refuses fail-closed: the capture cannot bring
        # the plugin's bytes back, so nothing is guessed or reinstalled.
        status, _h, body = booted.post_json("/api/ledger/undo",
                                            {"id": entry.id}, auth)
        assert status == 409
        assert booted.server.plugins.record(plugin_id)["state"] == "uninstalled"
        again = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert again["proposed"] is False and again.get("createdPlugin") is not True
        assert booted.server.plugins.list_records()[-1]["state"] == "uninstalled"
    finally:
        booted.close()


def test_an_unrecordable_plugin_creation_is_uninstalled(tmp_path):
    """A ledger entry that cannot be recorded un-installs the plugin:
    an unrecorded autonomous change does not stand (the skills
    un-create), and the refusal is the caller's to see."""
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    runtime = PluginRuntime(
        plugins_dir=tmp_path / "plugins", data_dir=tmp_path / "plugin-data",
        workspace_dir=tmp_path / "workspace", now="2026-11-11T16:00:00",
    )

    def refusing_recorder(result: dict) -> None:
        """The blob-cap refusal record() raises for an undoable entry
        whose capture cannot be stored."""
        raise LedgerError(
            "That change is larger than 10 bytes, so it cannot be recorded.")

    consolidator = Consolidator(
        activity, inbox, skills, clock,
        create_plugin_directly=lambda: True,
        on_plugin_created=refusing_recorder,
        plugin_maker=DeskPluginMaker(runtime),
    )
    for text in TILE_ASKS:
        activity.record("research", text)

    with pytest.raises(LedgerError):
        consolidator.consolidate(NOW)
    assert runtime.list_records(), "the desk did try to install"
    assert all(record["state"] == "uninstalled"
               for record in runtime.list_records())
    assert [c for c in inbox.waiting() if c.kind == "skill_proposal"] == []
    assert skills.active() == []


def test_plugins_switch_off_keeps_todays_card(tmp_path):
    """plugins_auto_create off: today's proposal card, byte for byte,
    and nothing installs."""
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    try:
        auth = booted.exchange()
        booted.server.settings.set("skills_auto_create", False)
        booted.server.settings.set("plugins_auto_create", False)
        for text in SIMILAR_ASKS:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is True and "cardId" in result
        _assert_todays_card(inbox.get(result["cardId"]))
        assert skills.active() == []
        assert booted.server.plugins.list_records() == []
        assert [e for e in booted.server.ledger.entries(20)
                if e.action == "plugin.created"] == []
    finally:
        booted.close()


def test_an_unbuildable_ask_keeps_todays_card(tmp_path):
    """An ask outside the tile vocabulary with the plugins switch on:
    the compile refuses it, nothing installs, and today's card stands
    byte for byte."""
    clock = FakeClock(NOW)
    activity = ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), clock)
    inbox = InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    skills = SkillStore(sqlite3.connect(":memory:", check_same_thread=False), clock)
    booted = server_harness.Booted(
        activity_log=activity, inbox_store=inbox, skill_store=skills, llm=ReplyStub()
    )
    try:
        auth = booted.exchange()
        booted.server.settings.set("skills_auto_create", False)
        for text in SCRIPT_ASKS:
            booted.post_json("/research", {"question": text}, auth)
        result = json.loads(booted.post_json("/inbox/consolidate", {}, auth)[2])
        assert result["proposed"] is True and "cardId" in result
        card = inbox.get(result["cardId"])
        assert card.kind == "skill_proposal"
        assert card.origin == ("Pattern noticed, 5th time: you keep asking to"
                               " Run my nightly numbers script")
        assert card.title == "Turn this into one click? (5 times)"
        assert "will not" in card.body
        assert booted.server.plugins.list_records() == []
        assert [e for e in booted.server.ledger.entries(20)
                if e.action == "plugin.created"] == []
        assert skills.active() == []
    finally:
        booted.close()
