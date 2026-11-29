"""Photograph the Memory islands' waits on the shell's face (ticket 030-5).

Run from the repository root in the ephemeral Playwright environment:

    uv run --no-project --with playwright --with keyring --with cryptography \
        python docs/evidence/2026-11-28-memory-waits/run_browser_proof.py

The script takes the shared render lock, boots one isolated desk (temporary
data folder, file-backed stand-in keychain, loopback mock model), seeds sample
data and facts through the app's own routes, then drives the two islands while
their requests are held by a page-level fetch shim. Each wait is photographed
with a non-idle face, released, and followed to idle. Nothing outside the
isolated desk's origin is requested. No real desk, keychain or model key is
read.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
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
VIEWPORT = {"width": 1280, "height": 900}
LOCK_WAIT_S = 30 * 60

# The page-level shim: a held request never leaves the browser until the test
# releases it, so the face is photographed while the real request is in flight.
HOLD_SHIM = r"""
(() => {
  const realFetch = window.fetch.bind(window);
  window.__held = [];
  window.fetch = function (input, init) {
    let spec = [];
    try { spec = JSON.parse(localStorage.getItem('__holdSpec') || '[]'); }
    catch (error) { spec = []; }
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    const method = String((init && init.method) || 'GET').toUpperCase();
    const match = spec.find((entry) =>
      url.indexOf(entry.url) >= 0 && (!entry.method || entry.method === method));
    if (!match) return realFetch(input, init);
    return new Promise((resolve, reject) => {
      window.__held.push({
        url: url,
        resolve: () => resolve(realFetch(input, init)),
        reject: (error) => reject(error),
      });
    });
  };
  window.__releaseHeld = function (part) {
    const index = window.__held.findIndex((entry) => entry.url.indexOf(part) >= 0);
    if (index < 0) return false;
    const held = window.__held.splice(index, 1)[0];
    held.resolve();
    return true;
  };
  window.__heldUrls = () => window.__held.map((entry) => entry.url);
})();
"""


def _load_audit():
    """Load the isolated boot helpers without running the audit CLI."""
    spec = importlib.util.spec_from_file_location("memory_waits_audit", AUDIT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {AUDIT_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _take_lock():
    """Take the one shared browser lock, polling while another run holds it."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    token = f"030-5-memory-waits:{os.getpid()}:{uuid.uuid4().hex}"
    deadline = time.monotonic() + LOCK_WAIT_S
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise RuntimeError(f"render lock stayed held past 30 minutes: {LOCK}")
            print("render lock is held; waiting 30s", flush=True)
            time.sleep(30)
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
    """The rail face's mood and tooltip, or nulls when no face is mounted."""
    return page.evaluate(
        "() => { const el = document.querySelector('.face-slot-rail .face-box'); "
        "return el ? {mood: el.getAttribute('data-mood'), title: el.getAttribute('title')} "
        ": {mood: null, title: null}; }")


def _spec(page, entries):
    """Set the fetch holds for the next requests on this document."""
    page.evaluate(
        "(entries) => localStorage.setItem('__holdSpec', JSON.stringify(entries))",
        entries)


def _release(page, part):
    """Let one held request run for real; fail when nothing was held."""
    released = page.evaluate("(part) => window.__releaseHeld(part)", part)
    assert released, f"no held request matched {part!r}: {page.evaluate('() => window.__heldUrls()')}"


def _hold(page, url, method):
    """Hold one URL and method; the face assertion proves the request parked."""
    _spec(page, [{"url": url, "method": method}])


def _wait_face(page, mood, label=None, timeout=8000):
    """Wait for the face's mood, and its tooltip to carry the label."""
    pattern = "" if label is None else label
    page.wait_for_function(
        "([mood, pattern]) => { const el = document.querySelector("
        "'.face-slot-rail .face-box'); if (!el) return false; "
        "const title = el.getAttribute('title') || ''; "
        "return el.getAttribute('data-mood') === mood && "
        "(!pattern || title.indexOf(pattern) >= 0); }",
        arg=[mood, pattern], timeout=timeout)


def _wait_idle(page, timeout=10000):
    """Wait for the face to return to idle after the wait ends."""
    page.wait_for_function(
        "() => { const el = document.querySelector('.face-slot-rail .face-box'); "
        "return el && el.getAttribute('data-mood') === 'idle'; }",
        timeout=timeout)


def _shot(page, name, record, expected_mood, expected_label):
    """Photograph the wait and record what the face says while it runs."""
    face = _face(page)
    assert face["mood"] == expected_mood, face
    if expected_label:
        assert expected_label in (face["title"] or ""), face
    path = HERE / name
    page.screenshot(path=str(path), full_page=True)
    record.append({
        "photograph": name,
        "mood": face["mood"],
        "title": face["title"],
        "label_expected": expected_label,
    })
    return face


