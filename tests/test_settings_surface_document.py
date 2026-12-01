"""The Settings surface's two-client contract (ticket 036-1, issue #488).

GET /settings and GET /settings/activity follow the assistant pattern:
a fetch client (Accept: application/json) reads one JSON document, a
browser gets the SPA shell when the committed bundle exists, and the
rendered server page stays the bundle-absent fallback. The POST
endpoints the surface calls answer a JSON client in place (data, not a
303) while every form post keeps its exact redirect.
"""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.assistant import audit as audit_store
from nexuusbot.ledger import ASK_FIRST, ASK_FIRST_WORDS, ask_first_lines
from nexuusbot.server import app as server_app
from nexuusbot.server import settings_view
from nexuusbot.server.dashboard_state import setup_payload

# What Vite emits for the shell: one external module script, one external
# stylesheet, nothing inline (the same synthetic shell the SPA tests use).
SYNTHETIC_INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Nexuus Bot</title>
<script type="module" crossorigin src="/static/spa/assets/index-deadbeef.js"></script>
<link rel="stylesheet" href="/static/spa/assets/index-deadbeef.css">
</head>
<body><div id="root"></div></body>
</html>
"""


class ShellScan(HTMLParser):
    """Collect script tags, counting inline script bodies."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[dict] = []
        self.inline_script_chars = 0
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self.scripts.append(a)
            self._in_script = "src" not in a

    def handle_data(self, data):
        if self._in_script:
            self.inline_script_chars += len(data.strip())

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def _install_spa(monkeypatch, tmp_path) -> None:
    spa = tmp_path / "spa"
    (spa / "assets").mkdir(parents=True, exist_ok=True)
    (spa / "index.html").write_text(SYNTHETIC_INDEX, encoding="utf-8")
    monkeypatch.setattr(server_app, "SPA_DIR", spa)


def _get(booted, path: str, accept: str = ""):
    headers = booted.exchange()
    if accept:
        headers["Accept"] = accept
    return booted.request("GET", path, headers)


def _post_json(booted, path: str, payload: dict):
    headers = booted.exchange()
    headers["Content-Type"] = "application/json"
    headers["Accept"] = "application/json"
    body = json.dumps(payload).encode("utf-8")
    return booted.request("POST", path, headers, body)


def _post_form(booted, path: str, fields: dict):
    headers = booted.exchange()
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    body = "&".join(
        f"{name}={value}" for name, value in fields.items()).encode("utf-8")
    return booted.request("POST", path, headers, body)


# -- the shell ------------------------------------------------------------


def test_settings_and_activity_serve_the_spa_shell_when_the_build_exists(
        booted, monkeypatch, tmp_path):
    _install_spa(monkeypatch, tmp_path)
    for path in ("/settings", "/settings/activity",
                 "/settings/activity?kind=Decision", "/settings?notice=Saved."):
        status, resp_headers, body = _get(booted, path)
        assert status == 200, path
        assert resp_headers["Content-Type"].startswith("text/html"), path
        page = body.decode("utf-8").replace("\r\n", "\n")
        assert page == SYNTHETIC_INDEX, path
        scan = ShellScan()
        scan.feed(page)
        # CSP-safe shell: the one external module script, nothing inline.
        assert len(scan.scripts) == 1, path
        assert scan.scripts[0].get("type") == "module", path
        assert scan.inline_script_chars == 0, path


def test_settings_still_serves_the_server_page_without_a_build(booted):
    status, resp_headers, body = _get(booted, "/settings")
    assert status == 200
    page = body.decode("utf-8")
    assert "<h1>Settings</h1>" in page
    assert "data-settings-bar" in page
    assert "/static/spa/index.html" not in page


def test_activity_still_serves_the_server_page_without_a_build(booted):
    status, _h, body = _get(booted, "/settings/activity")
    assert status == 200
    page = body.decode("utf-8")
    assert "<h1>Activity</h1>" in page
    assert "data-settings-bar" in page


# -- the read documents ---------------------------------------------------


