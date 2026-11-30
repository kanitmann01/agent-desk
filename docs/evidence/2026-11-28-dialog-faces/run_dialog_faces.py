"""Photograph both working dialogs in every mood the ticket names, three themes.

Run from the repository root with the same ephemeral environment as the
layout audit::

    uv run --no-project --with playwright --with keyring --with cryptography \\
        python docs/evidence/2026-11-28-dialog-faces/run_dialog_faces.py

The script takes the shared render lock, boots a temporary desk over a
temporary data folder with a file-backed keychain and the loopback mock
model, and closes all of it. No real desk, keychain or model key is read.
The two refusals are the walk's own route answers: a 500 for the plugin
fill and an aborted suggestion request, the same failures the tests drive,
so the blocked pose carries a real cause rather than a fabricated mood.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
AUDIT_PATH = REPO / "tests" / "browser" / "layout_audit.py"
LOCK = Path("D:/20-projects/Personal Agents/.scratch/render.lock")
MOCK_DELAY_MS = 4000
VIEWPORT = {"width": 1280, "height": 1200}
THEMES = ("unkey", "coforge", "momentuum")
VIEWPORT_HEIGHT = VIEWPORT["height"]

MODAL_FACE = '[data-face-slot="modal"] .face-box'
MODAL_STATE_JS = r"""
() => {
  const el = document.querySelector('[data-face-slot="modal"] .face-box');
  const rail = document.querySelector('[data-face-slot="rail"] .face-box');
  const dialog = document.querySelector('[role="dialog"]');
  const slot = document.querySelector('[data-face-slot="modal"]');
  return {
    present: !!el,
    mood: el ? (el.getAttribute('data-mood') || '') : '',
    title: el ? (el.getAttribute('title') || '') : '',
    step: el ? (el.getAttribute('data-step') || '') : '',
    size: el ? (el.getAttribute('data-size') || '') : '',
    dialog: !!dialog,
    dialogTitle: dialog ? ((dialog.querySelector('h2') || {}).textContent || '') : '',
    slotAriaHidden: slot ? slot.getAttribute('aria-hidden') : null,
    railPresent: !!rail,
    theme: document.documentElement.getAttribute('data-theme') || '',
  };
}
"""


def _load_audit():
    """Load the isolated boot helpers without running the audit CLI."""
    spec = importlib.util.spec_from_file_location("dialog_faces_audit", AUDIT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load tests/browser/layout_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _take_lock():
    """Take the one shared browser lock, waiting for another run to finish."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    token = f"030-7-dialog-faces:{os.getpid()}:{uuid.uuid4().hex}"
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


def _save_mock_connection(context, base: str, mock_port: int) -> None:
    """Save the loopback mock into the stand-in keychain."""
    response = context.request.post(
        base + "/api/connections",
        form={
            "provider": "custom",
            "label": "Dialog faces mock",
            "baseUrl": f"http://127.0.0.1:{mock_port}/v1",
            "apiKey": "sk-local",
            "model": "mock-chat",
        },
        max_redirects=0,
        timeout=60000,
    )
    assert response.status in (200, 201, 303), response.status


def _delete_connections(context, base: str) -> int:
    """Delete every saved connection, so the suggestion has no model."""
    listed = context.request.get(base + "/api/connections", timeout=60000)
    assert listed.status == 200, listed.status
    removed = 0
    for connection in listed.json().get("connections", []):
        response = context.request.post(
            base + f"/api/connections/{connection['id']}/delete",
            data=json.dumps({"confirm": True}),
            headers={"Content-Type": "application/json"},
            timeout=60000,
        )
        assert response.status in (200, 204), (response.status, response.text()[:200])
        removed += 1
    return removed


def _shot(page, mood: str, name: str, dialog: str) -> dict:
    """Wait for the dialog's face mood, photograph the page, and record it."""
    if mood != "idle":
        page.locator(f'{MODAL_FACE}[data-mood="{mood}"]').wait_for(timeout=30000)
    else:
        page.wait_for_timeout(600)
    state = page.evaluate(MODAL_STATE_JS)
    assert state["present"], state
    assert state["mood"] == mood, (name, state)
    assert state["dialog"], state
    assert state["slotAriaHidden"] == "true", state
    # One face only: the shell's rail slot leaves the document.
    assert state["railPresent"] is False, state
    path = HERE / dialog / f"{name}.png"
    # The viewport at 1280, not the whole scroll: the dialog is the subject.
    page.screenshot(path=str(path), full_page=False)
    record = {
        "dialog": dialog,
        "mood": mood,
        "theme": state["theme"],
        "file": str(path.relative_to(HERE)).replace(os.sep, "/"),
        "title": state["title"],
        "step": state["step"],
        "dialog_title": state["dialogTitle"],
        "size": state["size"],
        "slot_aria_hidden": state["slotAriaHidden"],
        "rail_slot_present": state["railPresent"],
    }
    print(f"  photographed {record['file']} ({state['mood']}, step {state['step'] or '-'})",
          flush=True)
    return record


