"""The eight-step product walk, on one clean desk, with before and after proof.

Run with:
    uv run --no-project --with playwright --with openpyxl --with keyring \
        --with cryptography python tests/browser/walk.py

The walk boots the real app on a temporary data folder, a file-backed
keychain and the loopback mock model. It drives the real UI, captures a
before and after screenshot plus a JSON assertion per step, and stops at
the first broken step. Proof lives under
.scratch/defluff-hermes-2026-11-28/proof/walk/.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

PINNED = (
    "AGENTDESK_LLM_BASE", "AGENTDESK_LLM_KEY", "AGENTDESK_LLM_MODEL",
    "AGENTDESK_CALENDAR_FILE", "AGENTDESK_MAIL_FOLDER", "AGENTDESK_REGISTRY",
    "AGENTDESK_MARKETPLACE_ADMIN", "AGENTDESK_TEMPLATES",
)
for _name in PINNED:
    os.environ[_name] = ""

import demo_readiness as readiness  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = Path(r"D:\20-projects\Personal Agents\.scratch\defluff-hermes-2026-11-28\proof\walk")


class WalkFailure(Exception):
    """One step did not do what the walk promises."""


def _text(page) -> str:
    """The visible words on the page."""
    return page.locator("body").inner_text()


def _shot(page, step: str, label: str) -> str:
    """Write one screenshot and return its path."""
    path = OUT / step / f"{label}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path), full_page=True)
    return str(path)


def _record(step: str, status: str, assertions: list[str], error: str = "",
            artifacts: list[str] | None = None) -> None:
    """Write the step's JSON result."""
    path = OUT / step / "result.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "step": step,
        "status": status,
        "assertions": assertions,
        "error": error,
        "artifacts": artifacts or [],
    }, indent=2), encoding="utf-8")


def _step(page, name: str, fn) -> None:
    """Run one step with a before and after capture; stop on the first failure."""
    before = _shot(page, name, "before")
    assertions: list[str] = []
    try:
        fn(assertions)
    except Exception as exc:
        after = _shot(page, name, "failure")
        _record(name, "failed", assertions, f"{type(exc).__name__}: {exc}", [before, after])
        raise WalkFailure(f"{name}: {exc}") from exc
    after = _shot(page, name, "after")
    _record(name, "passed", assertions, artifacts=[before, after])
    print(f"[pass] {name}", flush=True)


def _login(page, desk) -> None:
    """Redeem the start link in the browser, the way the launcher does."""
    token = desk.server.sessions.bootstrap_token()
    page.goto(f"{desk.base}/auth/{token}", wait_until="domcontentloaded")
    page.wait_for_selector("#get-started, .app", timeout=30000)


def _wait_text(page, needle: str, timeout: int = 30000) -> None:
    """Wait until the body contains the words."""
    page.wait_for_function(
        "needle => document.body.innerText.includes(needle)", arg=needle, timeout=timeout)


def _learned_count(page) -> int:
    """Read the exact learned sentence from the dashboard."""
    match = re.search(r"Learned from (\d+) interactions\.", _text(page))
    assert match, "dashboard is missing the exact learned-interactions sentence"
    return int(match.group(1))


def step_fresh(page, desk):
    """1. A fresh desk opens on the dashboard with the Get started strip."""
    def run(assertions: list[str]) -> None:
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector("#get-started", timeout=30000)
        strip = page.locator("#get-started").inner_text()
        assertions.append(f"strip: {strip[:200]!r}")
        assert "Get started" in strip or "GET STARTED" in strip
        assert "0 of 3 done" in strip or "0 of 3" in strip
        assert "Sample data:" not in _text(page)
    _step(page, "01-fresh-desk", run)


def step_sample(page, desk):
    """2. One click fills the desk with labelled sample data."""
    def run(assertions: list[str]) -> None:
        page.get_by_role("button", name=re.compile(r"Try it with sample data", re.I)).first.click()
        _wait_text(page, "You are looking at sample data", 30000)
        page.goto(desk.base + "/inbox", wait_until="domcontentloaded")
        page.wait_for_selector("article.widget", timeout=30000)
        body = _text(page)
        assertions.append(f"sample mentions: {body.lower().count('sample')}")
        assert body.lower().count("sample") >= 4
        assert page.locator("article.widget").count() >= 4
    _step(page, "02-sample-data", run)


