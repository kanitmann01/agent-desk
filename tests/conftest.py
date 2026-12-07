"""Shared test posture for the server suite.

The committed SPA build decides what GET / serves: the SPA shell when
static/spa/index.html exists, the server-rendered dashboard when it does
not. Tests default to the no-build posture so the dashboard renderers
stay covered exactly as before, whether or not the bundle is present in
this checkout; the SPA tests re-point app.SPA_DIR at the real build.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.server import app as server_app
from nexuusbot.server import memory_api as server_memory_api

import server_harness


@pytest.fixture(autouse=True)
def no_spa_build(monkeypatch, tmp_path):
    """Serve the rendered dashboard under test: SPA_DIR points nowhere.

    The memory api mixin reads its own SPA_DIR import, so both module
    namespaces are repointed."""
    monkeypatch.setattr(server_app, "SPA_DIR", tmp_path / "no-spa-build")
    monkeypatch.setattr(server_memory_api, "SPA_DIR", tmp_path / "no-spa-build")


@pytest.fixture()
def spa_build(monkeypatch, tmp_path):
    """Serve a synthetic SPA build for one test, then the posture returns.

    no_spa_build points SPA_DIR nowhere for every test; a tab contract test
    asks for this one instead, which puts a tiny Vite-shaped build in front
    of the server and can take it away again mid-test to check the rendered
    fallback. monkeypatch restores the real path afterwards."""
    return server_harness.install_spa(monkeypatch, tmp_path)


@pytest.fixture(autouse=True)
def sandbox_localappdata(monkeypatch, tmp_path):
    """Keep every test away from the real Windows notification store.

    A desk built by the app resolves the real notification store through
    LOCALAPPDATA at call time (%LOCALAPPDATA%/Microsoft/Windows/
    Notifications/wpndatabase.db), so a test that turns the mail watcher
    or the Outlook alerts feeder on would otherwise put the real store in
    reach of a poll. The sandbox holds no store, which is also the state
    the feeder's unavailable cause is verified against."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))


@pytest.fixture(autouse=True)
def sandbox_data_dir(monkeypatch, tmp_path):
    """Keep discovery away from the real user data directory.

    The presentation loader reads installed template packs from
    `<data dir>/plugins`, the same folder the server's plugin runtime
    uses, and AGENTDESK_DATA moves that folder. A test that does not name
    its own data dir would otherwise list whatever is installed in the
    real `~/.agent-desk/plugins`. An explicitly set AGENTDESK_DATA (the
    local CI tool pins one per run) is left alone."""
    if not os.environ.get("AGENTDESK_DATA"):
        monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "agentdesk-data"))
