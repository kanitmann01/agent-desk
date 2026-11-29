"""The demo readiness tool boots, walks and reports (spec 022, ticket 022-6).

The tool is the spec's measure of "done", so its own contract is pinned
here: it runs hermetically, prints one line per check and the metric
line, exits by the count, and leaves nothing behind (no changed
environment variable, no temporary folder). Which checks pass belongs to
the product; nothing here requires any of them to, so this test is green
on a checkout where the product does not yet have the behaviour.

    tests/browser/demo_readiness.py
"""

import importlib.util
import json
import os
import sys
import tempfile
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tests" / "browser" / "demo_readiness.py"


@pytest.fixture(scope="module")
def readiness():
    """The tool as a module, by path (tools is not a package)."""
    spec = importlib.util.spec_from_file_location("demo_readiness_under_test", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _BootStopped(Exception):
    """Stop the tool immediately after its factory call."""


class _GateResult:
    def __init__(self, key, number, title, status, evidence=(), note=""):
        self.key = key
        self.number = number
        self.title = title
        self.status = status
        self.evidence = tuple(evidence)
        self.note = note


class _ServerFactory:
    def __init__(self):
        self.create_calls = []

    def create_server(self, **kwargs):
        self.create_calls.append(kwargs)
        raise _BootStopped


def _install_fake_host(monkeypatch, factory):
    """Close every import the boot uses, so no production runner can execute."""
    host = types.ModuleType("nexuusbot")
    host.__path__ = []
    server_package = types.ModuleType("nexuusbot.server")
    server_package.__path__ = []
    server_app = types.ModuleType("nexuusbot.server.app")
    server_app.create_server = factory.create_server
    server_package.app = server_app
    keys_package = types.ModuleType("nexuusbot.keys")
    keys_package.__path__ = []
    secrets = types.ModuleType("nexuusbot.keys.secrets")

    class KeychainSecrets:
        def __init__(self, backend):
            self.backend = backend

    secrets.KeychainSecrets = KeychainSecrets
    probe_package = types.ModuleType("nexuusbot.probe")
    probe_package.__path__ = []
    core = types.ModuleType("nexuusbot.probe.core")
    core.GateResult = _GateResult
    core.UNKNOWN = "UNKNOWN"
    capabilities = types.ModuleType("nexuusbot.capabilities")
    capabilities.GATES = (
        ("exec-user-space", 1, "User-space execution"),
        ("uv-tls-bootstrap", 2, "uv bootstrap under corporate TLS"),
        ("power-automate-flows", 3, "Power Automate personal cloud flows"),
        ("onedrive-sync", 4, "OneDrive sync root"),
        ("edr-identity", 5, "EDR / AV identity"),
        ("embeddings", 6, "Endpoint embeddings"),
    )
    for module in (host, server_package, server_app, keys_package, secrets,
                   probe_package, core, capabilities):
        monkeypatch.setitem(sys.modules, module.__name__, module)


def test_desk_boot_passes_every_inert_gate_runner(
        readiness, tmp_path, monkeypatch):
    """The readiness constructor injects UNKNOWN runners and starts no desk."""
    factory = _ServerFactory()
    _install_fake_host(monkeypatch, factory)
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "before"))
    with pytest.raises(_BootStopped):
        readiness.Desk(tmp_path / "data", tmp_path / "keychain.json", 0)
    assert len(factory.create_calls) == 1
    runners = factory.create_calls[0].get("gate_runners")
    assert runners is not None
    assert set(runners) == {key for key, _number, _title in
                            sys.modules["nexuusbot.capabilities"].GATES}
    assert {runner().status for runner in runners.values()} == {"UNKNOWN"}


def _leftovers() -> list[str]:
    """This process's walk folders still present in the temp directory.

    The system temp folder is shared by every checkout on the machine, so
    the walk's folder carries the process id and this check reads only
    the folders this process could have made. The walk's contract is
    that it adds none.
    """
    prefix = f"agentdesk-ready-{os.getpid()}-"
    return sorted(name for name in os.listdir(tempfile.gettempdir())
                  if name.startswith(prefix))


