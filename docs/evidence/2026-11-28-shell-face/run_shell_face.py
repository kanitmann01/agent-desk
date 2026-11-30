"""Photograph the shell's face in every mood, theme and surface (spec 030).

Run from the repository root with the same ephemeral environment as the
layout audit::

    uv run --no-project --with playwright --with keyring --with cryptography \\
        python docs/evidence/2026-11-28-shell-face/run_shell_face.py

The script takes the shared render lock, boots a temporary desk over a
temporary data folder with a file-backed keychain and the loopback mock
model, and closes all of it. No real desk, keychain or model key is read.

For each theme it photographs:

- the rail face and the server-rendered page in all eight moods, under
  reduced-motion emulation, from real actions (rest, focus, a declared
  form wait, the Inbox's waiting truth, a held graph read, the Memory
  reflection's model call, a landed success and a landed failure);
- each working dialog in every mood it really holds (the plugin
  description: listening, working, done, blocked; the tracker setup:
  thinking, done, blocked, idle with no model).

Every mood is checked as a still pose: the face's inline pose signature is
read twice 400 ms apart and must be identical. The refusals are the walk's
own route answers, so a blocked pose carries a real cause rather than a
fabricated mood.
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
MOCK_DELAY_MS = 6000
VIEWPORT = {"width": 1280, "height": 1000}
THEMES = ("unkey", "coforge", "momentuum")
MOODS = ("idle", "listening", "thinking", "reading", "working",
         "waiting", "blocked", "done")
AGENT = "Nexuus Bot"
RAIL_PAGES = ("/", "/inbox", "/assistant", "/agents", "/memory", "/mail",
              "/marketplace", "/settings")

RAIL_GEO_JS = r"""
() => {
  const rail = document.querySelector('#main-rail');
  const main = document.querySelector('#main, main, .mkt-main');
  const app = document.querySelector('.app');
  const r = rail ? rail.getBoundingClientRect() : null;
  const m = main ? main.getBoundingClientRect() : null;
  return {
    rail_x: r ? Math.round(r.x * 10) / 10 : null,
    rail_width: r ? Math.round(r.width * 10) / 10 : null,
    main_x: m ? Math.round(m.x * 10) / 10 : null,
    main_width: m ? Math.round(m.width * 10) / 10 : null,
    classes: app ? String(app.className) : '',
  };
}
"""

FACE_JS = r"""
() => {
  const rail = document.querySelector('[data-face-slot="rail"] .face-box');
  const modal = document.querySelector('[data-face-slot="modal"] .face-box');
  const el = modal || rail;
  return {
    present: !!el,
    slot: modal ? 'modal' : (rail ? 'rail' : ''),
    mood: el ? (el.getAttribute('data-mood') || '') : '',
    title: el ? (el.getAttribute('title') || '') : '',
    size: el ? (el.getAttribute('data-size') || '') : '',
    reduced: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  };
}
"""

POSE_JS = r"""
() => {
  const el = document.querySelector('[data-face-slot] .face-box');
  if (!el) return null;
  const left = el.querySelector('.face-eye-left');
  const right = el.querySelector('.face-eye-right');
  const shape = (node) => node ? {
    transform: node.style.transform || '',
    borderRadius: node.style.borderRadius || '',
    shape: node.dataset ? (node.dataset.shape || '') : '',
  } : null;
  return {
    box: el.style.transform || '',
    radius: el.style.borderRadius || '',
    left: shape(left),
    right: shape(right),
    mood: el.getAttribute('data-mood') || '',
  };
}
"""


def _load_audit():
    """Load the isolated boot helpers without running the audit CLI."""
    spec = importlib.util.spec_from_file_location("shell_face_audit", AUDIT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load tests/browser/layout_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _take_lock():
    """Take the one shared browser lock, waiting for another run to finish."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    token = f"030-8-shell-face:{os.getpid()}:{uuid.uuid4().hex}"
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
            "label": "Shell face mock",
            "baseUrl": f"http://127.0.0.1:{mock_port}/v1",
            "apiKey": "sk-local",
            "model": "mock-chat",
        },
        max_redirects=0,
        timeout=60000,
    )
    assert response.status in (200, 201, 303), response.status


def _delete_connections(context, base: str) -> int:
    """Delete every saved connection, so the tracker suggestion has no model."""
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


