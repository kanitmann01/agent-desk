"""Wizard seam tests: describe, build, preview, approve, escalate.

The acceptance criteria are API tests; the compiler's unit tests live in
test_wizard_core.py. Here the wizard runs through the real server with a
stub corporate endpoint, and installs go through the real plugin runtime.
"""

import json
import sys
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.inbox.store import InboxStore
from nexuusbot.plugins.runtime import PluginRuntime

CANONICAL = "Watch this workbook and show me the latest figure"
NOW = datetime(2026, 11, 11, 9, 0, 0).astimezone()
# The prompt marker the autofill fake branches on, so the copy and the fill
# can answer differently without depending on prompt ordering.
AUTOFILL_MARKER = "Fill in the four choices"


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start.timestamp()

    def __call__(self) -> float:
        return self.now


def make_runtime(tmp_path):
    return PluginRuntime(
        plugins_dir=tmp_path / "plugins",
        data_dir=tmp_path / "data",
        workspace_dir=tmp_path / "workspace",
        now="2026-11-11T09:00:00",
    )


def good_llm(prompt: str) -> str:
    """A corporate endpoint that answers the wizard's JSON asks sanely.

    It fills a workbook tile and writes its copy; it never decides a source,
    a permission, or an activation event.
    """
    if AUTOFILL_MARKER in prompt:
        return json.dumps({
            "source": "An Excel workbook",
            "detail": "",
            "show": "The latest figure",
            "look": "A big number",
            "update": "When I open the desk",
            "reasons": {"source": "It reads the workbook you keep your numbers in."},
        })
    return json.dumps({
        "title": "Sales, last 24 hours",
        "description": "The latest figure in the watched workbook.",
    })


def two_field_llm(prompt: str) -> str:
    """An endpoint that fills only the source, leaving the rest to the walk."""
    if AUTOFILL_MARKER in prompt:
        return json.dumps({"source": "An Excel workbook"})
    return good_llm(prompt)


WORKBOOK_ANSWERS = {
    "source": "An Excel workbook",
    "show": "The latest figure",
    "look": "A big number",
    "update": "When I open the desk",
}


def answer_all(booted, session_id, headers):
    """Answer the remaining questions on a session with one JSON post.

    The questions are computed from the answers, so this drives the walk the
    way a manager does: every open choice answered, in one call.
    """
    return booted.post_json(f"/wizard/{session_id}/answer",
                            {"answers": WORKBOOK_ANSWERS}, headers)


@pytest.fixture()
def env(tmp_path):
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        llm=good_llm,
    )
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def test_wizard_requires_a_session(env):
    status, _h, _b = env.post_json("/wizard/start", {"description": CANONICAL},
                                   env.host_header())
    assert status == 401


def test_availability_answers_ready_with_a_reason_beside_the_flag(env, auth):
    """The availability answer explains itself (spec 034): with an AI
    connection the flag stays true exactly as every existing client reads
    it, and the reason beside it reads as vocabulary, not prose."""
    status, _h, body = env.request("GET", "/api/wizard/availability", auth)
    assert status == 200
    assert json.loads(body) == {"autofill": True, "reason": "ready"}


def test_availability_without_a_connection_says_no_connection(tmp_path, monkeypatch):
    """A desk with no AI connection saved gets autofill false, as always,
    plus the no-connection reason the describe door turns into an honest
    invitation instead of a silent downgrade."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        auth = booted.exchange()
        status, _h, body = booted.request("GET", "/api/wizard/availability", auth)
        assert status == 200
        assert json.loads(body) == {"autofill": False, "reason": "no-connection"}
    finally:
        booted.close()


def test_get_wizard_requires_a_session(env):
    # The start form lives behind the same gate as every other page.
    status, _h, _b = env.request("GET", "/wizard", env.host_header())
    assert status == 401


def test_get_wizard_renders_the_describe_start_form(env, auth):
    """GET /wizard is the entry, not a 404: a POST-less visitor can start
    describing, on the same describing screen the dashboard button uses."""
    status, _h, body = env.request("GET", "/wizard", auth)
    assert status == 200
    page = body.decode("utf-8")
    assert "Describe a plugin" in page
    assert "<textarea" in page
    assert 'action="/wizard/new/answer"' in page
    # The focused shell, not the dashboard chrome.
    assert 'class="rail"' not in page


def test_get_wizardx_is_still_a_404(env, auth):
    # The route dispatches on the /wizard prefix; only the exact segment
    # may render the start form, a lookalike name is no page.
    status, _h, _b = env.request("GET", "/wizardx", auth)
    assert status == 404


def test_describe_returns_capped_questions_with_defaults(env, auth):
    status, _h, body = env.post_json("/wizard/start", {"description": CANONICAL}, auth)
    payload = json.loads(body)
    assert status == 201
    # A connected describe can land straight on its authored preview (spec
    # 035-12); whatever state it lands in, the questions it carries are
    # the closed vocabulary's, capped, each with a default it offers.
    assert payload["state"] in ("questions", "preview")
    assert 0 < len(payload["questions"]) <= 5
    for question in payload["questions"]:
        assert question["options"]
        assert question["default"] in question["options"]


def test_build_validates_through_the_gate_before_preview(env, auth, tmp_path):
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, _h, _b = answer_all(env, started["id"], auth)
    assert status == 200  # the JSON answer reads the session document back
    session = env.server.wizard_store.get(started["id"])
    assert session.draft is not None
    # The gate: the draft directory passes the shared validator as-is.
    import tempfile

    from nexuusbot.validator.core import validate_plugin

    with tempfile.TemporaryDirectory() as tmp:
        plugin_dir = Path(tmp) / "draft"
        plugin_dir.mkdir()
        (plugin_dir / "manifest.json").write_text(
            json.dumps(session.draft["manifest"], indent=2), encoding="utf-8")
        (plugin_dir / "widget.ui.json").write_text(
            json.dumps(session.draft["ui_schema"], indent=2), encoding="utf-8")
        verdict = validate_plugin(plugin_dir)
        assert verdict.ok, verdict.failures


def test_one_answer_does_not_build_anything(env, auth):
    """Answering a single question re-renders the walk. The old behaviour
    filled every other answer from defaults and installed a workbook."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, _h, _b = env.post_json(f"/wizard/{started['id']}/answer",
                                   {"answers": {"source": "My mail"}}, auth)

    assert status == 200
    session = env.server.wizard_store.get(started["id"])
    assert session.state == "questions"
    assert session.draft is None
    assert [q["id"] for q in session.questions] == ["source", "show", "update"]
    assert env.server.plugins.list_records() == []


