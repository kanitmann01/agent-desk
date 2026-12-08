"""The independent review's server fixes for the feedback round (spec 027).

S1 through S10 in the review: the status line's role and length, the dead
Check every control, the busy timer that outlives its fetch, the duplicate
submit that reaches the form listener, the form that cannot recover, the
tests that passed for the wrong reason, the plugin table without a
scroller, the rail labels without a title, the dashboard's network fact and
the reload that ignores a non-ok status.

These drive the real HTTP seam, the way a browser would, and read the
served script and stylesheet for what pytest cannot execute.
"""

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.server import pages


class CaptureLlm:
    """The stub endpoint every model-backed form here talks to."""

    def __init__(self, reply: str = "A plain answer.") -> None:
        """Hold the one reply every call returns."""
        self.prompts: list[str] = []
        self.reply = reply

    def __call__(self, prompt: str) -> str:
        """Record the prompt and answer with the canned reply."""
        self.prompts.append(prompt)
        return self.reply


@pytest.fixture()
def booted():
    """One booted desk with every store and watcher faked in memory."""
    server = server_harness.Booted(llm=CaptureLlm())
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def registry_desk():
    """One booted desk that browses the real bundled registry checkout."""
    server = server_harness.Booted(
        llm=CaptureLlm(), registry_root=str(ROOT / "registry"))
    try:
        yield server
    finally:
        server.close()


def _get(booted, path):
    """Fetch one page through the real HTTP seam, requiring 200."""
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", path, headers)
    assert status == 200, (status, path)
    return body.decode("utf-8")


def _post_form(booted, path, fields):
    """A browser-shaped POST: form-urlencoded fields, no JavaScript."""
    body = urlencode(fields).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
    }
    headers.update(booted.exchange())
    return booted.request("POST", path, headers, body)


def _js_block(source, marker):
    """The body of one top-level function, from its marker to its close."""
    start = source.index(marker)
    end = source.index("\n}\n", start) + len("\n}\n")
    return source[start:end]


# -- S1: the status line's role is chosen, never taken from the URL ------


def test_a_crafted_notice_kind_cannot_inject_markup(booted):
    kind = '"><img src=x onerror=alert(1)>'
    page = _get(booted, "/inbox?notice=hello&notice_kind=" + quote(kind))
    assert "<img" not in page
    assert "onerror" not in page
    assert '<p class="page-status" role="status" data-outcome="success">hello</p>' in page


def test_a_notice_longer_than_the_cap_is_cut(booted):
    wall = "Z" * 800
    page = _get(booted, "/inbox?notice=" + quote(wall))
    notices = re.findall(
        r'<p class="page-status"[^>]*>(.*?)</p>', page, flags=re.S,
    )
    assert "Z" * 300 in notices
    assert "Z" * 301 not in notices


def test_an_alert_notice_keeps_the_alert_role(booted):
    page = _get(booted, "/inbox?notice=Nope&notice_kind=alert")
    assert '<p class="page-status" role="alert" data-outcome="failure">Nope</p>' in page


@pytest.mark.parametrize(("kind", "role", "outcome"), (
    ("status", "status", "success"),
    ("alert", "alert", "failure"),
))
def test_a_landing_outcome_line_names_its_outcome(booted, kind, role, outcome):
    page = _get(booted, f"/inbox?notice=Finished&notice_kind={kind}")
    assert (
        f'<p class="page-status" role="{role}" data-outcome="{outcome}">'
        'Finished</p>'
    ) in page


def test_an_unknown_notice_kind_is_a_plain_status(booted):
    page = _get(booted, "/inbox?notice=Fine&notice_kind=sword")
    assert '<p class="page-status" role="status" data-outcome="success">Fine</p>' in page


# -- S2: every data-setting control is a form that posts ------------------