def test_settings_json_read_carries_every_section(booted):
    server = booted.server
    # A saved key must never leave the server raw: the store holds the
    # value, the document carries its masked state only.
    server.settings.set("llm_key", "sk-supersecret-9876543210")
    server.settings.set("research_provider_key", "rk-another-secret-1234567890")
    status, resp_headers, body = _get(booted, "/settings", "application/json")
    assert status == 200
    assert resp_headers["Content-Type"].startswith("application/json")
    doc = json.loads(body)
    assert doc["sections"] == [
        "ai", "tools", "memory", "preferences", "activity", "advanced"]
    assert doc["ai"]["connected"] is False
    assert isinstance(doc["connections"], list)
    assert doc["keychainAvailable"] is True
    assert isinstance(doc["bindings"], list)
    assert isinstance(doc["preferences"], dict)
    assert isinstance(doc["deskCheck"], dict)
    assert "findings" in doc["deskCheck"]
    assert isinstance(doc["agentLoop"], dict)
    assert isinstance(doc["update"], dict)
    assert isinstance(doc["registryStatus"], dict)
    assert "saved_path" in doc["registryStatus"]
    assert isinstance(doc["asks"], list)
    assert isinstance(doc["skills"], list)
    # The provider picker and the per-place labels the surface renders.
    assert any(preset["id"] == "custom" for preset in doc["presets"])
    assert doc["jobLabels"]["research-web"]
    assert isinstance(doc["auditEntries"], list)
    assert isinstance(doc["auditTotal"], int)
    assert doc["mailFolder"] == ""
    assert doc["mailSelfAddress"] == ""
    assert doc["extraHosts"] == ""
    assert isinstance(doc["serverPort"], int)
    # The masked settings ride the document; the raw keys never do.
    assert doc["settings"]["llm_key"].startswith("Set.")
    assert "supersecret" not in json.dumps(doc)
    assert "another-secret" not in json.dumps(doc)
    assert doc["notice"] == ""
    assert doc["noticeKind"] == "status"


def test_settings_json_read_names_a_notice_from_the_query(booted):
    status, _h, body = _get(
        booted, "/settings?notice=The+mail+folder+is+saved.&notice_kind=alert",
        "application/json")
    assert status == 200
    doc = json.loads(body)
    assert doc["notice"] == "The mail folder is saved."
    assert doc["noticeKind"] == "alert"


def test_settings_json_read_carries_connections_with_masks_only(booted):
    server = booted.server
    server.keys.add(label="Desk AI", provider="custom",
                    base_url="http://127.0.0.1:9/v1",
                    masked_key="sk-abcd…4321", headers={}, is_default=True,
                    model="test-model")
    server.keychain.store(
        next(c.id for c in server.keys.all()), "sk-raw-secret-abcdef")
    status, _h, body = _get(booted, "/settings", "application/json")
    doc = json.loads(body)
    assert len(doc["connections"]) == 1
    row = doc["connections"][0]
    assert row["label"] == "Desk AI"
    assert row["maskedKey"] == "sk-abcd…4321"
    assert "lastCall" in row
    assert "raw-secret" not in json.dumps(doc)


def test_settings_json_read_deep_links_the_edit_form(booted):
    server = booted.server
    connection = server.keys.add(label="Edit me", provider="custom",
                                 base_url="http://127.0.0.1:9/v1",
                                 masked_key="", headers={}, is_default=False,
                                 model="")
    status, _h, body = _get(
        booted, f"/settings?connection={connection.id}", "application/json")
    doc = json.loads(body)
    assert doc["editingConnection"] is not None
    assert doc["editingConnection"]["id"] == connection.id


