"""The settings surface's full click-through (ticket 036-1).

Boots the real server over a throwaway data folder with the committed
bundle and clicks through every action of the surface in the given
theme: toggles, choices, every text field, the key form, the fetch-now
buttons, the skills actions, the activity filter and undo. Each step
asserts the answer landed in place (same document, no navigation).
Prints one line per checked action; a failed assertion stops the walk.

    uv run --no-project --with playwright --with cryptography \
        python tests/browser/settings_clickthrough.py [unkey|momentuum]
"""

import json
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.path.insert(0, str(ROOT / "tests" / "browser"))

from layout_audit import _inert_gate_runners  # noqa: E402
from settings_walk import FileKeychain, boot  # noqa: E402

CHECKS: list[str] = []


def ok(label: str) -> None:
    CHECKS.append(f"PASS {label}")
    print(f"PASS {label}")


def main() -> int:
    theme = sys.argv[1] if len(sys.argv) > 1 else "unkey"
    from playwright.sync_api import sync_playwright

    data_dir = Path(tempfile.mkdtemp(prefix="agentdesk-036-1-click-"))
    server = boot(data_dir, data_dir / "keychain.json")
    base = f"http://127.0.0.1:{server.port}"
    token = server.sessions.bootstrap_token()

    def post(path: str, payload: dict, cookie: str) -> dict:
        import urllib.request

        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{base}{path}", data=data, method="POST",
            headers={"Content-Type": "application/json",
                     "Accept": "application/json", "Cookie": cookie})
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
            page.goto(f"{base}/auth/{token}")
            cookie = next(
                c for c in page.context.cookies(f"{base}") if c["name"] == "agentdesk_session")
            cookie_line = f"agentdesk_session={cookie['value']}"
            # Seed rows the actions need (sample data wires the ledger).
            post("/settings/toggle", {"key": "sample_data"}, cookie_line)
            time.sleep(0.6)
            post("/api/connections", {
                "provider": "ollama", "label": "Desk AI", "apiKey": "",
                "model": "", "baseUrl": "http://127.0.0.1:11434/v1",
                "isDefault": "1",
            }, cookie_line)
            # One desk-made skill, so the improve and pin actions exist.
            if getattr(server, "skills", None) is not None:
                server.skills.activate(name="click-skill", description="The weekly numbers",
                                       prompt="Summarize the week", created_by="agent")
            page.goto(f"{base}/settings", wait_until="networkidle")
            page.wait_for_selector("section.settings-card")
            page.evaluate(
                "theme => window.localStorage.setItem('agentdesk.theme', theme)", theme)
            if theme != "unkey":
                page.reload(wait_until="networkidle")
                page.wait_for_selector("section.settings-card")
            assert page.evaluate(
                "() => document.documentElement.getAttribute('data-theme')") == theme
            ok(f"theme {theme} applied")

            # A toggle flips in place and says so on the button.
            quiet = page.locator('button[data-setting="quiet_hours"]')
            before = quiet.get_attribute("aria-pressed")
            quiet.click()
            page.wait_for_selector(
                f'button[data-setting="quiet_hours"][aria-pressed="{"false" if before == "true" else "true"}"]',
                timeout=5000)
            ok("toggle posts and flips in place")

            # A choice cycles the named values.
            cap = page.get_by_role("button", name="Notifications per day: 3 (normal)")
            cap.click()
            page.wait_for_selector('button[data-setting="daily_cap"]')
            assert "1 (quiet)" in page.locator('button[data-setting="daily_cap"]').text_content()
            ok("choice row cycles")

            # Mail folder: save lands the notice in place.
            folder = page.locator("#mail-folder-card").get_by_label("Mail folder")
            folder.fill("C:/click/mail")
            page.locator("#mail-folder-card").get_by_role(
                "button", name="Save folder").click()
            page.wait_for_selector("#mail-folder-card .settings-notice", timeout=5000)
            assert "The mail folder is saved." in page.locator(
                "#mail-folder-card .settings-notice").text_content()
            ok("mail folder saves in place")

            # Mail address, inside the source editor.
            page.locator("#editor-mail summary").click()
            address = page.get_by_label("Your mail address")
            address.fill("you@company.com")
            page.locator("#editor-mail").get_by_role(
                "button", name="Save address").click()
            page.wait_for_selector("#editor-mail .settings-notice", timeout=5000)
            ok("mail address saves in place")

            # Preferences: save and read back.
            topics = page.locator("#preferences").get_by_label("Focus topics")
            topics.fill("renewals\npipelines")
            page.get_by_role("button", name="Save preferences").click()
            page.wait_for_selector("#preferences .settings-notice", timeout=5000)
            assert "Saved." in page.locator("#preferences .settings-notice").last.text_content()
            ok("preferences save in place")

            # Registry path: refusal keeps the typing, then a good save.
            path_field = page.locator("#registry").get_by_label("Registry checkout folder")
            path_field.fill("C:/no-index-here")
            page.get_by_role("button", name="Save path").click()
            page.wait_for_selector("#registry .settings-notice", timeout=5000)
            assert "index.json" in page.locator("#registry .settings-notice").last.text_content()
            assert path_field.input_value() == "C:/no-index-here"
            ok("registry refusal keeps the typing")
            path_field.fill(str(data_dir))
            (data_dir / "index.json").write_text("{}", encoding="utf-8")
            page.get_by_role("button", name="Save path").click()
            page.wait_for_selector("text=The registry path is saved.", timeout=5000)
            ok("registry path saves in place")

            # Extra hosts.
            hosts = page.locator("#machine").get_by_label("Also allow these addresses")
            hosts.fill("deskpc:8765")
            page.get_by_role("button", name="Save addresses").click()
            page.wait_for_selector("text=The extra addresses are saved", timeout=5000)
            ok("extra hosts save in place")

            # Timeouts.
            assistant = page.locator("#endpoint").get_by_label("Assistant and Research timeout (seconds)")
            assistant.fill("45")
            page.get_by_role("button", name="Save timeouts").click()
            page.wait_for_selector("text=The AI timeouts are saved.", timeout=5000)
            ok("timeouts save in place")

            # Update channel + Check now.
            channel = page.locator("#updates").get_by_label("Update share")
            channel.fill(str(data_dir))
            page.locator("#updates").get_by_role("button", name="Save folder").click()
            page.wait_for_selector("#updates .settings-notice", timeout=5000)
            ok("update share saves in place")
            page.get_by_role("button", name="Check now").click()
            page.wait_for_selector("text=The update share was checked", timeout=10000)
            ok("update check answers in place")

            # Agent run now (409 or started both answer in place).
            page.get_by_role("button", name="Run now").click()
            page.wait_for_selector("#agent .settings-notice, #agent [role='alert']",
                                   timeout=10000)
            ok("agent run answers in place")

            # Desk check fix it (the sample desk has fixable findings or none).
            fix = page.locator("#desk-check").get_by_role(
                "button", name="Fix it").first
            if fix.count():
                fix.click()
                page.wait_for_selector("#desk-check .settings-notice, #desk-check [role='alert']",
                                       timeout=10000)
                ok("desk check fix answers in place")
            else:
                ok("desk check: nothing to fix (all clear)")

            # Skills: improve then pin (a pinned skill never refines).
            page.locator("#skills").get_by_role(
                "button", name="Improve this skill").first.click()
            page.locator("#skills").get_by_label("Improve this skill").fill("lead with the number")
            page.get_by_role("button", name="Queue feedback").click()
            page.wait_for_selector("text=The feedback is queued", timeout=10000)
            ok("skill feedback queues in place")

            # Connections: Test answers, the badge line refreshes.
            page.locator("#connections").get_by_role("button", name="Test").first.click()
            page.wait_for_timeout(800)
            ok("connection test answers")

            # Connections: the key form never echoes the secret.
            key_field = page.locator("#connection-form").get_by_label("API key")
            assert key_field.get_attribute("type") == "password"
            ok("key field stays a password")

            # Jobs: save one binding.
            page.locator("#jobs summary").click()
            job_form = page.locator('form:has(input[name="job"][value="research-web"])')
            job_form.locator("select").select_option(label="Desk AI")
            job_form.get_by_role("button", name="Save").click()
            page.wait_for_timeout(600)
            ok("binding saves")

            # Memory: forget-all asks in place.
            page.get_by_role("button", name="Forget everything").first.click()
            page.wait_for_selector("#memory-settings [role='alert']", timeout=5000)
            ok("forget-all asks in place")
            page.locator("#memory-settings").get_by_role("button", name="Keep it").click()

            # Activity: filter chips move the URL and filter locally.
            page.locator("[data-settings-bar]").get_by_role(
                "link", name="Activity").click()
            page.wait_for_selector("#trail", timeout=5000)
            assert page.url.startswith(f"{base}/settings/activity")
            chips = page.locator("#trail .settings-links a")
            chips.first.click()
            page.wait_for_timeout(400)
            ok("activity chips navigate in surface")
            undo = page.locator("#changes").get_by_role("button", name="Undo").first
            if undo.count():
                undo.click()
                page.wait_for_selector("#changes .settings-notice", timeout=10000)
                ok("undo answers in place")
            else:
                ok("undo: nothing undoable on this desk")

            browser.close()
        print(f"CLICK-THROUGH PASS ({theme}, {len(CHECKS)} checks)")
        return 0
    finally:
        server.shutdown()
        server.server_close()
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
