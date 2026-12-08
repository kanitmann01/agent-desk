"""The agents surface over HTTP: recall into one prompt, one endpoint
call, the honest run row, and the no-JavaScript page.

The seam is the booted server (the house rule): the fake endpoint
client is injected the way the assistant tests inject theirs, facts are
added over the memory routes, and every assertion reads the wire, the
injected stores or the captured prompts.
"""

import json
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.excel.watcher import Adapters as ExcelAdapters
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.excel.xlsx import parse_workbook_bytes
from nexuusbot.llm import LlmUnavailable, chat_client
from nexuusbot.memory.crypto import load_key
from nexuusbot.memory.store import MemoryStore
from excel_fixtures import base_workbook


class CaptureLlm:
    """The stub adapter the agent tests use: records every prompt."""

    def __init__(self, reply: str = "A plain answer.") -> None:
        self.prompts = []
        self.reply = reply

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


# The briefing the fake endpoint returns for a worksheet-brief run: plain
# text, grounded in the fixture workbook's own rows (164000 + 58000 +
# 22500), so the double never invents a number either.
WORKBOOK_BRIEFING = (
    "Watched workbook: Q4-sales.xlsx, first snapshot taken.\n"
    "- Revenue sits at 244500 across three product lines.\n"
    "- Nothing has changed since the snapshot."
)


def _review_first_settings():
    """The loop's switches as the capture tests assume them: auto-approve
    off, so captured facts stage as review cards. Spec 016 flipped the
    stored default to True for new folders, so the default no longer
    pins the review flow these tests exercise."""
    from nexuusbot.settings import SettingsStore

    settings = SettingsStore(sqlite3.connect(":memory:", check_same_thread=False),
                             time.time)
    settings.set("memory_auto_approve", False)
    return settings


@pytest.fixture()
def env():
    booted = server_harness.Booted(llm=CaptureLlm(reply=WORKBOOK_BRIEFING),
                                   settings_store=_review_first_settings())
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _add_fact(env, auth, text):
    status, _h, body = env.post_json("/memory/add", {"text": text}, auth)
    assert status == 201
    return json.loads(body)


def _run(env, auth, brief="the Q3 review should cover revenue", agent="worksheet-brief"):
    return env.post_json("/agents/run", {"agent": agent, "brief": brief}, auth)


def _runs(env):
    return env.server.agents.recent()


def _audit_rows(env, action):
    return [e for e in audit_store.entries(env.server.audit_conn) if e["action"] == action]


def _watch_over(tmp_path) -> ExcelWatch:
    """A real watch over the fixture workbook, registered and polled once.

    The same adapters the excel suite injects, so the worksheet-brief
    tests see the status a manager's registered workbook really yields
    rather than a hand-written dict.
    """
    workbook = tmp_path / "Q4-sales.xlsx"
    workbook.write_bytes(base_workbook())
    watch = ExcelWatch(
        sqlite3.connect(":memory:", check_same_thread=False),
        ExcelAdapters(
            copy_shadow=lambda p: Path(p),
            parse_workbook=lambda p: parse_workbook_bytes(Path(p).read_bytes()),
            clock=time.time,
        ),
    )
    watch.register(str(workbook))
    return watch


# -- the run --------------------------------------------------------------


