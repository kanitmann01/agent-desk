"""Settings has seven sections and opens on Your AI (spec 022, ticket 022-3).

The person's complaint was that adding a model's key sat at the bottom of a
ten-thousand-pixel page among thirty-two on/off switches. Pinned here from
the outside, on the page a person reads: the section bar, the order, what
each section holds, and that every address that worked before still names
something. Nothing here reads a helper or a stylesheet.
"""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.keys import health
from nexuusbot.keys.secrets import KeychainSecrets, MemoryKeychain
from nexuusbot.llm import LlmUnavailable
from nexuusbot.server import app as server_app
from nexuusbot.server import pages, settings_view

SECTIONS = ["ai", "tools", "memory", "preferences", "advanced", "diagnostics"]
BAR = ["Your AI", "Your tools", "Memory", "Preferences", "Activity", "Advanced", "Diagnostics"]
BAR_HREFS = ["#ai", "#tools", "#memory", "#preferences", "/settings/activity", "#advanced", "#diagnostics"]
# Every anchor the page had before the sections (spec 022's anchor map).
OLD_ADDRESSES = ["connections", "jobs", "sources", "learned", "preferences", "appearance",
                 "desk", "agent", "desk-check", "registry", "machine", "record",
                 "skills", "questions", "endpoint"]


def _instant_check(base_url, api_key, extra_headers=None, timeout=None):
    """A save-time prober that answers instantly and hermetically."""
    return health.ProbeResult(health.OUTCOME_OK, "", ["mock-chat"])


@pytest.fixture()
def env():
    """A booted desk with an in-memory keychain and nothing else saved."""
    booted = server_harness.Booted(keychain=KeychainSecrets(MemoryKeychain()),
                                   connection_check=_instant_check)
    try:
        yield booted
    finally:
        booted.close()


@pytest.fixture()
def auth(env):
    return env.exchange()


def _page(env, auth) -> str:
    return env.request("GET", "/settings", auth)[2].decode("utf-8")


def _sections(page: str) -> dict:
    """Each section's markup, from its wrapper to the next one (the last
    one runs to the end of the page)."""
    starts = [match.start() for match in re.finditer(r"<div class='settings-section'", page)]
    keys = re.findall(r"data-settings-section='([a-z]+)'", page)
    bounds = starts[1:] + [len(page)]
    return {key: page[start:end] for key, start, end in zip(keys, starts, bounds)}


def _visible(markup: str) -> str:
    """The words a reader sees in a fragment: tags dropped, text unescaped."""
    import html

    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split()).lower()


def _switches(markup: str) -> list:
    """The setting keys of every on/off button in a fragment, in order."""
    return re.findall(r"data-setting='([^']+)'", markup)


def test_the_bar_offers_seven_sections_in_order(env, auth):
    page = _page(env, auth)
    bar = page[page.index("data-settings-bar"):]
    bar = bar[:bar.index("</nav>")]
    assert re.findall(r"<a href='([^']+)'>([^<]+)</a>", bar) == list(zip(BAR_HREFS, BAR))


def test_the_settings_json_carries_the_diagnostics_reads(env, auth):
    """The SPA's one document carries what the Diagnostics matrix draws."""
    status, _headers, body = env.request("GET", "/settings",
                                        {**auth, "Accept": "application/json"})
    assert status == 200
    doc = json.loads(body)
    assert "diagnostics" in doc["sections"]
    assert set(doc["sources"]) == {"connected", "total", "items"}
    assert [item["id"] for item in doc["sources"]["items"]] == [
        "excel-watch", "calendar-bridge", "research-endpoint"]
    assert set(doc["research"]) == {"enabled", "lastAnsweredTs"}
    assert "cards" in doc["plugins"]


def test_diagnostics_holds_the_desk_health_matrix(env, auth):
    """The matrix moved off Home into its own Diagnostics section."""
    diagnostics = _sections(_page(env, auth))["diagnostics"]
    assert "Desk health" in diagnostics
    assert "<table class='matrix'>" in diagnostics
    for name in ("Workbook", "Calendar", "AI"):
        assert f"scope='row' title='{name}'" in diagnostics
    assert "aria-hidden='true'" in diagnostics
    assert "sources live" in diagnostics


