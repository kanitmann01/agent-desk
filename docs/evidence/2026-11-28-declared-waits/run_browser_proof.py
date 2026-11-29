"""Photograph the declared wait, landing success and refused run.

Run from the repository root with the same ephemeral environment as the
layout audit. The script takes the shared render lock, boots a temporary
desk with a file-backed keychain and the loopback mock model, then closes
all of it. No real desk, keychain or model key is read.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
AUDIT_PATH = REPO / "tests" / "browser" / "layout_audit.py"
LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
MOCK_DELAY_MS = 4000
VIEWPORT = {"width": 1280, "height": 900}


def _load_audit():
    """Load the isolated boot helpers without running the audit CLI."""
    spec = importlib.util.spec_from_file_location("declared_waits_audit", AUDIT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load tools/layout_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _take_lock():
    """Take the one shared browser lock, waiting for another run to finish."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    token = f"030-4-declared-waits:{os.getpid()}:{uuid.uuid4().hex}"
    deadline = time.monotonic() + 180
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise RuntimeError(f"render lock stayed held: {LOCK}")
            print("render lock is held; waiting 5s", flush=True)
            time.sleep(5)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(token + "\n")
        return token


def _release_lock(token: str) -> None:
    """Remove only the lock this run owns."""
    try:
        if LOCK.read_text(encoding="utf-8").strip() == token:
            LOCK.unlink()
    except OSError:
        pass



def _free_port() -> int:
    """A loopback port nothing listens on, for the dead-endpoint refusal."""
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def _save_mock_connection(context, base: str, mock_port: int) -> None:
    """Save the loopback mock into the stand-in keychain."""
    response = context.request.post(
        base + "/api/connections",
        form={
            "provider": "custom",
            "label": "Declared waits mock",
            "baseUrl": f"http://127.0.0.1:{mock_port}/v1",
            "apiKey": "sk-local",
            "model": "mock-chat",
        },
        max_redirects=0,
        timeout=60000,
    )
    assert response.status in (200, 201, 303), response.status


def _face(page):
    """The visible rail face facts used by the assertions and record."""
    return page.evaluate(
        "() => { const el = document.querySelector('.face-slot-rail .face-box'); "
        "return {mood: el.getAttribute('data-mood'), title: el.getAttribute('title'), "
        "hidden: el.closest('[aria-hidden=true]') !== null}; }")


