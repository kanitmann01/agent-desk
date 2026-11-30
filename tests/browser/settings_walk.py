"""The settings surface's browser walk (ticket 036-1, issue #488).

Boots the real server on an ephemeral port over a throwaway data folder
(never the user's ~/.agent-desk), logs in through the bootstrap token,
and drives the committed SPA's /settings and /settings/activity in
Chromium: every section in both themes, a toggle in flight with its
busy state, and an Activity undo in flight. Screenshots land in the
ticket's evidence folder; the temp data folder is removed at the end.

Run (Git Bash):

    AGENTDESK_EVIDENCE_OUT="docs/evidence/2026-11-29-one-surface" \
    uv run --no-project --with playwright python tests/browser/settings_walk.py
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

OUT = Path(os.environ.get(
    "AGENTDESK_EVIDENCE_OUT",
    str(ROOT / "docs" / "evidence" / "2026-11-29-one-surface")))

from layout_audit import _inert_gate_runners  # noqa: E402


class FileKeychain:
    """The keyring module's three methods over a JSON file."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        try:
            self.secrets: dict[str, str] = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            self.secrets = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.secrets), encoding="utf-8")

    def get_password(self, service: str, username: str):
        return self.secrets.get(f"{service}|{username}")

    def set_password(self, service: str, username: str, secret: str) -> None:
        self.secrets[f"{service}|{username}"] = secret
        self._save()

    def delete_password(self, service: str, username: str) -> None:
        self.secrets.pop(f"{service}|{username}", None)
        self._save()


def boot(data_dir: Path, keychain_file: Path):
    """The real server on port=0 over this data folder, polls included."""
    from nexuusbot.keys.secrets import KeychainSecrets
    from nexuusbot.server import app as server_app

    os.environ["AGENTDESK_DATA"] = str(data_dir)
    server = server_app.create_server(
        port=0,
        keychain=KeychainSecrets(backend=FileKeychain(keychain_file)),
        gate_runners=_inert_gate_runners())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server_app.start_background_polls(server)
    return server


def seed(server) -> None:
    """Give the surface real rows: a saved AI, mail, preferences,
    sample content (whose wiring lands in the ledger with an undo)."""
    import http.cookiejar
    import urllib.request

    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    token = server.sessions.bootstrap_token()
    with opener.open(f"http://127.0.0.1:{server.port}/auth/{token}", timeout=60) as response:
        response.read()

    def post(path: str, payload: dict) -> dict:
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"http://127.0.0.1:{server.port}{path}", data=data, method="POST",
            headers={"Content-Type": "application/json",
                     "Accept": "application/json"})
        with opener.open(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))

    post("/settings/toggle", {"key": "sample_data"})
    time.sleep(1.0)  # the seed's capture pass settles before the shots
    post("/api/connections", {
        "provider": "ollama", "label": "Desk AI", "apiKey": "",
        "model": "", "baseUrl": "http://127.0.0.1:11434/v1",
        "isDefault": "1",
    })
    post("/settings/mail/folder", {"folder": "C:/Users/demo/mail-exports"})
    post("/settings/mail/address", {"address": "you@company.com"})
    post("/settings/preferences", {
        "chart": "bar", "replyTone": "warm", "replyLength": "short",
        "insightDensity": "normal", "focusTopics": "renewals\npipelines",
        "prepMinutes": "20",
    })
    post("/settings/toggle", {"key": "quiet_hours"})


def main() -> int:
    from playwright.sync_api import sync_playwright

    data_dir = Path(tempfile.mkdtemp(prefix="agentdesk-036-1-"))
    keychain_file = data_dir / "keychain.json"
    OUT.mkdir(parents=True, exist_ok=True)
    server = None
    try:
        server = boot(data_dir, keychain_file)
        base = f"http://127.0.0.1:{server.port}"
        token = server.sessions.bootstrap_token()
        seed(server)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            # Log in once; the session cookie carries every later page.
            page.goto(f"{base}/auth/{token}")

            def set_theme(theme: str) -> None:
                page.evaluate(
                    "theme => window.localStorage.setItem('agentdesk.theme', theme)",
                    theme)

            def settings_shot(name: str) -> None:
                page.goto(f"{base}/settings", wait_until="networkidle")
                page.wait_for_selector("section.settings-card")
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / name), full_page=True)
                print(f"shot {name}")

            # Dark (the default Unkey theme), then light (Momentuum).
            settings_shot("01-settings-dark.png")
            set_theme("momentuum")
            settings_shot("01-settings-light.png")

            # The Activity sub-tab, same surface.
            def activity_shot(name: str) -> None:
                page.goto(f"{base}/settings/activity", wait_until="networkidle")
                page.wait_for_selector("#changes")
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / name), full_page=True)
                print(f"shot {name}")

            activity_shot("02-settings-activity-dark.png")
            activity_shot("02-settings-activity-light.png")
            set_theme("unkey")

            # A toggle in flight: hold the post open past the busy gate
            # so the pending verb is visible, then let it through.
            def hold(route, request):
                time.sleep(1.2)
                route.continue_()

            page.route("**/settings/toggle", hold)
            page.goto(f"{base}/settings", wait_until="networkidle")
            page.wait_for_selector('button[data-setting="calendar_enabled"]')
            page.get_by_role("button", name="Calendar reading: On").click()
            page.wait_for_selector('button[data-setting="calendar_enabled"][aria-busy="true"]',
                                   timeout=5000)
            page.wait_for_timeout(300)
            page.locator("#desk").scroll_into_view_if_needed()
            page.screenshot(path=str(OUT / "03-toggle-in-flight.png"))
            print("shot 03-toggle-in-flight.png")
            page.unroute("**/settings/toggle")
            page.wait_for_selector('button[data-setting="calendar_enabled"][aria-busy="true"]',
                                   state="detached", timeout=10000)

            # An Activity undo in flight, same hold on its route.
            page.route("**/api/ledger/undo", hold)
            page.goto(f"{base}/settings/activity", wait_until="networkidle")
            page.wait_for_selector("#changes button")
            page.locator("#changes").get_by_role("button", name="Undo").first.click()
            page.wait_for_selector("#changes button[aria-busy='true']", timeout=5000)
            page.wait_for_timeout(300)
            page.locator("#changes").scroll_into_view_if_needed()
            page.screenshot(path=str(OUT / "04-activity-undo-in-flight.png"))
            print("shot 04-activity-undo-in-flight.png")
            page.unroute("**/api/ledger/undo")

            browser.close()
        print("SETTINGS WALK PASS")
        return 0
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