def test_your_ai_comes_first_and_the_key_form_precedes_every_switch(env, auth):
    page = _page(env, auth)
    assert list(_sections(page)) == SECTIONS
    # The key form is on the first screen of the first section, and no
    # on/off switch sits above it anywhere on the page.
    assert page.index("data-settings-section='ai'") < page.index("id='connection-form'")
    assert page.index("id='connection-form'") < page.index("data-setting=")
    # The page is rendered whole and the script shows one section at a time.
    assert "[data-settings-bar]" in pages.APP_JS


def test_the_add_form_asks_for_three_things_and_hides_the_rest(env, auth):
    form = _sections(_page(env, auth))["ai"]
    form = form[form.index("id='connection-form'"):form.index("</form>")]
    before, rest = form.split("<details", 1)
    inside, after = rest.split("</details>", 1)
    outer = before + after
    for shown in ("id='conn-provider'", "id='conn-key'", "id='conn-model'", "Save"):
        assert shown in outer
    for hidden in ("id='conn-base'", "id='conn-label'", "name='isDefault'", "More options"):
        assert hidden in inside and hidden not in outer


def test_four_switches_come_before_advanced_and_the_computer_check_after_it(env, auth):
    page = _page(env, auth)
    marker = page.index("id='settings-advanced'")
    before = _switches(page[:marker])
    # The three source controls and the promoted Quiet hours card are the
    # everyday switches. Memory's finer learning controls live in Advanced.
    assert len(before) <= 4
    assert before == ["mail_enabled", "mail_feeder", "calendar_feeder", "quiet_hours"]
    # The computer check is for IT and is offered from Advanced only.
    check = page.index('href="/capabilities"')
    assert marker < check
    assert "Computer check (for IT)" in page[check:check + 200]
    assert page.count('href="/capabilities"') == 1


def test_your_ai_says_what_answers_and_shows_the_model(env, auth):
    your_ai = _sections(_page(env, auth))["ai"]
    assert "No AI key is saved yet. Add one below; it takes a minute." in your_ai
    status, _h, _body = env.post_json("/api/connections", {
        "label": "OpenAI personal", "provider": "openai",
        "baseUrl": "http://127.0.0.1:9/v1", "apiKey": "sk-test-0001",
        "model": "mock-chat"}, auth)
    assert status == 201
    your_ai = _sections(_page(env, auth))["ai"]
    assert "<b>OpenAI personal</b> answers everything" in your_ai
    assert "<span class='mono'>mock-chat</span>" in your_ai
    assert "Model: mock-chat" in your_ai  # the saved row names it too
    said = _visible(your_ai)
    for absent in ("not configured", "not set", "none bound", "unbound", "not bound"):
        assert absent not in said, absent
    assert "what uses your ai" in said
    assert "use a different model for one of these" in said


def test_connection_status_and_capabilities_read_the_same_failed_call(env, auth, monkeypatch):
    cause = "The model endpoint refused the request."
    status, _h, body = env.post_json("/api/connections", {
        "label": "OpenAI personal", "provider": "openai",
        "baseUrl": "http://127.0.0.1:9/v1", "apiKey": "sk-test-0001",
        "model": "mock-chat"}, auth)
    assert status == 201

    def fail_chat(*_args, **_kwargs):
        raise LlmUnavailable(cause)

    monkeypatch.setattr(server_app, "chat", fail_chat)
    status, _h, _body = env.post_json(
        "/assistant/ask", {"question": "What changed?"}, auth)
    assert status == 200

    settings = _page(env, auth)
    row = settings[settings.index("<td><b>OpenAI personal</b>"):]
    row = row[:row.index("</tr>")]
    assert "conn-status conn-error" in row
    assert "Call failed" in row
    assert "Last call: error" in row and cause in row
    assert ">Test</button>" in row
    assert "1 model cached" in row  # the successful key test stays a separate fact

    capabilities = env.request("GET", "/capabilities", auth)[2].decode("utf-8")
    endpoint = capabilities[capabilities.index("id='card-endpoint'"):]
    endpoint = endpoint[:endpoint.index("</article>")]
    assert "Last call:" in endpoint and "error" in endpoint
    assert cause in endpoint
    assert "No model listing" not in endpoint
    assert "The last call did not succeed." in settings


def _source_editor(markup: str, source: str) -> str:
    """One source row's native disclosure, from its opener to its close."""
    marker = markup.index(f"id='editor-{source}'")
    start = markup.rfind("<details", 0, marker)
    return markup[start:markup.index("</details>", marker)]