def test_a_run_creates_an_ok_row_whose_receipt_lists_the_recalled_facts(env, auth):
    _add_fact(env, auth, "revenue is 220")
    status, _h, body = _run(env, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["status"] == "ok"
    assert payload["artifact"]["kind"] == "outline"
    assert payload["artifact"]["text"] == WORKBOOK_BRIEFING
    assert [row["text"] for row in payload["facts"]] == ["revenue is 220"]
    stored = _runs(env)
    assert len(stored) == 1
    assert stored[0]["status"] == "ok"
    assert stored[0]["facts"] == payload["facts"]


def test_the_prompt_carries_the_bounded_block_when_facts_overlap_the_brief(env, auth):
    _add_fact(env, auth, "revenue is 220")
    _run(env, auth)
    prompt = env.server.llm.prompts[0]
    assert "Known facts about the user" in prompt
    assert "- revenue is 220" in prompt
    # The query ranked the fact: agent name joined to the brief.
    assert "the Q3 review should cover revenue" in prompt


def _agents_json(env, auth):
    """GET /agents as the SPA reads it (the server page was deleted, 037-16)."""
    status, _h, body = env.request(
        "GET", "/agents", {**auth, "Accept": "application/json"})
    assert status == 200
    return json.loads(body)


def test_without_overlap_the_receipt_says_used_nothing_and_the_prompt_carries_no_block(env, auth):
    _add_fact(env, auth, "the meeting room is booked")
    status, _h, body = _run(env, auth, brief="q3 business review")
    payload = json.loads(body)
    assert status == 200
    assert payload["facts"] == []
    assert "Known facts about the user" not in env.server.llm.prompts[0]
    document = _agents_json(env, auth)
    assert document["runs"][0]["facts"] == []


# -- honest degradation ----------------------------------------------------


def test_the_endpoint_switched_off_records_a_degraded_run_with_the_named_cause(env, auth):
    env.server.settings.set("endpoint_enabled", False)
    status, _h, body = _run(env, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["status"] == "degraded"
    assert "turned off in settings" in payload["cause"]
    assert payload["artifact"] is None
    assert env.server.llm.prompts == []
    rows = _runs(env)
    assert len(rows) == 1
    assert rows[0]["status"] == "degraded"
    assert "turned off in settings" in rows[0]["cause"]


def test_an_unconfigured_endpoint_degrades_with_the_adapter_cause(env, auth):
    env.server.llm = chat_client("", "k", "m")
    status, _h, body = _run(env, auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["status"] == "degraded"
    assert payload["cause"] == "no AI connection is saved"
    assert _runs(env)[0]["artifact"] is None


def test_a_failing_endpoint_degrades_with_its_named_cause(env, auth):
    def broken(prompt):
        raise LlmUnavailable("the endpoint did not answer: boom")

    env.server.llm = broken
    status, _h, body = _run(env, auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["status"] == "degraded"
    assert payload["cause"] == "the endpoint did not answer: boom"


# -- the page --------------------------------------------------------------


def test_the_agents_document_renders_roster_and_history(env, auth):
    _add_fact(env, auth, "revenue is 220")
    _run(env, auth)
    _run(env, auth, brief="q3 business review")
    document = _agents_json(env, auth)
    names = [row["name"] for row in document["roster"]]
    assert "Worksheet brief" in names
    assert document["packs"], "the presentation picker rides the document"
    assert document["endpointReady"] is False
    assert document["endpointSentence"]
    # The history: newest first, with the receipt and the artifact.
    assert len(document["runs"]) == 2
    assert any("revenue is 220" in str(run.get("facts")) for run in document["runs"])
    assert any(run.get("artifact") for run in document["runs"])


def test_presentation_packs_carry_no_recipe_aria_labels(env, auth):
    """The tile layout is the SPA's (037-16); the document carries ids and
    labels, never pre-built aria text."""
    document = _agents_json(env, auth)
    assert document["packs"]
    for row in document["packs"]:
        assert "aria-label" not in json.dumps(row)
        assert set(row["recipeLabels"]) == set(row["recipes"])


def test_model_output_is_carried_as_data_never_markup(env, auth):
    """The React kit escapes at render; the document carries the model's
    words as plain data (the server page that escaped them is deleted)."""
    hostile = "See <script>alert(1)</script> and <img src=x>"
    env.server.llm = CaptureLlm(reply=hostile)
    _run(env, auth)
    document = _agents_json(env, auth)
    assert hostile in json.dumps(document["runs"])


def test_the_empty_document_names_the_roster_and_honest_empties(env, auth):
    document = _agents_json(env, auth)
    assert document["runs"] == []
    assert document["live"] is False
    names = [row["name"] for row in document["roster"]]
    assert "Worksheet brief" in names


def test_a_stored_slides_run_is_carried_as_structured_data(env, auth):
    env.server.agents.record(
        "presentation", "the old deck", "ok",
        artifact={
            "kind": "slides",
            "title": "Q3 Review",
            "slides": [{"title": "Revenue", "bullets": ["revenue is 220"]}],
        },
    )
    run = _agents_json(env, auth)["runs"][0]
    assert run["artifact"]["kind"] == "slides"
    assert run["artifact"]["slides"] == [
        {"title": "Revenue", "bullets": ["revenue is 220"]}]


# -- the worksheet-brief agent ----------------------------------------------


def test_the_roster_lists_the_worksheet_brief_agent(env, auth):
    rows = {row["id"]: row for row in _agents_json(env, auth)["roster"]}
    assert rows["worksheet-brief"]["name"] == "Worksheet brief"


def test_a_worksheet_brief_run_is_grounded_in_the_workbook_and_the_facts_block(tmp_path):
    watch = _watch_over(tmp_path)
    booted = server_harness.Booted(excel=watch, llm=CaptureLlm(reply=WORKBOOK_BRIEFING))
    try:
        auth = booted.exchange()
        _add_fact(booted, auth, "the watched workbook tracks EMEA revenue")
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "worksheet-brief", "brief": "brief me on the watched workbook"},
            auth,
        )
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok"
        assert payload["artifact"]["kind"] == "outline"
        assert payload["artifact"]["text"] == WORKBOOK_BRIEFING
        prompt = booted.server.llm.prompts[0]
        assert "Sales workbook watched: Q4-sales.xlsx" in prompt
        assert "Known facts about the user" in prompt
        assert "- the watched workbook tracks EMEA revenue" in prompt
        assert [row["text"] for row in payload["facts"]] == [
            "the watched workbook tracks EMEA revenue"
        ]
    finally:
        watch.stop_polling()
        booted.close()


def test_with_no_workbook_connected_the_run_reports_the_honest_empty(env, auth):
    env.server.llm = CaptureLlm(
        reply="No workbook is being watched, so there is nothing to brief on."
    )
    status, _h, body = _run(env, auth, brief="brief me on the workbook",
                            agent="worksheet-brief")
    payload = json.loads(body)
    assert status == 200
    assert payload["status"] == "ok"
    assert payload["artifact"]["kind"] == "outline"
    assert "nothing to brief on" in payload["artifact"]["text"]
    # The inert watch yields the honest context, never a fabricated one.
    prompt = env.server.llm.prompts[0]
    assert "no sources connected yet" in prompt
    assert "Sales workbook watched" not in prompt
    assert "Known facts about the user" not in prompt


def test_a_stored_workbook_fact_ranks_into_the_receipt(env, auth):
    _add_fact(env, auth, "the watched workbook tracks EMEA revenue")
    env.server.llm = CaptureLlm(reply=WORKBOOK_BRIEFING)
    status, _h, body = _run(env, auth, brief="brief me on the watched workbook",
                            agent="worksheet-brief")
    payload = json.loads(body)
    assert status == 200
    assert [row["text"] for row in payload["facts"]] == [
        "the watched workbook tracks EMEA revenue"
    ]
    stored = _runs(env)
    assert stored[0]["facts"] == payload["facts"]


# -- the sealed bank -------------------------------------------------------


KEY = load_key(bytes(range(32)))


def test_a_locked_memory_bank_still_runs_with_no_block(tmp_path):
    db = tmp_path / "memory.sqlite3"
    seeded = MemoryStore(
        sqlite3.connect(str(db), check_same_thread=False), time.time, key=KEY
    )
    seeded.add("revenue is 220", source="page")
    seeded.conn.close()
    locked = MemoryStore(
        sqlite3.connect(str(db), check_same_thread=False), time.time,
        key_path=tmp_path / "memory.key",
    )
    assert locked.locked_cause is not None
    booted = server_harness.Booted(memory_store=locked, llm=CaptureLlm(reply=WORKBOOK_BRIEFING))
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json(
            "/agents/run",
            {"agent": "worksheet-brief", "brief": "the Q3 review should cover revenue"},
            auth,
        )
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok"
        assert payload["facts"] == []
        assert "Known facts about the user" not in booted.server.llm.prompts[0]
    finally:
        booted.close()


# -- the form and the refusals ---------------------------------------------


def test_a_form_post_redirects_back_to_the_agents_page(env, auth):
    body = "agent=worksheet-brief&brief=the+Q3+review".encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
        **auth,
    }
    status, headers_out, _b = env.request("POST", "/agents/run", headers, body)
    assert status == 303
    assert headers_out["Location"].split("?", 1)[0] == "/agents"
    assert len(_runs(env)) == 1


def test_the_run_row_says_did_not_finish_never_degraded(env, auth):
    """The row's wording is the SPA's; the document carries the status and
    the cause it words (the server page was deleted, 037-16)."""
    env.server.settings.set("endpoint_enabled", False)
    _run(env, auth)
    run = _agents_json(env, auth)["runs"][0]
    assert run["status"] == "degraded"
    assert "turned off in settings" in run["cause"]


def test_a_failed_form_run_notice_never_says_degraded(env, auth):
    env.server.settings.set("endpoint_enabled", False)
    body = "agent=worksheet-brief&brief=the+Q3+review".encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
        **auth,
    }
    status, headers_out, _b = env.request("POST", "/agents/run", headers, body)
    assert status == 303
    notice = parse_qs(urlsplit(headers_out["Location"]).query).get("notice", [""])[0]
    assert "did not finish" in notice
    assert "degraded" not in notice.lower()


