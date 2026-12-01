"""The surgical walk: the user-facing deal-breakers, driven through the real UI.

Run with:
    uv run --no-project --with playwright --with openpyxl --with keyring \
        --with cryptography python tests/browser/surgical_walk.py

Boots the real app over a fresh temporary data folder, with a file-backed
stand-in keychain and the shipped Workbook tracker installed through the
app's own registry route. It then drives the browser through seven steps,
capturing one screenshot and a JSON of the visible assertions per step.
Proof lives under
D:/20-projects/Personal Agents/agent-desk/.scratch/wiring-surgical/proof/walk/.

The walk stops at the first step that does not do what it promises, so a
red step is the product bug, not a later cascade.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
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

OUT = Path(r"D:\20-projects\Personal Agents\agent-desk\.scratch\wiring-surgical\proof\walk")

TEXT_AMOUNT_REASON = 'the amount column "Amount" has no numbers in its first 50 rows'
ASK_FIRST = ["Send email", "Delete your data", "Uninstall a plugin", "Install a plugin"]
FACT = "The Acme renewal is due December 15."
UNDO_SENTENCE = "You can undo this for 30 seconds."
WEEK_COPY = "Copy the week"


class WalkFailure(Exception):
    """One step did not do what the walk promises."""


def _text(page) -> str:
    """The visible words on the page."""
    return page.locator("body").inner_text()


def _shot(page, step: str, label: str) -> None:
    """Write one extra screenshot beside the step's own."""
    path = OUT / step / f"{label}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path), full_page=True)


def _wait_text(page, needle: str, timeout: int = 30000) -> None:
    """Wait until the body contains the words."""
    page.wait_for_function(
        "needle => document.body.innerText.includes(needle)", arg=needle, timeout=timeout)


def _record(step: str, status: str, visible: dict, assertions: list[str],
            error: str = "") -> None:
    """Write one step's JSON result."""
    path = OUT / step / f"{step}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "step": step,
        "status": status,
        "assertions": assertions,
        "visible": visible,
        "error": error,
    }, indent=2, ensure_ascii=False), encoding="utf-8")


def _step(page, name: str, fn) -> None:
    """Run one step, capture its screenshot and JSON, stop on the first failure."""
    visible: dict = {}
    assertions: list[str] = []
    try:
        fn(assertions, visible)
    except Exception as exc:
        shot = OUT / name / f"{name}.png"
        shot.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(shot), full_page=True)
        _record(name, "failed", visible, assertions, f"{type(exc).__name__}: {exc}")
        raise WalkFailure(f"{name}: {exc}") from exc
    shot = OUT / name / f"{name}.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(shot), full_page=True)
    _record(name, "passed", visible, assertions)
    print(f"[pass] {name}", flush=True)


def _login(page, desk) -> None:
    """Redeem the start link in the browser, the way the launcher does."""
    token = desk.server.sessions.bootstrap_token()
    page.goto(f"{desk.base}/auth/{token}", wait_until="domcontentloaded")
    page.wait_for_selector("#get-started, .app", timeout=30000)


def _install_tracker(desk) -> dict:
    """Install the shipped Workbook tracker through the app's registry route."""
    status, _headers, body = desk.post_json("/api/registry/install", {"id": "excel-report"})
    assert status == 200, f"installing excel-report answered {status}: {body[:200]!r}"
    result = json.loads(body.decode("utf-8"))
    assert result.get("ok"), f"the registry install was refused: {result}"
    return {"id": result["id"], "version": result["version"], "pilot": result["pilot"]}


def _craft_workbook(path: Path) -> None:
    """Two sheets: the first has text amounts, the second is the chosen reading."""
    from openpyxl import Workbook

    book = Workbook()
    decoy = book.active
    decoy.title = "Declared first"
    decoy.append(["Deal", "Region", "Stage", "Amount", "Close date", "Owner"])
    decoy.append(["Old renewal", "AMER", "Won", "TBD", "2026-05-01", "Sam"])
    decoy.append(["Archived bid", "EMEA", "Lost", "n/a", "2026-06-01", "Ana"])
    chosen = book.create_sheet("Archive first")
    chosen.append(["Deal", "Region", "Stage", "Amount", "Close date", "Owner"])
    chosen.append(["Acme", "AMER", "Propose", 10, "2026-12-15", "Priya"])
    chosen.append(["Bolt", "EMEA", "Qualify", 20, "2027-01-10", "Jon"])
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def step_boot(page, desk):
    """1. Boot the app: the dashboard loads on a fresh desk."""
    def run(assertions: list[str], visible: dict) -> None:
        response = page.goto(desk.base + "/", wait_until="domcontentloaded")
        assert response is not None and response.ok, "the dashboard answered a failed request"
        page.wait_for_selector("#get-started", timeout=30000)
        strip = page.locator("#get-started").inner_text()
        body = _text(page)
        visible["title"] = page.title()
        visible["strip"] = strip[:300]
        assertions.append("GET / answered 200")
        assertions.append("the Get started strip is on the dashboard")
        assert "The dashboard did not load" not in body
        assert "GET STARTED" in strip
        assert "Three steps and your desk is ready" in strip
    _step(page, "01-boot", run)


