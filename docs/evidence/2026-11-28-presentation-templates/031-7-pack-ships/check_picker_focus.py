"""Check the Agents template picker's native keyboard order in a real browser.

Run from the repository root with the same ephemeral environment as the layout
audit:

    uv run --no-project --with playwright --with keyring --with cryptography \
        python -I docs/evidence/2026-11-28-presentation-templates/031-7-pack-ships/check_picker_focus.py

The desk uses a fresh temporary data folder, a file-backed stand-in keychain and
the loopback mock model. No real desk, keychain or model key is read.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
AUDIT_PATH = REPO / "tools" / "layout_audit.py"
EXPECTED = [
    ("starter", "Starter"),
    ("executive", "Executive review"),
    ("working", "Working session"),
    ("minimal", "Minimal"),
]


def _load_audit():
    """Load the layout audit's isolated boot helpers without running its CLI."""
    spec = importlib.util.spec_from_file_location("picker_layout_audit", AUDIT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load tools/layout_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    """Boot the isolated desk, assert keyboard order, and print the evidence."""
    from playwright.sync_api import sync_playwright

    audit = _load_audit()
    tmp_root = Path(tempfile.mkdtemp(prefix="agentdesk-picker-focus-"))
    mock = None
    desk = None
    try:
        mock, mock_port = audit._start_mock()
        audit._pin_environment(tmp_root / "data", "full", mock_port)
        if str(REPO / "src") not in sys.path:
            sys.path.insert(0, str(REPO / "src"))
        desk = audit._boot_desk("full", tmp_root)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    viewport={"width": 1024, "height": 800},
                    device_scale_factor=1, reduced_motion="reduce")
                page = context.new_page()
                guard_started: list[dict] = []
                guard_held: list = []
                audit._install_request_guard(page, guard_started, guard_held)
                exchange = context.request.get(
                    desk["base"] + "/auth/" + desk["token"], max_redirects=0)
                assert exchange.status == 303, exchange.status
                page.goto(desk["base"] + "/agents",
                          wait_until="domcontentloaded", timeout=60000)
                radios = page.locator('input[name="template"]')
                assert radios.count() == len(EXPECTED)
                facts = radios.evaluate_all(
                    "els => els.map(el => ({value: el.value, "
                    "name: el.getAttribute('aria-label'), disabled: el.disabled}))")
                assert facts == [
                    {"value": value, "name": name, "disabled": False}
                    for value, name in EXPECTED
                ], facts

                page.locator("#brief-presentation").focus()
                page.keyboard.press("Tab")
                entered = page.evaluate(
                    "({value: document.activeElement.value, "
                    "name: document.activeElement.name})")
                assert entered == {"value": "starter", "name": "template"}, entered

                arrow_order = []
                for index, (value, _name) in enumerate(EXPECTED):
                    active = page.evaluate(
                        "({value: document.activeElement.value, "
                        "name: document.activeElement.name})")
                    assert active == {"value": value, "name": "template"}, active
                    arrow_order.append(value)
                    if index < len(EXPECTED) - 1:
                        page.keyboard.press("ArrowRight")

                page.keyboard.press("Tab")
                left = page.evaluate(
                    "({value: document.activeElement.value, "
                    "name: document.activeElement.name})")
                assert left == {"value": "dark", "name": "variant"}, left
                assert guard_held == [], guard_held
                print(json.dumps({
                    "check": "Agents template picker keyboard order",
                    "viewport": [1024, 800],
                    "browser": browser.version,
                    "tab_from_topic": entered,
                    "arrow_order": arrow_order,
                    "tab_after_group": left,
                    "external_requests": guard_started,
                    "result": "PASS",
                }, indent=2))
            finally:
                browser.close()
    finally:
        if desk is not None:
            server = desk["server"]
            server.shutdown()
            server.server_close()
            audit._close_stores(server)
        if mock is not None:
            mock.shutdown()
            mock.server_close()
        shutil.rmtree(tmp_root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
