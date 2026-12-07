"""The rail stays mounted while server-rendered pages move beneath it.

Run with:
    uv run --no-project --with playwright --with openpyxl --with keyring \
        --with cryptography python tests/browser/rail.py

The focused W8 check boots the server-rendered desk with the real SPA assets.
It proves the Memory island survives rail and history navigation, rail identity,
document-load count, state, focus, form binding, phone-menu dismissal,
full-load boundaries and the no-script fallback. Proof lives under
.scratch/defluff-hermes-2026-11-28/proof/W8-429/rail-scripts/.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

for _name in (
    "AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL",
    "AGENTDESK_CALENDAR_FILE", "AGENTDESK_MAIL_FOLDER", "AGENTDESK_REGISTRY",
    "AGENTDESK_MARKETPLACE_ADMIN", "AGENTDESK_TEMPLATES",
):
    os.environ[_name] = ""

import demo_readiness as readiness  # noqa: E402
from nexuusbot.server import app as server_app  # noqa: E402
from nexuusbot.server import memory_api as server_memory_api  # noqa: E402
from playwright.sync_api import (  # noqa: E402
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

OUT = Path(r"D:\20-projects\Personal Agents\.scratch\defluff-hermes-2026-11-28\proof\W8-429\rail-scripts")
MEMORY_ISLAND_FILTER = "#memory-loop-root label[for='ml-filter']"


def _shot(page, label: str) -> str:
    path = OUT / "screenshots" / f"{label}.png"
    page.screenshot(path=str(path), full_page=True)
    return str(path)


def _check(assertions: list[str], condition: bool, message: str) -> None:
    assertions.append(message)
    if not condition:
        raise AssertionError(message)


def _state(page) -> dict:
    return page.evaluate("""() => {
      const rail = document.querySelector('#main-rail')
        || document.getElementById('main-rail-fallback');
      const main = document.getElementById('main');
      const current = rail && rail.querySelector('a[aria-current="page"]');
      const waiting = rail && rail.querySelector('.sh-count');
      const heading = main && main.querySelector('h1');
      return {
        path: location.pathname,
        title: document.title,
        loads: window.__documentLoads,
        railSame: rail === window.__rail,
        waitingSame: waiting === window.__waiting,
        waitingCount: waiting ? waiting.textContent : null,
        current: current ? current.getAttribute('href') : null,
        collapsed: !!document.querySelector('.app.rail-collapsed'),
        theme: document.documentElement.getAttribute('data-theme'),
        focusIsHeading: !!heading && document.activeElement === heading
      };
    }""")


def _wait_page(page, path: str, heading: str) -> None:
    page.wait_for_function(
        "expected => location.pathname === expected.path"
        + " && document.querySelector('#main h1')"
        + " && document.querySelector('#main h1').textContent.includes(expected.heading)",
        arg={"path": path, "heading": heading},
        timeout=30000,
    )
    page.wait_for_selector("script[data-rail-page][data-rail-bound='1']",
                           state="attached", timeout=30000)


def _assert_persistent(assertions: list[str], state: dict, loads: int,
                       path: str, count: int) -> None:
    _check(assertions, state["railSame"], f"{path}: the original rail node stays mounted")
    _check(assertions, state["waitingSame"], f"{path}: the waiting-count node stays mounted")
    _check(assertions, state["loads"] == loads,
           f"{path}: document loads stay at {loads} (observed {state['loads']})")
    _check(assertions, state["waitingCount"] == str(count),
           f"{path}: waiting count stays {count}")
    _check(assertions, state["collapsed"], f"{path}: collapsed rail state persists")
    _check(assertions, state["theme"] == "coforge", f"{path}: theme persists")
    _check(assertions, state["current"] == path, f"{path}: current-page marker updates")
    _check(assertions, state["title"] == f"{path_label(path)}, Nexuus Bot",
           f"{path}: document title updates")
    _check(assertions, state["focusIsHeading"], f"{path}: focus moves to the new heading")


def path_label(path: str) -> str:
    return {"/inbox": "Inbox", "/memory": "Memory", "/settings": "Settings"}[path]


def _rail_selector(page) -> str:
    if page.locator("#main-rail").count():
        return "#main-rail"
    return "#main-rail-fallback"


def _rail_toggle(page):
    shell_toggle = page.locator(".sh-rail-toggle")
    if shell_toggle.count():
        return shell_toggle
    return page.locator(".rail-toggle")


def _navigate(assertions: list[str], page, artifacts: list[str], label: str,
              path: str, heading: str, loads: int, count: int) -> dict:
    page.locator(f"{_rail_selector(page)} a[href='{path}']").click()
    _wait_page(page, path, heading)
    state = _state(page)
    _assert_persistent(assertions, state, loads, path, count)
    artifacts.append(_shot(page, label))
    print(f"[pass] {label}", flush=True)
    return state


def _wait_memory_island(page) -> None:
    try:
        page.wait_for_selector(MEMORY_ISLAND_FILTER, timeout=10000)
    except PlaywrightTimeoutError:
        pass


def _phone_menu(page):
    shell_menu = page.locator(".sh-phone-menu")
    if shell_menu.count():
        return shell_menu, True
    return page.locator(".phone-menu"), False


def _real_spa_memory(page, desk, artifacts: list[str], assertions: list[str]) -> None:
    page.goto(desk.base + "/inbox", wait_until="domcontentloaded")
    page.wait_for_selector("#main-rail", timeout=30000)
    before = _state(page)["loads"]

    page.locator("#main-rail a[href='/memory']").click()
    page.wait_for_function(
        "() => location.pathname === '/memory'"
        " && document.querySelector('#main h1')"
        " && document.querySelector('#main h1').textContent.includes('Memory')",
        timeout=30000,
    )
    _wait_memory_island(page)
    marker = page.locator(MEMORY_ISLAND_FILTER)
    _check(assertions, marker.count() == 1 and marker.inner_text() == "Filter",
           "a real-SPA Memory rail click mounts the island-only Filter control")
    state = _state(page)
    _check(assertions, state["loads"] == before + 1,
           "a Memory page carrying a script takes one full document load")
    page.evaluate("window.__rail = document.getElementById('main-rail')")
    _check(assertions, _state(page)["railSame"],
           "the Memory island keeps its loaded document's rail node mounted")
    _check(assertions, state["current"] == "/memory",
           "the full-loaded Memory page marks the current rail link")
    artifacts.append(_shot(page, "11-real-spa-memory-island"))
    print("[pass] real-SPA Memory rail click mounts the island", flush=True)

    page.set_viewport_size({"width": 390, "height": 844})
    menu, shell_menu = _phone_menu(page)
    open_selector = ("#main-rail.sh-rail-open" if shell_menu
                     else "#main-rail-fallback.rail-open")
    menu.click()
    _check(assertions, page.locator(open_selector).count() == 1,
           "the phone menu opens before a rail swap")
    _check(assertions, menu.get_attribute("aria-expanded") == "true",
           "the open phone menu reports aria-expanded true")
    artifacts.append(_shot(page, "13-phone-menu-open"))
    page.locator("#main-rail a[href='/settings']").click()
    _wait_page(page, "/settings", "Settings")
    _check(assertions, page.locator(open_selector).count() == 0,
           "a successful rail swap closes the phone menu")
    _check(assertions, menu.get_attribute("aria-expanded") == "false",
           "a successful rail swap resets the phone menu aria-expanded")
    _check(assertions, _state(page)["railSame"],
           "a successful rail swap keeps the shell rail node mounted")
    artifacts.append(_shot(page, "14-phone-menu-closed"))
    print("[pass] a successful swap closes the phone menu", flush=True)

    loads = _state(page)["loads"]
    page.go_back()
    page.wait_for_function(
        "() => location.pathname === '/memory'"
        " && document.querySelector('#main h1')"
        " && document.querySelector('#main h1').textContent.includes('Memory')",
        timeout=30000,
    )
    _wait_memory_island(page)
    marker = page.locator(MEMORY_ISLAND_FILTER)
    _check(assertions, marker.count() == 1 and marker.inner_text() == "Filter",
           "Back to a real-SPA Memory page mounts the island-only Filter control")
    _check(assertions, _state(page)["loads"] == loads + 1,
           "Back to a Memory page carrying a script takes a full document load")
    artifacts.append(_shot(page, "12-real-spa-back-memory-island"))
    print("[pass] Back mounts the real-SPA Memory island", flush=True)

    loads = _state(page)["loads"]
    page.locator("#main-rail a[href='/assistant']").click()
    page.wait_for_function(
        "() => location.pathname === '/assistant'"
        " && document.querySelector('#root')"
        " && document.querySelector('#root').children.length > 0",
        timeout=30000,
    )
    _check(assertions, _state(page)["loads"] == loads + 1,
           "Assistant from Inbox is the SPA shell and takes a full document load")
    _check(assertions, page.locator("#main").count() == 0,
           "Assistant from Inbox does not adopt the noscript legacy main")
    artifacts.append(_shot(page, "15-assistant-spa-full-load"))
    print("[pass] Assistant from Inbox full-loads the SPA", flush=True)


def _run(page, desk, artifacts: list[str], assertions: list[str], spa_dir: Path) -> None:
    page.goto(desk.base + "/settings", wait_until="domcontentloaded")
    page.wait_for_selector("#main-rail", timeout=30000)
    page.locator("[data-settings-bar] a[href='#preferences']").click()
    page.wait_for_selector("[data-theme-option='coforge']", timeout=30000)
    page.locator(".theme-tile[data-theme-option='coforge']").click()
    page.locator(f"{_rail_selector(page)} a[href='/']").click()
    page.wait_for_url(desk.base + "/")
    page.wait_for_selector("#main-rail", timeout=30000)

    status, _headers, _body = desk.post_form(
        "/settings/toggle", {"key": "sample_data", "value": "1", "return_to": "/"})
    _check(assertions, status == 303, "sample data seeds through the real form route")
    page.goto(desk.base + "/", wait_until="domcontentloaded")
    page.wait_for_selector("#main-rail .sh-count", timeout=30000)
    _rail_toggle(page).click()
    page.evaluate("""() => {
      window.__rail = document.querySelector('#main-rail')
        || document.getElementById('main-rail-fallback');
      window.__waiting = window.__rail.querySelector('.sh-count');
    }""")
    baseline = _state(page)
    count = int(baseline["waitingCount"])
    _check(assertions, count > 0, "the dashboard exposes a nonzero waiting count")
    artifacts.append(_shot(page, "01-dashboard-before"))

    _navigate(assertions, page, artifacts, "02-inbox", "/inbox", "Inbox",
              baseline["loads"], count)
    _navigate(assertions, page, artifacts, "03-memory", "/memory", "Memory",
              baseline["loads"], count)
    _navigate(assertions, page, artifacts, "04-settings", "/settings", "Settings",
              baseline["loads"], count)

    page.locator("#conn-key-show").check()
    _check(assertions, page.locator("#conn-key").get_attribute("type") == "text",
           "the swapped Settings form keeps its existing key-reveal binding")
    artifacts.append(_shot(page, "05-settings-form-bound"))

    page.go_back()
    _wait_page(page, "/memory", "Memory")
    state = _state(page)
    _assert_persistent(assertions, state, baseline["loads"], "/memory", count)
    artifacts.append(_shot(page, "06-back-to-memory"))
    print("[pass] Back restores Memory without a document load", flush=True)

    page.go_forward()
    _wait_page(page, "/settings", "Settings")
    state = _state(page)
    _assert_persistent(assertions, state, baseline["loads"], "/settings", count)
    artifacts.append(_shot(page, "07-forward-to-settings"))
    print("[pass] Forward restores Settings without a document load", flush=True)

    loads = state["loads"]
    page.locator(f"{_rail_selector(page)} a[href='/']").click()
    page.wait_for_url(desk.base + "/")
    page.wait_for_function("before => window.__documentLoads > before", arg=loads)
    _check(assertions, _state(page)["loads"] == loads + 1,
           "the Dashboard boundary remains a full document load")
    artifacts.append(_shot(page, "08-dashboard-full-load"))
    print("[pass] Dashboard remains a full load", flush=True)

    loads = _state(page)["loads"]
    server_app.SPA_DIR = spa_dir
    page.locator(f"{_rail_selector(page)} a[href='/marketplace']").click()
    page.wait_for_url(desk.base + "/marketplace")
    page.wait_for_function("before => window.__documentLoads > before", arg=loads)
    page.wait_for_selector("#main-rail", timeout=30000)
    _check(assertions, _state(page)["loads"] == loads + 1,
           "the marketplace boundary remains a full document load")
    artifacts.append(_shot(page, "09-marketplace-full-load"))
    print("[pass] Marketplace remains a full load", flush=True)


def _no_script(browser, desk, artifacts: list[str], assertions: list[str]) -> None:
    context = browser.new_context(
        viewport={"width": 1280, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        token = desk.server.sessions.bootstrap_token()
        page.goto(f"{desk.base}/auth/{token}", wait_until="domcontentloaded")
        page.goto(desk.base + "/inbox", wait_until="domcontentloaded")
        rail_selector = _rail_selector(page)
        page.wait_for_selector(rail_selector, timeout=30000)
        links = page.locator(f"{rail_selector} a")
        _check(assertions, links.count() == 9,
               "scripting off still renders all nine server-rendered rail links")
        _check(assertions, page.locator(
            f"{rail_selector} a[href='/inbox'][aria-current='page']").count() == 1,
            "scripting off still renders the current-page marker")
        _check(assertions, page.locator(f"{rail_selector} a[href='/settings']").count() == 1,
               "scripting off keeps a working Settings link")
        artifacts.append(_shot(page, "10-no-script-rail"))
        print("[pass] no-script rail fallback", flush=True)
    finally:
        context.close()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "screenshots").mkdir(parents=True, exist_ok=True)
    (OUT / "screenshots" / "failure.png").unlink(missing_ok=True)
    for stale_video in OUT.glob("page@*.webm"):
        stale_video.unlink()
    folder = Path(tempfile.mkdtemp(prefix="defluff-rail-"))
    data_dir = folder / "data"
    data_dir.mkdir()
    keychain = folder / "rail-keychain.json"
    original_spa = server_app.SPA_DIR
    original_memory_spa = server_memory_api.SPA_DIR
    # Keep the server shell assets without an SPA entry or Memory islands:
    # Dashboard stays server-rendered and Memory remains a main-region swap.
    server_spa = folder / "server-spa"
    shutil.copytree(original_spa / "assets", server_spa / "assets")
    for name in ("memory-loop.js", "memory-graph.js"):
        (server_spa / "assets" / name).unlink()
    desk = readiness.Desk(data_dir, keychain)
    desk.login()
    artifacts: list[str] = []
    assertions: list[str] = []
    video_source = None
    browser = None
    context = None
    page = None
    playwright = sync_playwright().start()
    try:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            record_video_dir=str(OUT),
            record_video_size={"width": 1280, "height": 900},
        )
        context.add_init_script(
            "window.__documentLoads = Number(sessionStorage.getItem('railDocumentLoads') || 0) + 1;"
            " sessionStorage.setItem('railDocumentLoads', String(window.__documentLoads));")
        page = context.new_page()
        token = desk.server.sessions.bootstrap_token()
        page.goto(f"{desk.base}/auth/{token}", wait_until="domcontentloaded")
        _real_spa_memory(page, desk, artifacts, assertions)
        page.set_viewport_size({"width": 1280, "height": 900})
        server_app.SPA_DIR = server_spa
        server_memory_api.SPA_DIR = server_spa
        _run(page, desk, artifacts, assertions, original_spa)
        _no_script(browser, desk, artifacts, assertions)
        video = page.video
        context.close()
        context = None
        if video:
            video_source = Path(video.path())
        browser.close()
        browser = None
        if video_source and video_source.is_file():
            video_path = OUT / "rail-navigation.webm"
            shutil.move(str(video_source), str(video_path))
            artifacts.append(str(video_path))
        result = {"status": "passed", "assertions": assertions,
                  "artifacts": artifacts, "error": ""}
        (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"METRIC rail={len(assertions)} assertions", flush=True)
        return 0
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        if context:
            if page and not page.is_closed():
                try:
                    artifacts.append(_shot(page, "failure"))
                except Exception:
                    pass
            video = page.video if page else None
            context.close()
            context = None
            if video:
                video_source = Path(video.path())
        if browser:
            browser.close()
            browser = None
        if video_source and video_source.is_file():
            video_path = OUT / "rail-navigation.webm"
            if video_path.exists():
                video_path.unlink()
            shutil.move(str(video_source), str(video_path))
            artifacts.append(str(video_path))
        result = {"status": "failed", "assertions": assertions,
                  "artifacts": artifacts, "error": error}
        (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"RAIL FAILED: {error}", flush=True)
        return 1
    finally:
        playwright.stop()
        server_app.SPA_DIR = original_spa
        server_memory_api.SPA_DIR = original_memory_spa
        desk.close()
        readiness._remove(folder)


if __name__ == "__main__":
    raise SystemExit(main())