def _run_browser(desk, mock_port: int, browser) -> dict:
    """Drive the real worksheet form through wait, success and refusal."""
    context = browser.new_context(
        viewport=VIEWPORT, device_scale_factor=1, reduced_motion="reduce")
    external: list[str] = []

    def guard(route):
        """Keep every request on the isolated desk's own origin."""
        if not route.request.url.startswith(desk["base"] + "/"):
            external.append(route.request.url)
            route.abort()
            return
        route.continue_()

    context.route("**/*", guard)
    try:
        page = context.new_page()
        print("opening authenticated agents page", flush=True)
        page.goto(desk["base"] + "/auth/" + desk["token"],
                  wait_until="domcontentloaded", timeout=60000)
        _save_mock_connection(context, desk["base"], mock_port)
        page.goto(desk["base"] + "/agents",
                  wait_until="domcontentloaded", timeout=60000)
        print("agents page ready", flush=True)

        page.locator("#brief-worksheet-brief").fill("the Q3 business review")
        run = page.locator("#agent-worksheet-brief button[type=submit]")
        page.evaluate(
            "() => { window.__pauseDeclaredSubmit = e => e.preventDefault(); "
            "document.addEventListener('submit', window.__pauseDeclaredSubmit); }")
        print("pressing worksheet Run", flush=True)
        run.click()
        page.locator('.face-slot-rail .face-box[data-mood="working"]').wait_for(
            timeout=5000)
        working = _face(page)
        assert working["mood"] == "working", working
        assert working["title"] == "Nexuus Bot: Running...", working
        assert page.locator("#agents-history [data-wait-ph]").count() == 1
        working_path = HERE / "worksheet-working.png"
        page.screenshot(path=str(working_path), full_page=True)
        with page.expect_navigation(wait_until="domcontentloaded", timeout=60000):
            page.evaluate(
                "() => { document.removeEventListener('submit', "
                "window.__pauseDeclaredSubmit); "
                "HTMLFormElement.prototype.submit.call("
                "document.querySelector('#agent-worksheet-brief form')); }")

        page.locator('.face-slot-rail .face-box[data-mood="done"]').wait_for(
            timeout=60000)
        done = _face(page)
        outcome = page.locator('.page-status[data-outcome="success"]')
        assert outcome.count() == 1
        success_outcome = outcome.inner_text()
        done_path = HERE / "worksheet-done.png"
        page.screenshot(path=str(done_path), full_page=True)

        page.goto(desk["base"] + "/agents",
                  wait_until="domcontentloaded", timeout=60000)
        # The refusal must be reachable the way a real user reaches it:
        # the manager turns the endpoint switch off in Settings (the
        # desk's own toggle), then presses Run with a valid brief. The
        # runner answers degraded with the pinned cause, the landing
        # page shows the alert outcome, and the face holds blocked.
        toggle = context.request.post(
            desk["base"] + "/settings/toggle",
            form={"key": "endpoint_enabled"},
            max_redirects=0,
            timeout=60000,
        )
        assert toggle.status in (200, 201, 303), toggle.status
        page.locator("#brief-worksheet-brief").fill("the Q3 business review")
        run.click()
        page.locator('.face-slot-rail .face-box[data-mood="blocked"]').wait_for(
            timeout=60000)
        blocked = _face(page)
        refusal = page.locator('.page-status[data-outcome="failure"]')
        assert refusal.count() == 1
        refusal_text = refusal.inner_text()
        assert "Company endpoint calls are turned off" in refusal_text, refusal_text
        assert "Company endpoint calls are turned off" in blocked["title"], blocked
        assert blocked["mood"] == "blocked", blocked
        blocked_path = HERE / "worksheet-refused-blocked.png"
        page.screenshot(path=str(blocked_path), full_page=True)
        assert external == [], external

        return {
            "browser": browser.version,
            "viewport": VIEWPORT,
            "mock_delay_ms": MOCK_DELAY_MS,
            "navigation_paused_for_photograph": True,
            "refusal_via_settings_endpoint_toggle": True,
            "working": working,
            "done": done,
            "success_outcome": success_outcome,
            "blocked": blocked,
            "failure_outcome": refusal.inner_text(),
            "photographs": [working_path.name, done_path.name, blocked_path.name],
            "external_requests": external,
            "result": "PASS",
        }
    finally:
        context.close()


def main() -> int:
    """Take the lock, run one isolated browser proof, and print its record."""
    from playwright.sync_api import sync_playwright

    print("taking render lock", flush=True)
    token = _take_lock()
    print("booting isolated desk", flush=True)
    tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-declared-waits-"))
    mock = None
    desk = None
    try:
        audit = _load_audit()
        mock, mock_port = audit._start_mock(MOCK_DELAY_MS)
        audit._pin_environment(tmp_root / "data", "full", mock_port)
        if str(REPO / "src") not in sys.path:
            sys.path.insert(0, str(REPO / "src"))
        desk = audit._boot_desk("full", tmp_root)
        print("launching browser", flush=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            print("driving worksheet form", flush=True)
            try:
                record = _run_browser(desk, mock_port, browser)
            finally:
                browser.close()
        record["base_head"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        record["source_state"] = "working tree with ticket 030-4 changes"
        source_files = (
            "frontend/src/shell/Shell.tsx",
            "frontend/src/shell/island.tsx",
            "src/nexuusbot/server/pages.py",
            "src/nexuusbot/server/memory_view.py",
            "src/nexuusbot/server/static/spa/assets/server-shell.js",
        )
        record["source_sha256"] = {
            name: hashlib.sha256((REPO / name).read_bytes()).hexdigest()
            for name in source_files
        }
        record["isolation"] = {
            "data_folder": str(tmp_root / "data"),
            "keychain": str(tmp_root / "keychain.json"),
            "model_base": f"http://127.0.0.1:{mock_port}/v1",
            "real_desk_read": False,
            "real_keychain_read": False,
            "real_model_key_read": False,
        }
        (HERE / "browser-proof.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(record, indent=2))
        print("BROWSER PROOF PASS")
        return 0
    finally:
        if desk is not None:
            errors = audit._stop_desk(desk)
            if errors:
                print(json.dumps({"desk_cleanup_errors": errors}, indent=2))
        if mock is not None:
            mock.shutdown()
            mock.server_close()
        shutil.rmtree(tmp_root, ignore_errors=True)
        _release_lock(token)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