def _seed_review_card(context, base, text):
    """Stage one waiting memory draft through the app's own cards route."""
    response = context.request.post(
        base + "/inbox/cards",
        data=json.dumps({
            "kind": "memory_draft",
            "origin": "The ticket's browser proof put this card here for one wait.",
            "title": "Memory fact",
            "body": "Staged for the wait photograph.",
            "actionLabel": "Save to memory",
            "draft": text,
            "meta": {"memoryFact": {
                "kind": "world",
                "occurrence_ts": None,
                "entities": [["Acme", "org"]],
                "source_excerpt": f"The proof staged: {text}",
                "channel": "assistant",
                "method": "rules",
            }},
        }),
        headers={"Content-Type": "application/json"},
        timeout=60000,
    )
    assert response.status == 201, (response.status, response.text()[:300])
    return response.json()["id"]


def _run_browser(desk, mock_port, browser):
    """Drive the seven island waits, one photograph each."""
    context = browser.new_context(
        viewport=VIEWPORT, device_scale_factor=1, reduced_motion="reduce")
    context.add_init_script(script=HOLD_SHIM)
    external: list[str] = []

    def guard(route):
        """Keep every request on the isolated desk's own origin."""
        if not route.request.url.startswith(desk["base"] + "/"):
            external.append(route.request.url)
            route.abort()
            return
        route.continue_()

    context.route("**/*", guard)
    waits: list[dict] = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: print(f"page error: {error}", flush=True))
        page.on("console", lambda message: print(
            f"console {message.type}: {message.text}", flush=True)
            if message.type in ("error", "warning") else None)
        print("opening authenticated desk", flush=True)
        page.goto(desk["base"] + "/auth/" + desk["token"],
                  wait_until="domcontentloaded", timeout=60000)
        print("seeding sample data and facts through the app's routes", flush=True)
        audit = _load_audit()
        notes = audit._seed(context, desk["base"], "data", desk["root"])
        notes += audit._seed_busy(context, desk["base"], desk["root"], desk["server"],
                                   mock_port, [])
        print("seeded: " + "; ".join(notes[-6:]), flush=True)
        draft = _seed_review_card(
            context, desk["base"], "Acme renews in February and has 40 seats.")
        print(f"review card staged: {draft}", flush=True)
        junk = context.request.post(
            desk["base"] + "/memory/add",
            data=json.dumps({"text": "I do not have any information about that."}),
            headers={"Content-Type": "application/json"}, timeout=60000)
        assert junk.status in (200, 201), (junk.status, junk.text()[:200])
        print("junk fact seeded for the sweep", flush=True)

        # 1. The Memory island's first read, held before it leaves.
        _spec(page, [{"url": "/api/memory/loop", "method": "GET"}])
        print("opening /memory with its first read held", flush=True)
        page.goto(desk["base"] + "/memory", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        state = page.evaluate(
            "() => ({held: window.__heldUrls ? window.__heldUrls() : null, "
            "spec: localStorage.getItem('__holdSpec'), "
            "scripted: document.documentElement.dataset.scripted || null, "
            "faces: document.querySelectorAll('.face-slot-rail .face-box').length, "
            "face: document.querySelector('.face-slot-rail .face-box') "
            "? {mood: document.querySelector('.face-slot-rail .face-box')"
            ".getAttribute('data-mood'), title: document.querySelector("
            "'.face-slot-rail .face-box').getAttribute('title')} : null})")
        print("first-read state: " + json.dumps(state), flush=True)
        _wait_face(page, "reading", "Reading your memory…", timeout=5000)
        _shot(page, "memory-first-read.png", waits, "reading", "Reading your memory…")
        _spec(page, [])
        _release(page, "/api/memory/loop")
        page.locator("#ml-add-input").wait_for(timeout=15000)
        _wait_idle(page)
        print("memory first read: reading, then idle", flush=True)

        # 2. The capture switch's quiet gate and its line.
        _hold(page, "/settings/toggle", "POST")
        page.get_by_role("switch", name=re.compile("^Learn facts as you work")).click()
        _wait_face(page, "working", "Saving Learn facts as you work…")
        _shot(page, "capture-setting.png", waits, "working", "Saving Learn facts as you work…")
        _spec(page, [])
        _release(page, "/settings/toggle")
        _wait_idle(page)
        print("capture setting: working, then idle", flush=True)

        # 3. Save a typed fact.
        _hold(page, "/memory/add", "POST")
        page.locator("#ml-add-input").fill("The Acme renewal is due December 15.")
        page.get_by_role("button", name="Save fact").click()
        _wait_face(page, "working", "Saving your fact…")
        _shot(page, "add-fact.png", waits, "working", "Saving your fact…")
        _spec(page, [])
        _release(page, "/memory/add")
        _wait_idle(page)
        print("add fact: working, then idle", flush=True)

        # 4. Approve the staged review card.
        _hold(page, "/inbox/cards/", "POST")
        page.get_by_role("listitem").filter(
            has_text="Acme renews in February and has 40 seats."
        ).get_by_role("button", name="Approve", exact=True).first.click()
        _wait_face(page, "working", "Saving this fact…")
        _shot(page, "review-approve.png", waits, "working", "Saving this fact…")
        _spec(page, [])
        _release(page, "/inbox/cards/")
        _wait_idle(page)
        print("review approve: working, then idle", flush=True)

        # 5. Reflect observations on the model.
        page.get_by_role("tab", name=re.compile("Observations")).click()
        _hold(page, "/memory/reflect", "POST")
        page.get_by_role("button", name="Ask your AI for observations").click()
        _wait_face(page, "thinking", "Asking your AI for observations…")
        _shot(page, "reflect.png", waits, "thinking", "Asking your AI for observations…")
        _spec(page, [])
        _release(page, "/memory/reflect")
        _wait_idle(page)
        print("reflect: thinking, then idle", flush=True)

        # 6. The removal check, held through its second second.
        page.get_by_role("tab", name=re.compile("Facts")).click()
        _hold(page, "/api/memory/remove/preview", "POST")
        page.get_by_role("button", name=re.compile("^Forget…")).first.click()
        _wait_face(page, "reading", "Checking...")
        # The preview's own line names the wait from its second second.
        page.wait_for_function(
            "() => { const el = document.querySelector('.face-slot-rail .face-box'); "
            "return el && (el.getAttribute('title') || '').indexOf("
            "'Checking what else changes…') >= 0; }", timeout=6000)
        _shot(page, "removal-check.png", waits, "reading", "Checking what else changes…")
        _spec(page, [])
        _release(page, "/api/memory/remove/preview")
        page.get_by_role("dialog").wait_for(timeout=15000)
        page.get_by_role("button", name="Cancel", exact=True).click()
        _wait_idle(page)
        print("removal check: reading, then idle", flush=True)

        # 7. The graph page's first read.
        _spec(page, [{"url": "/api/memory/graph", "method": "GET"}])
        print("opening /memory/graph with its first read held", flush=True)
        page.goto(desk["base"] + "/memory/graph",
                  wait_until="domcontentloaded", timeout=60000)
        _wait_face(page, "reading", "Reading the graph…", timeout=5000)
        _shot(page, "graph-first-read.png", waits, "reading", "Reading the graph…")
        _spec(page, [])
        _release(page, "/api/memory/graph")
        page.locator("#mg-title").wait_for(timeout=15000)
        _wait_idle(page)
        print("graph first read: reading, then idle", flush=True)

        # 8. The sweep's declared wait: pause the submit for the photograph,
        # then submit the same form for real and follow the page back.
        print("opening /memory/sweep with one junk candidate", flush=True)
        page.goto(desk["base"] + "/memory/sweep",
                  wait_until="domcontentloaded", timeout=60000)
        page.locator("form[action='/memory/sweep'] input[type=checkbox]").first.check()
        page.evaluate(
            "() => { window.__pauseSweepSubmit = event => event.preventDefault(); "
            "document.addEventListener('submit', window.__pauseSweepSubmit); }")
        page.locator("form[action='/memory/sweep'] button[type=submit]").click()
        _wait_face(page, "working", "Deleting...")
        _shot(page, "sweep-wait.png", waits, "working", "Deleting...")
        with page.expect_navigation(wait_until="domcontentloaded", timeout=60000):
            page.evaluate(
                "() => { document.removeEventListener('submit', window.__pauseSweepSubmit); "
                "HTMLFormElement.prototype.submit.call("
                "document.querySelector(\"form[action='/memory/sweep']\")); }")
        _wait_idle(page)
        print("sweep: working on its declared wait, then idle", flush=True)

        assert external == [], external

        return {
            "browser": browser.version,
            "viewport": VIEWPORT,
            "holds": (
                "page-level fetch shim for the island writes; the sweep's native "
                "submit is paused with preventDefault for its photograph, then the "
                "same form is submitted for real"
            ),
            "navigation_paused_for_photograph": True,
            "seeded": {
                "sample_data": True,
                "facts": 3,
                "review_card": draft,
                "junk_fact": "I do not have any information about that.",
            },
            "waits": waits,
            "photographs": [wait["photograph"] for wait in waits],
            "external_requests": external,
            "result": "PASS",
        }
    finally:
        context.close()


def main() -> int:
    """Take the lock, run one isolated browser proof, and record it."""
    from playwright.sync_api import sync_playwright

    print("taking render lock", flush=True)
    token = _take_lock()
    print("booting isolated desk", flush=True)
    tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-memory-waits-"))
    mock = None
    desk = None
    try:
        audit = _load_audit()
        mock, mock_port = audit._start_mock(0)
        audit._pin_environment(tmp_root / "data", "data", mock_port)
        if str(REPO / "src") not in sys.path:
            sys.path.insert(0, str(REPO / "src"))
        desk = audit._boot_desk("data", tmp_root)
        desk["root"] = tmp_root
        print("launching browser", flush=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                record = _run_browser(desk, mock_port, browser)
            finally:
                browser.close()
        record["base_head"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        record["source_state"] = "working tree with ticket 030-5 changes"
        source_files = (
            "frontend/src/memory/loop/MemoryLoop.tsx",
            "frontend/src/memory/MemoryGraph.tsx",
            "frontend/src/memory/feedback.tsx",
            "frontend/src/face/useFaceWait.ts",
            "src/nexuusbot/server/static/spa/assets/memory-loop.js",
            "src/nexuusbot/server/static/spa/assets/memory-graph.js",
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


if __name__ == "__main__":
    raise SystemExit(main())