def test_your_tools_shows_each_tools_live_state_and_one_inline_editor(env, auth):
    tools = _sections(_page(env, auth))["tools"]
    assert "No sales workbook is connected." in tools
    assert "No calendar is connected." in tools
    assert "data-pick" in tools and "Open a workbook" in tools
    # A desk without a client ID shows the one control, disabled, and says why.
    assert "<button class='btn btn-primary' type='button' disabled>Connect Outlook</button>" in tools
    assert "Not configured." in tools
    assert "Off. Nothing is read." in tools
    for source in ("workbook", "calendar", "mail"):
        editor = _source_editor(tools, source)
        assert "<details class='source-editor'" in editor
        assert "<summary class='btn btn-secondary source-editor-summary'>" in editor
        assert ">Edit<span class='source-editor-mark'" in editor
    # The old calendar edit link is now only the small documentation link.
    assert "href='/walkthrough/calendar'>Set up</a>" not in tools
    assert "href='/walkthrough/calendar'>Setup guide</a>" in tools
    # The mail digest's switch, the Outlook alerts switch under it in
    # the same card (spec 028 re-homed), then the calendar reminders
    # switch under that (spec 035).
    assert _switches(tools) == ["mail_enabled", "mail_feeder", "calendar_feeder"]


def test_workbook_editor_keeps_the_picker_and_links_to_its_inline_mapping(env, auth):
    tools = _sections(_page(env, auth))["tools"]
    editor = _source_editor(tools, "workbook")
    assert "data-pick" in editor and "Open a workbook" in editor
    assert "href='#workbook-mapping'>Data mapping</a>" in editor
    assert "id='workbook-mapping'" in editor
    assert 'action="/sources/excel-watch/mapping"' in editor
    assert 'name="sheet"' in editor
    for role in ("deal", "region", "stage", "amount", "close"):
        assert f"name='{role}'" in editor


def test_calendar_editor_posts_to_every_existing_bridge_endpoint(env, auth):
    editor = _source_editor(_sections(_page(env, auth))["tools"], "calendar")
    assert 'action="/sources/calendar-bridge/path"' in editor
    assert 'name="path"' in editor and 'id="calendar-path"' in editor
    assert 'action="/sources/calendar-bridge/upload"' in editor
    assert 'enctype="multipart/form-data"' in editor
    assert 'type="file"' in editor and (
        'accept=".ics,.json,text/calendar,application/json"' in editor)
    for action, hook in (("pick", "data-calendar-pick"),
                         ("retest", "data-calendar-retest"),
                         ("reset", "data-calendar-reset")):
        assert f'action="/sources/calendar-bridge/{action}"' in editor
        assert hook in editor
    assert 'name="return_to" value="/settings#tools"' in editor


def test_mail_folder_is_a_visible_card_and_the_editor_keeps_only_the_address(env, auth):
    tools = _sections(_page(env, auth))["tools"]
    editor = _source_editor(tools, "mail")
    assert 'action="/settings/mail/folder"' not in editor
    assert 'action="/settings/mail/address"' in editor
    assert 'name="address"' in editor and 'id="mail-self-address"' in editor
    assert 'href="/mail">Open the mail page</a>' in editor
    assert tools.count('action="/settings/mail/folder"') == 1
    folder_card = tools[tools.index("id='mail-folder-card'"):]
    folder_card = folder_card[:folder_card.index("</section>")]
    assert 'action="/settings/mail/folder"' in folder_card
    assert 'name="folder"' in folder_card and 'id="mail-folder"' in folder_card
    assert "source-editor" not in folder_card
    assert "settings-disclosure" not in tools
    assert "Mail folder and your address" not in tools


def test_the_memory_card_explains_memory_and_advanced_owns_its_fine_controls(env, auth):
    page = _page(env, auth)
    sections = _sections(page)
    memory = sections["memory"]
    assert "remembers facts about you and your work" in memory
    assert _switches(memory) == []
    assert "action='/memory/forget-all'" in memory and "Forget everything" in memory
    assert "href='/memory'" in memory
    advanced = sections["advanced"]
    for key in ("memory_auto_approve", "memory_capture_assistant",
                "memory_capture_research"):
        assert advanced.count(f"data-setting='{key}'") == 1
    # What the desk learned about you is its own card and carries no switch.
    learned = memory[memory.index("id='learned'"):]
    assert "data-setting=" not in learned