def step_workbook(page, desk, book: Path):
    """2. Upload a two-sheet workbook through the tracker setup; it names the chosen sheet."""
    def run(assertions: list[str], visible: dict) -> None:
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".tracker-card", timeout=30000)
        page.locator(".tracker-card").get_by_role("button", name="Set up").click()
        dialog = page.get_by_role("dialog", name="Set up this tracker")
        dialog.wait_for(timeout=30000)
        dialog.get_by_role("button", name="Upload a file instead").click()
        dialog.get_by_label("Workbook file").set_input_files(str(book))
        dialog.get_by_role("button", name="Upload this file").click()
        sheet = dialog.get_by_label("Sheet", exact=True)
        sheet.wait_for(timeout=60000)
        sheet.select_option("Archive first")
        dialog.get_by_text("Acme", exact=True).wait_for(timeout=60000)
        dialog.get_by_role("radio", name="Value column").click()
        dialog.locator(".preview-grid thead").get_by_role("button", name="Amount", exact=True).click()
        dialog.get_by_role("radio", name="Row label").click()
        dialog.locator(".preview-grid thead").get_by_role("button", name="Deal", exact=True).click()
        dialog.get_by_role("button", name="Continue").click()
        dialog.get_by_role("button", name="Confirm", exact=True).click()
        dialog.wait_for(state="hidden", timeout=60000)
        page.wait_for_function(
            "() => { const f = document.querySelector('.tracker-card .figure');"
            " return f && f.textContent.trim() === '30'; }", timeout=60000)
        card = page.locator(".tracker-card").first.inner_text()
        figure = page.locator(".tracker-card .figure").first.inner_text().strip()
        label = page.locator(".tracker-card .figure-unit").first.inner_text().strip()
        caption = page.locator(".tracker-card .cell-foot").first.inner_text().strip()
        hero = page.locator(".cell-hero").inner_text()
        note = page.locator(".cell-hero .pipeline-note").inner_text().strip()
        visible.update({
            "trackerCard": card,
            "figure": figure,
            "figureLabel": label,
            "caption": caption,
            "heroLabel": page.locator(".cell-hero .brief-label").inner_text().strip(),
            "heroNote": note,
        })
        assertions.append(f"tracker figure {figure!r} labelled {label!r}")
        assertions.append(f"caption {caption!r}")
        assert figure == "30"
        assert label == "Total"
        assert "Archive first" in caption
        assert "pipeline.xlsx" in caption
        assert "2 rows" in caption
        assert re.search(r"read (just now|\d)", caption), "the caption carries no read time"
        assert "Archive first" in card
        assert "Net change in pipeline" in hero
        assert "Last read" in note
    _step(page, "02-workbook-total", run)


def step_mapping(page, desk):
    """3. A text amount column is refused beside the column, then fixed."""
    def run(assertions: list[str], visible: dict) -> None:
        # The strip holds the hero's setup walk; Not now puts it away so the
        # configured Pipeline head offers its Change data (mapping) control.
        page.get_by_role("button", name="Not now").click()
        button = page.get_by_role("button", name="Change data (mapping)")
        button.wait_for(timeout=30000)
        button.click()
        dialog = page.get_by_role("dialog", name="Change sales data")
        dialog.wait_for(timeout=30000)
        page.get_by_label("Sheet", exact=True).select_option("Declared first")
        dialog.get_by_text("TBD", exact=True).wait_for(timeout=60000)
        chips = page.evaluate(
            "() => Object.fromEntries(Array.from(document.querySelectorAll('[data-role-chip]'))"
            ".map(n => [n.getAttribute('data-role-chip'), n.textContent.trim()]))")
        assert chips["amount"].endswith("Amount"), f"amount chip: {chips['amount']!r}"
        dialog.get_by_role("button", name="Save and re-test").click()
        alert = dialog.get_by_role("alert")
        alert.wait_for(timeout=30000)
        reason = alert.inner_text().strip()
        beside = page.locator(".sales-map-grid th").filter(has_text="Amount") \
            .locator("[data-column-reason]").inner_text().strip()
        visible["chips"] = chips
        visible["reason"] = reason
        visible["reasonBesideColumn"] = beside
        assertions.append(f"refusal {reason!r}")
        assertions.append(f"reason beside the Amount header {beside!r}")
        assert reason == TEXT_AMOUNT_REASON
        assert beside == TEXT_AMOUNT_REASON
        _shot(page, "03-mapping-reason", "refusal")
        # Fix it: read the numeric sheet again and save.
        page.get_by_label("Sheet", exact=True).select_option("Archive first")
        page.locator('.sales-map-grid').get_by_text("Acme", exact=True).wait_for(timeout=60000)
        dialog.get_by_role("button", name="Save and re-test").click()
        dialog.wait_for(state="hidden", timeout=60000)
        page.wait_for_function(
            "() => { const f = document.querySelector('.tracker-card .figure');"
            " return f && f.textContent.trim() === '30'; }", timeout=60000)
        figure = page.locator(".tracker-card .figure").first.inner_text().strip()
        hero = page.locator(".cell-hero").inner_text()
        visible["fixedFigure"] = figure
        assertions.append(f"after the fix the total is {figure!r}")
        assert figure == "30"
        assert "Net change in pipeline" in hero
    _step(page, "03-mapping-reason", run)