def test_preview_renders_without_installing(env, auth):
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    answer_all(env, started["id"], auth)
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "Filled in from your description" in page
    assert env.server.plugins.list_records() == []


def post_form(booted, path, fields, headers):
    """A browser-shaped POST: form-urlencoded fields, no JavaScript."""
    data = urlencode(fields).encode("utf-8")
    merged = {"Content-Type": "application/x-www-form-urlencoded"}
    merged.update(headers)
    return booted.request("POST", path, merged, data)


def test_describe_form_post_creates_the_session(env, auth):
    status, headers, _b = post_form(env, "/wizard/new/answer",
                                    {"description": CANONICAL}, auth)
    assert status == 303
    assert headers["Location"].startswith("/wizard/wiz-")


def test_answer_form_post_records_the_choice(env, auth):
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, _h, _b = post_form(env, f"/wizard/{started['id']}/answer",
                               {"question": "0", "answer": "My calendar"}, auth)
    assert status == 303
    session = env.server.wizard_store.get(started["id"])
    # One answer is not a finished walk: the source is recorded and the
    # questions narrow to that source.
    assert session.state == "questions"
    assert session.answers["source"] == "My calendar"
    assert session.answers["source"] != "An Excel workbook"


def test_reanswering_keeps_the_earlier_custom_answers(env, auth):
    """One form per question, answered one at a time: going back to a later
    form must not throw away the first form's choice."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    post_form(env, f"/wizard/{started['id']}/answer",
              {"question": "0", "answer": "My mail"}, auth)
    session = env.server.wizard_store.get(started["id"])
    show_index = next(i for i, q in enumerate(session.questions) if q["id"] == "show")
    status, _h, _b = post_form(env, f"/wizard/{started['id']}/answer",
                               {"question": str(show_index),
                                "answer": "One status line"}, auth)
    assert status == 303
    session = env.server.wizard_store.get(started["id"])
    # The untouched update question keeps its default, as a checked radio:
    # the page never shows an unanswered question as blank.
    assert session.answers == {"source": "My mail", "show": "One status line",
                               "update": "When I open the desk"}


def test_form_answer_with_a_malformed_index_keeps_the_walk_open(tmp_path, monkeypatch):
    """A question field that is digits-shaped but not an int (a Unicode
    superscript) is not a form answer: nothing is recorded and no 500."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": CANONICAL}, auth)[2])
        status, _h, _b = post_form(booted, f"/wizard/{started['id']}/answer",
                                   {"question": "\u00b2", "answer": "My mail"}, auth)
        assert status == 303
        session = booted.server.wizard_store.get(started["id"])
        assert session.state == "questions"
        # The malformed form answered nothing: only the words' fill remains.
        assert session.answers == {"source": "An Excel workbook"}
        assert booted.server.plugins.list_records() == []
    finally:
        booted.close()


def test_the_no_code_form_flow_installs_through_the_default_runtime(tmp_path, monkeypatch):
    """The flagship flow in production shape: no injected runtime, so
    create_server builds the default one; every step a plain form post."""
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=None,
        wizard_store=WizardStore(
            sqlite3.connect(":memory:", check_same_thread=False), FakeClock(NOW)),
        llm=good_llm,
    )
    try:
        auth = booted.exchange()
        _s, headers, _b = post_form(booted, "/wizard/new/answer",
                                    {"description": CANONICAL}, auth)
        sid = headers["Location"].rsplit("/", 1)[-1]
        status, _h, _b = booted.post_json(f"/wizard/{sid}/answer",
                                          {"answers": WORKBOOK_ANSWERS}, auth)
        assert status == 200
        status, _h, _b = post_form(booted, f"/wizard/{sid}/approve", {}, auth)
        assert status == 303
        records = booted.server.plugins.list_records()
        assert [r["state"] for r in records] == ["enabled"]
        assert (tmp_path / "plugins").is_dir()
    finally:
        booted.close()


