"""Shared harness for server tests: boot the real thing on a real port.

The HTTP API is the primary seam, so these tests drive the actual server
over actual sockets: no fakes between the test and the wire. Everything a
test asserts lives on the Booted object; close() must be called (use the
booted fixture) so no listener outlives a test.
"""

import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sqlite3
import time

from nexuusbot.agents.store import AgentRunStore
from nexuusbot.assistant import audit as audit_store
from nexuusbot.assistant.research_store import ResearchStore
from nexuusbot.calendar.watcher import Adapters as CalendarAdapters
from nexuusbot.calendar.watcher import CalendarBridge
from nexuusbot.capabilities import GATES, CapabilitiesCache
from nexuusbot.consents import ConsentStore
from nexuusbot.excel.watcher import Adapters as ExcelAdapters
from nexuusbot.excel.watcher import ExcelWatch
from nexuusbot.inbox.store import InboxStore
from nexuusbot.keys import health
from nexuusbot.keys.secrets import KeychainSecrets, MemoryKeychain
from nexuusbot.keys.store import KeysStore
from nexuusbot.layout import LayoutStore
from nexuusbot.ledger.store import Ledger
from nexuusbot.mail.store import MailStore
from nexuusbot.memory.profile import LearnedProfileStore
from nexuusbot.memory.store import MemoryStore
from nexuusbot.engine import Action, TurnResult
from nexuusbot.plugins.runtime import PluginRuntime
from nexuusbot.probe.core import UNKNOWN, GateResult
from nexuusbot.repetition.activity import ActivityLog
from nexuusbot.repetition.skills import SkillStore
from nexuusbot.server import app as server_app
from nexuusbot.server import memory_api as server_memory_api
from nexuusbot.settings import SettingsStore
from nexuusbot.wizard.core import WizardStore


def _inert_audit():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    audit_store.ensure_schema(conn)
    return conn


