"""The activity page: the decision log, newest first (ticket #41).

The donor approvals module's activity page, on this app's audit store:
inbox decisions (accepted, dismissed, edited, snoozed, more-info, pending)
rendered newest first, in the server-rendered design language, and the
settings page links it. Also covers the what-this-touches honesty for
the new vocabulary and the plugin lifecycle rows.
"""

import json
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.assistant.audit import VOCABULARY
from nexuusbot.llm import chat_client, chat_stream
from test_llm_chat import StreamingEndpoint, ScriptedEndpoint


@pytest.fixture()
def env():
    booted = server_harness.Booted()
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _add_and_decide(env, auth):
    """Two cards whose decisions produce one row per vocabulary word."""
    cards = []
    for title in ("First card", "Second card"):
        status, _h, body = env.post_json("/inbox/cards", {
            "kind": "suggestion", "origin": "origin line", "title": title,
            "body": "body", "actionLabel": "Accept"}, auth)
        assert status == 201
        cards.append(json.loads(body))
    first, second = cards
    env.post_json(f"/inbox/cards/{first['id']}/edit", {"draft": "the draft"}, auth)
    env.post_json(f"/inbox/cards/{first['id']}/snooze", {"choice": "1h"}, auth)
    env.post_json(f"/inbox/cards/{first['id']}/more-info",
                  {"instruction": "add the margin column"}, auth)
    env.post_json(f"/inbox/cards/{first['id']}/accept", {}, auth)
    env.post_json(f"/inbox/cards/{second['id']}/dismiss", {}, auth)
    return first, second


def test_the_activity_page_is_one_trail_under_settings(env, auth):
    status, headers, body = env.request("GET", "/activity", auth)
    assert status == 302
    assert headers["Location"] == "/settings/activity"
    _add_and_decide(env, auth)
    status, _h, body = env.request("GET", "/settings/activity", auth)
    assert status == 200
    page = body.decode("utf-8")
    for word in ("accepted", "dismissed", "edited", "snoozed", "more-info"):
        assert word in page
    # Newest first, asserted on the table-row markup (the intro
    # paragraph names the words too, so bare words would be vacuous):
    # the dismissal (last action) precedes the edit (first action).
    assert page.index("<b>dismissed</b>") < page.index("<b>edited</b>")
    assert "Second card" in page
    assert "add the margin column" in page


def test_the_trail_carries_non_decisions_too(env, auth):
    # The old page sent model calls to the CSV export; that split hid the
    # desk's own record from the screen. One trail shows the row and the
    # action code, and the export still carries it byte for byte.
    audit_store.record(env.server.audit_conn, "llm.research",
                       target="https://llm.example", detail="a question")
    _add_and_decide(env, auth)
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "Model call" in page
    assert "llm.research" in page
    assert "a question" in page
    csv = env.request("GET", "/audit/export.csv", auth)[2].decode("utf-8")
    assert "llm.research" in csv


def test_the_questions_you_asked_sit_on_the_same_screen(env, auth):
    env.server.activity_log.record("research", "what changed in the margin?")
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "Questions you asked" in page
    assert "what changed in the margin?" in page


def test_ask_tables_exclude_inbox_decision_titles(env, auth):
    env.server.activity_log.record("research", "what changed in the margin?")
    env.server.activity_log.record("assistant", "draft the customer follow-up")
    title = "Harborlight Freight renewal for Kestrel Foods"
    status, _h, body = env.post_json("/inbox/cards", {
        "kind": "suggestion", "origin": "origin line", "title": title,
        "body": "private body", "actionLabel": "Accept"}, auth)
    assert status == 201
    card = json.loads(body)
    status, _h, _b = env.post_json(
        f"/inbox/cards/{card['id']}/dismiss", {}, auth)
    assert status == 200

    settings = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "what changed in the margin?" in settings
    assert "draft the customer follow-up" in settings
    assert title not in settings

    activity = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    questions = activity.split("<h2>Questions you asked</h2>", 1)[1]
    assert "what changed in the margin?" in questions
    assert "draft the customer follow-up" in questions
    assert title not in questions
    assert "inbox.dismissed" not in questions
    assert title in activity.split("<h2>Questions you asked</h2>", 1)[0]