def test_preferences_holds_the_six_the_themes_and_visible_quiet_hours(env, auth):
    page = _page(env, auth)
    sections = _sections(page)
    preferences = sections["preferences"]
    assert "id='preferences'" in preferences and "id='appearance'" in preferences
    # Four are choices and two are typed (topics, minutes): six in all.
    assert preferences.count("<select id='pref-") == 4
    assert "id='pref-focusTopics'" in preferences and "id='pref-prepMinutes'" in preferences
    quiet = preferences[preferences.index("id='quiet-hours'"):]
    quiet = quiet[:quiet.index("</section>")]
    assert "Quiet hours" in quiet
    assert _switches(quiet) == ["quiet_hours"]
    assert "source-editor" not in quiet and "<details" not in quiet
    assert "data-setting='quiet_hours'" not in sections["advanced"]


@pytest.mark.parametrize("renderer", (
    settings_view._outlook_alerts_section,
    settings_view._calendar_feeder_section,
))
def test_a_failed_fetch_run_has_a_clear_alert(renderer):
    markup = renderer({}, {
        "collector": "notification-store",
        "platform": "test-os",
        "lastRunTs": 1_700_000_000.0,
        "lastResult": "error",
        "lastError": "The notification store could not be read.",
        "written": 0,
    })
    opener = markup.index("class='settings-run-alert'")
    alert = markup[opener:markup.index("</div>", opener)]
    assert "role='alert'" in markup[:markup.index(">", opener)]
    assert "Last run needs attention." in alert
    assert "result <b class='mono'>error</b>" in alert
    assert "The notification store could not be read." in alert


def test_advanced_opens_with_its_one_line_and_holds_the_rest(env, auth):
    page = _page(env, auth)
    advanced = _sections(page)["advanced"]
    assert _visible(advanced).startswith(
        "advanced the defaults are right for most people. change these only if you know why.")
    for anchor in OLD_ADDRESSES:
        assert f"id='{anchor}'" in page, anchor
    for anchor in ("desk", "agent", "desk-check", "endpoint", "registry", "machine",
                   "record", "skills", "questions"):
        assert f"id='{anchor}'" in advanced, anchor
    # The six recommendation switches are rendered once, and only here.
    for key in ("recommendations", "recommend_deadlines", "recommend_meetings",
                "recommend_horizon_days", "recommend_model_rank", "recommend_threshold"):
        assert page.count(f"data-setting='{key}'") == 1, key
        assert f"data-setting='{key}'" in advanced, key
    # The old endpoint card is down to its one remaining field.
    endpoint = advanced[advanced.index("id='endpoint'"):]
    endpoint = endpoint[:endpoint.index("</section>")]
    assert "name='presentationTimeout'" in endpoint
    assert "name='assistantTimeout'" in endpoint
    assert "id='llm-base'" not in endpoint and "id='llm-key'" not in endpoint


def test_what_a_person_reads_never_says_job_binding_or_bound(env, auth):
    said = _visible(_page(env, auth))
    for banned in ("none bound", "unbound", "not bound", " job ", "binding"):
        assert banned not in said, banned


TOGGLE_FORM = "<form method='post' action='/settings/toggle'"


def _toggle_rows(page: str) -> list:
    """Each switch row as (key, its label span markup), in page order.

    The mail digest's row sits nested inside the outer Mail row's span,
    so the row's own label is the last hinted span before its form.
    """
    parts = page.split(TOGGLE_FORM)
    keys = _switches(page)
    assert len(parts) == len(keys) + 1
    rows = []
    for key, before, form in zip(keys, parts[:-1], parts[1:]):
        assert f"name='key' value='{key}'" in form, key
        start = before.rfind("<span title=")
        label = before[start:] if start >= 0 else "(no hinted label span)"
        rows.append((key, label))
    return rows


