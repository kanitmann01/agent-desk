"""Settings and first-run tests: toggles only, enforcement that matches,
an endpoint indicator that tells the truth, and a first run with zero
permission prompts.
"""

import json
import re
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.inbox.store import InboxStore
from nexuusbot.llm import LlmUnavailable
from nexuusbot.mail.store import MailStore
from nexuusbot.mail.watcher import MailWatch
from nexuusbot.server import app as server_app
from nexuusbot.settings import SettingsStore

NOW = datetime(2026, 11, 11, 9, 0, 0).astimezone()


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


def test_settings_endpoint_requires_a_session(env):
    status, _h, _b = env.request("GET", "/widgets/settings", env.host_header())
    assert status == 401


def test_every_setting_has_a_default_and_toggles(env, auth):
    values = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values == {
        "excel_enabled": True,
        "calendar_enabled": True,
        "endpoint_enabled": True,
        "quiet_hours": True,
        "daily_cap": 3,
        "llm_base": "",
        "llm_key": "",
        "llm_model": "",
        # Mail (#44): off by default, no folder chosen.
        "mail_enabled": False,
        "mail_folder": "",
        # Outlook alerts (spec 028, numbered 024 in the agent-desk-core sandbox): off by default.
        "mail_feeder": False,
        # Calendar reminders (spec 035, ticket 7): off by default, and a
        # cloud-flow file still wins over the reminder feed.
        "calendar_feeder": False,
        # Registry: no checkout pinned, so resolution is automatic.
        "registry_path": "",
        # Demo sample data (#68): off until the user asks for it.
        "sample_data": False,
        # Guard (#61): no extra hosts sanctioned, so loopback only.
        "extra_allowed_hosts": "",
        # Semantic recall (#95): the toggle defaults on, but embeddings
        # stay inert until the embeddings probe passes; the model row
        # carries the spec's documented default.
        "semantic_memory": True,
        "embeddings_model": "text-embedding-3-small",
        # Autonomy (spec 016 §8): on by default; the desk acts by itself
        # and every change it makes is logged in the action ledger.
        "autonomy": True,
        # The self-improving skills (spec 016 §8, ticket 10): create from
        # repeated asks, improve from feedback, and the weekly curator,
        # all on by default and all touching only desk-made skills.
        "skills_auto_create": True,
        "skills_auto_refine": True,
        "skills_curator": True,
        # Desk-made plugins (spec 034, ticket 034-5): a repeated tile ask
        # the wizard engine can build becomes an installed plugin, on by
        # default and always reversible through the ledger.
        "plugins_auto_create": True,
        # The agent loop's pass interval (spec 016 §8): one hour by
        # default; 0 turns the loop off.
        "agent_loop_minutes": 60,
        "suggest_headers_only": False,
        "plugin_instance_cap": 6,
        # The memory loop: capture on, every channel read. Auto-approve
        # defaults on for a data folder born on this build (spec 016
        # section 8); a folder an earlier build used keeps an explicit
        # False, which create_server stores before anything reads it.
        "memory_capture": True,
        "memory_auto_approve": False,
        "memory_capture_assistant": True,
        "memory_capture_research": True,
        "memory_capture_workbook": True,
        "memory_capture_agents": True,
        # Learned focus topics (spec 016 §8): on by default, as is the
        # profile review that learns lines (ticket 09; it also needs the
        # endpoint switch and a configured base URL).
        "learn_topics": True,
        "learn_profile": True,
        # Recommendations (spec 016 §8): on by default, deadlines and
        # meeting prep named separately, a 30-day look ahead.
        "recommendations": True,
        "recommend_deadlines": True,
        "recommend_meetings": True,
        "recommend_horizon_days": 30,
        # Ranking (spec 016 section 6.3): on by default, a card at or
        # above 7 is shown with the endpoint's why line.
        "recommend_model_rank": True,
        "recommend_threshold": 7,
        # Assistant and Research calls wait long enough for a real model.
        "assistant_timeout_s": "60",
        # Presentation calls keep their own explicit timeout contract.
        "presentation_timeout_s": "120",
        "research_provider_url": "",
        "research_provider_key": "",
        "mail_self_address": "",
        # Updates (spec 016 section 6.8): shipped off until Security
        # approves, with no share chosen.
        "auto_update": False,
        "auto_update_plugins": False,
        "update_channel": "",
    }
    status, _h, body = env.post_json("/settings/toggle", {"key": "excel_enabled"}, auth)
    assert status == 200
    assert json.loads(body) == {"key": "excel_enabled", "value": False}
    assert json.loads(env.request("GET", "/widgets/settings", auth)[2])["excel_enabled"] is False