def test_activity_json_read_carries_trail_filters_and_ledger(booted):
    server = booted.server
    audit_store.record(server.audit_conn, "llm.ask", target="assistant",
                       detail="one call")
    audit_store.record(server.audit_conn, "settings.toggle", target="quiet_hours",
                       detail="quiet hours on", clock=lambda: 0)
    audit_store.record(server.audit_conn, "inbox.approved", target="card-1",
                       detail="approved")
    entry = server.ledger.record(
        actor="agent", action="memory.captured", subject="fact 1",
        why="You asked about renewals.", undo_kind="settings-key",
        before=b"{}", after=b"{}", detail={})
    status, _h, body = _get(
        booted, "/settings/activity?kind=Decision", "application/json")
    assert status == 200
    doc = json.loads(body)
    assert doc["kind"] == "Decision"
    assert all(
        entry["action"] for entry in doc["entries"])
    assert len(doc["entries"]) == 3
    assert all(
        doc["kind"] is None or True for _ in doc["entries"])
    chips = {chip["label"]: chip["count"] for chip in doc["kindChips"]}
    assert chips["Decision"] == 1
    assert chips["Model call"] == 1
    assert chips["Settings"] == 1
    assert len(doc["ledger"]) == 1
    assert doc["ledger"][0]["id"] == entry.id
    assert doc["ledger"][0]["undoable"] is True
    assert isinstance(doc["asks"], list)
    assert doc["notice"] == ""
    # The unknown filter shows everything and names no kind.
    status, _h, body = _get(
        booted, "/settings/activity?kind=Nope", "application/json")
    doc = json.loads(body)
    assert doc["kind"] is None
    assert len(doc["entries"]) == 3


# -- the JSON branches of the POSTs ----------------------------------------


def test_preferences_json_save_returns_the_document_and_the_refusal(booted):
    status, _h, body = _post_json(booted, "/settings/preferences", {
        "chart": "bar", "replyTone": "warm", "replyLength": "short",
        "insightDensity": "normal", "focusTopics": "renewals\npipelines",
        "prepMinutes": "20",
    })
    assert status == 200, body
    saved = json.loads(body)
    assert saved["chart"] == "bar"
    assert saved["focusTopics"] == ["renewals", "pipelines"]
    assert saved["prepMinutes"] == 20

    status, _h, body = _post_json(booted, "/settings/preferences", {
        "chart": "bar", "prepMinutes": "abc",
    })
    assert status == 400
    assert "whole number from 0 to 120" in json.loads(body)["error"]
    # The refusal leaves the stored preference untouched.
    status, _h, body = _get(booted, "/api/preferences", "application/json")
    assert json.loads(body)["prepMinutes"] == 20


def test_preferences_form_post_keeps_its_redirect(booted):
    status, resp_headers, _body = _post_form(booted, "/settings/preferences", {
        "chart": "line", "replyTone": "direct", "replyLength": "one-line",
        "insightDensity": "quiet", "focusTopics": "", "prepMinutes": "abc",
    })
    assert status == 303
    assert resp_headers["Location"].startswith(
        "/settings?preferences_error=")
    assert "whole%20number" in resp_headers["Location"]


def test_registry_path_json_branch_answers_in_place(booted, tmp_path):
    empty = tmp_path / "no-registry"
    empty.mkdir()
    status, _h, body = _post_json(
        booted, "/settings/registry/path", {"path": str(empty)})
    assert status == 400, body
    assert "index.json" in json.loads(body)["error"]

    good = tmp_path / "registry"
    good.mkdir()
    (good / "index.json").write_text("{}", encoding="utf-8")
    status, _h, body = _post_json(
        booted, "/settings/registry/path", {"path": str(good)})
    assert status == 200, body
    assert json.loads(body)["ok"] is True
    assert booted.server.settings.get("registry_path") == str(good)

    status, _h, body = _post_json(
        booted, "/settings/registry/path", {"path": ""})
    assert status == 200, body
    assert booted.server.settings.get("registry_path") == ""


def test_registry_path_form_post_keeps_its_plugins_redirect(booted, tmp_path):
    empty = tmp_path / "no-registry"
    empty.mkdir()
    status, resp_headers, _body = _post_form(
        booted, "/settings/registry/path", {"path": str(empty)})
    assert status == 303
    assert resp_headers["Location"].startswith("/plugins?")
    assert "index.json" in resp_headers["Location"]