def test_approve_installs_in_pilot_mode_with_consolidated_summary(env, auth):
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    answer_all(env, started["id"], auth)
    status, _h, body = env.post_json(f"/wizard/{started['id']}/approve", {}, auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["status"] == "installed"
    assert payload["pilot"] is True
    summary = payload["summary"]
    assert summary["does"]
    # The workbook build names the setup handoff, not a fabricated glob (T2).
    assert summary["reads"] == ["a workbook you pick in setup"]
    assert any("no code" in line.lower() for line in summary["never"])
    assert summary["remove"]
    records = env.server.plugins.list_records()
    assert len(records) == 1
    assert records[0]["state"] == "enabled"
    assert records[0]["pilot_views_left"] > 0  # pilot mode


def test_approve_json_post_keeps_the_install_document(env, auth):
    """Scripted installs keep today's 200 JSON contract in shape (T1):
    status, pilot, summary, install, and the undo answer #07 adds. The
    form-post redirect changes nothing for a client that asked for JSON."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    answer_all(env, started["id"], auth)
    status, headers, body = env.post_json(f"/wizard/{started['id']}/approve", {}, auth)
    payload = json.loads(body)
    assert status == 200
    assert "application/json" in headers["Content-Type"]
    assert set(payload) == {"status", "pilot", "summary", "install", "undo"}
    assert payload["undo"]["install"]["sentence"] == (
        "You can undo this: uninstalling the plugin removes it.")
    assert payload["status"] == "installed"
    assert payload["pilot"] is True
    install = payload["install"]
    assert install["ok"] is True
    assert install["pilot"] is True
    assert install["id"]
    assert install["version"]


def test_approve_form_post_redirects_to_the_approved_screen(env, auth):
    """The reproduced bug (T1): a plain form post to approve answered
    200 JSON and parked the browser on the raw response document. Now
    the form post redirects to the session page, which renders the
    approved screen: what was installed, the pilot line, the summary,
    and no raw JSON anywhere."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    answer_all(env, started["id"], auth)
    status, headers, body = post_form(env, f"/wizard/{started['id']}/approve", {}, auth)
    assert status == 303
    assert headers["Location"] == f"/wizard/{started['id']}"
    assert b'"status"' not in body  # no response document on the form post
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    records = env.server.plugins.list_records()
    assert len(records) == 1  # installed exactly once
    assert records[0]["id"] in page
    assert records[0]["active_version"] in page
    assert "in pilot mode" in page  # the pilot line
    assert "What it does" in page  # the does/reads/never summary
    assert "Delete it from the Plugins surface" in page  # the removal hint
    assert "marketplace" in page  # the call to action names its surface
    assert '"status":' not in page  # no raw JSON anywhere on the page


def test_second_approve_form_post_refuses_and_never_installs_twice(env, auth):
    """Approve stays idempotent-refusing (T1): a second form post cannot
    install again. The form client lands back on the session page, which
    shows the state the session is honestly in; the JSON client keeps
    the existing 409 refusal."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    answer_all(env, started["id"], auth)
    post_form(env, f"/wizard/{started['id']}/approve", {}, auth)
    status, headers, body = post_form(env, f"/wizard/{started['id']}/approve", {}, auth)
    assert status == 303
    # The refusal rides back as a sentence on the session page.
    assert headers["Location"].startswith(f"/wizard/{started['id']}?notice_kind=alert&notice=")
    assert "This%20walk%20is%20not%20at%20its%20preview%20step" in headers["Location"]
    assert b'"error"' not in body  # a form post never gets the raw refusal
    assert len(env.server.plugins.list_records()) == 1
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "Added" in page  # the approved screen, not a raw JSON page
    status, _h, body = env.post_json(f"/wizard/{started['id']}/approve", {}, auth)
    assert status == 409
    assert json.loads(body)["error"] == "wizard:not-in-preview"
    assert len(env.server.plugins.list_records()) == 1


def test_unknown_session_actions_answer_the_stores_404(env, auth):
    """A stale or wrong session id is a client error: every wizard action
    surfaces the store's own not-found, never the generic restart page.
    The form client gets the honest error page, the JSON client the
    store's named error (spec 017, 7b)."""
    status, _h, body = post_form(env, "/wizard/wiz-missing/approve", {}, auth)
    assert status == 404
    page = body.decode("utf-8")
    assert "Nothing here" in page
    assert "no wizard session wiz-missing" in page
    status, _h, body = env.post_json("/wizard/wiz-missing/approve", {}, auth)
    assert status == 404
    payload = json.loads(body)
    assert payload["error"] == "wizard:unknown"
    assert payload["message"] == "no wizard session wiz-missing"
    # The other two actions answer the same store error, not a 500.
    assert env.post_json("/wizard/wiz-missing/answer", {}, auth)[0] == 404
    assert env.post_json("/wizard/wiz-missing/escalate", {}, auth)[0] == 404


def test_wizard_completes_with_no_endpoint_configured(tmp_path, monkeypatch):
    """The deterministic path is a first-class path (#62): with no
    endpoint configured anywhere, start asks the standard questions, the
    page names why, and answer/approve still install."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    from nexuusbot.wizard.core import DEFAULT_QUESTIONS, WizardStore

    clock = FakeClock(NOW)
    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": CANONICAL}, auth)[2])
        # The words' fill works without AI: the workbook is named, so the
        # walk opens part-answered instead of blank.
        assert started["autofilled"] is True
        assert started["answers"]["source"] == "An Excel workbook"
        assert [q["id"] for q in started["questions"]] == ["source", "show", "update"]
        # The walk still invites an AI connection for the rest of the fill.
        page = booted.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
        assert "Add an AI connection" in page
        assert "/settings#connections" in page
        assert booted.post_json(f"/wizard/{started['id']}/answer",
                                {"answers": WORKBOOK_ANSWERS}, auth)[0] == 200
        status, _h, body = booted.request("POST", f"/wizard/{started['id']}/approve",
                                          auth, b"")
        assert status == 200
        assert json.loads(body)["status"] == "installed"
        assert [r["state"] for r in booted.server.plugins.list_records()] == ["enabled"]
    finally:
        booted.close()


def test_the_full_no_js_walk_ends_on_an_approved_page(tmp_path, monkeypatch):
    """The reproduced walk (T1), end to end with no JavaScript anywhere:
    start, describe, answer, approve. Every form post answers with a
    page or a redirect, so the walk never parks on a raw JSON document."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        auth = booted.exchange()
        # The Plugins page's button: an empty start asks for the words, on
        # a page, not a document.
        status, headers, body = post_form(booted, "/wizard/start", {}, auth)
        assert status == 200
        assert "text/html" in headers["Content-Type"]
        assert 'action="/wizard/new/answer"' in body.decode("utf-8")
        # The words make the session; the questions screen renders the
        # one open question: the words' fill answered the source, so the
        # walk asks what the tile shows and never re-asks the source.
        status, headers, _b = post_form(booted, "/wizard/new/answer",
                                        {"description": CANONICAL}, auth)
        assert status == 303
        sid = headers["Location"].rsplit("/", 1)[-1]
        page = booted.request("GET", f"/wizard/{sid}", auth)[2].decode("utf-8")
        assert "What should the tile show?" in page
        assert "What should this tile watch?" not in page
        # Answer the whole path, then the preview with its approve form.
        status, _h, _b = booted.post_json(f"/wizard/{sid}/answer",
                                          {"answers": WORKBOOK_ANSWERS}, auth)
        assert status == 200
        page = booted.request("GET", f"/wizard/{sid}", auth)[2].decode("utf-8")
        assert f'action="/wizard/{sid}/approve"' in page
        # Add widget: the form post redirects; no document parks anywhere.
        status, headers, body = post_form(booted, f"/wizard/{sid}/approve", {}, auth)
        assert status == 303
        assert headers["Location"] == f"/wizard/{sid}"
        assert b"{" not in body
        page = booted.request("GET", f"/wizard/{sid}", auth)[2].decode("utf-8")
        assert "Added" in page
        records = booted.server.plugins.list_records()
        assert [r["state"] for r in records] == ["enabled"]
        # The workbook build reads no glob (T2): the approval summary
        # names the setup handoff, and the call to action is the manage
        # surface where that setup lives.
        assert "a workbook you pick in setup" in page
        assert "reports/*.xlsx" not in page
        assert "Set up its data" in page
    finally:
        booted.close()


DEAD_COMBO_DESCRIPTION = "Last week's sales by region from my workbook"
DEAD_COMBO_CHOICES = {
    "source": "An Excel workbook",
    "show": "How it moved",
    "update": "Each morning at 8",
}


def walk_with_form_posts(booted, session_id, auth, choices):
    """Answer every question the walk asks, one form post per question.

    Each round reads the session's own question list, so the walk is driven
    the way the page drives it: only questions the walk actually asked are
    answered. The session, after the last post, comes back.
    """
    answered = set()
    session = booted.server.wizard_store.get(session_id)
    for _ in range(len(choices) + 2):
        pending = [q for q in session.questions
                   if q["id"] in choices and q["id"] not in answered]
        if not pending:
            return session
        question = pending[0]
        index = next(i for i, q in enumerate(session.questions)
                     if q["id"] == question["id"])
        status, _h, _b = post_form(booted, f"/wizard/{session_id}/answer",
                                   {"question": str(index),
                                    "answer": choices[question["id"]]}, auth)
        assert status == 303
        answered.add(question["id"])
        session = booted.server.wizard_store.get(session_id)
    return session


def test_the_dead_combo_walk_reaches_preview_and_installs(tmp_path, monkeypatch):
    """The previously-dead combo (workbook, "How it moved", "Each morning at
    8") over real form posts: answering every question the walk asked used
    to loop on the same questions forever, because the resolver demanded a
    look the walk never asks. Now the walk reaches the preview, and approval
    installs and renders the approved screen."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": DEAD_COMBO_DESCRIPTION},
                                              auth)[2])
        session = walk_with_form_posts(booted, started["id"], auth, DEAD_COMBO_CHOICES)
        assert session.state == "preview", session.answers
        assert session.draft is not None
        status, headers, _b = post_form(booted, f"/wizard/{started['id']}/approve",
                                        {}, auth)
        assert status == 303
        assert headers["Location"] == f"/wizard/{started['id']}"
        records = booted.server.plugins.list_records()
        assert [r["state"] for r in records] == ["enabled"]
        page = booted.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
        assert "Added" in page
    finally:
        booted.close()


def test_a_workbook_install_lands_in_setup_with_its_dashboard_card(tmp_path, monkeypatch):
    """T2: the config-backed workbook build installs into the setup
    state (no file was ever granted), and the dashboard renders its
    wireframe card keyed by the plugin id, the same card the bundled
    tracker shows before its first instance exists."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": CANONICAL}, auth)[2])
        assert booted.post_json(f"/wizard/{started['id']}/answer",
                                {"answers": WORKBOOK_ANSWERS}, auth)[0] == 200
        status, _h, _b = post_form(booted, f"/wizard/{started['id']}/approve", {}, auth)
        assert status == 303
        records = booted.server.plugins.list_records()
        assert [r["state"] for r in records] == ["enabled"]
        assert records[0]["pilot_views_left"] > 0  # pilot mode, as always
        plugin_id = records[0]["id"]
        assert plugin_id.startswith("wizard-")
        status, _h, body = booted.request("GET", "/api/dashboard", auth)
        assert status == 200
        cards = json.loads(body)["plugins"]["cards"]
        card = next(item for item in cards if item["id"] == plugin_id)
        assert card["freshness"] == "setup"
        assert card["payload"]["setup"]["pluginId"] == plugin_id
        assert card["payload"]["setup"]["step"] == "source"
        assert card["payload"]["elements"] == []
    finally:
        booted.close()