def test_an_unknown_agent_id_is_refused_with_a_named_error(env, auth):
    status, _h, body = env.post_json(
        "/agents/run", {"agent": "chef", "brief": "cook"}, auth
    )
    assert status == 400
    assert "unknown agent" in json.loads(body)["error"]
    assert _runs(env) == []


def test_an_unconfigured_presentation_run_is_degraded_and_stores_no_file(env, auth):
    status, _h, body = env.post_json(
        "/agents/run",
        {"agent": "presentation", "brief": "a deck", "template": "starter",
         "variant": "dark", "recipe": "briefing"},
        auth,
    )
    assert status == 200
    payload = json.loads(body)
    assert payload["status"] == "degraded"
    assert payload["cause"] == "no AI connection is saved"
    assert payload["artifact"] is None
    assert _runs(env)[0]["artifact"] is None


def test_a_blank_brief_is_refused(env, auth):
    status, _h, body = env.post_json(
        "/agents/run", {"agent": "worksheet-brief", "brief": "   "}, auth
    )
    assert status == 400
    error = json.loads(body)["error"]
    assert "brief" in error
    assert "worksheet-brief" in error
    assert "presentation" not in error


def test_an_oversize_brief_is_refused(env, auth):
    status, _h, body = env.post_json(
        "/agents/run", {"agent": "worksheet-brief", "brief": "x" * 401}, auth
    )
    assert status == 400
    assert "400" in json.loads(body)["error"]