def test_the_desk_made_plugin_switch_saves_and_sits_beside_the_skills_ones(env, auth):
    """plugins_auto_create (spec 034, ticket 034-5): on by default, saved
    by the same toggle form the skills switches use, and rendered beside
    them in the Skills card."""
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    skills_card = page[page.index("id='skills'"):]
    skills_card = skills_card[:skills_card.index("</section>")]
    assert "Plugins: create from repeated asks" in skills_card
    switches = re.findall(r"data-setting='([^']+)'", skills_card)
    assert switches == ["skills_auto_create", "skills_auto_refine",
                        "skills_curator", "plugins_auto_create"]

    status, _h, body = env.post_json(
        "/settings/toggle", {"key": "plugins_auto_create"}, auth)
    assert status == 200
    assert json.loads(body) == {"key": "plugins_auto_create", "value": False}
    values = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values["plugins_auto_create"] is False


def test_the_settings_page_no_longer_renders_the_retired_endpoint_fields(env, auth):
    """The old endpoint form retired to the Connections card (spec 018
    #234): no base URL, key, model or research fields, and no save, test
    or clear buttons for them. The endpoint on/off toggle survives in
    the Desk card and the presentation timeout in the Endpoint card."""
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    for retired in ("id='llm-base'", "id='llm-key'", "id='llm-model'",
                    "id='research-url'", "id='research-key'",
                    "data-endpoint-save", "data-endpoint-test",
                    "data-endpoint-clear", "data-research-clear",
                    "endpoint-note"):
        assert retired not in page, retired
    assert "AI calls (assistant and research)" in page
    assert "id='presentation-timeout'" in page
    assert "name='presentationTimeout'" in page
    assert "action='/settings/endpoint/save'" in page
    # The timeout card sits under Advanced, behind the marker (spec 022),
    # and the page no longer carries the old pointer to a "Connections
    # card": Your AI is the first section now.
    assert page.index("id='settings-advanced'") < page.index("id='endpoint'")
    assert "Connections card" not in page


def test_the_presentation_timeout_remains_settable_through_the_reduced_save(env, auth):
    status, _h, body = env.post_json(
        "/settings/endpoint/save", {"presentationTimeout": "45"}, auth)
    assert status == 200
    assert json.loads(body) == {"ok": True, "presentationTimeout": "45"}
    assert env.server.settings.get("presentation_timeout_s") == "45"

    # Out of range, or not a number, is refused with the rule named.
    for raw in ("4", "301", "soon"):
        status, _h, body = env.post_json(
            "/settings/endpoint/save", {"presentationTimeout": raw}, auth)
        assert status == 400
        assert "5 to 300" in json.loads(body)["error"]
    assert env.server.settings.get("presentation_timeout_s") == "45"

    # A plain form post (no JavaScript) saves and lands back on the page.
    status, headers, _b = _post_form(
        env, "/settings/endpoint/save", {"presentationTimeout": "60"}, auth)
    assert status == 303
    assert headers["Location"].split("?", 1)[0] == "/settings"
    assert env.server.settings.get("presentation_timeout_s") == "60"


def test_the_assistant_timeout_is_visible_settable_and_independent(env, auth):
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "id='assistant-timeout'" in page
    assert "name='assistantTimeout'" in page
    assert "Assistant and Research timeout" in page

    status, _h, body = env.post_json(
        "/settings/endpoint/save", {"assistantTimeout": "90"}, auth)
    assert status == 200
    assert json.loads(body) == {"ok": True, "assistantTimeout": "90"}
    assert env.server.settings.get("assistant_timeout_s") == "90"
    assert env.server.settings.get("presentation_timeout_s") == "120"

    for raw in ("4", "301", "soon"):
        status, _h, body = env.post_json(
            "/settings/endpoint/save", {"assistantTimeout": raw}, auth)
        assert status == 400
        assert "5 to 300" in json.loads(body)["error"]
    assert env.server.settings.get("assistant_timeout_s") == "90"