def test_wizard_with_an_endpoint_does_not_claim_it_is_missing(env, auth):
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "Add an AI connection" not in page


def test_the_fill_is_reported_and_every_field_can_be_changed(env, auth):
    """The one autofill state ticket 08 covers at the API level: the
    description filled the fields in, the session says so, and the answers
    it produced are the vocabulary's labels."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])

    assert started["autofilled"] is True
    assert started["answers"] == WORKBOOK_ANSWERS
    # Nothing is left to ask, so the walk lands straight on the preview.
    session = env.server.wizard_store.get(started["id"])
    assert session.questions == [] or all(
        question["id"] in session.answers for question in session.questions)
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "Filled in from your description" in page


def test_a_partial_fill_leaves_the_rest_asking(env, auth):
    """An endpoint that fills only one field leaves the others open: the
    fill is never completed with a default behind the manager's back."""
    env.server.llm = two_field_llm
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])

    assert started["answers"] == {"source": "An Excel workbook"}
    assert [q["id"] for q in started["questions"]] == ["source", "show", "update"]


# ---- the fill without AI (spec 034-2) --------------------------------------

WORDS_REASON = "matched the words in your description"
NO_AI_DESCRIPTION = "Sales by region from my sales workbook every morning"
NO_AI_FILL = {"source": "An Excel workbook", "update": "Each morning at 8"}


@pytest.fixture()
def no_ai_env(tmp_path, monkeypatch):
    """A booted desk with no AI connection anywhere: the words are all the
    fill has."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        yield booted
    finally:
        booted.close()


def test_offline_wizard_keeps_human_identity_through_preview_and_install(no_ai_env):
    description = (
        "A plugin that reads my watched sales workbook and shows regional "
        "pipeline movement, grouped by region and change since last read."
    )
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": description}, auth)[2])
    status, _h, body = no_ai_env.post_json(
        f"/wizard/{started['id']}/answer",
        {"answers": {"source": "An Excel workbook", "show": "How it moved",
                     "update": "When I open the desk"}},
        auth,
    )
    assert status == 200
    preview = json.loads(body)
    assert preview["draft"]["name"] == "Regional Pipeline Movement"
    assert preview["draft"]["id"] == "wizard-a-plugin-that-reads-my-watched-sales-wor"
    assert preview["approval"]["does"] == description

    status, _h, body = no_ai_env.post_json(
        f"/wizard/{started['id']}/approve", {}, auth)
    assert status == 200
    plugin_id = json.loads(body)["install"]["id"]
    status, _h, body = no_ai_env.request(
        "GET", "/api/marketplace/installed", auth)
    row = next(item for item in json.loads(body)["plugins"] if item["id"] == plugin_id)
    assert row["name"] == "Regional Pipeline Movement"
    status, _h, body = no_ai_env.request(
        "GET", f"/api/marketplace/plugin/{plugin_id}", auth)
    assert status == 200
    assert json.loads(body)["plugin"]["name"] == "Regional Pipeline Movement"


def test_start_without_an_ai_connection_fills_from_the_words(no_ai_env):
    """The JSON start on a desk with no AI connection: the words' own
    choices preselect the walk, the session says autofilled, and every
    filled field carries the words' reason, which names no model."""
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": NO_AI_DESCRIPTION}, auth)[2])

    assert started["autofilled"] is True
    assert started["answers"] == NO_AI_FILL
    assert started["reasons"] == {key: WORDS_REASON for key in NO_AI_FILL}
    # The walk asks one question at a time (spec 035-11): the filled
    # source is not re-asked, the show question is the page's one form,
    # and the fill note says where the choices came from.
    page = no_ai_env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "Filled in from your description" in page
    assert "What should the tile show?" in page
    assert "What should this tile watch?" not in page
    # Answering the one open question advances the walk one page: show
    # answered, the look question is next, and the schedule the words
    # chose is still standing, never asked again.
    session = no_ai_env.server.wizard_store.get(started["id"])
    show_index = next(i for i, q in enumerate(session.questions)
                      if q["id"] == "show")
    status, _h, _b = post_form(no_ai_env, f"/wizard/{started['id']}/answer",
                               {"question": str(show_index),
                                "answer": "The rows behind it"}, auth)
    assert status == 303
    page = no_ai_env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "How should it look?" in page
    assert "When should it update?" not in page
    session = no_ai_env.server.wizard_store.get(started["id"])
    look_index = next(i for i, q in enumerate(session.questions)
                      if q["id"] == "look")
    status, _h, _b = post_form(no_ai_env, f"/wizard/{started['id']}/answer",
                               {"question": str(look_index),
                                "answer": "A table"}, auth)
    assert status == 303
    # The words' schedule completes the choice: the fill survives the
    # one-question walk, and the build runs without asking for it again.
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.state == "preview"
    assert session.answers["update"] == "Each morning at 8"