def _wait_mood(page, mood: str, timeout_ms: int = 30000) -> dict:
    """Poll the visible face until its data-mood is the expected one."""
    deadline = time.monotonic() + timeout_ms / 1000.0
    last: dict = {}
    while time.monotonic() < deadline:
        try:
            last = page.evaluate(FACE_JS)
        except Exception:  # noqa: BLE001 - navigation briefly removes the face
            last = {}
        if last.get("present") and last.get("mood") == mood:
            return last
        page.wait_for_timeout(60)
    return last


def _still(page, attempts: int = 5) -> dict:
    """Read the pose twice 400 ms apart; the two must be identical.

    Under reduced motion the brain applies a static target and schedules
    no frame; a working mood with a row step can still move once when the
    step changes, so a differing read is retried briefly before it is
    called not still.
    """
    last: dict = {}
    for _ in range(attempts):
        first = page.evaluate(POSE_JS)
        page.wait_for_timeout(400)
        second = page.evaluate(POSE_JS)
        last = {"first": first, "second": second,
                "still": first is not None and first == second}
        if last["still"]:
            return last
    return last


def _face_clip(page, path: Path) -> None:
    """One padded crop of the visible face."""
    box = page.locator('[data-face-slot="rail"] .face-box, '
                       '[data-face-slot="modal"] .face-box').first.bounding_box()
    path.parent.mkdir(parents=True, exist_ok=True)
    if box is None:
        page.screenshot(path=str(path), full_page=False)
        return
    pad = 10
    viewport = page.viewport_size or VIEWPORT
    x = max(0.0, float(box["x"]) - pad)
    y = max(0.0, float(box["y"]) - pad)
    width = min(float(box["width"]) + pad * 2, float(viewport["width"]) - x)
    height = min(float(box["height"]) + pad * 2, float(viewport["height"]) - y)
    page.screenshot(path=str(path), clip={"x": x, "y": y,
                                          "width": max(1.0, width),
                                          "height": max(1.0, height)})


def _check(page, theme: str, surface: str, mood: str, name: str,
           expected: str, timeout_ms: int) -> dict:
    """Check the face facts and the still pose once for one mood."""
    state = _wait_mood(page, expected, timeout_ms)
    assert state.get("present"), (theme, surface, mood, state)
    assert state.get("mood") == expected, (theme, surface, mood, state)
    assert state.get("title", "").startswith(AGENT), (theme, state)
    assert state.get("reduced") is True, (theme, state)
    still = _still(page)
    assert still["still"], (theme, surface, mood, still)
    return {
        "theme": theme, "surface": surface, "mood": expected,
        "slot": state.get("slot"), "title": state.get("title"),
        "size": state.get("size"), "reduced_motion": state.get("reduced"),
        "still_pose": still["still"], "pose": still["first"], "name": name,
    }


def _pair(page, theme: str, mood: str, name: str,
          timeout_ms: int = 30000) -> list[dict]:
    """One real mood on the rail and on its server-rendered page.

    The mood is checked and proven still once, then the rail face crop and
    the page photograph are taken from that same moment, so the short done
    pulse cannot expire between the two surfaces.
    """
    records = _check(page, theme, "rail", mood, name, mood, timeout_ms)
    server = dict(records, surface="server")
    face_path = HERE / "photos" / "rail" / theme / f"{mood}-face.png"
    page_path = HERE / "photos" / "server" / theme / f"{mood}-page.png"
    face_path.parent.mkdir(parents=True, exist_ok=True)
    page_path.parent.mkdir(parents=True, exist_ok=True)
    _face_clip(page, face_path)
    page.screenshot(path=str(page_path), full_page=False)
    records["file"] = str(face_path.relative_to(HERE)).replace(os.sep, "/")
    server["file"] = str(page_path.relative_to(HERE)).replace(os.sep, "/")
    print(f"  photographed {server['file']} and {records['file']} "
          f"({mood}, still pose)", flush=True)
    return [records, server]


def _shot(page, theme: str, surface: str, mood: str, name: str,
          expected: str, timeout_ms: int = 30000) -> dict:
    """One dialog mood: check, prove still, photograph the dialog and its face."""
    record = _check(page, theme, surface, mood, name, expected, timeout_ms)
    folder = HERE / "photos" / surface / theme
    folder.mkdir(parents=True, exist_ok=True)
    page_path = folder / f"{mood}-page.png"
    face_path = folder / f"{mood}-face.png"
    page.screenshot(path=str(page_path), full_page=False)
    _face_clip(page, face_path)
    record["file"] = str(page_path.relative_to(HERE)).replace(os.sep, "/")
    record["face_file"] = str(face_path.relative_to(HERE)).replace(os.sep, "/")
    print(f"  photographed {record['file']} ({mood}, still pose)", flush=True)
    return record