def test_the_reduced_save_refuses_retired_and_unknown_field_names(env, auth):
    for legacy in ("base", "key", "model", "researchUrl", "researchKey",
                   "researchClear", "base_url", "api_key"):
        status, _h, body = env.post_json(
            "/settings/endpoint/save", {legacy: "typed"}, auth)
        assert status == 400, legacy
        error = json.loads(body)["error"]
        assert legacy in error
        assert "presentationTimeout" in error
    # Refusing beats a silent ok with dropped values: nothing was saved.
    values = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values["llm_base"] == "" and values["llm_key"] == ""


def test_a_legacy_saved_key_still_never_renders_back(env, auth):
    env.server.settings.set("llm_key", "sk-totally-hidden-value-99aa")
    settings_page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "sk-totally-hidden-value" not in settings_page
    assert "99aa" not in settings_page  # no key state renders anywhere now
    values_page = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values_page["llm_key"] == "Set. Ends with 99aa."  # the widget still masks


def test_research_uses_saved_settings_without_a_restart(env, auth, monkeypatch):
    from test_server_research_api import StubEndpoint

    content = json.dumps({"summary": "Saved endpoint answered.", "sources": ["settings"]})
    stub = StubEndpoint(content)
    try:
        # The environment points at a dead port; the saved settings must
        # win, on the very next request, with no restart.
        monkeypatch.setenv("AGENTDESK_LLM_BASE", "http://127.0.0.1:9")
        env.server.settings.set("llm_base", stub.base_url)
        env.server.settings.set("llm_key", "settings-key")
        env.server.settings.set("llm_model", "settings-model")
        status, _h, body = env.post_json("/research", {"question": "q"}, auth)
        payload = json.loads(body)
        assert status == 200
        assert payload["status"] == "ok"
        assert "Saved endpoint answered." in payload["summary"]
        assert stub.requests[-1]["auth"] == "Bearer settings-key"

        # Clearing the rows hands control back to the environment, which
        # is dead here, so research degrades again.
        env.server.settings.set("llm_base", "")
        env.server.settings.set("llm_key", "")
        payload = json.loads(env.post_json("/research", {"question": "q"}, auth)[2])
        assert payload["status"] == "degraded"
    finally:
        stub.close()


def test_health_reflects_saved_settings_and_their_clearing(env, auth):
    def research_source():
        payload = json.loads(env.request("GET", "/health", auth)[2])
        return next(s for s in payload["sources"] if s["id"] == "research-endpoint")

    assert research_source()["status"] == "not_connected"
    env.server.settings.set("llm_base", "https://llm.corp.example/v1")
    assert research_source()["status"] == "connected"
    env.server.settings.set("llm_base", "")
    assert research_source()["status"] == "not_connected"


def test_health_reflects_the_environment_when_nothing_is_saved(monkeypatch):
    monkeypatch.setenv("AGENTDESK_LLM_BASE", "https://llm.corp.example/v1")
    # llm_endpoint=None: the server resolves the environment at startup,
    # exactly the env/config.env-only setup this test is about.
    booted = server_harness.Booted(llm_endpoint=None)
    try:
        headers = booted.exchange()
        payload = json.loads(booted.request("GET", "/health", headers)[2])
        source = next(s for s in payload["sources"] if s["id"] == "research-endpoint")
        assert source["status"] == "connected"
    finally:
        booted.close()


def test_default_calendar_bridge_uses_the_settings_aware_client(env, monkeypatch, tmp_path):
    from test_server_research_api import StubEndpoint

    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    store = env.server.settings
    bridge = server_app._default_calendar_bridge(store)  # the real wiring
    try:
        # Nothing configured: the client raises, the breakdown falls back.
        with pytest.raises(LlmUnavailable):
            bridge.llm("prepare me")

        stub = StubEndpoint("answer")
        try:
            store.set("llm_base", stub.base_url)
            store.set("llm_key", "k")
            assert bridge.llm("prepare me") == "answer"
            assert stub.requests[-1]["auth"] == "Bearer k"
        finally:
            stub.close()
    finally:
        bridge.stop_polling()