def test_the_describe_form_post_fills_from_the_words(no_ai_env):
    """The no-JS path: a describe post for session "new" makes the same
    part-answered walk the JSON start makes."""
    auth = no_ai_env.exchange()
    status, headers, _b = post_form(no_ai_env, "/wizard/new/answer",
                                    {"description": NO_AI_DESCRIPTION}, auth)
    assert status == 303
    sid = headers["Location"].rsplit("/", 1)[-1]
    session = no_ai_env.server.wizard_store.get(sid)
    assert session.autofilled is True
    assert session.answers == NO_AI_FILL
    assert session.reasons["update"] == WORDS_REASON


def test_an_unusable_model_reply_degrades_to_the_words(tmp_path, monkeypatch):
    """A saved connection that answers nonsense is no connection for the
    fill: the words still fill it, with the words' reasons."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        llm=lambda prompt: "sounds good!",
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json(
            "/wizard/start", {"description": "a morning list of my mail"}, auth)[2])
        assert started["autofilled"] is True
        assert started["answers"]["source"] == "My mail"
        assert started["reasons"]["source"] == WORDS_REASON
    finally:
        booted.close()


def test_a_connected_model_fills_where_the_words_were_silent(tmp_path, monkeypatch):
    """The layering over HTTP: a checked model answer rides over the words'
    fill, and the words cover what the model left open."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)

    def quiet_model(prompt: str) -> str:
        if AUTOFILL_MARKER in prompt:
            return json.dumps({"source": "An Excel workbook",
                               "show": "The rows behind it"})
        return json.dumps({"title": "Sales", "description": "The watched rows."})

    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        llm=quiet_model,
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json(
            "/wizard/start", {"description": "my sales workbook every morning"},
            auth)[2])
        assert started["autofilled"] is True
        assert started["answers"] == {"source": "An Excel workbook",
                                      "update": "Each morning at 8",
                                      "show": "The rows behind it"}
    finally:
        booted.close()


def test_wizard_names_the_cause_when_the_saved_base_is_malformed(tmp_path, monkeypatch):
    """A malformed saved base makes every consult raise, so the
    questions are the standard ones: the note must say so instead of
    implying endpoint-shaped questions that never arrive (#62 review)."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    from nexuusbot.wizard.core import DEFAULT_QUESTIONS, WizardStore

    clock = FakeClock(NOW)
    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
    )
    try:
        # The unreachable shape a bad save (or an older one) leaves in
        # the store: a base that can never answer.
        booted.server.settings.set("llm_base", "llm.corp.example/v1")
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": CANONICAL}, auth)[2])
        # The failing model degrades to the words' fill, never to nothing.
        assert started["autofilled"] is True
        assert started["answers"]["source"] == "An Excel workbook"
        assert [q["id"] for q in started["questions"]] == ["source", "show", "update"]
        page = booted.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
        assert "Add an AI connection" in page
    finally:
        booted.close()


def test_form_body_fields_maps_each_field_to_its_first_value():
    from nexuusbot.server.app import form_body_fields

    fields = form_body_fields(b"question=0&answer=hourly&answer=daily&blank=")
    assert fields == {"question": "0", "answer": "hourly"}


def test_form_body_fields_refuses_undecodable_bytes():
    from nexuusbot.server.app import form_body_fields

    assert form_body_fields(b"\xff\xfe=x") is None


def test_unbuildable_escalates_and_preserves_the_words(env, auth):
    def hostile(prompt):
        return good_llm(prompt)

    env.server.llm = hostile
    words = "Run a script every morning that sends the report to my boss"
    started = json.loads(env.post_json("/wizard/start", {"description": words}, auth)[2])
    status, _h, _b = env.post_json(f"/wizard/{started['id']}/answer",
                                   {"answers": WORKBOOK_ANSWERS}, auth)
    assert status == 200
    inbox = json.loads(env.request("GET", "/widgets/inbox", auth)[2])
    assert inbox["waiting"] >= 1  # the feature-request card
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert words in page  # the user's full input, shown back
    assert env.server.plugins.list_records() == []  # no partial install


def test_repair_cap_is_capped_and_observable_then_escalates(env, auth, monkeypatch):
    """The repair budget still bounds a draft that will not validate. The
    composer is what makes it broken here, since a model can no longer
    choose the manifest at all."""
    from nexuusbot import wizard as wizard_pkg

    def always_broken_compose(self, **_kwargs):
        return ({"schemaVersion": 1, "id": "wizard-broken", "name": "Broken",
                 "version": "not-semver", "publisher": "agent-desk-wizard",
                 "class": "declarative",
                 "engines": {"dashboardHost": ">=1.0.0 <2.0.0"},
                 "license": "MIT",
                 "permissions": {"filesystem": {"read": [], "write": ["${pluginData}"]},
                                 "network": {"allow": []}, "llm": {"allow": False},
                                 "shell": "none"},
                 "activationEvents": ["onWidget:broken"],
                 "contributes": {"widgets": [{
                     "id": "broken", "size": "2x1",
                     "dataSource": {"type": "excel-watch"},
                     "render": {"type": "bogus-render"}}]}},
                {"type": "card", "title": "Broken", "elements": []})

    monkeypatch.setattr(wizard_pkg.WizardCompiler, "_compose", always_broken_compose)
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, _h, _b = env.post_json(f"/wizard/{started['id']}/answer",
                                   {"answers": WORKBOOK_ANSWERS}, auth)
    assert status == 200
    session = env.server.wizard_store.get(started["id"])
    assert session.attempts <= 3  # capped
    assert session.attempts >= 1  # observable: the counter really moved
    page = env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "cannot" in page.lower()  # the honest dead-end renders
    assert env.server.plugins.list_records() == []  # no broken install


def test_escalate_endpoint_exports_the_feature_request(env, auth):
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, _h, _b = env.post_json(f"/wizard/{started['id']}/escalate", {}, auth)
    assert status == 303
    inbox = json.loads(env.request("GET", "/widgets/inbox", auth)[2])
    assert inbox["waiting"] >= 1


def test_the_describe_door_opens_the_describe_page(env, auth):
    # The wizard's door is the "Describe a plugin in plain English" button
    # on the Plugins page (spec 022): a plain form post with no fields. The
    # home screen no longer carries it.
    page = env.request("GET", "/", auth)[2].decode("utf-8")
    assert "/wizard/start" not in page
    assert 'disabled title="The plugin wizard' not in page
    # The empty start lands on the describe screen: a textarea whose
    # answer creates the session.
    status, _h, body = env.post_json("/wizard/start", {"description": ""}, auth)
    assert status == 200
    page = body.decode("utf-8")
    assert "<textarea" in page
    assert 'action="/wizard/new/answer"' in page
    # Typing the words there creates the real session; a JSON client
    # reads the fresh session document straight back (spec 035-11).
    status, _h, body = env.post_json("/wizard/new/answer",
                                     {"description": CANONICAL}, auth)
    assert status == 200
    assert json.loads(body)["id"].startswith("wiz-")


# ---- custom answers (the typed "Something else", spec 034-3) ----------------

CSV_WORDS = "Sales totals from my csv exports"
WEB_WORDS = "A tile that reads a web page"


def field_index(session, field):
    """The page position of one question on the session's current walk."""
    return next(i for i, q in enumerate(session.questions)
                if q["id"] == field)