def test_the_walk_reports_every_check_and_the_metric(readiness, capsys):
    before = {name: os.environ.get(name)
              for name in ("AGENTDESK_DATA",) + readiness.PINNED_EMPTY}
    folders = set(_leftovers())

    code = readiness.main()

    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    verdicts = [line for line in lines if line.startswith(("PASS R", "FAIL R"))]
    # A new check is a new number (spec 022's frozen-list rule); 24 and
    # 25 belong to the sibling slices, so the walk's numbers jump there.
    assert [int(line[6:8]) for line in verdicts] == list(readiness.CHECK_NUMBERS)
    assert len(verdicts) == readiness.CHECK_COUNT
    assert readiness.CHECK_NUMBERS[-1] == 30
    assert all(line.startswith(("PASS R", "FAIL R")) for line in verdicts)
    passed = sum(line.startswith("PASS") for line in verdicts)
    assert lines[-1] == f"METRIC ready={passed}"
    assert code == (0 if passed == readiness.CHECK_COUNT else 1)
    # Nothing the walk touched outlives it. A folder another run removed
    # while this walk was running is not the walk's leftover.
    assert {name: os.environ.get(name) for name in before} == before
    remaining = set(_leftovers())
    assert remaining <= folders, f"the walk left {sorted(remaining - folders)}"


def test_r30_builds_and_inspects_every_shipped_template(readiness, capsys):
    """The check drives the real deck tools for all three shipped packs."""
    ok, detail = readiness._template_decks_pass()
    assert ok, detail
    for template_id in ("executive", "working", "minimal"):
        assert template_id in detail, detail
    report = readiness.Report()
    report.run(30, "each presentation template builds a sound deck",
               lambda: (ok, detail))
    assert report.passed == 1
    assert "PASS R30" in capsys.readouterr().out


def test_the_mock_endpoint_lists_models_and_remembers_what_it_was_sent(readiness):
    mock = readiness._load_mock()
    assert "mock-chat" in mock.MODELS
    reply = mock.reply_for(
        "You turn a conversation snippet into a few durable memory facts.\n\ncontent:\n"
        "You: Remember this: The Acme renewal is due December 15\nAssistant: Noted.")
    assert "The Acme renewal is due December 15" in reply
    quiet = mock.reply_for(
        "You turn a conversation snippet into a few durable memory facts.\n\ncontent:\n"
        "You: What changed?\nAssistant: Nothing.")
    assert '"facts": []' in quiet
    # The engine turn gets two calls the boundary's vocabulary knows, so
    # the side-car smoke proves the action path and not only the stream.
    engine = json.loads(mock.reply_for(
        "You act for a small business desk.\n\nThe desk's context:\n{}"))
    assert [call["tool"] for call in engine] == ["desk_names", "add_card"]


class _FakeDesk:
    """The two HTTP reads and one undo post the R28/R29 halves make."""

    def __init__(self, *, dashboard=None, ledger=None, audit=None) -> None:
        """Hold the canned payloads and record the undo posts."""
        self.dashboard = dashboard or {}
        self.ledger = list(ledger or [])
        self.audit = list(audit or [])
        self.posts = []

    def get_json(self, path):
        """One canned answer by path."""
        if path == "/api/dashboard":
            return self.dashboard
        if path.startswith("/api/ledger"):
            return {"entries": list(self.ledger)}
        if path == "/audit/tail":
            return {"entries": list(self.audit)}
        return {}

    def post_json(self, path, payload=None):
        """Undo marks the entry undone; anything else is a 404."""
        self.posts.append((path, payload))
        if path == "/api/ledger/undo":
            target = (payload or {}).get("id")
            for row in self.ledger:
                if row["id"] == target:
                    row["undoneBy"] = "undo-entry"
            return 200, {}, b"{}"
        return 404, {}, b"{}"


def _engine_row(*, backend: str, ok: bool = True, actions: int = 0,
                acted: int = 0, refused: int = 0, note: str = "") -> dict:
    """One engine step row in the shape the loop writes it."""
    return {"name": "engine", "ok": ok, "ms": 1,
            "note": note or f"backend {backend}",
            "detail": {"backend": backend, "ok": ok, "actions": actions,
                       "acted": acted, "refused": refused,
                       "note": note}}


def test_r28_zero_cards_fail_when_the_connect_step_is_in_the_build(readiness):
    """The old pass-on-empty rule is gone: a missing line is a failure."""
    desk = _FakeDesk(dashboard={"plugins": {"cards": []}})
    ok, detail = readiness._connect_lines_name_held(
        desk, {"Harborlight Freight"}, connect_present=True)
    assert ok is False
    assert "none carries" in detail