def test_ask_tables_keep_their_filtered_window_after_other_interactions(env, auth):
    env.server.activity_log.record("research", "what changed in the margin?")
    env.server.activity_log.record("assistant", "draft the customer follow-up")
    env.server.activity_log.record("skill.run", "revenue-note")
    env.server.activity_log.record("insight.press", "Check counter-evidence")
    env.server.activity_log.record("memory.edit", "fact 7")
    env.server.activity_log.record("memory.delete", "fact 8")
    env.server.activity_log.record("plugin.run", "Private plugin name")
    env.server.activity_log.record("plugin.refresh", "Private source name")
    for number in range(250):
        env.server.activity_log.record("inbox.snoozed", f"Private card title {number}")

    settings = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "what changed in the margin?" in settings
    assert "draft the customer follow-up" in settings
    for private in ("revenue-note", "Check counter-evidence", "fact 7", "fact 8",
                    "Private plugin name", "Private source name"):
        assert private not in settings

    activity = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    questions = activity.split("<h2>Questions you asked</h2>", 1)[1]
    assert "what changed in the margin?" in questions
    assert "draft the customer follow-up" in questions
    for private in ("revenue-note", "Check counter-evidence", "fact 7", "fact 8",
                    "Private plugin name", "Private source name",
                    "Private card title"):
        assert private not in questions


def test_the_trail_keeps_older_rows_inside_its_window(env, auth):
    # The trail asks the store for 300 rows; the background polls (hourly
    # excel, half-hourly calendar) would fill a 100-row window in days.
    audit_store.record(env.server.audit_conn, "inbox.denied",
                       target="old-card", detail="a decision from before the noise")
    for i in range(100):
        audit_store.record(env.server.audit_conn, "excel.poll",
                           detail=f"poll {i}")
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "<b>dismissed</b>" in page
    assert "a decision from before the noise" in page
    assert "101 entries" in page


def test_the_summary_counts_the_decision_family_once(env, auth):
    # inbox.* and demo.* both speak as Decision. The summary groups them;
    # it must not print the same label twice with split counts.
    audit_store.record(env.server.audit_conn, "inbox.denied",
                       target="old-card", detail="one")
    audit_store.record(env.server.audit_conn, "demo.cleared",
                       target="demo.cleared", detail="two")
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "2 decision" in page
    # A target that only echoes the action code is not worth a column.
    assert "two demo.cleared" not in page


def test_the_trail_empty_state_names_what_will_appear(env, auth):
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "Nothing recorded yet" in page
    assert "newest first" in page


def test_settings_page_links_the_activity_page(env, auth):
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert 'href="/settings/activity"' in page
    assert "Open the activity trail" in page


def test_pending_word_appears_when_a_snooze_returns(env, auth):
    status, _h, body = env.post_json("/inbox/cards", {
        "kind": "brief", "origin": "origin", "title": "Morning brief",
        "body": "body"}, auth)
    card = json.loads(body)
    # A snooze in the past is due immediately: the next read returns it
    # and logs the return as pending.
    env.server.inbox.snooze(card["id"], env.server.inbox.now_ts() - 10)
    env.request("GET", "/widgets/inbox", auth)
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "pending" in page
    assert "snooze returned" in page


def test_the_kind_filter_shows_one_family(env, auth):
    audit_store.record(env.server.audit_conn, "llm.research",
                       target="https://llm.example", detail="a question")
    audit_store.record(env.server.audit_conn, "inbox.denied",
                       target="old-card", detail="a decision")
    page = env.request("GET", "/settings/activity?kind=Model%20call", auth)[2].decode("utf-8")
    assert "llm.research" in page
    assert "<b>dismissed</b>" not in page
    assert "1 model call entries" in page
    assert "Questions you asked" not in page
    assert "href='/settings/activity'" in page