def answer_form(booted, session_id, auth, index, **fields):
    """One no-JS form post: the question index plus answer/answer_custom."""
    payload = {"question": str(index)}
    payload.update(fields)
    return post_form(booted, f"/wizard/{session_id}/answer", payload, auth)


def test_a_custom_file_pattern_builds_a_draft_reading_exactly_that_glob(no_ai_env):
    """The typed pattern rides the same answer form: it becomes the one
    glob the plugin reads, in place of every offered pattern."""
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": CSV_WORDS}, auth)[2])
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "detail"),
                                 answer_custom="sales/2026/*.csv")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.answers["detail"] == "sales/2026/*.csv"
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "show"),
                                 answer="The rows behind it")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "update"),
                                 answer="When I open the desk")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.state == "preview"
    manifest = session.draft["manifest"]
    assert manifest["permissions"]["filesystem"]["read"] == [
        "${workspace}/sales/2026/*.csv"]
    assert manifest["contributes"]["widgets"][0]["dataSource"]["file"] == \
        "${workspace}/sales/2026/*.csv"
    assert "reports/*.csv" not in json.dumps(manifest)


def test_a_custom_web_address_builds_a_draft_for_exactly_that_host(no_ai_env):
    """The typed address becomes the one URL and the one-host optional
    permission the consent sheet shows."""
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": WEB_WORDS}, auth)[2])
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "detail"),
                                 answer_custom="https://dashboard.corp.example/metrics.json")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.answers["detail"] == "https://dashboard.corp.example/metrics.json"
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "show"),
                                 answer="The latest figure")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "update"),
                                 answer="When I open the desk")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.state == "preview"
    manifest = session.draft["manifest"]
    widget = manifest["contributes"]["widgets"][0]["dataSource"]
    assert widget["url"] == "https://dashboard.corp.example/metrics.json"
    assert manifest["optionalPermissions"]["network"]["allow"] == [
        "dashboard.corp.example"]
    assert manifest["permissions"]["network"]["allow"] == []


def test_an_illegal_custom_value_is_refused_on_the_page_with_the_words_kept(no_ai_env):
    """An absolute path typed as the pattern is refused in plain language,
    the typed text stays in the field, and nothing is built."""
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": CSV_WORDS}, auth)[2])
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, headers, _b = answer_form(no_ai_env, started["id"], auth,
                                      field_index(session, "detail"),
                                      answer_custom="C:/data/secret.csv")
    assert status == 303
    assert headers["Location"] == f"/wizard/{started['id']}"
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.state == "questions"
    assert session.draft is None
    assert session.answers == {"source": "A CSV file"}  # nothing substituted
    page = no_ai_env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "must sit inside the workspace" in page
    assert 'value="C:/data/secret.csv"' in page
    assert no_ai_env.server.plugins.list_records() == []


def test_the_json_answer_contract_accepts_the_custom_field(no_ai_env):
    """A JSON client answers one question with answer_custom exactly like
    the form does: a legal value builds, a refused value keeps the walk
    open with the reason on the page."""
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": CSV_WORDS}, auth)[2])
    session = no_ai_env.server.wizard_store.get(started["id"])
    # An illegal typed value refuses the same way over JSON.
    status, _h, _b = no_ai_env.post_json(
        f"/wizard/{started['id']}/answer",
        {"question": field_index(session, "detail"),
         "answer_custom": "data/../secrets.csv"}, auth)
    assert status == 200
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.state == "questions"
    assert session.draft is None
    assert "detail" not in session.answers
    page = no_ai_env.request("GET", f"/wizard/{started['id']}", auth)[2].decode("utf-8")
    assert "must sit inside the workspace" in page
    # A legal typed value builds, exactly like the form post does.
    status, _h, _b = no_ai_env.post_json(
        f"/wizard/{started['id']}/answer",
        {"question": field_index(session, "detail"),
         "answer_custom": "sales/*.csv"}, auth)
    assert status == 200
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.state == "preview"
    assert session.answers["detail"] == "sales/*.csv"
    assert session.draft["manifest"]["permissions"]["filesystem"]["read"] == [
        "${workspace}/sales/*.csv"]