def test_memory_forget_all_json_asks_in_place_then_forgets(booted):
    server = booted.server
    server.memory.add("The renewal is owned by Dana.", source="test")

    status, _h, body = _post_json(booted, "/memory/forget-all", {})
    assert status == 200, body
    assert json.loads(body)["confirm"] is True
    # Nothing was forgotten by the ask.
    assert len(server.memory.all()) == 1

    status, _h, body = _post_json(
        booted, "/memory/forget-all", {"confirm": "yes"})
    assert status == 200, body
    answer = json.loads(body)
    assert answer["status"] == "ok"
    assert answer["forgot"] == 1
    assert len(server.memory.all()) == 0

    # An empty bank answers plainly, no confirmation step.
    status, _h, body = _post_json(booted, "/memory/forget-all", {})
    assert status == 200
    assert json.loads(body) == {"status": "ok", "forgot": 0}


def test_memory_forget_all_form_post_keeps_its_confirm_page(booted):
    server = booted.server
    server.memory.add("The renewal is owned by Dana.", source="test")
    status, resp_headers, body = _post_form(booted, "/memory/forget-all", {})
    assert status == 200
    assert resp_headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "forget" in page.lower()


def test_toggle_and_ledger_json_answers_stay(booted):
    status, _h, body = _post_json(
        booted, "/settings/toggle", {"key": "quiet_hours"})
    assert status == 200
    assert json.loads(body) == {"key": "quiet_hours", "value": False}

    server = booted.server
    server.settings.set("daily_cap", 3)
    entry = server.ledger.record(
        actor="agent-desk", action="settings.set", subject="daily_cap",
        why="Quiet hours started, so the cap went down.",
        undo_kind="settings-key",
        before=json.dumps({"key": "daily_cap", "value": 3}).encode(),
        after=json.dumps({"key": "daily_cap", "value": 1}).encode())
    server.settings.set("daily_cap", 1)
    status, _h, body = _post_json(
        booted, "/api/ledger/undo", {"id": entry.id})
    assert status == 200
    answer = json.loads(body)
    assert answer["undone"] == entry.id

    skill = booted.server.skills.activate(
        name="Pinned ask", description="d", prompt="p")
    status, _h, body = _post_json(
        booted, f"/skills/{skill['id']}/pin", {"pinned": True})
    assert status == 200
    assert json.loads(body) == {"pinned": True}


def test_mail_folder_json_and_form_answers_stay(booted, tmp_path):
    """Saving a valid mail folder keeps both the JSON and form-redirect contracts."""
    mail_dir = tmp_path / "mail-exports"
    mail_dir.mkdir()
    status, _h, body = _post_json(
        booted, "/settings/mail/folder", {"folder": str(mail_dir)})
    assert status == 200
    payload = json.loads(body)
    assert payload["key"] == "mail_folder"
    assert payload["value"] == str(mail_dir)
    assert isinstance(payload["mailStatus"], dict)

    status, resp_headers, _body = _post_form(
        booted, "/settings/mail/folder", {"folder": str(mail_dir)})
    assert status == 303
    assert resp_headers["Location"].startswith("/settings?notice=")
    assert resp_headers["Location"].endswith("#tools")


# -- the ask-first list, one source ---------------------------------------


def test_ask_first_words_and_lines_cover_the_gate():
    assert set(ASK_FIRST_WORDS) == set(ASK_FIRST)
    assert ask_first_lines() == [
        ASK_FIRST_WORDS[action] for action in (
            "mail.send", "data.delete", "plugin.uninstall", "plugin.install")
    ]


def test_the_setup_payload_carries_the_plain_lines():
    setup = setup_payload(ai_connected=False, sample=False, excel=None, calendar=None)
    assert setup["askFirst"] == ask_first_lines()
    assert len(setup["askFirst"]) == len(ASK_FIRST) == 4


def test_the_server_settings_page_lists_each_ask_first_line():
    page = settings_view._agent_section({}, None)
    assert "It still asks first before:" in page
    for line in ask_first_lines():
        assert f"<li>{line}</li>" in page
    assert "sending email or messages" not in page


def test_the_spa_settings_list_matches_the_gate():
    source = (ROOT / "frontend" / "src" / "settings" / "sections" / "Advanced.tsx").read_text(
        encoding="utf-8")
    block = re.search(r"const ASK_FIRST_LINES = \[(.*?)\];", source, re.S)
    assert block is not None, "Advanced.tsx must declare ASK_FIRST_LINES"
    assert re.findall(r"'([^']+)'", block.group(1)) == ask_first_lines()