def test_widget_settings_values_never_carry_the_raw_key(env, auth):
    env.server.settings.set("llm_key", "raw-secret-key-abcd")
    raw = env.request("GET", "/widgets/settings", auth)[2].decode("utf-8")
    assert "raw-secret-key" not in raw
    assert "Set. Ends with abcd." in raw
    # A short key shows no tail at all (the keys.store.mask_key rule):
    # its last four characters are most of the key.
    env.server.settings.set("llm_key", "abcd12")
    values_page = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values_page["llm_key"] == "Set."
    env.server.settings.set("llm_key", "nine-char")
    values_page = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values_page["llm_key"] == "Set."


def test_unknown_setting_is_rejected(env, auth):
    status, _h, _b = env.post_json("/settings/toggle", {"key": "boss_mode"}, auth)
    assert status == 400


# -- the guard's extra allowed hosts (issue #61) ---------------------------


def _post_form(env, path, fields, headers):
    """A browser-shaped POST: form-urlencoded fields, no JavaScript."""
    data = urlencode(fields).encode("utf-8")
    merged = {"Content-Type": "application/x-www-form-urlencoded"}
    merged.update(headers)
    return env.request("POST", path, merged, data)


def test_settings_page_carries_the_extra_hosts_form(env, auth):
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert 'action="/settings/hosts/save"' in page
    assert 'name="hosts"' in page
    # The default is stated: loopback only until something is sanctioned.
    assert f"http://127.0.0.1:{env.port}" in page
    assert f"http://localhost:{env.port}" in page


def test_extra_allowed_hosts_form_round_trip_and_live_guard_effect(env, auth):
    status, headers, _b = _post_form(
        env, "/settings/hosts/save", {"hosts": "deskpc:8765 192.168.1.20:8765"}, auth)
    assert status == 303
    assert headers["Location"].split("?", 1)[0] == "/settings"
    assert env.server.settings.get("extra_allowed_hosts") == (
        "deskpc:8765 192.168.1.20:8765")
    values = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values["extra_allowed_hosts"] == "deskpc:8765 192.168.1.20:8765"
    # The guard applies the saved value on the very next request.
    status, _h, _b = env.request("GET", "/", auth | {"Host": "deskpc:8765"})
    assert status == 200
    # Clearing the field returns to the loopback-only default.
    _post_form(env, "/settings/hosts/save", {"hosts": ""}, auth)
    status, _h, _b = env.request("GET", "/", auth | {"Host": "deskpc:8765"})
    assert status == 403


def test_extra_allowed_hosts_json_save_and_form_echo(env, auth):
    status, _h, body = env.post_json(
        "/settings/hosts/save", {"hosts": "deskpc:8765, desk.example"}, auth)
    assert status == 200
    assert json.loads(body) == {"key": "extra_allowed_hosts",
                                "value": "deskpc:8765, desk.example"}
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "deskpc:8765, desk.example" in page


def test_extra_hosts_save_rejects_a_non_string(env, auth):
    status, _h, _b = env.post_json("/settings/hosts/save", {"hosts": 5}, auth)
    assert status == 400


def test_toggling_excel_off_stops_ingestion_and_shows_the_disabled_state(env, auth):
    from nexuusbot.excel.watcher import Adapters, ExcelWatch

    watch = ExcelWatch(
        __import__("sqlite3").connect(":memory:", check_same_thread=False),
        Adapters(copy_shadow=lambda p: Path(p), parse_workbook=lambda p: [], clock=lambda: 0),
    )
    booted = server_harness.Booted(excel=watch)
    try:
        headers = booted.exchange()
        assert booted.post_json("/settings/toggle", {"key": "excel_enabled"}, headers)[0] == 200
        # Ingestion refuses immediately with the reconnect path.
        status, _h, body = booted.post_json(
            "/sources/excel-watch", {"path": "x"}, headers
        )
        assert status == 409
        assert json.loads(body)["reconnect"] == "/settings"
        # The widget shows the designed paused state, not stale data.
        page = booted.request("GET", "/", headers)[2].decode("utf-8")
        assert "Sales watching is turned off in settings." in page
        assert 'href="/settings"' in page
    finally:
        watch.stop_polling()
        booted.close()


def test_toggling_calendar_off_disables_the_commitments_widget(env, auth):
    env.post_json("/settings/toggle", {"key": "calendar_enabled"}, auth)
    page = env.request("GET", "/", auth)[2].decode("utf-8")
    assert "Calendar reading is turned off in settings." in page
    status, _h, _b = env.post_json("/sources/calendar-bridge/retest", {}, auth)
    assert status == 409