def test_an_unknown_kind_falls_back_to_the_whole_trail(env, auth):
    audit_store.record(env.server.audit_conn, "inbox.denied",
                       target="old-card", detail="a decision")
    page = env.request("GET", "/settings/activity?kind=Nonsense", auth)[2].decode("utf-8")
    assert "<b>dismissed</b>" in page
    assert "1 entries" in page


# -- 035-8: the sub-tab reads as part of the Settings page ----------------

def test_the_activity_page_shows_the_settings_bar_with_activity_current(env, auth):
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "data-settings-bar" in page
    bar = page[page.index("data-settings-bar"):]
    bar = bar[:bar.index("</nav>")]
    assert "<a href='/settings/activity' aria-current='page'>Activity</a>" in bar
    # The other five entries open their sections on the Settings document.
    # A bare #ai stays on this page: the fragment is not here, so the tab
    # changes the address and nothing else responds.
    assert "<a href='/settings#ai'>Your AI</a>" in bar
    assert "<a href='/settings#advanced'>Advanced</a>" in bar
    assert "<a href='#ai'>" not in bar
    assert bar.count("aria-current") == 1
    # The shell crumb and rail own navigation: no dangling back link.
    assert "Back to settings" not in page


def test_the_activity_sections_are_stamped_cards(env, auth):
    _add_and_decide(env, auth)
    audit_store.record(env.server.audit_conn, "llm.research",
                       target="https://llm.example", detail="a question")
    env.server.activity_log.record("research", "what changed in the margin?")
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    # Three stamped cards: the desk's changes, the trail, the questions.
    assert page.count("<section class='card settings-card'") == 3
    assert "id='changes'" in page and "id='trail'" in page and "id='questions'" in page
    for heading in ("Changes the desk made by itself", "The trail",
                    "Questions you asked"):
        assert f"<h2>{heading}</h2>" in page, heading
    assert "<span class='stamp'>" in page
    assert "ENTRIES</span>" in page
    assert "ASKED</span>" in page
    # The live-state stamps read the store counts, never decoration: the
    # trail stamp names the same count the summary line does.
    stamp_count = int(re.search(r">(\d+) ENTRIES<", page).group(1))
    summary_count = int(re.search(r">(\d+) entries", page).group(1))
    assert stamp_count == summary_count
    assert "1 ASKED</span>" in page


def test_the_undo_failure_renders_through_the_shared_status_line(env, auth):
    from urllib.parse import quote
    sentence = "That change is not in the ledger."
    page = env.request(
        "GET", f"/settings/activity?notice={quote(sentence)}", auth
    )[2].decode("utf-8")
    assert (
        f'<p class="page-status" role="alert" data-outcome="failure">{sentence}</p>'
        in page
    )
    # The shared line's length cap holds: a URL cannot paste a wall of text.
    wall = "x" * 400
    page = env.request(
        "GET", f"/settings/activity?notice={quote(wall)}", auth
    )[2].decode("utf-8")
    assert "x" * 300 in page
    assert "x" * 301 not in page


def test_a_form_undo_failure_redirects_to_the_alert_notice(env, auth):
    from urllib.parse import quote, urlencode
    form = urlencode({"id": "missing", "return_to": "/settings/activity"}).encode()
    headers = dict(auth)
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    status, resp_headers, _body = env.request("POST", "/api/ledger/undo",
                                              headers=headers, body=form)
    assert status == 303
    location = resp_headers["Location"]
    assert location.startswith("/settings/activity?notice=")
    status, _h, body = env.request("GET", location, auth)
    assert status == 200
    assert (
        '<p class="page-status" role="alert" data-outcome="failure">'
        in body.decode("utf-8")
    )


def test_the_filter_chips_sit_in_a_link_group(env, auth):
    audit_store.record(env.server.audit_conn, "llm.research",
                       target="https://llm.example", detail="a question")
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "<div class='settings-links'>" in page
    assert "<p class='settings-links'>" not in page
    assert "<a class='btn' href='/settings/activity'>All 1</a>" in page


# -- 038-11: the default view is quiet, searchable, and one scroller ------