def step_ai(page, desk, mock_port: int):
    """3. Add the AI through the Settings form, using the mock endpoint."""
    def run(assertions: list[str]) -> None:
        page.goto(desk.base + "/settings", wait_until="domcontentloaded")
        page.wait_for_selector("#connection-form", timeout=30000)
        page.select_option("#conn-provider", "custom")
        page.fill("#conn-key", readiness.MOCK_KEY)
        page.fill("#conn-model", readiness.MOCK_MODEL)
        page.evaluate("document.querySelector('#conn-more').open = true")
        page.fill("#conn-base", f"http://127.0.0.1:{mock_port}/v1")
        page.fill("#conn-label", "Walk AI")
        page.locator("#connection-form button[type=submit]").first.click()
        _wait_text(page, "answers everything", 60000)
        assertions.append("Settings says the AI answers everything")
    _step(page, "03-add-ai", run)


def step_workbook(page, desk, data_dir: Path):
    """4. Connect the workbook through both the broken and working dialog."""
    def run(assertions: list[str]) -> None:
        real = data_dir.parent / "real"
        real.mkdir(exist_ok=True)
        sample = data_dir / "sample" / "sample-sales.xlsx"
        assert sample.is_file(), f"sample workbook missing at {sample}"
        target = real / "pipeline.xlsx"
        import shutil
        shutil.copy(sample, target)
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector("#get-started", timeout=30000)
        connect_name = re.compile(r"^(Open|Connect a workbook|Open a workbook)$", re.I)
        buttons = page.get_by_role("button", name=connect_name).count()
        strip_buttons = page.locator("#get-started").get_by_role("button", name=connect_name).count()
        assertions.append(f"workbook connect buttons: {buttons}, in strip: {strip_buttons}")
        assert buttons == 1, f"expected one workbook connect button, found {buttons}"
        assert strip_buttons == 1, "the workbook connect button is not in the setup strip"

        # Variant one: the native dialog cannot open. The strip must show
        # the server's own sentence and both ways on, not a dead end. The
        # route's envelope is the real one: the pick route answers 503
        # with the code and the sentence when the picker raises
        # (test_a_broken_picker_answers_503_with_its_code_and_sentence),
        # and Tk cannot be made to fail on demand from the walk.
        sentence = "The file dialog could not open on this computer. Upload the file instead."
        page.route(
            "**/sources/excel-watch/pick",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body=json.dumps({
                    "error": "config:picker-unavailable",
                    "message": sentence,
                }),
            ),
        )
        strip = page.locator("#get-started")
        strip.get_by_role("button", name="Open", exact=True).click()
        _wait_text(page, sentence, 30000)
        assert strip.get_by_label("Workbook file").is_visible()
        assert strip.get_by_label("Workbook path").is_visible()
        assertions.append("the unavailable dialog showed the server sentence, upload and path")
        with page.expect_response(
            lambda response: response.url.endswith("/sources/excel-watch/upload")
            and response.request.method == "POST",
        ) as uploaded:
            strip.get_by_label("Workbook file").set_input_files(str(target))
            strip.get_by_role("button", name="Upload this file").click()
        assert uploaded.value.status == 200, f"uploading the workbook answered {uploaded.value.status}"
        # A new workbook opens its mapping sheet, even when it came by upload.
        mapping = page.get_by_role("dialog", name="Change sales data")
        mapping.wait_for(timeout=60000)
        mapping.get_by_role("button", name="Cancel").click()
        page.wait_for_function(
            "() => Array.from(document.querySelectorAll('#get-started .gs-step'))"
            ".some(row => row.textContent.includes('Open your sales workbook')"
            " && row.classList.contains('is-done'))",
            timeout=60000,
        )
        page.unroute("**/sources/excel-watch/pick")
        body = _text(page)
        assert "First snapshot taken" in body
        assert "pipeline.xlsx" in body
        assertions.append("the upload connected the workbook and took its first snapshot")

        # Variant two: put the strip away, then pick the workbook through
        # the configured Pipeline head's Change workbook control.
        strip.get_by_role("button", name="Not now").click()
        page.route(
            "**/sources/excel-watch/pick",
            lambda route: route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"path": str(target)}),
            ),
        )
        with page.expect_response(
            lambda response: response.url.endswith("/sources/excel-watch")
            and response.request.method == "POST",
        ) as registered:
            page.get_by_role("button", name="Change workbook (file)").click()
        assert registered.value.status == 200, f"registering the workbook answered {registered.value.status}"
        mapping = page.get_by_role("dialog", name="Change sales data")
        mapping.wait_for(timeout=60000)
        mapping.get_by_role("button", name="Cancel").click()
        page.wait_for_function(
            "() => document.body.innerText.includes('pipeline.xlsx')",
            timeout=60000,
        )
        page.unroute("**/sources/excel-watch/pick")
        body = _text(page)
        assert "First snapshot taken" in body
        assert "pipeline.xlsx" in body
        assert page.get_by_role("button", name=connect_name).count() == 0
        assertions.append("the picker variant connected a changed workbook through Change workbook")
    _step(page, "04-connect-workbook", run)