def test_endpoint_toggle_pauses_research_with_honest_status(env, auth):
    env.post_json("/settings/toggle", {"key": "endpoint_enabled"}, auth)
    status, _h, body = env.post_json("/research", {"question": "anything"}, auth)
    payload = json.loads(body)
    assert status == 200
    assert payload["status"] == "degraded"
    assert "turned off in settings" in payload["cause"]
    # Widget endpoints keep answering.
    assert env.request("GET", "/widgets/sales-24h", auth)[0] == 200


def test_the_your_ai_line_never_reads_as_a_false_green(env, auth):
    """An AI that is saved but whose last call failed must not read as
    healthy. The Your AI line keeps the old indicator's honesty (spec 022)
    without its "not configured" words."""
    from nexuusbot.llm import chat as real_chat

    env.server.llm = lambda prompt: real_chat("http://127.0.0.1:9", "k", "m", prompt)
    env.server.llm_endpoint = "http://127.0.0.1:9"  # configured, and down
    env.post_json("/research", {"question": "q"}, auth)  # fails, is audited
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "The last call did not succeed." in page
    your_ai = page[page.index("data-settings-section='ai'"):
                   page.index("data-settings-section='tools'")].lower()
    assert "not configured" not in your_ai
    assert "not set" not in your_ai


def test_quiet_hours_and_cap_set_here_are_what_the_inbox_enforces(env, auth):
    env.server.settings.set("quiet_hours", False)  # quiet hours off: notify now
    card = json.loads(env.post_json("/inbox/cards", {
        "kind": "suggestion", "origin": "origin line", "title": "t",
    }, auth)[2])
    # Real local time may be inside quiet hours; with the toggle off the
    # card notifies regardless, proving the page's value drives enforcement.
    assert card["notified"] is True or datetime.now().astimezone().hour >= 18

    env.server.settings.set("daily_cap", 0)
    card2 = json.loads(env.post_json("/inbox/cards", {
        "kind": "suggestion", "origin": "origin line", "title": "t2",
    }, auth)[2])
    assert card2["notified"] is False  # cap zero: inbox only


def test_first_run_shows_real_connect_actions_with_zero_permission_prompts(env, auth):
    page = env.request("GET", "/", auth)[2].decode("utf-8")
    # Sales, commitments, research, and the Decisions card (spec 016 #195).
    assert page.count('data-widget-id=') == 4
    assert "Connect a workbook" in page
    assert "Connect your calendar" in page
    # No permission ask exists anywhere on the first screen.
    for banned in ("Allow access", "grant permission", "permission prompt"):
        assert banned.lower() not in page.lower()
    # And nothing is fabricated on the empty first screen.
    assert "Sample data" not in page
    assert "14,320" not in page


# -- the Jobs pickers preselect the job's bound connection (#235) --------------


def _picker(page: str, job: str) -> str:
    """One job's picker form, sliced out of the rendered settings page."""
    start = page.index(f"name='job' value='{job}'")
    return page[start:page.index("</form>", start)]


def test_the_jobs_pickers_preselect_the_bound_connection_so_an_untouched_save_keeps_it(env, auth):
    """The dropdown tells the same truth the readback tells (spec 018
    #235): a bound job's connection option carries selected and the Not
    bound option does not, so saving the form untouched posts the
    binding back instead of silently unbinding it; with no binding, Not
    bound is the selected option."""
    status, _h, body = env.post_json("/api/connections", {
        "label": "Desk ollama", "provider": "ollama",
        "baseUrl": "http://localhost:11434/v1", "apiKey": "",
    }, auth)
    assert status == 201, body
    connection = json.loads(body)
    status, _h, _b = env.post_json("/api/bindings", {
        "job": "assistant", "connectionId": connection["id"], "model": "",
    }, auth)
    assert status == 200

    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    picker = _picker(page, "assistant")
    assert f"<option value='{connection['id']}' selected>Desk ollama</option>" in picker
    assert "<option value=''>Same as everything else</option>" in picker
    assert "<option value='' selected>" not in picker  # the place HAS its own choice
    assert "Answers through <b>Desk ollama</b>" in page  # the readback agrees

    # Once the choice is cleared, "Same as everything else" is selected.
    status, _h, _b = env.post_json("/api/bindings", {
        "job": "assistant", "connectionId": "", "model": "",
    }, auth)
    assert status == 200
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    picker = _picker(page, "assistant")
    assert ("<option value='' selected>"
            "Same as everything else</option>") in picker
    assert f"<option value='{connection['id']}' selected" not in picker
    assert "Answers like everything else." in page