def test_every_switch_row_explains_itself_without_script(env, auth):
    """Every toggle row (035-9): the hint rides in the label's native
    title for hover, is named for a reader by the label's aria-label,
    and a quiet mark says a hint is there. No popover, no script."""
    rows = _toggle_rows(_page(env, auth))
    assert len(rows) == 31  # the page's whole switch inventory, hinted
    for key, label in rows:
        assert "title='" in label, key
        assert "aria-label='" in label, key
        assert ("<svg class='setting-hint' aria-hidden='true' focusable='false'"
                in label), key
        assert not re.search(r">\s*i\s*<", label), key
        sentence = re.search(r"title='([^']+)'", label).group(1)
        assert re.search(rf"aria-label='[^']+\.\s*{re.escape(sentence)}'", label), key


def test_specific_rows_render_their_own_hint_sentence(env, auth):
    """A choice row and on/off rows keep the full sentence as both the
    native title and accessible name; the icon mark stays out of both."""
    page = _page(env, auth)
    sections = _sections(page)
    expected = {
        "advanced": {
            "sample_data": ("Sample data",
                            "Fills a fresh desk with labelled example content, "
                            "all tagged Sample; off removes exactly what it added."),
            "recommend_deadlines": ("Deadline recommendations",
                                    "Turns a deadline saved in memory into a waiting "
                                    "card in Decisions."),
            "learn_profile": ("Learn lines about you from your recent asks",
                              "Learns short lines about you from your recent asks; "
                              "it needs your AI on too."),
            "skills_auto_create": ("Skills: create from repeated asks",
                                   "Turns an ask you repeat into a saved skill, by itself."),
            "agent_loop_minutes": ("Check every",
                                   "Sets how often the desk runs its own pass; off "
                                   "stops the automatic checks."),
            "memory_auto_approve": ("Learn automatically",
                                    "Saves a fact as soon as the desk notices it; "
                                    "off, it waits for you in the inbox."),
        },
        "tools": {
            "mail_enabled": ("Mail digest (headers only)",
                             "Builds the mail digest from the headers of your "
                             "exported mail files."),
            "mail_feeder": ("Fetch Outlook alerts",
                            "Reads Outlook alerts from the notification store on "
                            "this computer into the mail folder."),
            "calendar_feeder": ("Read Outlook reminders",
                                "Reads Outlook reminders from the OS notification "
                                "store into a calendar file."),
        },
    }
    for section, rows in expected.items():
        for key, (label, sentence) in rows.items():
            row = dict(_toggle_rows(sections[section]))[key]
            assert ("<svg class='setting-hint' aria-hidden='true' focusable='false'"
                    in row), key
            assert f"title='{sentence}'" in row, key
            assert f"aria-label='{label}. {sentence}'" in row, key


def test_an_address_that_names_a_card_opens_the_section_that_holds_it(env, auth):
    """The script maps every id inside a section to that section, so a
    form's return_to or a saved link lands on the section, then the card."""
    page = _page(env, auth)
    sections = _sections(page)
    holders = {}
    for key, markup in sections.items():
        for element_id in re.findall(r"id='([^']+)'", markup):
            holders.setdefault(element_id, key)
    for card, section in (("connections", "ai"), ("sources", "tools"), ("learned", "memory"),
                          ("appearance", "preferences"), ("skills", "advanced")):
        assert holders[card] == section, card
    # Preferences keeps its card's id as the section's own address.
    assert "data-settings-section='preferences'>" in page
    assert "data-settings-section='ai' id='ai'>" in page


def test_an_environment_key_is_in_use_in_settings_and_never_none_saved(env, auth, monkeypatch):
    """One key state, read from one place (finding 7): the top line and the
    Your AI card both read the resolution hub. An AI set in the environment
    answers, so the card must say it is in use, never NONE SAVED."""
    monkeypatch.setenv("AGENTDESK_LLM_BASE", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("AGENTDESK_LLM_KEY", "sk-env-key")
    monkeypatch.setenv("AGENTDESK_LLM_MODEL", "env-model")
    your_ai = _sections(_page(env, auth))["ai"]
    assert "<b>The AI set on this computer</b> answers everything" in your_ai
    assert "with <span class='mono'>env-model</span>" in your_ai
    assert "NONE SAVED" not in your_ai
    assert "IN USE" in your_ai


def test_a_desk_with_no_key_at_all_still_says_none_saved(env, auth):
    """The other side of the same fact: the stamp follows the hub. With no
    saved connection and no environment AI there is nothing to claim."""
    your_ai = _sections(_page(env, auth))["ai"]
    assert "NONE SAVED" in your_ai
    assert "IN USE" not in your_ai