def _inert_activity():
    return ActivityLog(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_skills():
    return SkillStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_settings():
    return SettingsStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_inbox():
    return InboxStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_memory():
    return MemoryStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_layout():
    return LayoutStore(sqlite3.connect(":memory:", check_same_thread=False))


def _inert_wizard_store():
    return WizardStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_mail_store():
    return MailStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_research_store():
    """The research answer store joins the inert in-memory defaults:
    without this, a boot with no injection falls through to
    create_server's _default_research_store(), which writes the real
    ~/.agent-desk/research.sqlite3."""
    return ResearchStore(sqlite3.connect(":memory:", check_same_thread=False))


def _inert_agents_store():
    """The agent runs store joins the inert in-memory defaults:
    without this, a boot with no injection falls through to
    create_server's _default_agents_store(), which writes the real
    ~/.agent-desk/agents.sqlite3."""
    return AgentRunStore(sqlite3.connect(":memory:", check_same_thread=False))

def _inert_ledger():
    """The action ledger joins the inert in-memory defaults: without this, a
    boot with no injection falls through to create_server's _default_ledger(),
    which writes the real ~/.agent-desk/ledger.sqlite3."""
    return Ledger(":memory:")


def _inert_keys_store():
    """The connections store joins the inert in-memory defaults: without
    this, a boot with no injection falls through to create_server's
    _default_keys_store(), which writes the real ~/.agent-desk/keys.sqlite3."""
    return KeysStore(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_keychain():
    """The keychain joins the inert defaults: the in-memory fake, so no
    boot in the suite touches a real OS keychain (spec 018)."""
    return KeychainSecrets(MemoryKeychain())


def _inert_model_check(base_url, api_key, model, extra_headers=None, timeout=None):
    """The pre-save key check, answered instantly and hermetically.

    No boot in the suite may reach a real provider by saving a key; the
    tests that exercise the check itself inject the real
    health.deep_check against a loopback stub."""
    return health.ProbeResult(health.OUTCOME_OK, "")


def _inert_presentation_runner(argv, timeout):
    """No Office process in unit tests; render tests replace this runner."""
    result = subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
    result.renderer = "none"
    return result



def _inert_capabilities_cache():
    return CapabilitiesCache(sqlite3.connect(":memory:", check_same_thread=False), time.time)


def _inert_gate_runners() -> dict:
    """Honest placeholders, not fakes of a pass: a re-test under the
    default harness records UNKNOWN and says no probe ran. Tests that
    exercise a gate inject the real gate function over fakes, like the
    probe tests do, so nothing here ever touches the environment."""
    def runner_for(key: str, number: int, title: str):
        def run() -> GateResult:
            return GateResult(
                key=key, number=number, title=title, status=UNKNOWN,
                evidence=("injected test runner: no probe ran",),
                note="the test harness's placeholder runner",
            )
        return run

    return {key: runner_for(key, number, title) for key, number, title in GATES}


def _inert_excel() -> ExcelWatch:
    """A watch that never polls: tests inject their own when they care."""
    adapters = ExcelAdapters(
        copy_shadow=lambda p: Path(p),
        parse_workbook=lambda p: [],
        clock=time.time,
    )
    return ExcelWatch(sqlite3.connect(":memory:", check_same_thread=False), adapters)


def _inert_calendar() -> CalendarBridge:
    """A bridge that finds no file: the designed empty state."""
    adapters = CalendarAdapters(read_calendar=lambda: None, clock=time.time)
    return CalendarBridge(sqlite3.connect(":memory:", check_same_thread=False), adapters)


def _inert_plugins(root: Path) -> PluginRuntime:
    """A runtime rooted in the boot's own temp folder: create_server now
    builds a real one under the user data directory when none is given,
    so the default here keeps the suite off the real disk. Tests that
    care inject their own."""
    return PluginRuntime(
        plugins_dir=root / "plugins",
        data_dir=root / "plugin-data",
        workspace_dir=root / "workspace",
        now="2026-11-11T16:00:00",
    )


class FakeEngine:
    """The canned engine the engine tests inject (spec 023).

    A boot with this runner takes its engine turns from here instead of
    the real side-car, which no test ever starts: run_turn records the
    context and connection it was handed and answers the canned actions
    through the boundary's own shapes, so the pass, the tools route and
    the ledger toll are all the real ones.
    """

    def __init__(self, actions: tuple[Action, ...] = ()) -> None:
        """Hold the actions every turn answers with."""
        self.actions = tuple(actions)
        self.turns: list[dict] = []

    def available(self) -> bool:
        """The fake is always installed."""
        return True

    def run_turn(self, context: str, *, connection=None, **kwargs) -> TurnResult:
        """Record the turn and answer the canned actions and event kinds."""
        self.turns.append({"context": context, "connection": connection})
        return TurnResult(
            backend="sidecar",
            actions=self.actions,
            events=(
                {"type": "system/init"},
                {"type": "text", "text": "thinking"},
                {"type": "result", "text": "[]"},
            ),
            note="the fake's turn",
        )


def _engine_actions(**calls: dict) -> tuple[Action, ...]:
    """Build boundary actions from keyword tool calls, undo kinds declared."""
    from nexuusbot.engine import tool_by_name

    actions = []
    for name, args in calls.items():
        spec = tool_by_name(name)
        actions.append(Action(tool=name, args=args, undo_kinds=spec.undo_kinds,
                              why=spec.summary))
    return tuple(actions)


class Booted:
    """A running NexuusBotServer plus small helpers for raw requests.

    Keyword arguments pass straight through to create_server, so tests can
    inject their own excel watch, calendar bridge and picker adapter.
    Without them the server gets inert in-memory watches, so tests never
    touch the real user data directory.
    """

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("excel", _inert_excel())
        kwargs.setdefault("calendar", _inert_calendar())
        kwargs.setdefault("audit_conn", _inert_audit())
        kwargs.setdefault("activity_log", _inert_activity())
        kwargs.setdefault("skill_store", _inert_skills())
        kwargs.setdefault("settings_store", _inert_settings())
        kwargs.setdefault("inbox_store", _inert_inbox())
        kwargs.setdefault("memory_store", _inert_memory())
        # The learned profile binds a JSON file, so a boot gets one under
        # this boot's own temp folder: no suite touches the real
        # ~/.agent-desk/profile.learned.json. Tests pass None explicitly
        # to boot the default store over AGENTDESK_DATA.
        self._profile_root = tempfile.TemporaryDirectory(prefix="agentdesk-profile-")
        kwargs.setdefault(
            "learned_profile",
            LearnedProfileStore(
                Path(self._profile_root.name) / "profile.learned.json"))
        # The layout store joins the inert in-memory defaults, so no boot
        # in the suite touches the real ~/.agent-desk/layout.sqlite3.
        kwargs.setdefault("layout_store", _inert_layout())
        # The wizard sessions join the inert in-memory defaults: without
        # this, a boot with no injection falls through to create_server's
        # _default_wizard_store(), which writes the real
        # ~/.agent-desk/wizard.sqlite3. Tests that care inject their own.
        kwargs.setdefault("wizard_store", _inert_wizard_store())
        # The capabilities cache joins the inert in-memory defaults, and
        # the runner set is the placeholder set: no boot in the suite can
        # probe the real environment, even by accident.
        kwargs.setdefault("capabilities_cache", _inert_capabilities_cache())
        kwargs.setdefault("gate_runners", _inert_gate_runners())
        # The mail handled-thread store joins the inert in-memory
        # defaults. The mail watcher itself is never booted here: the
        # toggle defaults to off and create_server constructs a watcher
        # only when it is on, so no boot in the suite polls a folder.
        # Outbox writes (only from tests that accept a reply draft
        # explicitly) land in a tmp folder owned by this boot.
        kwargs.setdefault("mail_store", _inert_mail_store())
        kwargs.setdefault("research_store", _inert_research_store())
        # The agent runs store joins the inert in-memory defaults, so no
        # boot in the suite touches the real ~/.agent-desk/agents.sqlite3.
        kwargs.setdefault("agents_store", _inert_agents_store())
        # The ledger joins the inert defaults for the same reason: a boot
        # with no injection must never create the real ledger.sqlite3.
        kwargs.setdefault("ledger", _inert_ledger())
        # The connections store and the keychain join the inert defaults:
        # no boot in the suite creates the real keys.sqlite3 or touches a
        # real OS keychain; tests that care inject their own inspectable
        # fake keychain.
        kwargs.setdefault("keys_store", _inert_keys_store())
        kwargs.setdefault("keychain", _inert_keychain())
        # The pre-save model check answers instantly: a save that reaches
        # a real provider is a network dependency this suite never has.
        kwargs.setdefault("model_check", _inert_model_check)
        if "outbox_dir" not in kwargs:
            self._outbox_root = tempfile.TemporaryDirectory(prefix="agentdesk-outbox-")
            outbox = Path(self._outbox_root.name) / "outbox"
            outbox.mkdir(parents=True, exist_ok=True)
            kwargs["outbox_dir"] = outbox
        # The consent allows are in-memory and process-lifetime by design;
        # a fresh store per boot is the inert default.
        kwargs.setdefault("consents", ConsentStore())
        # The inert plugin runtime lives in a temp folder owned by this
        # boot and removed in close(), mirroring the in-memory stores.
        # Built only when no runtime was given, so injected ones spare
        # the temp dir entirely.
        if "plugins" not in kwargs:
            self._plugins_root = tempfile.TemporaryDirectory(
                prefix="agentdesk-plugins-")
            kwargs["plugins"] = _inert_plugins(Path(self._plugins_root.name))
        # The registry browsing joins the inert defaults: an empty root
        # is the honest unavailable state, so no boot in the suite reads
        # or installs from a real registry checkout by accident. Tests
        # that care inject their own fixture root.
        kwargs.setdefault("registry_root", "")
        # Same spirit as the inert watches: unless a test says otherwise,
        # no endpoint is configured, so tests never depend on this
        # machine's real AGENTDESK_LLM_BASE.
        kwargs.setdefault("llm_endpoint", "")
        # Template packs the user installs live under AGENTDESK_TEMPLATES.
        # A boot that does not set it gets an empty temp dir, so the suite
        # never lists whatever happens to sit in the real home directory.
        # A preset path that no longer exists is a leak from an earlier
        # boot whose Windows cleanup failed; treating it as absent keeps a
        # deleted temp folder from failing the next boot's template tests.
        self._decks_root = tempfile.TemporaryDirectory(prefix="agentdesk-decks-")
        self._prev_templates = os.environ.get("AGENTDESK_TEMPLATES")
        if self._prev_templates is None or not Path(self._prev_templates).is_dir():
            self._templates_root = tempfile.TemporaryDirectory(prefix="agentdesk-templates-")
            os.environ["AGENTDESK_TEMPLATES"] = self._templates_root.name
        kwargs.setdefault("port", 0)
        self.server = server_app.create_server(**kwargs)
        self.server.presentation_runner = _inert_presentation_runner
        self.server.presentation_dir = Path(self._decks_root.name)
        # Memory captures run inline under test, so a request's capture
        # has landed by the time its response is read.
        self.server.memory_capture_runner = lambda job: job()
        # Deck plan and fill run inline under test, so a POST's row is settled
        # by the time the response is read. Production keeps the daemon thread.
        # A caller that needs the real thread sets this back itself.
        self.server.presentation_run_runner = lambda job: job()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def port(self) -> int:
        return self.server.port

    def host_header(self) -> dict[str, str]:
        return {"Host": f"127.0.0.1:{self.port}"}

    def request(self, method: str, path: str, headers: dict[str, str] | None = None, body: bytes | None = None):
        """One real HTTP request; returns (status, headers, body)."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def post_json(self, path: str, payload: dict | None = None, headers: dict[str, str] | None = None):
        """One real authenticated-shape POST with a JSON body."""
        data = json.dumps(payload or {}).encode("utf-8")
        merged = {"Content-Type": "application/json", "Content-Length": str(len(data))}
        merged.update(headers or {})
        return self.request("POST", path, headers=merged, body=data)

    def exchange(self) -> dict[str, str]:
        """Walk the bootstrap exchange; returns headers for authed requests."""
        status, headers, _ = self.request("GET", f"/auth/{self.token()}", self.host_header())
        assert status == 303, f"expected 303 from auth exchange, got {status}"
        cookie = headers["Set-Cookie"].split(";")[0]
        return {"Cookie": cookie, "Host": f"127.0.0.1:{self.port}"}

    def token(self) -> str:
        return self.server.sessions.bootstrap_token()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        # The environment goes back before the temp folders are removed: a
        # Windows cleanup that fails must not strand this boot's template
        # path in the process env for the next test.
        if getattr(self, "_prev_templates", None) is None:
            os.environ.pop("AGENTDESK_TEMPLATES", None)
        else:
            os.environ["AGENTDESK_TEMPLATES"] = self._prev_templates
        root = getattr(self, "_plugins_root", None)
        if root is not None:
            root.cleanup()
        profile_root = getattr(self, "_profile_root", None)
        if profile_root is not None:
            profile_root.cleanup()
        outbox_root = getattr(self, "_outbox_root", None)
        if outbox_root is not None:
            outbox_root.cleanup()
        decks_root = getattr(self, "_decks_root", None)
        if decks_root is not None:
            decks_root.cleanup()
        templates_root = getattr(self, "_templates_root", None)
        if templates_root is not None:
            templates_root.cleanup()


# -- the tab contract -----------------------------------------------------
#
# Every tab migration proves the same three answers for its address: the
# SPA shell when the bundle exists, a JSON document for a fetch client, and
# the server-rendered page when it does not. This is that contract in one
# place, built from the Settings surface's own tests (ticket 037-2).

# What Vite emits for the shell: one external module script, one external
# stylesheet, nothing inline, nothing remote.
SYNTHETIC_SPA_INDEX = """<!doctype html>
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


class SpaBuild:
    """A synthetic SPA build a test can serve or hide, restored at teardown.

    The committed bundle decides what GET serves, and a contract test needs
    both postures in one run: the shell in front of the server, then the
    bundle gone for the rendered fallback. The monkeypatch that put it there
    is held here so it can take it away again, and puts the real path back
    when the test ends.
    """

    def __init__(self, monkeypatch, root: Path) -> None:
        """Point at a written build; call serve() to put it in front."""
        self._monkeypatch = monkeypatch
        self.root = root

    @property
    def index(self) -> Path:
        """The shell file Vite would have emitted."""
        return self.root / "index.html"

    @property
    def shell(self) -> str:
        """The shell as written, with the platform's line endings settled."""
        return self.index.read_text(encoding="utf-8").replace("\r\n", "\n")

    def serve(self) -> None:
        """Answer GETs with the shell, in both SPA module namespaces."""
        self._point(self.root)

    def hide(self) -> None:
        """Answer GETs with the server-rendered page, as no build would."""
        self._point(self.root.parent / "no-spa-build")

    def _point(self, path: Path) -> None:
        # The memory api mixin reads its own SPA_DIR import, so both module
        # namespaces move together, exactly as conftest's no-build posture
        # does it.
        self._monkeypatch.setattr(server_app, "SPA_DIR", path)
        self._monkeypatch.setattr(server_memory_api, "SPA_DIR", path)


def install_spa(monkeypatch, tmp_path: Path) -> SpaBuild:
    """Write the synthetic build under tmp_path and serve it."""
    root = tmp_path / "spa"
    (root / "assets").mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text(SYNTHETIC_SPA_INDEX, encoding="utf-8")
    build = SpaBuild(monkeypatch, root)
    build.serve()
    return build


def _get(booted, path: str, accept: str = ""):
    """One authenticated GET, optionally asking for a document."""
    headers = booted.exchange()
    if accept:
        headers["Accept"] = accept
    return booted.request("GET", path, headers)


def assert_tab_contract(
        booted, path: str, json_keys: list[str], *,
        spa: SpaBuild, server_marker: str) -> None:
    """Assert the three answers every migrated tab owes its address.

    With the bundle the GET is the SPA shell, no server page beside it. A
    fetch client (Accept: application/json) gets one JSON document that
    carries every named key. Without the bundle the GET is the server's own
    page, known by server_marker and never the SPA index.
    """
    spa.serve()
    status, headers, body = _get(booted, path)
    assert status == 200, path
    assert headers["Content-Type"].startswith("text/html"), path
    page = body.decode("utf-8").replace("\r\n", "\n")
    assert page == spa.shell, path
    assert "<main" not in page, path

    status, headers, body = _get(booted, path, "application/json")
    assert status == 200, path
    assert headers["Content-Type"].startswith("application/json"), path
    document = json.loads(body)
    for key in json_keys:
        assert key in document, f"{path} JSON is missing {key!r}"

    spa.hide()
    status, headers, body = _get(booted, path)
    assert status == 200, path
    assert headers["Content-Type"].startswith("text/html"), path
    page = body.decode("utf-8")
    assert server_marker in page, path
    assert "/static/spa/index.html" not in page, path