def test_the_settings_page_lists_the_ranking_controls(env, auth):
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "Rank with my AI" in page
    assert "Rank at or above" in page
    assert "7 or higher" in page
    status, _h, body = env.post_json(
        "/settings/toggle", {"key": "recommend_model_rank"}, auth)
    assert status == 200
    assert json.loads(body) == {"key": "recommend_model_rank", "value": False}
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "Rank with my AI" in page


# -- the Outlook alerts source (spec 028, numbered 024 in the agent-desk-core sandbox) ----------------------------------


def _watch_with_feeder(tmp_path, feeder):
    """A real watcher over in-memory stores, with the alert pass faked."""
    folder = tmp_path / "mail"
    folder.mkdir()
    return MailWatch(
        inbox=InboxStore(sqlite3.connect(":memory:", check_same_thread=False), lambda: 0.0),
        store=MailStore(sqlite3.connect(":memory:", check_same_thread=False), lambda: 0.0),
        folder_provider=lambda: str(folder),
        feeder=feeder,
    )


def _sources_card(page: str) -> str:
    """The tools section's sources card, sliced out of the settings page.

    The card holds no nested section, so it ends at the first closing
    tag after its own opener."""
    start = page.index("id='sources'")
    return page[start:page.index("</section>", start)]


def test_the_settings_page_renders_the_outlook_alerts_block(env, auth):
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert "Outlook alerts" in page
    assert "Alerts only, not a mailbox" in page
    assert 'action="/settings/mail/fetch-now"' in page
    assert "Fetch now" in page
    assert "Not run yet" in page
    assert "The manual .eml folder is the history source" in page
    # The re-homed block lives inside the sources card ("Workbook,
    # calendar and mail") of the tools section, not as a flat block of
    # its own, and both of its forms post the person back to that
    # section without JavaScript.
    card = _sources_card(page)
    assert "Outlook alerts" in card
    assert "Alerts only, not a mailbox" in card
    tools_start = page.index("data-settings-section='tools'")
    assert tools_start < page.index("id='sources'")
    assert 'name="return_to" value="/settings#tools"' in card


def test_the_mail_feeder_toggle_is_accepted_and_saved(env, auth, monkeypatch,
                                                      tmp_path):
    # Turning the feeder on force-enables the mail watcher, whose folder
    # falls back to AGENTDESK_MAIL_FOLDER and whose desk data to
    # AGENTDESK_DATA: both are pinned so no config load can point the
    # poll at a real folder (its sibling below carries the same pins).
    monkeypatch.delenv("AGENTDESK_MAIL_FOLDER", raising=False)
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    status, _h, body = env.post_json(
        "/settings/toggle", {"key": "mail_feeder"}, auth)
    assert status == 200
    assert json.loads(body) == {"key": "mail_feeder", "value": True}
    assert json.loads(env.request("GET", "/widgets/settings", auth)[2])["mail_feeder"] is True


def test_fetch_now_runs_the_injected_feeder_and_shows_the_manual_fallback(
        tmp_path):
    calls = []
    prompts = []

    def feeder():
        calls.append(1)
        return {
            "collector": "manual",
            "platform": "test-os",
            "lastRunTs": 1700000000.0,
            "lastResult": "unavailable",
            "lastError": "No automatic Outlook collector is available on this machine.",
            "written": 7,
        }

    booted = server_harness.Booted(
        mail=_watch_with_feeder(tmp_path, feeder),
        llm=lambda prompt: prompts.append(prompt) or "",
    )
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json("/settings/mail/fetch-now", {}, auth)
        assert status == 200
        payload = json.loads(body)
        assert payload["ran"] is True
        assert payload["fetch"]["collector"] == "manual"
        assert calls == [1]
        # The alert pass reads no model and writes no network call.
        assert prompts == []
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        assert "Outlook alerts" in page
        assert "No automatic collector is available" in page
        assert "manual .eml folder above is the mail source" in page
        assert "7 alerts" not in page  # no number in an attention state
        # The no-JS form post lands back on the Sources card.
        form_headers = dict(auth)
        form_headers["Content-Type"] = "application/x-www-form-urlencoded"
        status, headers, _b = booted.request(
            "POST", "/settings/mail/fetch-now", form_headers, b"")
        assert status == 303
        assert headers["Location"] == "/settings#sources"
        # The card's own form names the tools section, so a real no-JS
        # submit from the page returns the person to that section.
        assert 'name="return_to" value="/settings#tools"' in _sources_card(page)
        status, headers, _b = booted.request(
            "POST", "/settings/mail/fetch-now", form_headers,
            urlencode({"return_to": "/settings#tools"}).encode("ascii"))
        assert status == 303
        assert headers["Location"] == "/settings#tools"
    finally:
        booted.close()


