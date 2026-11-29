"""Photograph the background truth on a server-rendered page, loop on and off.

Run from the repository root. The script takes the shared render lock, boots
a temporary desk with a file-backed keychain and the loopback mock model,
and closes all of it. No real desk, keychain or model key is read.

The pass is held open by a stand-in step, because the real desk check ends
too fast to photograph: the endpoint, the shell and the browser are the
real ones. The same desk then has its loop switched off, and a fresh page
must stay idle and log no console error.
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
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
AUDIT_PATH = REPO / "tests" / "browser" / "layout_audit.py"
LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
VIEWPORT = {"width": 1280, "height": 900}
SCREENSHOT = HERE / "server-page-working.png"
FACE_SHOT = HERE / "server-page-working-face.png"


def _load_audit():
    """Load the isolated boot helpers without running the audit CLI."""
    spec = importlib.util.spec_from_file_location("background_truth_audit", AUDIT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load tests/browser/layout_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _take_lock():
    """Take the one shared browser lock, waiting for another run to finish."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    token = f"030-6-background:{os.getpid()}:{uuid.uuid4().hex}"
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


def _face(page):
    """The visible rail face facts used by the assertions and record."""
    return page.evaluate(
        "() => { const el = document.querySelector('.face-slot-rail .face-box'); "
        "return el ? {mood: el.getAttribute('data-mood'), "
        "title: el.getAttribute('title')} : null; }")


def _boot_with_slow_pass(audit, tmp_root):
    """Boot the isolated desk, then hold a real pass open on a stand-in step."""
    from nexuusbot.agentloop.loop import AgentLoop, Step

    desk = audit._boot_desk("full", tmp_root)
    server = desk["server"]
    server.settings.set("agent_loop_minutes", 60)
    started = threading.Event()
    release = threading.Event()

    def slow(ctx):
        """Hold the pass open until the photograph is taken."""
        started.set()
        release.wait(30)
        return {"ok": True}

    loop = AgentLoop(
        server, data_dir=tmp_root / "claim",
        steps=[Step("slow", 100, lambda settings: True, slow)])
    server.agent_loop = loop
    assert loop.run_now() is True
    assert started.wait(5), "the stand-in step did not start"
    return desk, loop, release


def _run_browser(audit, tmp_root, browser):
    """Photograph working with the loop on, then prove idle with it off."""
    desk, loop, release = _boot_with_slow_pass(audit, tmp_root)
    try:
        context = browser.new_context(
            viewport=VIEWPORT, device_scale_factor=1, reduced_motion="reduce")
        external: list[str] = []
        console_errors: list[str] = []

        def guard(route):
            """Keep every request on the isolated desk's own origin."""
            if route.request.url.startswith(desk["base"] + "/"):
                route.continue_()
                return
            external.append(route.request.url)
            route.abort()

        context.route("**/*", guard)
        try:
            page = context.new_page()
            page.set_default_timeout(30000)
            page.set_default_navigation_timeout(60000)
            page.on(
                "console",
                lambda message: console_errors.append(message.text)
                if message.type == "error" else None)
            page.on("pageerror", lambda error: console_errors.append(str(error)))
            print("opening authenticated agents page", flush=True)
            page.goto(desk["base"] + "/auth/" + desk["token"],
                      wait_until="domcontentloaded", timeout=60000)
            page.goto(desk["base"] + "/agents",
                      wait_until="domcontentloaded", timeout=60000)
            print("agents page ready; waiting for the working face", flush=True)
            page.locator(
                '.face-slot-rail .face-box[data-mood="working"]').wait_for(timeout=15000)
            working = _face(page)
            assert working is not None, "no rail face on the server page"
            assert working["mood"] == "working", working
            assert "Working on slow" in (working["title"] or ""), working
            status_while_running = loop.status()
            page.screenshot(path=str(SCREENSHOT), full_page=True)
            page.locator(".sh-brand").screenshot(path=str(FACE_SHOT))
            print("working photographed", flush=True)

            # The loop off: end the pass, switch the cadence off, and open a
            # fresh page. The shell's first read answers enabled: false.
            release.set()
            deadline = time.monotonic() + 10
            while loop.is_running() and time.monotonic() < deadline:
                time.sleep(0.05)
            desk["server"].settings.set("agent_loop_minutes", 0)
            print("loop off; opening a fresh server page", flush=True)
            page.goto(desk["base"] + "/agents",
                      wait_until="domcontentloaded", timeout=60000)
            page.locator(
                '.face-slot-rail .face-box[data-mood="idle"]').wait_for(timeout=15000)
            idle = _face(page)
            assert idle is not None and idle["mood"] == "idle", idle
            # One quiet tick is enough to expose a failing request or an
            # error mood; the face stays idle and the console stays clean.
            page.wait_for_timeout(2500)
            after_wait = _face(page)
            assert after_wait == idle, after_wait
            status_after = loop.status()
            assert status_after["enabled"] is False, status_after
            assert status_after["running"] is False, status_after
            assert console_errors == [], console_errors
            assert external == [], external
            return {
                "browser": browser.version,
                "viewport": VIEWPORT,
                "page": "/agents (server-rendered)",
                "pass_stand_in_step": "slow",
                "status_while_running": status_while_running,
                "working": working,
                "status_after_loop_off": status_after,
                "idle": idle,
                "idle_after_one_quiet_tick_ms": 2500,
                "console_errors": console_errors,
                "external_requests": external,
                "photograph": SCREENSHOT.name,
                "face_photograph": FACE_SHOT.name,
                "result": "PASS",
            }
        finally:
            context.close()
    finally:
        release.set()
        loop.stop(timeout=2)
        errors = audit._stop_desk(desk)
        if errors:
            print(json.dumps({"desk_cleanup_errors": errors}, indent=2))


def main() -> int:
    """Take the lock, run one isolated browser proof with one retry."""
    from playwright.sync_api import sync_playwright

    print("taking render lock", flush=True)
    token = _take_lock()
    print("booting isolated desk", flush=True)
    try:
        audit = _load_audit()
        last_error: str | None = None
        for attempt in (1, 2):
            tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-background-truth-"))
            mock = None
            try:
                mock, mock_port = audit._start_mock(0)
                audit._pin_environment(tmp_root / "data", "full", mock_port)
                if str(REPO / "src") not in sys.path:
                    sys.path.insert(0, str(REPO / "src"))
                print(f"launching browser (attempt {attempt})", flush=True)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    try:
                        record = _run_browser(audit, tmp_root, browser)
                    finally:
                        browser.close()
                record["base_head"] = subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
                record["source_state"] = "working tree with ticket 030-6 changes"
                source_files = (
                    "frontend/src/shell/Shell.tsx",
                    "frontend/src/dashboard/Dashboard.tsx",
                    "frontend/src/App.tsx",
                    "src/nexuusbot/agentloop/loop.py",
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
                record["attempts"] = attempt
                (HERE / "browser-proof.json").write_text(
                    json.dumps(record, indent=2) + "\n", encoding="utf-8")
                print(json.dumps(record, indent=2))
                print("BROWSER PROOF PASS")
                return 0
            except Exception as exc:  # noqa: BLE001 - record the attempt and retry once
                last_error = f"{type(exc).__name__}: {exc}"
                print(f"attempt {attempt} failed: {last_error}", flush=True)
            finally:
                if mock is not None:
                    mock.shutdown()
                    mock.server_close()
                shutil.rmtree(tmp_root, ignore_errors=True)
        print(json.dumps({"result": "FAIL", "error": last_error}, indent=2))
        return 1
    finally:
        _release_lock(token)


if __name__ == "__main__":
    raise SystemExit(main())