def test_r28_zero_cards_are_honest_without_the_connect_step(readiness):
    """A build without the connect step says so instead of claiming a line."""
    desk = _FakeDesk(dashboard={"plugins": {"cards": []}})
    ok, detail = readiness._connect_lines_name_held(
        desk, {"Harborlight Freight"}, connect_present=False)
    assert ok is True
    assert "not in this build" in detail


def test_r28_a_real_line_passes_and_an_unheld_name_fails(readiness):
    """A card line naming a held name passes; one naming another fails."""
    held = "Also in your desk: Harborlight Freight, 3 things you told the desk."
    desk = _FakeDesk(dashboard={"plugins": {"cards": [
        {"payload": {"insight": {"blocks": [{"text": held}]}}}]}})
    ok, detail = readiness._connect_lines_name_held(
        desk, {"Harborlight Freight"}, connect_present=True)
    assert ok is True and "1 connect line" in detail
    unheld = "Also in your desk: Quiebro Nova, 1 thing you told the desk."
    desk = _FakeDesk(dashboard={"plugins": {"cards": [
        {"payload": {"insight": {"blocks": [{"text": unheld}]}}}]}})
    ok, detail = readiness._connect_lines_name_held(
        desk, {"Harborlight Freight"}, connect_present=True)
    assert ok is False and "quiebro nova" in detail


def test_r29_engine_half_fails_without_an_engine_action(readiness):
    """A row that is ok but proposed nothing does not pass the engine half."""
    desk = _FakeDesk()
    status = {"lastSteps": [_engine_row(backend="sidecar", note="0 action(s)")]}
    ok, detail = readiness._engine_half(desk, status, [], installed=True)
    assert ok is False
    assert "proposed no action" in detail


def test_r29_a_fallback_note_passes_only_the_fallback_half(readiness):
    """The honest fallback passes the toll half, never the side-car half."""
    desk = _FakeDesk()
    row = _engine_row(backend="fallback", actions=0,
                      note=readiness.FALLBACK_NOTE)
    status = {"lastSteps": [row]}
    assert readiness._engine_half(desk, status, [], installed=False)[0] is True
    assert readiness._engine_half(desk, status, [], installed=True)[0] is False
    window = [{"id": "e1", "ts": 1, "action": "recommend.added",
               "subject": "recommendation/deadline:x", "undoable": True}]
    assert readiness._pass_toll_half(_FakeDesk(ledger=window), window)[0] is True


def test_r29_a_successful_engine_action_passes_both_halves(readiness):
    """An engine entry and a clean engine row satisfy the engine and toll halves."""
    window = [{"id": "e1", "ts": 2, "action": "recommend.added",
               "subject": "recommendation/engine:abc", "undoable": True}]
    desk = _FakeDesk(ledger=window, audit=[{
        "action": "engine.pass", "status": "ok",
        "detail": "2 action(s), 2 acted, 0 refused"}])
    status = {"lastSteps": [_engine_row(
        backend="sidecar", actions=2, acted=2, refused=0,
        note="2 action(s)")]}
    assert readiness._engine_half(desk, status, window, installed=True)[0] is True
    assert readiness._pass_toll_half(desk, window)[0] is True


def test_the_pass_waits_base_on_the_engine_turn_ceiling(readiness):
    """R27 and R29 wait past a real side-car turn, not 30 seconds."""
    assert readiness.READY_PASS_WAIT_S >= 150.0


def test_the_sample_tracker_boot_opens_a_dashboard_card(readiness, tmp_path, monkeypatch):
    """R28's sample boot installs the tracker and opens the sample workbook.

    The card is the thing R28's connect-line half reads; this pins that
    the boot step really produces one, independently of whether this
    build carries the connect producer.
    """
    for name in readiness.PINNED_EMPTY:
        monkeypatch.setenv(name, "")
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("AGENTDESK_DATA", str(data))
    desk = readiness.Desk(data, tmp_path / "keychain.json",
                          readiness._free_udp_port())
    try:
        desk.login()
        status, _headers, _body = desk.post_json(
            "/settings/toggle", {"key": "sample_data"})
        assert status == 200
        ok, detail = readiness._open_sample_tracker(desk)
        assert ok, detail
        cards = ((desk.get_json("/api/dashboard").get("plugins") or {})
                 .get("cards") or [])
        assert any(card.get("pluginId") == "excel-report" for card in cards), cards
    finally:
        desk.post_json("/settings/toggle", {"key": "sample_data"})
        desk.close()