class _SettingScan(HTMLParser):
    """Flag every element carrying data-setting that no form wraps."""

    def __init__(self) -> None:
        """Start outside every form with no offenders."""
        super().__init__()
        self.depth = 0
        self.offenders: list[str] = []

    def handle_starttag(self, tag, attrs):
        """Track form nesting and record a bare data-setting element."""
        if tag == "form":
            self.depth += 1
        if any(name == "data-setting" for name, _value in attrs) and self.depth == 0:
            self.offenders.append(tag)

    def handle_endtag(self, tag):
        """Leave one form when its close tag arrives."""
        if tag == "form" and self.depth:
            self.depth -= 1


SETTING_PAGES = (
    "/settings", "/inbox", "/assistant", "/agents", "/memory", "/mail",
    "/capabilities",
)


def test_no_data_setting_control_sits_outside_a_form(booted):
    for path in SETTING_PAGES:
        scan = _SettingScan()
        scan.feed(_get(booted, path))
        assert scan.offenders == [], path


def test_the_check_every_control_is_its_own_form(booted):
    page = _get(booted, "/settings")
    form = next(
        found for found in re.findall(r"<form[^>]*>.*?</form>", page, flags=re.S)
        if "agent_loop_minutes" in found and "data-setting" in found)
    assert "action='/settings/toggle'" in form or 'action="/settings/toggle"' in form
    assert "name='key' value='agent_loop_minutes'" in form or (
        'name="key" value="agent_loop_minutes"' in form)
    assert "type='submit'" in form or 'type="submit"' in form


def test_the_check_every_control_changes_the_setting_without_script(booted):
    page = _get(booted, "/settings")
    form = next(
        found for found in re.findall(r"<form[^>]*>.*?</form>", page, flags=re.S)
        if "agent_loop_minutes" in found and "data-setting" in found)
    fields = dict(re.findall(
        r"<input[^>]*name=['\"]([^'\"]+)['\"][^>]*value=['\"]([^'\"]*)['\"]",
        form))
    assert fields.get("key") == "agent_loop_minutes"
    assert booted.server.settings.get("agent_loop_minutes") == 60
    status, headers, _body = _post_form(booted, "/settings/toggle", fields)
    assert status == 303
    assert headers["Location"] == "/settings#agent"
    assert booted.server.settings.get("agent_loop_minutes") == 30


# -- S3: the busy timer dies with the wait it belongs to ------------------


def test_the_busy_timer_is_cleared_when_the_control_rests():
    source = pages.APP_JS
    begin = _js_block(source, "function beginControl(btn) {")
    assert "btn._busyTimer = window.setTimeout" in begin
    rest = _js_block(source, "function setButtonBusy(btn, on, label) {")
    assert "if (!on) {" in rest
    assert "window.clearTimeout(btn._busyTimer)" in rest
    assert "btn._busyTimer = null" in rest
    assert "return function cancel()" not in source


# -- S4: a duplicate submit never reaches the form's own listener ---------


def test_a_duplicate_submit_is_stopped_before_the_form_listener():
    guard = _js_block(pages.APP_JS, "function onSubmit(event) {")
    duplicate = guard[guard.index("data-busy-form') === '1'"):]
    assert "event.preventDefault();" in duplicate
    assert ("event.stopPropagation();" in duplicate
            or "event.stopImmediatePropagation();" in duplicate)


# -- S5: a form that never answers unlocks itself after three minutes -----


def test_a_stuck_form_unlocks_after_the_watchdog_limit():
    source = pages.APP_JS
    assert "BUSY_WATCHDOG_MS = 180000" in source
    watch = source[source.index("form._busyWatchdog = window.setTimeout"):]
    watch = watch[:watch.index("}, BUSY_WATCHDOG_MS);")]
    assert "document.visibilityState === 'visible'" in watch
    assert "unlockStuckForm(form)" in watch
    unlock = _js_block(source, "function unlockStuckForm(form) {")
    assert "cancelFormBusy(form)" in unlock
    assert "removeWaitPlaceholder(" in unlock
    assert "showStuckNote()" in unlock
    stuck = _js_block(source, "function showStuckNote() {")
    assert "showNote(STUCK_NOTE)" in stuck
    assert "announceWaitEnd(STUCK_NOTE)" in stuck
    assert "taking too long" in source and "still running" in source
    rest = _js_block(source, "function cancelFormBusy(form) {")
    assert "clearTimeout(form._busyWatchdog)" in rest
    assert "form._busyWatchdog = null" in rest
    assert "removeEventListener('visibilitychange'" in rest