# -- the deck form: the picker refusal answers like its siblings -----------

def _presentation_form(env, auth, accept: str | None = None, **fields):
    """A browser-shaped deck post: urlencoded, no JavaScript."""
    body = urlencode(
        {"agent": "presentation", "brief": "the Q3 review", **fields}
    ).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
        **auth,
    }
    if accept is not None:
        headers["Accept"] = accept
    return env.request("POST", "/agents/run", headers, body)


def test_a_form_post_with_an_unknown_template_lands_back_with_a_notice(env, auth):
    env.server.llm_endpoint = "http://127.0.0.1:9/v1"
    status, headers_out, body = _presentation_form(
        env, auth, template="nope", variant="dark", recipe="briefing",
        accept="application/json")
    assert status == 200
    assert "application/json" in headers_out.get("Content-Type", "")
    document = json.loads(body)
    assert "Choose a template, a variant and a slide outline" in document["notice"]
    assert document["noticeKind"] == "alert"
    assert document["typedBrief"] == "the Q3 review"
    assert _runs(env) == []


def test_a_json_post_with_an_unknown_template_names_the_valid_ids(env, auth):
    env.server.llm_endpoint = "http://127.0.0.1:9/v1"
    status, _h, body = env.post_json(
        "/agents/run",
        {"agent": "presentation", "brief": "the Q3 review",
         "template": "nope", "variant": "dark", "recipe": "briefing"},
        auth,
    )
    assert status == 400
    payload = json.loads(body)
    assert "starter" in payload["templates"]
    assert {"briefing", "qbr", "competitor-brief"} <= set(payload["recipes"])
    assert _runs(env) == []