def step_unreadable(page, desk):
    """4. A broken workbook still loads: the hero names the cause and the last good read."""
    def run(assertions: list[str], visible: dict) -> None:
        status = desk.get_json("/api/dashboard")["sales"]["status"]
        path = Path(status["path"])
        assert path.is_file(), f"connected workbook missing at {path}"
        path.rename(path.with_name(path.name + ".moved"))
        page.get_by_role("button", name="Refresh from workbook").click()
        page.wait_for_function(
            "() => { const n = document.querySelector('.cell-hero .pipeline-note');"
            " return n && n.textContent.includes('Last good read'); }", timeout=60000)
        note = page.locator(".cell-hero .pipeline-note").inner_text().strip()
        label = page.locator(".cell-hero .brief-label").inner_text().strip()
        value = page.locator(".cell-hero .figure, .cell-hero .value").first.inner_text().strip()
        visible.update({"causeNote": note, "heroLabel": label, "heroValue": value})
        assertions.append(f"hero note {note!r}")
        assert "Net change in pipeline" in label
        assert "Can't read the workbook" in note
        assert "Last good read" in note
        assert value == "-", f"a figure was invented for an unreadable workbook: {value!r}"
        # A plain refresh of the dashboard must still render the page.
        response = page.reload(wait_until="domcontentloaded")
        assert response is not None and response.ok, "the refreshed dashboard answered a failed request"
        page.wait_for_selector("#dashboard-main", timeout=30000)
        body = _text(page)
        note = page.locator(".cell-hero .pipeline-note").inner_text().strip()
        value = page.locator(".cell-hero .figure, .cell-hero .value").first.inner_text().strip()
        visible["afterReload"] = {"note": note, "value": value,
                                  "failedRequestCopy": "The dashboard did not load" in body}
        assertions.append("a plain dashboard reload still renders the page")
        assert "The dashboard did not load" not in body
        assert "could not reach its own server" not in note
        assert "Can't read the workbook" in note
        assert "Last good read" in note
        assert value == "-"
    _step(page, "04-unreadable-workbook", run)


def step_mail(page, desk):
    """5. Accepting a mail draft names the outbox and says nothing was sent."""
    def run(assertions: list[str], visible: dict) -> None:
        status, _headers, body = desk.post_json("/inbox/cards", {
            "kind": "suggestion",
            "origin": "Walk mail",
            "title": "Reply to Priya about the board deck",
            "body": "Priya asked for the board deck.",
            "actionLabel": "Write to outbox",
            "draft": "The deck is ready for Monday.",
            "meta": {"mailDraft": {
                "messageId": "<original@example.com>",
                "to": "priya@example.com",
                "subject": "Re: Board deck",
            }},
        })
        assert status == 201, f"seeding the mail card answered {status}: {body[:200]!r}"
        card_id = json.loads(body.decode("utf-8"))["id"]
        page.goto(desk.base + "/inbox", wait_until="domcontentloaded")
        card = page.locator(f"article#card-{card_id}")
        card.wait_for(timeout=30000)
        card.get_by_role("button", name="Write to outbox").click()
        _wait_text(page, "Nothing was sent.", 60000)
        notice = page.locator('.page-status[data-outcome="success"]').first.inner_text().strip()
        outbox = str(Path(desk.server.outbox_dir))
        mail_files = sorted(p.name for p in Path(outbox).glob("*.eml"))
        visible.update({"notice": notice, "outbox": outbox, "emlFiles": mail_files})
        assertions.append("the confirmation is a success status line")
        assertions.append(f"the outbox holds {mail_files}")
        assert "Wrote the draft to the outbox at" in notice
        assert outbox in notice
        assert notice.endswith("Nothing was sent.")
        assert mail_files, "the acceptance wrote no .eml file"
        assert page.locator("button[data-accept]").count() == 0
    _step(page, "05-mail-nothing-sent", run)