def _set_theme(page, theme: str) -> None:
    """Pin the theme in localStorage; the next navigation applies it."""
    page.evaluate(
        "(theme) => { try { localStorage.setItem('agentdesk.theme', theme); } "
        "catch (error) {} }", theme)


def _settle(page, url: str) -> None:
    """Open one server page and wait for its shell island."""
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_selector(".app", timeout=30000)
    page.wait_for_timeout(700)


def _measure_rail(page, base: str) -> list[dict]:
    """Measure the rail's column on every page the rail reaches, both states."""
    rows: list[dict] = []
    for path in RAIL_PAGES:
        for collapsed in (False, True):
            page.evaluate(
                "(value) => { try { localStorage.setItem("
                "'agentdesk.railCollapsed', value); } catch (error) {} }",
                "1" if collapsed else "0")
            page.goto(base + path, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector(".app", timeout=30000)
            page.wait_for_timeout(600)
            geometry = page.evaluate(RAIL_GEO_JS)
            rows.append({"path": path, "collapsed": collapsed, **geometry})
    page.evaluate(
        "() => { try { localStorage.setItem("
        "'agentdesk.railCollapsed', '0'); } catch (error) {} }")
    return rows


def _check_rail_columns(rows: list[dict]) -> None:
    """Every page keeps one rail width per state, and the main column follows."""
    for collapsed in (False, True):
        state = [row for row in rows if row["collapsed"] is collapsed]
        widths = {row["rail_width"] for row in state}
        assert len(widths) == 1, (collapsed, widths)
        xs = {row["rail_x"] for row in state}
        assert len(xs) == 1, (collapsed, xs)
        mains = {row["main_x"] for row in state if row["main_x"] is not None}
        assert len(mains) <= 1, (collapsed, mains)
        for row in state:
            assert ("rail-collapsed" in row["classes"]) is collapsed, row
    expanded = next(row["rail_width"] for row in rows if not row["collapsed"])
    narrow = next(row["rail_width"] for row in rows if row["collapsed"])
    assert expanded > narrow, (expanded, narrow)


def _fresh_moods(page, base: str, theme: str) -> list[dict]:
    """Idle and listening on the unseeded desk's Agents page."""
    shots: list[dict] = []
    _set_theme(page, theme)
    _settle(page, base + "/agents")
    shots.extend(_pair(page, theme, "idle", "agents at rest"))
    page.locator("#brief-worksheet-brief").focus()
    shots.extend(_pair(page, theme, "listening", "brief focused"))
    return shots


def _waiting(page, base: str, theme: str) -> list[dict]:
    """The full seed's Inbox leaves the face waiting at rest."""
    _set_theme(page, theme)
    _settle(page, base + "/inbox")
    return _pair(page, theme, "waiting", "inbox waiting")


def _thinking(page, base: str, theme: str, held: list) -> list[dict]:
    """The Memory page's reflection model call on the observations tab."""
    _set_theme(page, theme)
    _settle(page, base + "/memory")
    page.get_by_role("tab", name="Observations").click()
    page.wait_for_timeout(300)
    page.get_by_role("button", name="Ask your AI for observations").click()
    shots = _pair(page, theme, "thinking", "memory reflection")
    for route in held:
        try:
            route.abort()
        except Exception:  # noqa: BLE001 - an aborted hold is already gone
            pass
    held.clear()
    return shots


def _reading(page, base: str, theme: str, flags: dict,
             held: list) -> list[dict]:
    """A fact's removal preview is a user read: reading at request rank."""
    _set_theme(page, theme)
    _settle(page, base + "/memory")
    page.locator("#ml-add-input").fill(
        "The Acme renewal is due December 15.")
    page.get_by_role("button", name="Save fact").click()
    page.get_by_text("Saved. The fact is now in stored knowledge.").wait_for(
        timeout=30000)
    flags["hold_remove"] = True
    page.get_by_role("button", name="Forget…").first.click()
    shots = _pair(page, theme, "reading", "removal preview held")
    flags["hold_remove"] = False
    for route in held:
        try:
            route.abort()
        except Exception:  # noqa: BLE001 - an aborted hold is already gone
            pass
    held.clear()
    return shots


def _working(page, base: str, theme: str) -> list[dict]:
    """A declared worksheet wait, held before its native submit."""
    _set_theme(page, theme)
    _settle(page, base + "/agents")
    page.locator("#brief-worksheet-brief").fill("the Q3 business review")
    page.evaluate(
        "() => { window.__pauseDeclaredSubmit = e => e.preventDefault(); "
        "document.addEventListener('submit', window.__pauseDeclaredSubmit); }")
    page.locator("#agent-worksheet-brief button[type=submit]").click()
    shots = _pair(page, theme, "working", "worksheet wait")
    # Leave the paused form without running it; its real landing is the
    # done capture below.
    page.evaluate(
        "() => { document.removeEventListener('submit', "
        "window.__pauseDeclaredSubmit); }")
    return shots


def _done(page, base: str, theme: str) -> list[dict]:
    """A real worksheet run lands success and holds done."""
    _set_theme(page, theme)
    _settle(page, base + "/agents")
    page.locator("#brief-worksheet-brief").fill("the Q3 business review")
    page.locator("#agent-worksheet-brief button[type=submit]").click()
    return _pair(page, theme, "done", "worksheet landed", timeout_ms=120000)


def _blocked(page, base: str, theme: str) -> list[dict]:
    """A run with the model endpoint off lands a refusal and holds blocked."""
    toggle = page.request.post(
        base + "/settings/toggle",
        form={"key": "endpoint_enabled"},
        max_redirects=0,
        timeout=60000,
    )
    assert toggle.status in (200, 201, 303), toggle.status
    _set_theme(page, theme)
    _settle(page, base + "/agents")
    page.locator("#brief-worksheet-brief").fill("the Q3 business review")
    page.locator("#agent-worksheet-brief button[type=submit]").click()
    shots = _pair(page, theme, "blocked", "run refused", timeout_ms=120000)
    toggle = page.request.post(
        base + "/settings/toggle",
        form={"key": "endpoint_enabled"},
        max_redirects=0,
        timeout=60000,
    )
    assert toggle.status in (200, 201, 303), toggle.status
    return shots


def _open_describe(page, base: str) -> None:
    """Open the plugin description dialog on the catalog page."""
    page.goto(base + "/marketplace", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Describe a plugin in plain English",
                     exact=True).first.click()
    page.wait_for_selector('.setup-sheet[role="dialog"]', timeout=15000)
    page.locator("#mkt-describe-words").focus()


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


def _close_dialog(page) -> None:
    """Close the open dialog by its own control."""
    close = page.get_by_role("button", name="Close dialog", exact=True)
    close.first.click()
    page.wait_for_timeout(250)


def _dialogs(page, base: str, theme: str, workbook: Path,
             flags: dict) -> list[dict]:
    """The two working dialogs in every mood each really holds."""
    shots: list[dict] = []
    print("  plugin description: listening", flush=True)
    _open_describe(page, base)
    page.locator("#mkt-describe-words").type("A morning list of my mail", delay=15)
    shots.append(_shot(page, theme, "dialog-describe", "listening",
                       "describe listening", "listening"))
    print("  plugin description: working", flush=True)
    page.get_by_role("button", name="Fill it in for me").click()
    shots.append(_shot(page, theme, "dialog-describe", "working",
                       "describe working", "working"))
    print("  plugin description: done", flush=True)
    page.get_by_role("button", name="Change or continue").wait_for(timeout=30000)
    shots.append(_shot(page, theme, "dialog-describe", "done",
                       "describe done", "done"))
    _close_dialog(page)

    print("  plugin description: blocked", flush=True)
    flags["wizard_refusal"] = True
    _open_describe(page, base)
    page.locator("#mkt-describe-words").type("A morning list of my mail", delay=15)
    page.get_by_role("button", name="Fill it in for me").click()
    page.get_by_role("alert").wait_for(timeout=15000)
    shots.append(_shot(page, theme, "dialog-describe", "blocked",
                       "describe blocked", "blocked"))
    _close_dialog(page)
    flags["wizard_refusal"] = False

    print("  tracker setup: thinking", flush=True)
    _open_tracker(page, base, workbook)
    shots.append(_shot(page, theme, "dialog-tracker", "thinking",
                       "tracker thinking", "thinking"))
    print("  tracker setup: done", flush=True)
    page.get_by_role("button", name="Accept").wait_for(timeout=30000)
    shots.append(_shot(page, theme, "dialog-tracker", "done",
                       "tracker done", "done"))
    _close_dialog(page)

    print("  tracker setup: blocked", flush=True)
    flags["suggest_abort"] = True
    _open_tracker(page, base, workbook)
    page.get_by_role("alert").wait_for(timeout=15000)
    shots.append(_shot(page, theme, "dialog-tracker", "blocked",
                       "tracker blocked", "blocked"))
    _close_dialog(page)
    flags["suggest_abort"] = False

    print("  tracker setup: idle with no model", flush=True)
    removed = _delete_connections(page.context, base)
    assert removed >= 1, removed
    _open_tracker(page, base, workbook)
    page.get_by_role("link", name="Your AI").wait_for(timeout=30000)
    shots.append(_shot(page, theme, "dialog-tracker", "idle",
                       "tracker idle", "idle"))
    _close_dialog(page)
    return shots


def _run_theme(context, desk: dict, mock_port: int, theme: str,
               workbook: Path, flags: dict, held: list,
               external: list[str]) -> list[dict]:
    """All eight rail/server moods and both dialogs for one theme."""
    base = desk["base"]
    page = context.new_page()

    def guard(route):
        """Keep every request on the isolated desk; answer the two refusals."""
        url = route.request.url
        if not url.startswith(base + "/"):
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
        if flags["hold_reflect"] and path.startswith("/memory/reflect"):
            held.append(route)
            return
        if flags["hold_remove"] and path == "/api/memory/remove/preview":
            held.append(route)
            return
        route.continue_()

    page.route("**/*", guard)
    shots: list[dict] = []
    try:
        page.goto(base + "/auth/" + desk["token"],
                  wait_until="domcontentloaded", timeout=60000)
        _save_mock_connection(context, base, mock_port)
        print(f"theme {theme}: waiting", flush=True)
        shots.extend(_waiting(page, base, theme))
        print(f"theme {theme}: thinking", flush=True)
        flags["hold_reflect"] = True
        shots.extend(_thinking(page, base, theme, held))
        flags["hold_reflect"] = False
        print(f"theme {theme}: reading", flush=True)
        shots.extend(_reading(page, base, theme, flags, held))
        print(f"theme {theme}: working", flush=True)
        shots.extend(_working(page, base, theme))
        print(f"theme {theme}: done", flush=True)
        shots.extend(_done(page, base, theme))
        print(f"theme {theme}: blocked", flush=True)
        shots.extend(_blocked(page, base, theme))
        print(f"theme {theme}: dialogs", flush=True)
        shots.extend(_dialogs(page, base, theme, workbook, flags))
    finally:
        for route in held:
            try:
                route.abort()
            except Exception:  # noqa: BLE001 - an aborted hold is already gone
                pass
        held.clear()
        page.close()
    return shots


def _run_fresh(context, desk: dict, theme: str, external: list[str]) -> list[dict]:
    """The two moods the unseeded desk can show before the full seed."""
    base = desk["base"]
    page = context.new_page()

    def guard(route):
        """Keep every request on the isolated desk's own origin."""
        if not route.request.url.startswith(base + "/"):
            external.append(route.request.url)
            route.abort()
            return
        route.continue_()

    page.route("**/*", guard)
    try:
        page.goto(base + "/auth/" + desk["token"],
                  wait_until="domcontentloaded", timeout=60000)
        return _fresh_moods(page, base, theme)
    finally:
        page.close()


def main() -> int:
    """Take the lock, run one isolated browser proof, and write its record."""
    from playwright.sync_api import sync_playwright

    print("taking render lock", flush=True)
    token = _take_lock()
    print("booting isolated desk", flush=True)
    tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-shell-face-"))
    mock = None
    desk = None
    try:
        audit = _load_audit()
        mock, mock_port = audit._start_mock(MOCK_DELAY_MS)
        # The model comes from the saved connection alone: with no startup
        # endpoint pinned, deleting every connection really leaves the desk
        # with no model, which is the tracker dialog's idle state.
        audit._pin_environment(tmp_root / "data", "full", None)
        if str(REPO / "src") not in sys.path:
            sys.path.insert(0, str(REPO / "src"))
        desk = audit._boot_desk("full", tmp_root)
        base = desk["base"]
        workbook = tmp_root / "data" / "sample" / "sample-sales.xlsx"
        external: list[str] = []
        photographs: list[dict] = []
        flags = {"wizard_refusal": False, "suggest_abort": False,
                 "hold_reflect": False, "hold_remove": False}
        held: list = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                print("measuring the rail column on every rail page", flush=True)
                measure_context = browser.new_context(
                    viewport=VIEWPORT, device_scale_factor=1,
                    reduced_motion="reduce")
                measure_page = measure_context.new_page()
                measure_page.goto(base + "/auth/" + desk["token"],
                                  wait_until="domcontentloaded", timeout=60000)
                rail_rows = _measure_rail(measure_page, base)
                measure_context.close()
                _check_rail_columns(rail_rows)
                print("fresh desk: idle and listening", flush=True)
                for theme in THEMES:
                    context = browser.new_context(
                        viewport=VIEWPORT, device_scale_factor=1,
                        reduced_motion="reduce")
                    context.add_init_script(
                        f"try {{ localStorage.setItem('agentdesk.theme', "
                        f"'{theme}'); }} catch (error) {{}}")
                    try:
                        photographs.extend(
                            _run_fresh(context, desk, theme, external))
                    finally:
                        context.close()
                print("seeding the full desk", flush=True)
                seed_context = browser.new_context(viewport=VIEWPORT)
                seed_page = seed_context.new_page()
                seed_page.goto(base + "/auth/" + desk["token"],
                               wait_until="domcontentloaded", timeout=60000)
                audit._seed(seed_context, base, "full", tmp_root)
                seed_context.close()
                assert workbook.is_file(), workbook
                for theme in THEMES:
                    print(f"theme {theme}", flush=True)
                    context = browser.new_context(
                        viewport=VIEWPORT, device_scale_factor=1,
                        reduced_motion="reduce")
                    context.add_init_script(
                        f"try {{ localStorage.setItem('agentdesk.theme', "
                        f"'{theme}'); }} catch (error) {{}}")
                    try:
                        photographs.extend(_run_theme(
                            context, desk, mock_port, theme, workbook,
                            flags, held, external))
                    finally:
                        context.close()
            finally:
                browser.close()
        assert external == [], external
        assert len(photographs) == len(THEMES) * 24, len(photographs)
        by_theme: dict[str, list[dict]] = {theme: [] for theme in THEMES}
        for item in photographs:
            by_theme[item["theme"]].append(item)
        for theme, items in by_theme.items():
            rail = sorted(item["mood"] for item in items
                          if item["surface"] == "rail")
            server = sorted(item["mood"] for item in items
                            if item["surface"] == "server")
            assert rail == sorted(MOODS), (theme, rail)
            assert server == sorted(MOODS), (theme, server)
            assert all(item["still_pose"] for item in items), theme
        files = [item["file"] for item in photographs]
        record = {
            "tool": "shell-face-evidence",
            "version": 1,
            "head": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
            "viewport": VIEWPORT,
            "themes": list(THEMES),
            "moods": list(MOODS),
            "mock_delay_ms": MOCK_DELAY_MS,
            "motion": "reduce",
            "photographs": photographs,
            "rail_measurements": rail_rows,
            "counts": {
                "files": len([name for name in files
                              if (HERE / name).is_file()]),
                "records": len(photographs),
                "themes": len(THEMES),
                "moods": len(MOODS),
                "still_poses": len([item for item in photographs
                                    if item["still_pose"]]),
            },
            "external_requests": external,
            "isolation": {
                "data_folder": str(tmp_root / "data"),
                "keychain": str(tmp_root / "keychain.json"),
                "model_base": f"http://127.0.0.1:{mock_port}/v1",
                "real_desk_read": False,
                "real_keychain_read": False,
                "real_model_key_read": False,
            },
            "result": "PASS",
        }
        (HERE / "photographs.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8")
        lines = [
            f"{item['file']}  {item['theme']}/{item['surface']}/{item['mood']}"
            f"  title={item['title']!r} still={item['still_pose']}"
            for item in photographs
        ]
        (HERE / "photographs.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")
        print(json.dumps({"files": record["counts"]["files"],
                          "records": len(photographs),
                          "themes": len(THEMES), "moods": len(MOODS),
                          "external_requests": external}, indent=2))
        print("SHELL FACE PROOF PASS")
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