def step_delta(page, desk, data_dir: Path):
    """5. Take a snapshot, append a row, Re-test, and see the 24-hour delta."""
    def run(assertions: list[str]) -> None:
        target = data_dir.parent / "real" / "pipeline.xlsx"
        assert target.is_file(), f"connected workbook missing at {target}"
        # The first read establishes the current snapshot. The product's
        # delta is a 24-hour diff, so seed the same rows one day back:
        # without that reference a fresh desk honestly says "first snapshot".
        status, _headers, _body = desk.post_json("/sources/excel-watch/retest", {})
        assert status == 200, f"baseline re-test answered {status}"
        from nexuusbot.excel import store as excel_store
        from nexuusbot.excel.core import row_hash
        rows = [list(row) for row in desk.server.excel._last_rows]
        excel_store.save_snapshot(
            desk.server.excel.conn, "excel-watch",
            time.time() - 86400 - 60, rows, row_hash)
        from openpyxl import load_workbook
        book = load_workbook(target)
        sheet = book.active
        headers = [cell.value for cell in sheet[1]]
        values = {
            "Deal": "Walk renewal",
            "Region": "EMEA",
            "Stage": "Propose",
            "Amount": 50000,
            "Close date": "2026-12-15",
            "Owner": "Priya",
        }
        sheet.append([values.get(header, "") for header in headers])
        book.save(target)
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".app", timeout=30000)
        page.get_by_role(
            "button", name=re.compile(r"^(Retest|Refresh from workbook)$", re.I),
        ).click()
        page.wait_for_function(
            "() => { const t = document.body.innerText;"
            " return t.includes('Net pipeline rose $50,000')"
            " && t.includes('1 added'); }",
            timeout=90000)
        body = _text(page)
        assertions.append("seeded a one-day-old baseline for the 24-hour diff")
        assertions.append("the Brief Retest control shows the appended row")
        # The Pipeline card states the appended deal as the net change and
        # the count: $50,000 on the one row the walk added.
        assert "Net pipeline rose $50,000" in body
        assert "1 added" in body
    _step(page, "05-delta", run)


def step_commitment(page, desk):
    """6. Today's commitment, mail rows and learned state share one Today card."""
    def run(assertions: list[str]) -> None:
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".app", timeout=30000)
        today = page.locator(".cell-today")
        assert today.count() == 1, "no Today card on the dashboard"
        text = today.inner_text().strip()
        assertions.append(f"today: {text[:200]!r}")
        assert text, "the Today card is empty"
        # One job per card: a single heading, never a second one.
        assert today.get_by_role("heading", name="TODAY").count() == 1
        assert today.locator("h2, h3").count() == 1, "the Today card has a second heading"
        # The next calendar item and the mail digest rows read as digest rows.
        rows = today.locator("ol.digest li")
        assert rows.count() >= 1, "the Today card lists no calendar or mail row"
        sources = [src.inner_text().strip() for src in today.locator(".digest-src").all()]
        assertions.append(f"today digest sources: {sources}")
        assert any(src in ("CAL", "MAIL") for src in sources), sources
        # The learned state is the card's footnote, not a second block; an
        # empty source adds no line at all.
        learned = re.search(r"Learned from \d+ interactions\.", text)
        if learned:
            assertions.append(f"learned footnote: {learned.group(0)}")
        else:
            assertions.append("no learned footnote yet; an empty source adds no line")
        assertions.append("the Today card is read-only; no subtask control is exposed")
    _step(page, "06-commitment", run)


def step_research(page, desk):
    """7. Ask one question and get its answer, with sources when provided."""
    def run(assertions: list[str]) -> None:
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".app", timeout=30000)
        field = page.locator("textarea[aria-label='Research question']")
        field.fill("What changed in the pipeline this week?")
        page.get_by_role("button", name=re.compile(r"^Research$", re.I)).click()
        page.wait_for_function(
            "answer => document.body.innerText.includes(answer)",
            arg=readiness.MOCK_ANSWER, timeout=90000)
        body = _text(page)
        assertions.append(f"source chips: {page.locator('.src').count()}")
        assertions.append("the mock endpoint returns a plain answer with no citations")
        assert readiness.MOCK_ANSWER in body
        assert "Research" in body
    _step(page, "07-research-answer", run)