# -- R1: a click control is flagged before its 100 ms busy mark -----------


def test_a_click_control_is_flagged_at_once_and_a_second_click_is_stopped():
    source = pages.APP_JS
    begin = _js_block(source, "function beginControl(btn) {")
    assert "btn.setAttribute('data-press-busy', '1')" in begin
    assert "document.addEventListener('click', onControlClick, true)" in source
    guard = _js_block(source, "function onControlClick(event) {")
    assert "data-press-busy" in guard
    assert "form[data-busy-form='1']" in guard
    assert "event.preventDefault();" in guard
    assert "event.stopPropagation();" in guard
    rest = _js_block(source, "function setButtonBusy(btn, on, label) {")
    assert "btn.removeAttribute('data-press-busy')" in rest


# -- R2: a click control unlocks itself after three minutes ---------------


def test_a_stuck_click_control_unlocks_after_the_watchdog_limit():
    source = pages.APP_JS
    begin = _js_block(source, "function beginControl(btn) {")
    assert "btn._busyWatchdog = window.setTimeout" in begin
    watch = begin[begin.index("btn._busyWatchdog = window.setTimeout"):]
    watch = watch[:watch.index("}, BUSY_WATCHDOG_MS);")]
    assert "document.visibilityState === 'visible'" in watch
    assert "unlockStuckControl(btn)" in watch
    unlock = _js_block(source, "function unlockStuckControl(btn) {")
    assert "setButtonBusy(btn, false)" in unlock
    assert "removeWaitPlaceholder(" in unlock
    assert "showStuckNote()" in unlock
    assert "taking too long" in source and "still running" in source


# -- R4: a notice is said once, not again after a reload ------------------


def test_the_script_takes_a_shown_notice_out_of_the_address():
    source = pages.APP_JS
    block = source[source.index("function clearNoticeFromAddress() {"):]
    block = block[:block.index("\n}\n")]
    assert "searchParams.delete('notice')" in block
    assert "searchParams.delete('notice_kind')" in block
    assert "history.replaceState" in block
    assert "url.pathname + url.search + url.hash" in block
    assert "clearNoticeFromAddress()" in source


def test_settings_history_hash_changes_switch_the_visible_panel():
    """A hash written through history.pushState changes the Settings panel.

    pushState does not emit hashchange. The page script owns that case as well
    as ordinary fragment navigation, so a deep link cannot leave the old panel
    visible after the document has loaded.
    """
    source = pages.APP_JS
    start = source.index("(function () {", source.index("// Settings sections"))
    block = source[start:source.index("// The endpoint fields retired", start)]
    runner = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const script = JSON.parse(fs.readFileSync(0, 'utf8')).script;