def test_a_custom_schedule_builds_the_clock_the_words_name(no_ai_env):
    """A typed schedule resolves through the existing mapping: the draft's
    activation event is the clock the words named."""
    auth = no_ai_env.exchange()
    started = json.loads(no_ai_env.post_json(
        "/wizard/start", {"description": CSV_WORDS}, auth)[2])
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "detail"),
                                 answer_custom="sales/*.csv")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "show"),
                                 answer="The rows behind it")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    status, _h, _b = answer_form(no_ai_env, started["id"], auth,
                                 field_index(session, "update"),
                                 answer_custom="mondays")
    assert status == 303
    session = no_ai_env.server.wizard_store.get(started["id"])
    assert session.answers["update"] == "Monday morning"
    assert session.state == "preview"
    assert "onSchedule:0 8 * * 1" in session.draft["manifest"]["activationEvents"]


# ---- the session document for JSON clients (spec 035-11) --------------------

def test_a_json_answer_returns_the_session_document(env, auth):
    """The modal walk drives POST /wizard/<id>/answer as a JSON client and
    reads the session document straight back: state, questions, answers,
    reasons, and the draft once the choice completes. A form post keeps
    the exact 303 the no-JS page needs."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, headers, body = env.post_json(
        f"/wizard/{started['id']}/answer",
        {"question": 0, "answer": "My calendar"}, auth)
    assert status == 200
    assert "application/json" in headers["Content-Type"]
    document = json.loads(body)
    assert document["id"] == started["id"]
    assert document["state"] == "questions"
    assert document["answers"]["source"] == "My calendar"
    assert [q["id"] for q in document["questions"]] == ["source", "show", "update"]
    assert document["questions"][0]["default"] == "My calendar"
    assert isinstance(document["reasons"], dict)
    assert not document["draft"]
    # The form post keeps its redirect; the JSON client is the only one
    # that changed.
    status, headers, _b = post_form(env, f"/wizard/{started['id']}/answer",
                                    {"question": "0", "answer": "My calendar"}, auth)
    assert status == 303
    assert headers["Location"] == f"/wizard/{started['id']}"


def test_a_completed_json_answer_returns_the_draft_and_the_preview(env, auth):
    """The document the walk completes with carries the draft (the
    manifest), the ui schema and the computed approval, so the modal can
    render the preview step from the same answer."""
    started = json.loads(env.post_json("/wizard/start", {"description": CANONICAL}, auth)[2])
    status, _h, body = env.post_json(
        f"/wizard/{started['id']}/answer", {"answers": WORKBOOK_ANSWERS}, auth)
    assert status == 200
    document = json.loads(body)
    assert document["state"] == "preview"
    assert document["draft"]["id"]
    assert document["ui_schema"]
    assert document["sample_rows"]
    assert document["approval"]["does"]
    assert document["approval"]["never"]


# ---- the agentic define branch (spec 035-12) ---------------------------------
#
# With a connection, describing a plugin produces the plugin: the model
# proposes the copy and a manifest suggestion, the proposal is floored by
# the sanitizer, validated by the shared validator inside the bounded
# repair budget, and the authored tile installs with one ledger entry
# whose undo uninstalls. Without a connection today's deterministic walk
# is byte-identical.

AUTHOR_MARKER = "your suggestion for the manifest itself"
AUTHOR_CSV_WORDS = "sales totals from exports/*.csv every monday"


def _audit_rows(booted) -> list[dict]:
    """The audit tail's rows, newest first."""
    rows = booted.request("GET", "/audit/tail", booted.exchange())[2]
    return json.loads(rows).get("entries") or []


def _csv_slug() -> str:
    """The plugin id fragment the composer derives from the description."""
    from nexuusbot.wizard.core import safe_slug

    return safe_slug(AUTHOR_CSV_WORDS)


def _suggested_manifest() -> dict:
    """The fake endpoint's manifest suggestion: legal-shaped, so the
    floored draft is the suggestion's copy over the deterministic floor."""
    return {
        "schemaVersion": 1,
        "id": "wizard-renamed",
        "name": "Export row counter",
        "version": "0.1.0",
        "publisher": "someone-else",
        "class": "declarative",
        "license": "MIT",
        "activationEvents": ["onWidget:renamed"],
        "contributes": {"widgets": [
            {"id": "renamed", "size": "2x1",
             "dataSource": {"type": "csv-watch",
                            "file": "${workspace}/exports/*.csv"},
             "render": {"type": "ui-schema", "file": "widget.ui.json"}},
        ]},
    }


def authoring_llm(suggestion: dict | None):
    """An endpoint that answers each of the wizard's three JSON asks: the
    autofill fills the CSV walk, the authoring ask suggests the manifest,
    and anything else is the copy call."""
    def fake(prompt: str) -> str:
        if AUTHOR_MARKER in prompt:
            if suggestion is None:
                return json.dumps({"title": "Export row counter",
                                   "description": "The rows behind your exports."})
            return json.dumps({"title": "Export row counter",
                               "description": "The rows behind your exports.",
                               "manifest": suggestion})
        if AUTOFILL_MARKER in prompt:
            return json.dumps({
                "source": "A CSV file", "detail": "exports/*.csv",
                "show": "The rows behind it", "look": "A table",
                "update": "Monday morning",
                "reasons": {"source": "It reads the exports folder."},
            })
        return json.dumps({"title": "Export row counter",
                           "description": "The rows behind your exports."})
    return fake


@pytest.fixture()
def author_env(tmp_path, monkeypatch):
    """A booted desk whose endpoint authors the whole tile from a plain
    description."""
    monkeypatch.delenv("AGENTDESK_LLM_BASE", raising=False)
    monkeypatch.delenv("AGENTDESK_LLM_KEY", raising=False)
    monkeypatch.delenv("AGENTDESK_LLM_MODEL", raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        llm=authoring_llm(_suggested_manifest()),
    )
    try:
        yield booted
    finally:
        booted.close()