def _quiet_fixture(env):
    """One decision, two registry reads and one old no-AI row."""
    audit_store.record(env.server.audit_conn, "inbox.denied",
                       target="old-card", detail="a decision")
    for number in range(2):
        audit_store.record(env.server.audit_conn, "registry.read",
                           target="registry",
                           detail=f"{number} plugins from pinned")
    audit_store.record(env.server.audit_conn, "llm.assistant",
                       status="error", detail="no AI connection is saved")


def test_the_default_view_hides_the_quiet_rows_with_a_count(env, auth):
    _quiet_fixture(env)
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    assert "<b>dismissed</b>" in page
    assert "registry.read" not in page
    assert "no AI connection is saved" not in page
    assert "3 quiet rows hidden" in page
    assert "2 registry reads and 1 old call with no AI connection" in page
    assert "show=all" in page


def test_the_show_link_brings_the_quiet_rows_back(env, auth):
    _quiet_fixture(env)
    page = env.request("GET", "/settings/activity?show=all",
                       auth)[2].decode("utf-8")
    assert "registry.read" in page
    assert "no AI connection is saved" in page
    assert "3 quiet rows hidden" not in page


def test_search_narrows_the_trail(env, auth):
    audit_store.record(env.server.audit_conn, "llm.research",
                       target="https://llm.example",
                       detail="what changed in the margin?")
    audit_store.record(env.server.audit_conn, "excel.poll",
                       detail="poll 0")
    page = env.request("GET", "/settings/activity?q=margin",
                       auth)[2].decode("utf-8")
    assert "what changed in the margin?" in page
    assert "poll 0" not in page
    assert "1 entries" in page
    assert "name='q'" in page
    assert "value='margin'" in page
    # The search is case-insensitive.
    page = env.request("GET", "/settings/activity?q=MARGIN",
                       auth)[2].decode("utf-8")
    assert "what changed in the margin?" in page
    # A search with no match says so instead of showing an empty table.
    page = env.request("GET", "/settings/activity?q=nothing-matches",
                       auth)[2].decode("utf-8")
    assert "Nothing matches" in page


def test_the_json_document_carries_the_same_window(env, auth):
    _quiet_fixture(env)
    headers = dict(auth)
    headers["Accept"] = "application/json"
    doc = json.loads(env.request("GET", "/settings/activity", headers)[2])
    assert doc["quietCount"] == 3
    assert doc["query"] == ""
    assert doc["trailCount"] == 1
    assert all(row["action"] != "registry.read" for row in doc["entries"])
    doc = json.loads(env.request(
        "GET", "/settings/activity?q=registry.read", headers)[2])
    assert doc["query"] == "registry.read"
    assert doc["quietCount"] == 0
    assert [row["action"] for row in doc["entries"]] == ["registry.read"] * 2


def test_the_trail_has_one_scroller(env, auth):
    audit_store.record(env.server.audit_conn, "inbox.denied",
                       target="old-card", detail="a decision")
    page = env.request("GET", "/settings/activity", auth)[2].decode("utf-8")
    # The page is the scroller; the tables do not carry their own.
    assert "<div class='table-scroll'>" not in page
    assert "<table class='rows'>" in page


# -- 08: the week's model usage on the audit record -------------------------


def _activity_json(env, auth, path="/settings/activity"):
    headers = dict(auth)
    headers["Accept"] = "application/json"
    return json.loads(env.request("GET", path, headers)[2])


def test_an_audit_row_keeps_the_token_counts_the_provider_reported(env):
    """The existing audit record carries the usage beside the endpoint and
    result; a call that reports none keeps NULL, never a zero."""
    audit_store.record(env.server.audit_conn, "llm.assistant",
                       target="https://llm.example",
                       usage={"input_tokens": 11, "output_tokens": 5})
    audit_store.record(env.server.audit_conn, "llm.research",
                       target="https://llm.example")
    without, with_usage = audit_store.entries(env.server.audit_conn, 2)
    assert (with_usage["input_tokens"], with_usage["output_tokens"]) == (11, 5)
    assert (without["input_tokens"], without["output_tokens"]) == (None, None)


