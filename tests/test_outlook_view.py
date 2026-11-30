"""The one Connect Outlook control and where it shows.

States: not set up on this desk (disabled, says why), connect, connected
and synced N minutes ago, and the organisation's one-time approval with
the admin consent link to copy. The dashboard payload carries the same
status for the React strip and brief.
"""

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import json

import server_harness
from test_microsoft_oauth import CONFIG, account

from nexuusbot.server.outlook_view import CONNECT_PATH, outlook_connect_html, synced_text

NOW = 1_800_000_000.0
BASE = {"configured": True, "connected": False, "account": "", "error": "",
        "adminConsentUrl": "", "syncedTs": None}


def test_an_unconfigured_desk_shows_the_button_disabled_and_why():
    out = outlook_connect_html({**BASE, "configured": False}, NOW)
    assert "disabled>Connect Outlook</button>" in out
    assert "Not configured." in out and "AGENTDESK_MS_CLIENT_ID" in out
    assert CONNECT_PATH not in out


def test_a_configured_desk_offers_one_connect_link():
    assert f"href='{CONNECT_PATH}'>Connect Outlook</a>" in outlook_connect_html(BASE, NOW)


def test_a_connected_desk_says_when_it_last_synced():
    out = outlook_connect_html({**BASE, "connected": True, "account": "kanit@contoso.com",
                                "syncedTs": NOW - 7 * 60}, NOW)
    assert "kanit@contoso.com" in out and "Synced 7 min ago." in out
    assert "action='/oauth/microsoft/disconnect'" in out
    assert synced_text(NOW - 20, NOW) == "Synced just now."
    assert synced_text(None, NOW).startswith("Connected.")


def test_a_consent_error_names_the_one_time_approval_and_the_link():
    url = "https://login.microsoftonline.com/organizations/adminconsent?client_id=abc"
    out = outlook_connect_html({**BASE, "error": "Your organisation needs to approve this app once.",
                                "adminConsentUrl": url}, NOW)
    assert "Your organisation needs to approve this app once." in out
    assert f"readonly value='{url}'" in out


def test_a_consent_refusal_lands_on_the_connect_page_with_the_admin_link():
    acct, _ = account()
    booted = server_harness.Booted(microsoft=acct)
    try:
        auth = booted.exchange()
        location = booted.request("GET", CONNECT_PATH, auth)[1]["Location"]
        state = parse_qs(urlsplit(location).query)["state"][0]
        booted.request("GET", f"/oauth/microsoft/callback?state={state}&error=consent_required"
                       "&error_description=AADSTS65001%3A+admin+approval+required",
                       {"Host": f"localhost:{booted.port}"})
        page = booted.request("GET", "/walkthrough/calendar", auth)[2].decode()
        assert "Your organisation needs to approve this app once." in page
        assert CONFIG.admin_consent_url.replace("&", "&amp;") in page or CONFIG.admin_consent_url in page
        dashboard = json.loads(booted.request("GET", "/api/dashboard", auth)[2])
        assert dashboard["setup"]["outlook"]["adminConsentUrl"] == CONFIG.admin_consent_url
    finally:
        booted.close()