def test_a_refusal_round_trips_the_typed_ideas_beside_the_brief(env, auth):
    env.server.llm_endpoint = "http://127.0.0.1:9/v1"
    status, _h, body = _presentation_form(
        env, auth, template="nope", variant="dark", recipe="briefing",
        ideas="keep it to five slides", accept="application/json")
    assert status == 200
    document = json.loads(body)
    assert "Choose a template, a variant and a slide outline" in document["notice"]
    assert document["typedBrief"] == "the Q3 review"
    assert document["typedIdeas"] == "keep it to five slides"
    assert document["deck"]["topic"] == "the Q3 review"
    assert document["deck"]["ideas"] == "keep it to five slides"
    assert _runs(env) == []


def test_oversize_ideas_are_refused_like_the_brief(env, auth):
    env.server.llm_endpoint = "http://127.0.0.1:9/v1"
    status, _h, body = env.post_json(
        "/agents/run",
        {"agent": "presentation", "brief": "the Q3 review",
         "template": "starter", "variant": "dark", "recipe": "briefing",
         "ideas": "x" * 401},
        auth,
    )
    assert status == 400
    assert "ideas" in json.loads(body)["error"]
    assert _runs(env) == []


def test_the_agents_routes_require_a_session(env):
    status, _h, _b = env.post_json(
        "/agents/run", {"agent": "worksheet-brief", "brief": "x"}, env.host_header()
    )
    assert status == 401
    status, _h, _b = env.request("GET", "/agents", env.host_header())
    assert status == 401


# -- feedback: how a run landed becomes a reviewable memory fact ------------

# A declarative sentence the deterministic rules retain (it names Dana),
# so the capture tests never depend on an endpoint answering.
FEEDBACK = "My manager Dana prefers concise slide decks."


def _post_feedback(env, auth, run_id, text):
    return env.post_json(f"/agents/runs/{run_id}/feedback", {"feedback": text}, auth)


def _loop(env, auth):
    status, _h, body = env.request("GET", "/api/memory/loop", auth)
    assert status == 200
    return json.loads(body)


def test_posting_feedback_stages_one_agents_channel_card_built_from_the_own_words(env, auth):
    _run(env, auth)  # an ok run, so the transcript carries a real artifact
    run_id = _runs(env)[0]["id"]
    env.server.settings.set("endpoint_enabled", False)  # the rules read the feedback
    status, _h, body = _post_feedback(env, auth, run_id, FEEDBACK)
    assert status == 200
    payload = json.loads(body)
    assert payload["feedback"] == FEEDBACK and payload["feedbackTs"] is not None
    state = _loop(env, auth)
    [candidate] = state["candidates"]
    assert candidate["channel"] == "agents" and candidate["channelLabel"] == "Agents"
    assert candidate["method"] == "rules" and candidate["text"] == FEEDBACK
    # The excerpt is the run transcript: agent, brief, artifact, feedback.
    excerpt = candidate["excerpt"]["text"]
    assert "the Q3 review should cover revenue" in excerpt
    assert "Watched workbook" in excerpt
    assert FEEDBACK in excerpt
    # The card's own origin copy names the channel, like every other origin.
    [card] = env.server.inbox.waiting()
    assert "Agents" in card.origin
    # The feedback is stored on the run, timestamped.
    stored = _runs(env)[0]
    assert stored["feedback"] == FEEDBACK and stored["feedbackTs"] is not None