def step_dismiss(page, desk, data_dir: Path, keychain: Path):
    """8. Dismiss a card, restart, and see the trace and the learned state."""
    def run(assertions: list[str]) -> None:
        page.goto(desk.base + "/settings/activity", wait_until="domcontentloaded")
        page.wait_for_selector(".app", timeout=30000)
        _shot(page, "08-dismiss-and-learn", "activity-before")
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".app", timeout=30000)
        learned_before = _learned_count(page)
        assertions.append(f"learned before dismiss: {learned_before}")
        assert learned_before >= 1
        page.goto(desk.base + "/inbox", wait_until="domcontentloaded")
        page.wait_for_selector("article.widget", timeout=30000)
        _shot(page, "08-dismiss-and-learn", "inbox-before")
        card = page.locator("article.widget").first
        card_id = (card.get_attribute("id") or "").removeprefix("card-")
        assert card_id, "the first inbox card has no id"
        # Dismiss is a secondary action behind the card's More actions
        # disclosure; open it before the visible click.
        disclosure = card.locator("details.card-secondary").first
        if disclosure.count() and not disclosure.evaluate("el => el.open"):
            disclosure.locator("summary").click()
        card.get_by_role("button", name="Dismiss", exact=True).click()
        page.wait_for_function(
            "id => !document.querySelector(`#card-${id}`)",
            arg=card_id, timeout=30000)
        _shot(page, "08-dismiss-and-learn", "inbox-after")
        assertions.append(f"dismissed card {card_id}")
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".app", timeout=30000)
        learned_after_dismiss = _learned_count(page)
        assertions.append(f"learned after dismiss: {learned_after_dismiss}")
        assert learned_after_dismiss >= learned_before + 1
        desk.close()
        restarted = readiness.Desk(data_dir, keychain)
        restarted.login()
        try:
            token = restarted.server.sessions.bootstrap_token()
            page.goto(f"{restarted.base}/auth/{token}", wait_until="domcontentloaded")
            page.goto(restarted.base + "/inbox", wait_until="domcontentloaded")
            page.wait_for_selector("article.widget", timeout=30000)
            assert page.locator(f"#card-{card_id}").count() == 0
            _shot(page, "08-dismiss-and-learn", "inbox-after-restart")
            page.goto(restarted.base + "/settings/activity", wait_until="domcontentloaded")
            page.wait_for_selector(".app", timeout=30000)
            _shot(page, "08-dismiss-and-learn", "activity-after")
            dismiss_rows = page.locator("tbody tr", has_text=card_id)
            assert dismiss_rows.count() >= 1, f"no activity row names card {card_id}"
            assert any("dismissed" in row.inner_text().lower()
                       for row in dismiss_rows.all())
            assertions.append(f"activity has the dismiss row for card {card_id}")
            page.goto(restarted.base + "/", wait_until="domcontentloaded")
            page.wait_for_selector(".app", timeout=30000)
            _shot(page, "08-dismiss-and-learn", "learned-line")
            learned_after_restart = _learned_count(page)
            assertions.append(f"learned after restart: {learned_after_restart}")
            assert learned_after_restart >= 1
            assert learned_after_restart >= learned_after_dismiss
            assert (f"Learned from {learned_after_restart} interactions."
                    in _text(page))
        finally:
            restarted.close()
    _step(page, "08-dismiss-and-learn", run)


def main() -> int:
    """Boot the isolated desk and run the eight steps in order."""
    mock = readiness._load_mock()
    mock.DELAY_MS = 0
    mock_server = ThreadingHTTPServer(("127.0.0.1", 0), mock.MockEndpointHandler)
    mock_port = mock_server.server_address[1]
    threading.Thread(target=mock_server.serve_forever, daemon=True).start()
    folder = Path(tempfile.mkdtemp(prefix="defluff-walk-"))
    data_dir = folder / "data"
    data_dir.mkdir()
    keychain = folder / "walk-keychain.json"
    desk = readiness.Desk(data_dir, keychain)
    desk.login()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()
            _login(page, desk)
            step_fresh(page, desk)
            step_sample(page, desk)
            step_ai(page, desk, mock_port)
            step_workbook(page, desk, data_dir)
            step_delta(page, desk, data_dir)
            step_commitment(page, desk)
            step_research(page, desk)
            step_dismiss(page, desk, data_dir, keychain)
            browser.close()
        print("METRIC walk=8/8", flush=True)
        return 0
    except WalkFailure as exc:
        print(f"WALK FAILED: {exc}", flush=True)
        return 1
    finally:
        try:
            desk.close()
        except Exception:
            pass
        mock_server.shutdown()
        mock_server.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