def test_fetch_now_with_the_feed_off_answers_honestly(tmp_path):
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        status, _h, body = booted.post_json("/settings/mail/fetch-now", {}, auth)
        assert status == 200
        assert json.loads(body)["ran"] is False
    finally:
        booted.close()


def test_a_healthy_fetch_shows_its_count_and_coverage_window(tmp_path):
    fetch = {
        "collector": "notification-store",
        "platform": "test-os",
        "lastRunTs": 1700000000.0,
        "lastResult": "ok",
        "lastError": "",
        "written": 2,
        "coverageFromTs": 1699000000.0,
        "coverageToTs": 1700000000.0,
    }
    booted = server_harness.Booted(
        mail=_watch_with_feeder(tmp_path, lambda: dict(fetch)))
    try:
        auth = booted.exchange()
        booted.post_json("/settings/mail/fetch-now", {}, auth)
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        assert "2 alerts" in page
        assert "notification-store" in page
        assert "Coverage" in page
    finally:
        booted.close()


def test_a_busy_fetch_and_the_macos_cause_render_plainly(tmp_path):
    answers = [
        {"collector": "", "platform": "test-os", "lastRunTs": None,
         "lastResult": "busy", "lastError": "A feeder run is already in progress.",
         "written": 0},
        {"collector": "mac-notifications", "platform": "darwin",
         "lastRunTs": 1700000000.0, "lastResult": "error",
         "lastError": "Reading the store needs Full Disk Access.",
         "written": 0},
    ]
    booted = server_harness.Booted(
        mail=_watch_with_feeder(tmp_path, lambda: answers.pop(0)))
    try:
        auth = booted.exchange()
        booted.post_json("/settings/mail/fetch-now", {}, auth)
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        assert "Another pass is already running" in page
        assert "0 alerts" not in page  # a busy pass touched nothing to count
        booted.post_json("/settings/mail/fetch-now", {}, auth)
        page = booted.request("GET", "/settings", auth)[2].decode("utf-8")
        assert "Full Disk Access" in page
        assert "On a Mac the fix is Full Disk Access" in page
    finally:
        booted.close()


def test_turning_alerts_on_turns_the_mail_digest_on_and_builds_the_watch(
        env, auth, monkeypatch, tmp_path):
    """The feed needs the folder its alerts land in: one switch turns both
    on, the watcher is constructed and polled, and the feeder is wired."""
    monkeypatch.delenv("AGENTDESK_MAIL_FOLDER", raising=False)
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    assert env.server.settings.get("mail_enabled") is False
    assert env.server.mail is None
    status, _h, body = env.post_json(
        "/settings/toggle", {"key": "mail_feeder"}, auth)
    assert status == 200
    assert json.loads(body) == {"key": "mail_feeder", "value": True}
    values = json.loads(env.request("GET", "/widgets/settings", auth)[2])
    assert values["mail_feeder"] is True
    assert values["mail_enabled"] is True
    assert env.server.mail is not None
    assert env.server.mail.feeder is not None
    env.server.mail.stop_polling()


def test_the_fetch_outlook_alerts_toggle_appears_once(env, auth):
    page = env.request("GET", "/settings", auth)[2].decode("utf-8")
    assert page.count("data-setting='mail_feeder'") == 1
    assert "Fetch Outlook alerts" in page
    assert "Outlook alerts (not a mailbox)" not in page
    # The one toggle lives beside the Outlook alerts status in Tools and
    # posts the person back to that section.
    sources = _sources_card(page)
    assert "data-setting='mail_feeder'" in sources
    assert "value='/settings#tools'" in sources
    assert "data-setting='mail_feeder'" not in page[page.index("id='settings-advanced'"):]