def test_feedback_becomes_a_fact_the_next_run_recalls(env, auth):
    _run(env, auth, brief="a deck for the Q3 business review")
    run_id = _runs(env)[0]["id"]
    env.server.settings.set("endpoint_enabled", False)
    status, _h, _b = _post_feedback(env, auth, run_id, FEEDBACK)
    assert status == 200
    env.server.settings.set("endpoint_enabled", True)
    [candidate] = _loop(env, auth)["candidates"]
    status, _h, _b = env.post_json(
        f"/inbox/cards/{candidate['cardId']}/accept", {}, auth
    )
    assert status == 200
    state = _loop(env, auth)
    [fact] = state["facts"]
    assert fact["text"] == FEEDBACK
    assert fact["origin"]["id"] == "review:agents"
    assert fact["origin"]["label"] == "Agents"
    # The next brief overlaps the feedback, and the receipt names the fact.
    status, _h, body = _run(env, auth, brief="my manager wants the Q3 deck kept concise")
    payload = json.loads(body)
    assert payload["status"] == "ok"
    assert [row["text"] for row in payload["facts"]] == [FEEDBACK]


def test_without_an_endpoint_the_rules_still_stage_a_candidate(env, auth):
    env.server.llm = chat_client("", "k", "m")  # nothing configured
    _run(env, auth)
    run_id = _runs(env)[0]["id"]
    status, _h, _b = _post_feedback(env, auth, run_id, FEEDBACK)
    assert status == 200
    state = _loop(env, auth)
    [candidate] = state["candidates"]
    assert candidate["channel"] == "agents"
    # The endpoint could not be asked, so the candidate is the user's own
    # words read by the deterministic rules.
    assert candidate["text"] == FEEDBACK and candidate["method"] == "rules"


def test_the_agents_channel_has_its_own_switch_and_the_master_switch_stops_it(env, auth):
    _run(env, auth)
    run_id = _runs(env)[0]["id"]
    channels = {c["id"]: c for c in _loop(env, auth)["capture"]["channels"]}
    assert channels["agents"] == {
        "id": "agents", "label": "Agents",
        "setting": "memory_capture_agents", "on": True,
    }
    # The switch itself flips through the settings route.
    status, _h, body = env.post_json(
        "/settings/toggle", {"key": "memory_capture_agents"}, auth
    )
    assert status == 200
    assert json.loads(body) == {"key": "memory_capture_agents", "value": False}
    _post_feedback(env, auth, run_id, FEEDBACK)
    assert _loop(env, auth)["candidates"] == []
    # The master switch off stops every channel, agents included.
    status, _h, _b = env.post_json(
        "/settings/toggle", {"key": "memory_capture_agents"}, auth
    )
    env.server.settings.set("memory_capture", False)
    _post_feedback(env, auth, run_id, FEEDBACK)
    assert _loop(env, auth)["candidates"] == []
    assert _loop(env, auth)["capture"]["enabled"] is False


def test_rejecting_the_card_leaves_nothing_stored(env, auth):
    env.server.settings.set("endpoint_enabled", False)
    _run(env, auth)
    run_id = _runs(env)[0]["id"]
    _post_feedback(env, auth, run_id, FEEDBACK)
    [candidate] = _loop(env, auth)["candidates"]
    status, _h, _b = env.post_json(
        f"/inbox/cards/{candidate['cardId']}/dismiss", {}, auth
    )
    assert status == 200
    state = _loop(env, auth)
    assert state["candidates"] == [] and state["facts"] == []
    # The dismissed words are not re-proposed: the inbox keeps the
    # rejection for its thirty-day window, like every other channel.
    _post_feedback(env, auth, run_id, FEEDBACK)
    assert _loop(env, auth)["candidates"] == []