def step_week(page, desk):
    """6. Copy the week line, and the clipboard matches the visible sentence."""
    def run(assertions: list[str], visible: dict) -> None:
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector(".wc-week-text", timeout=30000)
        week = page.locator(".wc-week-text").first.inner_text().strip()
        assert week.startswith("This week:"), f"week line: {week!r}"
        page.context.grant_permissions(
            ["clipboard-read", "clipboard-write"], origin=desk.base)
        button = page.locator("button.wc-week-copy").first
        assert button.inner_text().strip() == WEEK_COPY
        button.click()
        page.wait_for_function(
            "() => document.querySelector('button.wc-week-copy').textContent.trim() === 'Copied'",
            timeout=10000)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        visible.update({"weekLine": week, "clipboard": clip})
        assertions.append(f"week line {week!r}")
        assertions.append("the copy action turned into Copied")
        assert clip == week, f"clipboard {clip!r} does not match visible {week!r}"
    _step(page, "06-week-copy", run)


def step_ask_first(page, desk):
    """7. The four ask-first lines on the strip and Settings; the 30 second undo sentence."""
    def run(assertions: list[str], visible: dict) -> None:
        page.goto(desk.base + "/", wait_until="domcontentloaded")
        page.wait_for_selector("#dashboard-main", timeout=30000)
        finish = page.locator("button.finish-setup")
        finish.wait_for(timeout=30000)
        finish.click()
        page.wait_for_selector("#get-started .gs-ask-first", timeout=30000)
        strip_lines = [item.strip() for item in page.locator(
            '#get-started ul[aria-label="Asks first before"] li').all_inner_texts()]
        visible["stripAskFirst"] = strip_lines
        assertions.append(f"strip list {strip_lines}")
        assert strip_lines == ASK_FIRST

        page.goto(desk.base + "/settings", wait_until="domcontentloaded")
        page.wait_for_selector("#agent", timeout=60000)
        _wait_text(page, "It still asks first before:", 60000)
        settings_lines = [item.strip() for item in page.locator("#agent .ask-first li").all_inner_texts()]
        visible["settingsAskFirst"] = settings_lines
        assertions.append(f"Settings list {settings_lines}")
        assert settings_lines == ASK_FIRST

        status, _headers, body = desk.post_json("/memory/add", {"text": FACT})
        assert status == 201, f"saving a fact answered {status}: {body[:200]!r}"
        page.goto(desk.base + "/memory", wait_until="domcontentloaded")
        page.wait_for_selector("#memory-loop-root", timeout=30000)
        _wait_text(page, FACT, 60000)
        row = page.locator("li.ml-row", has_text=FACT).first
        row.get_by_role("button", name=re.compile("Forget")).click()
        dialog = page.locator('.ml-dialog[aria-labelledby="ml-dialog-h"]')
        dialog.wait_for(timeout=60000)
        title = dialog.locator("#ml-dialog-h").inner_text().strip()
        notes = [n.strip() for n in dialog.locator("p.ml-note").all_inner_texts()]
        window_s = desk.get_json("/api/memory/loop")["undoWindowS"]
        visible.update({"dialogTitle": title, "dialogNotes": notes, "undoWindowS": window_s})
        assertions.append(f"memory dialog notes {notes}")
        assertions.append(f"server undo window {window_s}")
        assert title == FACT
        assert UNDO_SENTENCE in notes
        assert window_s == 30
    _step(page, "07-ask-first-undo", run)


def main() -> int:
    """Boot the isolated desk and run the seven steps in order."""
    OUT.mkdir(parents=True, exist_ok=True)
    log: list[str] = []

    def say(line: str) -> None:
        print(line, flush=True)
        log.append(line)

    folder = Path(tempfile.mkdtemp(prefix="surgical-walk-"))
    data_dir = folder / "data"
    data_dir.mkdir()
    keychain = folder / "walk-keychain.json"
    book = folder / "pipeline.xlsx"
    _craft_workbook(book)
    desk = readiness.Desk(data_dir, keychain)
    desk.login()
    try:
        installed = _install_tracker(desk)
        say(f"installed {installed['id']} v{installed['version']} pilot={installed['pilot']}")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1100})
            page = context.new_page()
            _login(page, desk)
            step_boot(page, desk)
            step_workbook(page, desk, book)
            step_mapping(page, desk)
            step_unreadable(page, desk)
            step_mail(page, desk)
            step_week(page, desk)
            step_ask_first(page, desk)
            browser.close()
        say("METRIC walk=7/7")
        return 0
    except WalkFailure as exc:
        say(f"WALK FAILED: {exc}")
        return 1
    finally:
        (OUT / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        try:
            desk.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