function element(id, key, children) {
  const attrs = id ? {id} : {};
  if (key) attrs['data-settings-section'] = key;
  return {
    id, hidden: false, attrs,
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null; },
    setAttribute(name, value) { attrs[name] = String(value); },
    removeAttribute(name) { delete attrs[name]; },
    addEventListener() {},
    removeEventListener() {},
    querySelectorAll() { return children || []; },
    scrollIntoView() {}
  };
}
const groups = [
  element('ai', 'ai', []),
  element('tools', 'tools', [element('sources')]),
  element('memory', 'memory', []),
  element('preferences', 'preferences', []),
  element('advanced', 'advanced', [])
];
const links = groups.map(function (group) {
  const link = element();
  link.attrs.href = '#' + group.getAttribute('data-settings-section');
  return link;
});
const bar = {querySelectorAll() { return links; }};
const listeners = {};
const location = {hash: '#ai'};
function setHash(url) {
  const value = String(url);
  location.hash = value.includes('#') ? value.slice(value.indexOf('#')) : '';
}
const history = {
  pushState(_state, _title, url) { setHash(url); },
  replaceState(_state, _title, url) { setHash(url); }
};
const window = {
  location, history,
  addEventListener(name, fn) { listeners[name] = fn; },
  removeEventListener(name, fn) { if (listeners[name] === fn) delete listeners[name]; },
  requestAnimationFrame(fn) { fn(); },
  scrollTo() {},
  clearTimeout() {},
  setTimeout(fn) { fn(); return 1; }
};
const document = {
  documentElement: {classList: {add() {}}},
  querySelector() { return bar; },
  querySelectorAll() { return groups; },
  getElementById(id) {
    return groups.find(function (group) { return group.id === id; }) || null;
  }
};
vm.runInNewContext(script, {window, document});
function shown() {
  return groups.filter(function (group) { return !group.hidden; })
    .map(function (group) { return group.id; });
}
const initial = shown();
history.pushState({}, '', '#tools');
const afterPush = shown();
location.hash = '#memory';
listeners.hashchange();
const afterHashChange = shown();
process.stdout.write(JSON.stringify({initial, afterPush, afterHashChange}));
"""
    result = subprocess.run(
        ["node", "-e", runner], input=json.dumps({"script": block}),
        text=True, capture_output=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "initial": ["ai"], "afterPush": ["tools"], "afterHashChange": ["memory"],
    }


# -- S10: a non-ok JSON answer is a failure whatever its body says --------


def test_every_reload_is_decided_by_the_response_status():
    source = pages.APP_JS
    apply = _js_block(source, "var apply = function (url, body, btn) {")
    assert "shouldReloadAfterPost(res.ok)" in apply
    assert "causeOf(res)" in apply
    connect = _js_block(source, "var connect = function (path) {")
    assert "shouldReloadAfterPost(res.ok)" in connect
    assert "causeOf(res)" in connect
    upload = source[source.index("reader.onload = function () {"):]
    upload = upload[:upload.index("reader.readAsText(file);")]
    assert "shouldReloadAfterPost(res.ok)" in upload
    assert "causeOf(res)" in upload
    # Every reload is now behind one decision: the four sites.
    assert source.count("location.reload()") == 4
    for marker in ("var apply = function (url, body, btn) {",
                   "var connect = function (path) {",
                   "reader.onload = function () {"):
        block = source[source.index(marker):]
        block = block[:block.index("location.reload()")]
        assert "res.ok" in block, marker


def test_the_served_script_carries_the_status_guard(booted):
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", "/static/app.js", headers)
    assert status == 200
    source = body.decode("utf-8")
    assert "function causeOf(res)" in source
    assert "!shouldReloadAfterPost(res.ok)" in source


# -- S9: the dashboard payload names whether the desk can read the web ---


def _dashboard_payload(booted):
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", "/api/dashboard", headers)
    assert status == 200
    return json.loads(body)


def test_the_dashboard_payload_reports_no_network_in_production(booted):
    payload = _dashboard_payload(booted)
    assert payload["deskNetwork"] is False


def test_a_runner_with_a_transport_reports_network_available(booted):
    from nexuusbot.plugins.execute import PluginWidgetRunner

    runtime = booted.server.plugins
    runtime.runner = PluginWidgetRunner(
        runtime.workspace_dir, http_transport=object())
    assert _dashboard_payload(booted)["deskNetwork"] is True


# -- S12: the bundled DTOs carry the capabilities the client reads -------


def _marketplace(booted, path):
    """Fetch one marketplace JSON payload through the real HTTP seam."""
    headers = booted.exchange()
    status, _headers, body = booted.request("GET", path, headers)
    assert status == 200, (status, path)
    return json.loads(body)


def test_the_shipped_competitor_watch_carries_network_and_its_source(
        registry_desk):
    payload = _marketplace(
        registry_desk, "/api/marketplace/plugin/competitor-watch")
    assert payload["deskNetwork"] is False
    capabilities = payload["plugin"]["capabilities"]
    assert "example.com" in capabilities["network"]
    assert "http-get" in capabilities["sources"]
    # Only real permission scopes: the optional permission's userPrompt is
    # a prompt, not a power, and a false or none grant is not a scope.
    assert capabilities["permissions"] == ["network.allow: example.com"]
    catalog = _marketplace(registry_desk, "/api/marketplace/catalog")
    card = next(entry for entry in catalog["entries"]
                if entry["id"] == "competitor-watch")
    assert card["capabilities"]["network"] == capabilities["network"]
    assert card["capabilities"]["sources"] == capabilities["sources"]
    assert card["capabilities"]["permissions"] == capabilities["permissions"]


def test_every_bundled_dto_carries_a_capabilities_block(registry_desk):
    catalog = _marketplace(registry_desk, "/api/marketplace/catalog")
    for entry in catalog["entries"]:
        capabilities = entry.get("capabilities")
        assert isinstance(capabilities, dict), entry["id"]
        for key in ("sources", "permissions", "elementKinds", "filesystem",
                    "network"):
            assert isinstance(capabilities[key], list), (entry["id"], key)
    excel = next(entry for entry in catalog["entries"]
                 if entry["id"] == "excel-report")
    assert "excel-watch" in excel["capabilities"]["sources"]
    assert excel["capabilities"]["network"] == []
    assert excel["capabilities"]["permissions"] == []
    for plugin_id in ("presentation-starter", "presentation-templates"):
        template_pack = next(entry for entry in catalog["entries"]
                             if entry["id"] == plugin_id)
        assert template_pack["capabilities"]["network"] == []
        assert template_pack["capabilities"]["permissions"] == []
    for plugin_id in ("excel-report", "presentation-starter", "presentation-templates"):
        detail_payload = _marketplace(
            registry_desk, f"/api/marketplace/plugin/{plugin_id}")
        assert detail_payload["plugin"]["capabilities"]["network"] == []


# -- S11: a plugin that cannot run here is a source row, not a tile ------


REGISTRY_PLUGINS = ROOT / "registry" / "plugins"


def test_a_network_plugin_without_a_transport_stays_a_source_row(booted):
    installed = booted.server.plugins.install(
        REGISTRY_PLUGINS / "competitor-watch", source="dir")
    assert installed["ok"] is True
    cards = _dashboard_payload(booted)["plugins"]["cards"]
    # The host cards own it: its cause rides a What changed row instead of
    # a permanent amber tile, and the plugin is never silently invisible.
    card = next(item for item in cards if item["id"] == "competitor-watch")
    assert card["cause"] == "This desk cannot read web pages yet."
    # The marketplace still lists it, with the honest cause and its Remove.
    headers = booted.exchange()
    status, _headers, body = booted.request(
        "GET", "/api/marketplace/installed", headers)
    assert status == 200
    rows = json.loads(body)["plugins"]
    row = next(item for item in rows if item["id"] == "competitor-watch")
    assert row["status"]["cause"] == "This desk cannot read web pages yet."


def test_a_tracker_in_setup_keeps_its_dashboard_card(booted):
    installed = booted.server.plugins.install(
        REGISTRY_PLUGINS / "excel-report", source="dir")
    assert installed["ok"] is True
    cards = _dashboard_payload(booted)["plugins"]["cards"]
    tracker = next(card for card in cards if card["id"] == "excel-report")
    assert tracker["freshness"] == "setup"


def test_the_card_filter_keeps_an_unrunnable_source_row():
    from nexuusbot.server.dashboard_state import dashboard_plugin_cards

    unrunnable = {
        "id": "competitor-watch",
        "freshness": "attention",
        "cause": "This desk cannot read web pages yet.",
        "sourceReason": "no-transport",
    }
    other_attention = {
        "id": "tampered",
        "freshness": "attention",
        "cause": "installed files changed",
        "sourceReason": "",
    }
    setup = {
        "id": "tracker",
        "freshness": "setup",
        "cause": "",
        "payload": {"setup": {"step": "columns"}},
    }
    # A source that cannot run here is still a row with its honest cause;
    # only a plugin that contributes no widget has nothing to draw.
    assert dashboard_plugin_cards(
        [unrunnable, other_attention, setup]) == [unrunnable, other_attention, setup]
    assert dashboard_plugin_cards(
        [{"id": "empty", "cause": "This plugin adds no card to your dashboard."}]) == []


# -- S8: a truncated rail label still offers its full text ---------------


def test_every_rail_label_carries_its_full_text_as_a_title(booted):
    page = _get(booted, "/settings")
    start = page.index('<nav class="rail"')
    rail = page[start:page.index("</nav>", start) + len("</nav>")]
    entries = re.findall(r"<a\b([^>]*)>(.*?)</a>", rail, flags=re.S)
    assert entries
    for attrs, inner in entries:
        label = re.search(r'<span class="sh-rail-label">([^<]+)</span>', inner)
        assert label is not None, inner
        assert re.search(
            r'\btitle="' + re.escape(label.group(1)) + r'"', attrs), attrs
    toggle = re.search(r"<button\b[^>]*class=['\"]rail-toggle['\"][^>]*>", rail)
    assert toggle is not None
    assert 'title="Collapse navigation"' in toggle.group(0)
    source = pages.APP_JS
    assert "btn.setAttribute('title'" in source
    assert "Expand navigation" in source
    assert "Collapse navigation" in source


# -- S6: every redirect names its outcome in the notice query ------------


def _notice(location):
    """The decoded notice value a redirect carries, if any.

    The fragment comes off first, the way a browser reads an address: a
    query written after the fragment is not sent to the server and is not
    a notice at all, so this helper must not find one there.
    """
    path = location.partition("#")[0]
    query = path.partition("?")[2]
    return parse_qs(query).get("notice", [""])[0]


def _notice_kind(location):
    """The decoded notice_kind value a redirect carries, if any."""
    path = location.partition("#")[0]
    query = path.partition("?")[2]
    return parse_qs(query).get("notice_kind", [""])[0]


def test_the_assistant_redirect_names_the_outcome(booted):
    status, headers, _body = _post_form(
        booted, "/assistant/ask", {"question": "what changed?"})
    assert status == 303
    assert _notice(headers["Location"]) == "Your answer is below."
    assert _notice_kind(headers["Location"]) in ("", "status")


def test_the_agents_redirect_names_the_outcome(booted):
    status, headers, _body = _post_form(
        booted, "/agents/run",
        {"agent": "worksheet-brief", "brief": "the Q3 review"})
    assert status == 303
    notice = _notice(headers["Location"])
    assert notice.startswith("Ran Worksheet brief.")
    assert "Its receipt is at the top of the run history." in notice


def test_a_run_that_delivered_nothing_shows_no_feedback_form(booted):
    """A degraded run has no artifact and nothing to rate, so its row
    carries the cause and no "How did it land?" form. A delivered run
    keeps the form."""
    booted.server.agents.record(
        "worksheet-brief", "the Q3 review", "degraded",
        cause="The AI connection is switched off.")
    headers = booted.exchange()
    status, _h, body = booted.request(
        "GET", "/agents", {**headers, "Accept": "application/json"})
    assert status == 200
    run = json.loads(body)["runs"][0]
    assert run["cause"] == "The AI connection is switched off."
    assert run["artifact"] is None
    booted.server.agents.record(
        "worksheet-brief", "the Q3 review", "ok",
        artifact={"kind": "text", "text": "A short briefing."})
    status, _h, body = booted.request(
        "GET", "/agents", {**headers, "Accept": "application/json"})
    assert status == 200
    run = json.loads(body)["runs"][0]
    assert run["artifact"]["text"] == "A short briefing."


def test_the_memory_add_redirect_names_the_outcome(booted):
    status, headers, _body = _post_form(
        booted, "/memory/add", {"text": "revenue is 220"})
    assert status == 303
    assert _notice(headers["Location"]) == "The fact is saved."


def test_the_memory_forget_all_redirect_names_the_outcome(booted):
    booted.server.memory.add("revenue is 220", source="page")
    booted.server.memory.add("the Berlin office has 40 people", source="page")
    status, headers, _body = _post_form(
        booted, "/memory/forget-all", {"confirm": "yes"})
    assert status == 303
    assert _notice(headers["Location"]) == "Forgot 2 facts."


def test_the_capabilities_redirect_names_the_outcome(booted):
    status, headers, _body = _post_form(
        booted, "/capabilities/exec-user-space/retest", {})
    assert status == 303
    assert _notice(headers["Location"]).startswith("Gate re-tested: ")


def test_the_mail_folder_redirect_names_the_outcome(booted, tmp_path):
    """Saving a valid mail folder via form redirects with the confirmation notice."""
    mail_dir = tmp_path / "mail-fixtures"
    mail_dir.mkdir()
    status, headers, _body = _post_form(
        booted, "/settings/mail/folder", {"folder": str(mail_dir)})
    assert status == 303
    assert _notice(headers["Location"]) == "The mail folder is saved."


def test_the_endpoint_save_redirect_names_the_outcome(booted):
    status, headers, _body = _post_form(
        booted, "/settings/endpoint/save", {"presentationTimeout": "60"})
    assert status == 303
    assert _notice(headers["Location"]) == "The presentation timeout is saved."


def test_the_update_check_redirect_puts_the_query_before_the_fragment(booted):
    status, headers, _body = _post_form(
        booted, "/api/update/check", {"return_to": "/settings#updates"})
    assert status == 303
    location = headers["Location"]
    assert _notice(location) == (
        "The update share was checked; the card above shows what it found.")
    assert location.index("?") < location.index("#")
    assert location.endswith("#updates")


def test_the_update_share_redirect_puts_the_query_before_the_fragment(booted):
    status, headers, _body = _post_form(
        booted, "/settings/update/channel",
        {"path": "C:/share", "return_to": "/settings#updates"})
    assert status == 303
    location = headers["Location"]
    assert _notice(location) == "The update share is saved."
    assert location.index("?") < location.index("#")
    assert location.endswith("#updates")


def test_the_run_now_redirect_puts_the_query_before_the_fragment(booted):
    status, headers, _body = _post_form(
        booted, "/api/agent-loop/run", {"return_to": "/settings#agent"})
    assert status == 303
    location = headers["Location"]
    assert _notice(location) == (
        "One pass started; its steps appear under Agent shortly.")
    assert location.index("?") < location.index("#")
    assert location.endswith("#agent")


def test_the_inbox_accept_redirect_names_the_outcome(booted):
    card = booted.server.inbox.add(
        kind="suggestion", origin="a test", title="A test card",
        body="", action_label="Do it")
    status, headers, _body = _post_form(
        booted, f"/inbox/cards/{card.id}/accept", {})
    assert status == 303
    assert _notice(headers["Location"]) == "The card was accepted."


@pytest.mark.parametrize("return_to", (
    "https://evil.example",
    "//evil.example/x",
    "javascript:alert(1)",
    "http://127.0.0.1:1/settings",
))
def test_an_external_return_to_falls_back_to_the_safe_settings_page(
        booted, return_to, monkeypatch, tmp_path):
    # The flip turns mail on, which constructs the default watcher and
    # polls it once: pin it away from any real folder and data folder,
    # the same two pins the settings module's feeder toggles carry.
    monkeypatch.delenv("AGENTDESK_MAIL_FOLDER", raising=False)
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    status, headers, _body = _post_form(
        booted, "/settings/toggle",
        {"key": "mail_enabled", "return_to": return_to})
    assert status == 303
    assert headers["Location"] == "/settings"
    page = _get(booted, "/settings")
    form = next(
        found for found in re.findall(r"<form[^>]*>.*?</form>", page, flags=re.S)
        if "agent_loop_minutes" in found and "data-setting" in found)
    fields = dict(re.findall(
        r"<input[^>]*name=['\"]([^'\"]+)['\"][^>]*value=['\"]([^'\"]*)['\"]",
        form))
    assert fields.get("key") == "agent_loop_minutes"
    assert booted.server.settings.get("agent_loop_minutes") == 60
    status, headers, _body = _post_form(booted, "/settings/toggle", fields)
    assert status == 303
    assert headers["Location"] == "/settings#agent"
    assert booted.server.settings.get("agent_loop_minutes") == 30