def test_a_form_feedback_post_redirects_back_and_the_page_shows_it(env, auth):
    _run(env, auth)
    run_id = _runs(env)[0]["id"]
    body = f"feedback={quote(FEEDBACK)}".encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
        **auth,
    }
    status, headers_out, _b = env.request(
        "POST", f"/agents/runs/{run_id}/feedback", headers, body
    )
    assert status == 303
    assert headers_out["Location"].split("?", 1)[0] == "/agents"
    document = _agents_json(env, auth)
    assert document["runs"][0]["feedback"] == FEEDBACK
    assert document["runs"][0]["feedbackTs"]


def test_blank_and_oversize_feedback_are_refused_with_named_errors(env, auth):
    _run(env, auth)
    run_id = _runs(env)[0]["id"]
    status, _h, body = _post_feedback(env, auth, run_id, "   ")
    assert status == 400
    assert "feedback" in json.loads(body)["error"]
    status, _h, body = _post_feedback(env, auth, run_id, "x" * 4001)
    assert status == 400
    assert "4000" in json.loads(body)["error"]
    assert _runs(env)[0]["feedback"] == ""


def test_feedback_on_an_unknown_run_is_a_404(env, auth):
    status, _h, body = _post_feedback(env, auth, 99, FEEDBACK)
    assert status == 404
    assert "run" in json.loads(body)["error"]


def test_each_feedback_writes_one_agents_feedback_audit_row(env, auth):
    env.server.settings.set("endpoint_enabled", False)
    _run(env, auth)
    run_id = _runs(env)[0]["id"]
    _post_feedback(env, auth, run_id, FEEDBACK)
    rows = _audit_rows(env, "agents.feedback")
    assert len(rows) == 1
    assert rows[0]["target"] == "worksheet-brief"
    # Counts and ids only, never the feedback's words.
    assert "Dana" not in rows[0]["detail"]
    assert f"run {run_id}" in rows[0]["detail"]


# -- the audit row and the hermetic default ---------------------------------


def test_each_run_writes_one_agents_run_audit_row(env, auth):
    _add_fact(env, auth, "revenue is 220")
    _run(env, auth)
    rows = _audit_rows(env, "agents.run")
    assert len(rows) == 1
    assert rows[0]["target"] == "worksheet-brief"
    assert rows[0]["status"] == "ok"
    assert "used 1" in rows[0]["detail"] or "1 fact" in rows[0]["detail"]


def test_a_degraded_run_audits_as_an_error_naming_its_cause(env, auth):
    env.server.settings.set("endpoint_enabled", False)
    _run(env, auth)
    rows = _audit_rows(env, "agents.run")
    assert len(rows) == 1
    assert rows[0]["status"] == "error"
    assert "degraded" in rows[0]["detail"]


def test_a_transient_memory_failure_runs_the_agent_with_no_facts(env, auth, caplog):
    # A locked store file raises OperationalError mid-read; the run must
    # proceed with the designed empty receipt, the way a locked bank
    # already does, never the generic error page.
    import logging
    import sqlite3

    def locked(_query):
        raise sqlite3.OperationalError("database is locked")

    env.server.memory.recall = locked
    with caplog.at_level(logging.WARNING, logger="nexuusbot.server"):
        status, _h, body = _run(env, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["status"] == "ok"
    assert payload["facts"] == []
    assert any("could not be read just now" in record.getMessage()
               for record in caplog.records)
    assert "Known facts about the user" not in env.server.llm.prompts[0]


def test_a_boot_with_no_injection_never_writes_the_real_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    booted = server_harness.Booted(llm=CaptureLlm(reply=WORKBOOK_BRIEFING))
    try:
        auth = booted.exchange()
        status, _h, _b = booted.request("GET", "/agents", auth)
        assert status == 200
        assert not (tmp_path / "agents.sqlite3").exists()
    finally:
        booted.close()