def _open_describe(page, base: str) -> None:
    """Open the plugin description dialog on the catalog page."""
    page.goto(base + "/marketplace", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Describe a plugin in plain English",
                     exact=True).first.click()
    page.wait_for_selector('.setup-sheet[role="dialog"]', timeout=15000)
    page.locator("#mkt-describe-words").focus()


def _close_dialog(page) -> None:
    """Close the open dialog by its own control."""
    close = page.get_by_role("button", name="Close dialog", exact=True)
    close.first.click()
    page.wait_for_timeout(250)


def _open_tracker(page, base: str, workbook: Path) -> None:
    """Open the tracker setup dialog from the seeded tracker card."""
    page.goto(base + "/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(900)
    buttons = page.locator(".tracker-card button")
    opened = False
    for index in range(min(buttons.count(), 30)):
        button = buttons.nth(index)
        if (button.inner_text() or "").strip() in ("Set up", "Edit"):
            button.click()
            opened = True
            break
    if not opened:
        raise RuntimeError("no Set up or Edit control on the tracker card")
    page.wait_for_selector('.setup-sheet[role="dialog"]', timeout=15000)
    # Headless has no native file dialog. Upload is the remaining way in
    # that still stages this workbook and opens the columns step.
    page.get_by_role("button", name="Upload a file instead").click()
    page.locator('input[aria-label="Workbook file"]').set_input_files(str(workbook))
    page.get_by_role("button", name="Upload this file").click()


def _run_theme(context, desk: dict, mock_port: int, theme: str,
               workbook: Path, flags: dict, external: list[str]) -> list[dict]:
    """Photograph the eight dialog states for one theme."""
    base = desk["base"]
    page = context.new_page()
    shots: list[dict] = []
    page.goto(base + "/auth/" + desk["token"],
              wait_until="domcontentloaded", timeout=60000)
    # The theme boot reads localStorage before the first paint; pin it
    # here and every later navigation wears it.
    page.evaluate(
        "(theme) => { try { localStorage.setItem('agentdesk.theme', theme); } "
        "catch (error) {} }", theme)
    _save_mock_connection(context, base, mock_port)

    # Plugin description: listening, working (row index stepping), done.
    print("plugin description: listening", flush=True)
    _open_describe(page, base)
    page.locator("#mkt-describe-words").type("A morning list of my mail", delay=15)
    shots.append(_shot(page, "listening", f"{theme}-listening", "plugin-description"))
    print("plugin description: working", flush=True)
    page.get_by_role("button", name="Fill it in for me").click()
    first = _shot(page, "working", f"{theme}-working", "plugin-description")
    # The row index steps down the five rows while the fill runs.
    page.wait_for_function(
        """(first) => {
          const el = document.querySelector('[data-face-slot="modal"] .face-box');
          return el && el.getAttribute('data-step') !== first;
        }""", arg=first["step"], timeout=5000)
    stepped = page.evaluate(MODAL_STATE_JS)
    assert stepped["step"] != first["step"], (first, stepped)
    first["step_after_wait"] = stepped["step"]
    shots.append(first)
    print("plugin description: done", flush=True)
    page.get_by_role("button", name="Change or continue").wait_for(timeout=30000)
    shots.append(_shot(page, "done", f"{theme}-done", "plugin-description"))
    _close_dialog(page)

    # Plugin description: a refused fill holds blocked with its cause.
    print("plugin description: blocked", flush=True)
    flags["wizard_refusal"] = True
    _open_describe(page, base)
    page.locator("#mkt-describe-words").type("A morning list of my mail", delay=15)
    page.get_by_role("button", name="Fill it in for me").click()
    page.get_by_role("alert").wait_for(timeout=15000)
    blocked = _shot(page, "blocked", f"{theme}-blocked", "plugin-description")
    blocked["alert"] = page.get_by_role("alert").inner_text()
    shots.append(blocked)
    _close_dialog(page)
    flags["wizard_refusal"] = False

    # Tracker setup: thinking while the columns are chosen, done when ready.
    print("tracker setup: thinking", flush=True)
    _open_tracker(page, base, workbook)
    shots.append(_shot(page, "thinking", f"{theme}-thinking", "tracker-setup"))
    print("tracker setup: done", flush=True)
    page.get_by_role("button", name="Accept").wait_for(timeout=30000)
    shots.append(_shot(page, "done", f"{theme}-done", "tracker-setup"))
    _close_dialog(page)

    # Tracker setup: a failed suggestion holds blocked with its cause.
    print("tracker setup: blocked", flush=True)
    flags["suggest_abort"] = True
    _open_tracker(page, base, workbook)
    page.get_by_role("alert").wait_for(timeout=15000)
    blocked = _shot(page, "blocked", f"{theme}-blocked", "tracker-setup")
    blocked["alert"] = page.get_by_role("alert").inner_text()
    shots.append(blocked)
    _close_dialog(page)
    flags["suggest_abort"] = False

    # Tracker setup: no model configured stays idle, with the hint shown.
    print("tracker setup: idle with no model", flush=True)
    removed = _delete_connections(context, base)
    assert removed >= 1, removed
    _open_tracker(page, base, workbook)
    page.get_by_role("link", name="Your AI").wait_for(timeout=30000)
    idle = _shot(page, "idle", f"{theme}-idle", "tracker-setup")
    idle["hint"] = page.locator(".setup-note").inner_text()
    shots.append(idle)
    _close_dialog(page)

    page.close()
    return shots


def _run_browser(desk: dict, mock_port: int, browser, workbook: Path) -> dict:
    """Run each theme in its own context and collect the photographs."""
    external: list[str] = []
    photographs: list[dict] = []
    flags = {"wizard_refusal": False, "suggest_abort": False}
    for theme in THEMES:
        print(f"theme {theme}", flush=True)
        context = browser.new_context(
            viewport=VIEWPORT, device_scale_factor=1, reduced_motion="reduce")
        context.add_init_script(
            f"try {{ localStorage.setItem('agentdesk.theme', '{theme}'); }} "
            "catch (error) {}")

        def guard(route, _request):
            """Keep every request on the isolated desk; answer the two refusals."""
            url = route.request.url
            if not url.startswith(desk["base"] + "/"):
                external.append(url)
                route.abort()
                return
            path = urllib.parse.urlparse(url).path
            if flags["wizard_refusal"] and path == "/wizard/start" \
                    and route.request.method == "POST":
                route.fulfill(status=500, content_type="application/json",
                              body=json.dumps({"error": "the fill was refused"}))
                return
            if flags["suggest_abort"] and path.endswith("/suggest"):
                route.abort()
                return
            route.continue_()

        context.route("**/*", guard)
        try:
            photographs.extend(_run_theme(
                context, desk, mock_port, theme, workbook, flags, external))
        finally:
            context.close()
    assert len(photographs) == len(THEMES) * 8, len(photographs)
    by_theme = {theme: [item for item in photographs if item["theme"] == theme]
                for theme in THEMES}
    for theme, items in by_theme.items():
        moods = sorted(item["mood"] for item in items)
        assert moods == sorted(
            ["listening", "working", "done", "blocked",
             "thinking", "done", "blocked", "idle"]), (theme, moods)
    return {
        "photographs": photographs,
        "external_requests": external,
        "themes": list(THEMES),
        "viewport": VIEWPORT,
        "motion": "reduce",
        "mock_delay_ms": MOCK_DELAY_MS,
        "refusals": {
            "plugin_fill": "the walk answered /wizard/start with 500",
            "tracker_suggestion": "the walk aborted /suggest",
            "tracker_idle": "every saved connection was deleted, so no model answered",
        },
    }


def main() -> int:
    """Take the lock, run one isolated browser proof, and print its record."""
    from playwright.sync_api import sync_playwright

    print("taking render lock", flush=True)
    token = _take_lock()
    print("booting isolated desk", flush=True)
    tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-dialog-faces-"))
    mock = None
    desk = None
    try:
        audit = _load_audit()
        mock, mock_port = audit._start_mock(MOCK_DELAY_MS)
        # The endpoint comes from the saved connection alone: no startup
        # endpoint is pinned, so deleting the connection really leaves the
        # desk with no model (the idle capture's honest state).
        audit._pin_environment(tmp_root / "data", "full", None)
        if str(REPO / "src") not in sys.path:
            sys.path.insert(0, str(REPO / "src"))
        desk = audit._boot_desk("full", tmp_root)
        workbook = tmp_root / "data" / "sample" / "sample-sales.xlsx"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                seeded = browser.new_context(viewport=VIEWPORT)
                page = seeded.new_page()
                page.goto(desk["base"] + "/auth/" + desk["token"],
                          wait_until="domcontentloaded", timeout=60000)
                audit._seed(seeded, desk["base"], "full", tmp_root)
                seeded.close()
            finally:
                pass
            assert workbook.is_file(), workbook
            print("driving both dialogs", flush=True)
            try:
                record = _run_browser(desk, mock_port, browser, workbook)
            finally:
                browser.close()
        record["base_head"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        record["source_state"] = "working tree with ticket 030-7 changes"
        record["isolation"] = {
            "data_folder": str(tmp_root / "data"),
            "keychain": str(tmp_root / "keychain.json"),
            "model_base": f"http://127.0.0.1:{mock_port}/v1",
            "real_desk_read": False,
            "real_keychain_read": False,
            "real_model_key_read": False,
        }
        record["result"] = "PASS"
        (HERE / "photographs.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8")
        lines = [
            f"{item['file']}  {item['theme']}/{item['dialog']}/{item['mood']}"
            f"  title={item['title']!r}"
            for item in record["photographs"]
        ]
        (HERE / "photographs.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")
        print(json.dumps({"photographs": len(record["photographs"]),
                          "external_requests": record["external_requests"],
                          "result": record["result"]}, indent=2))
        print("DIALOG FACES PROOF PASS")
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


if __name__ == "__main__":
    raise SystemExit(main())