def test_the_week_summary_counts_model_calls_and_the_tokens_reported(env, auth):
    """Seven days, this desk's own model-call rows: calls counted, tokens
    summed where the provider reported them, older rows left out and other
    kinds never counted."""
    now = time.time()
    audit_store.record(env.server.audit_conn, "llm.assistant", target="e",
                       usage={"input_tokens": 11, "output_tokens": 5},
                       clock=lambda: now - 86_400)
    audit_store.record(env.server.audit_conn, "llm.research", target="e",
                       usage={"input_tokens": 7, "output_tokens": None},
                       clock=lambda: now - 2 * 86_400)
    audit_store.record(env.server.audit_conn, "llm.assistant", target="e",
                       clock=lambda: now - 86_400)
    audit_store.record(env.server.audit_conn, "llm.assistant", target="e",
                       usage={"input_tokens": 900, "output_tokens": 900},
                       clock=lambda: now - 8 * 86_400)
    audit_store.record(env.server.audit_conn, "excel.poll",
                       clock=lambda: now - 3_600)

    doc = _activity_json(env, auth)
    assert doc["usage"] == {"calls": 3, "inputTokens": 18, "outputTokens": 5}


def test_a_week_with_no_reported_usage_draws_no_summary(env, auth):
    """A provider that sends no usage is no line, not a row of zeros."""
    audit_store.record(env.server.audit_conn, "llm.assistant", target="e")
    doc = _activity_json(env, auth)
    assert doc["usage"] is None


def test_the_ask_call_site_records_the_usage_the_provider_sent(env, auth):
    """The non-stream assistant call keeps the provider's counts on the
    same llm.assistant row Activity already shows."""
    body = json.dumps({
        "choices": [{"message": {"content": "pong"}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 4},
    }).encode("utf-8")
    stub = ScriptedEndpoint(body=body)
    try:
        env.server.llm = chat_client(stub.base_url + "/v1", "k", "m")
        status, _h, _b = env.post_json("/assistant/ask", {"question": "hi"}, auth)
        assert status == 200
    finally:
        stub.close()
    rows = [row for row in audit_store.entries(env.server.audit_conn, 50)
            if row["action"] == "llm.assistant"]
    assert rows and rows[0]["input_tokens"] == 12
    assert rows[0]["output_tokens"] == 4


def test_the_streamed_call_site_records_the_usage_the_provider_sent(env, auth):
    """The streamed assistant call keeps the terminal usage chunk's counts
    on its llm.assistant row, exactly like the blocking call."""
    stub = StreamingEndpoint(
        ["pong"], usage={"prompt_tokens": 9, "completion_tokens": 2})
    try:
        env.server.llm_stream = (
            lambda prompt, timeout=None: chat_stream(
                stub.base_url, "k", "m", prompt, timeout=timeout or 30))
        status, _h, _b = env.post_json(
            "/assistant/ask", {"question": "hi", "stream": True}, auth)
        assert status == 200
    finally:
        stub.close()
    rows = [row for row in audit_store.entries(env.server.audit_conn, 50)
            if row["action"] == "llm.assistant"]
    assert rows and rows[0]["input_tokens"] == 9
    assert rows[0]["output_tokens"] == 2


def test_the_activity_ledger_carries_a_self_heal_detail_and_diff(env, auth):
    """The self-heal row's detail, with its diff, reaches the SPA from the
    payload Activity already serves."""
    env.server.ledger.record(
        actor="agent", action="deskcheck.fixed", subject="inbox-unreadable-rows",
        why="Set aside 1 inbox row(s) this version cannot read.",
        undo_kind="inbox-rows", before=b"[]",
        detail={"finding": "inbox-unreadable-rows", "count": 1,
                "diff": {"changed": ["app/report.py"], "changedCount": 1}})
    doc = _activity_json(env, auth)
    [row] = [row for row in doc["ledger"] if row["action"] == "deskcheck.fixed"]
    assert row["detail"]["finding"] == "inbox-unreadable-rows"
    assert row["detail"]["diff"] == {"changed": ["app/report.py"],
                                     "changedCount": 1}