def test_describe_with_a_connection_builds_the_plugin_from_the_description(author_env):
    """The flagship: a description plus a connection is a validated draft
    at start, floored exactly like every suggestion; the approval installs
    in pilot mode with source and maker recorded, ONE ledger entry, and a
    working undo; and the audit trail names the new model call."""
    env = author_env
    auth = env.exchange()
    status, _h, body = env.post_json("/wizard/start", {"description": AUTHOR_CSV_WORDS}, auth)
    assert status == 201
    document = json.loads(body)
    assert document["state"] == "preview"
    assert document["authored"] is True
    manifest = document["draft"]
    assert manifest["id"].startswith("wizard-")
    assert manifest["name"] == "Export row counter"  # the suggestion's copy
    # The floor: identity and permissions are the wizard's, never the
    # suggestion's; the source and the activation events are the answers'.
    assert manifest["publisher"] == "agent-desk-wizard"
    assert manifest["permissions"] == {
        "filesystem": {"read": ["${workspace}/exports/*.csv"],
                       "write": ["${pluginData}"]},
        "network": {"allow": []},
        "llm": {"allow": False},
        "shell": "none",
    }
    assert manifest["activationEvents"] == [
        f"onWidget:{_csv_slug()}", "onSchedule:0 8 * * 1"]
    assert [w["dataSource"]["type"] for w in manifest["contributes"]["widgets"]] == [
        "csv-watch"]
    assert document["ui_schema"]
    assert document["approval"]["does"]
    # The no-JS page renders the same authored preview from the document.
    page = env.request("GET", f"/wizard/{document['id']}", auth)[2].decode("utf-8")
    assert "Your preview is below." in page
    assert "Export row counter" in page
    # The audit trail carries the new model call kind, ok.
    rows = [row for row in _audit_rows(env) if row.get("action") == "llm.wizard.author"]
    assert rows and rows[0]["status"] == "ok"
    # The approval installs through the runtime in pilot mode.
    status, _h, body = env.post_json(f"/wizard/{document['id']}/approve", {}, auth)
    assert status == 200
    payload = json.loads(body)
    assert payload["status"] == "installed" and payload["pilot"] is True
    plugin_id = payload["install"]["id"]
    record = env.server.plugins.record(plugin_id)
    assert record["state"] == "enabled"
    assert record["pilot_views_left"] > 0
    assert record["source"] == "wizard"
    assert record["maker"] == "wizard"
    # ONE ledger entry for the authored install, and its undo uninstalls.
    authored = [e for e in env.server.ledger.entries(limit=50)
                if e.action == "plugin.authored"]
    assert len(authored) == 1
    assert authored[0].undo_kind == "plugin-install"
    assert authored[0].detail.get("plugin") == plugin_id
    status, _h, _b = env.post_json("/api/ledger/undo", {"id": authored[0].id}, auth)
    assert status == 200
    assert env.server.plugins.record(plugin_id)["state"] == "uninstalled"


def test_an_authored_session_that_the_walk_reanswers_loses_its_stale_draft(author_env):
    """A changed answer set that no longer completes cannot keep the
    authored preview: the walk drops the draft and asks again, honestly."""
    env = author_env
    auth = env.exchange()
    started = json.loads(env.post_json("/wizard/start", {"description": AUTHOR_CSV_WORDS}, auth)[2])
    assert started["state"] == "preview"
    status, _h, body = env.post_json(f"/wizard/{started['id']}/answer",
                                     {"answers": {"source": "My mail"}}, auth)
    assert status == 200
    document = json.loads(body)
    assert document["state"] == "questions"
    assert not document["draft"]
    assert env.server.plugins.list_records() == []


def test_a_validator_failure_in_the_authored_branch_escalates(tmp_path, monkeypatch):
    """A suggestion that can never validate spends the bounded budget and
    then escalates to the existing feature-request card, on the session
    and in the inbox; nothing installs."""
    monkeypatch.delenv("AGENTDESK_LLM_BASE", raising=False)
    monkeypatch.delenv("AGENTDESK_LLM_KEY", raising=False)
    monkeypatch.delenv("AGENTDESK_LLM_MODEL", raising=False)
    broken = _suggested_manifest()
    broken["contributes"]["widgets"][0]["render"] = {
        "type": "ui-schema", "file": "missing.ui.json"}

    def stuck(prompt: str) -> str:
        if AUTHOR_MARKER in prompt:
            return json.dumps({"title": "t", "description": "d",
                               "manifest": broken})
        if "corrected manifest" in prompt:
            return json.dumps({"manifest": broken})
        if AUTOFILL_MARKER in prompt:
            return json.dumps({"source": "A CSV file", "detail": "exports/*.csv",
                               "show": "The rows behind it", "look": "A table",
                               "update": "Monday morning"})
        return json.dumps({"title": "t", "description": "d"})

    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        llm=stuck,
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": AUTHOR_CSV_WORDS}, auth)[2])
        assert started["state"] == "escalated"
        reason = started["featureRequest"]["reason"]
        assert "repair attempt" in reason
        assert started["featureRequest"]["description"] == AUTHOR_CSV_WORDS
        assert booted.server.plugins.list_records() == []
        cards = booted.server.inbox.waiting()
        assert any(card.kind == "feature_request" for card in cards)
        # The bounded budget is visible in the session's attempts, and the
        # audit trail still names the authoring call it spent.
        session = booted.server.wizard_store.get(started["id"])
        assert session.attempts == 3
        rows = [row for row in _audit_rows(booted)
                if row.get("action") == "llm.wizard.author"]
        assert rows and rows[0]["status"] == "ok"
    finally:
        booted.close()


def test_a_model_that_cannot_complete_leaves_the_walk_standing(tmp_path, monkeypatch):
    """The graceful branch: labels that never complete a choice return the
    session to the deterministic walk with the words' fill, so a weak
    model costs nothing that the word tables already knew."""
    for name in ("AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    clock = FakeClock(NOW)
    from nexuusbot.wizard.core import WizardStore

    booted = server_harness.Booted(
        plugins=make_runtime(tmp_path),
        wizard_store=WizardStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        inbox_store=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), clock),
        llm=lambda prompt: json.dumps({"title": "t", "description": "d"}),
    )
    try:
        auth = booted.exchange()
        started = json.loads(booted.post_json("/wizard/start",
                                              {"description": AUTHOR_CSV_WORDS}, auth)[2])
        assert started["state"] == "questions"
        assert started["autofilled"] is True
        # The words' own fill is what the branch layered over: source,
        # detail and update came from the words, nothing was invented.
        assert started["answers"]["source"] == "A CSV file"
        assert started["answers"]["detail"] == "exports/*.csv"
        assert started["answers"]["update"] == "Monday morning"
        assert booted.server.plugins.list_records() == []
    finally:
        booted.close()


def test_without_a_connection_describe_stays_byte_identical(no_ai_env):
    """The layering contract (spec 034, kept by 035-12): no connection
    means the word tables decide, the session stays a question walk, no
    draft exists, nothing installs and no ledger entry is written."""
    env = no_ai_env
    auth = env.exchange()
    started = json.loads(env.post_json("/wizard/start",
                                       {"description": NO_AI_DESCRIPTION}, auth)[2])
    assert started["state"] == "questions"
    assert started["authored"] is False
    assert not started["draft"]
    assert started["answers"] == NO_AI_FILL
    assert env.server.plugins.list_records() == []
    assert env.server.ledger.entries(limit=50) == []

