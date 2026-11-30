"""Microsoft sign-in: auth code + PKCE against a fake token endpoint.

No test reaches Microsoft: the token endpoint is a function that
records what it was sent, the keychain is MemoryKeychain, and Graph
reads replay an empty page. What must hold: the PKCE pair matches, a
state that did not start here is refused, the refresh token lands in
the keychain (in pieces, since a Windows credential is small), no token
reaches a response, a log line or the activity log, the admin-consent
codes produce the one-time-approval sentence and link, and disconnect
empties the keychain.
"""

import base64
import hashlib
import json
import logging
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness

from nexuusbot.keys.secrets import KeychainSecrets, MemoryKeychain
from nexuusbot.microsoft.oauth import (
    CONSENT_NEEDED,
    NOT_CONFIGURED,
    SCOPES,
    MicrosoftAccount,
    MicrosoftConfig,
    SignInError,
    config_from_env,
)

ACCESS = "AT-sentinel-access-token"
REFRESH = "RT-sentinel-" + "r" * 2600  # longer than one Windows credential
CLAIMS = base64.urlsafe_b64encode(json.dumps({"preferred_username": "kanit@contoso.com"}).encode()).decode().rstrip("=")
ID_TOKEN = f"e30.{CLAIMS}.sig"
CONFIG = MicrosoftConfig("11111111-2222-3333-4444-555555555555")


class FakeTokenEndpoint:
    def __init__(self, reply=None):
        self.calls = []
        self.reply = reply or {"access_token": ACCESS, "refresh_token": REFRESH,
                               "id_token": ID_TOKEN, "expires_in": 3600}

    def __call__(self, url, fields):
        self.calls.append((url, dict(fields)))
        return dict(self.reply)


def account(post=None, config=CONFIG, vault=None):
    vault = vault if vault is not None else MemoryKeychain()
    return MicrosoftAccount(KeychainSecrets(vault), config=lambda: config,
                            post=post or FakeTokenEndpoint(),
                            get_json=lambda url, headers=None: {"value": []}), vault


def sign_in(acct, code="the-code"):
    url = acct.begin("http://localhost:8765/oauth/microsoft/callback")
    state = parse_qs(urlsplit(url).query)["state"][0]
    acct.finish({"state": state, "code": code})
    return url


def test_the_authorize_url_carries_pkce_scopes_and_state():
    post = FakeTokenEndpoint()
    acct, _ = account(post)
    url = sign_in(acct)
    query = parse_qs(urlsplit(url).query)
    assert url.startswith("https://login.microsoftonline.com/organizations/oauth2/v2.0/authorize?")
    assert query["scope"] == [SCOPES]
    assert query["code_challenge_method"] == ["S256"]
    verifier = post.calls[0][1]["code_verifier"]
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert query["code_challenge"] == [expected]
    assert post.calls[0][1]["grant_type"] == "authorization_code"
    assert "client_secret" not in post.calls[0][1]  # a public client


def test_a_sign_in_saves_the_refresh_token_in_pieces_and_reads_it_back():
    acct, vault = account()
    sign_in(acct)
    assert acct.connected()
    assert acct.status()["account"] == "kanit@contoso.com"
    assert all(len(secret) <= 1000 for secret in vault.secrets.values())
    assert acct._saved()["refresh_token"] == REFRESH
    assert acct.access_token() == ACCESS


def test_a_state_that_did_not_start_here_is_refused():
    post = FakeTokenEndpoint()
    acct, vault = account(post)
    acct.begin("http://localhost:8765/oauth/microsoft/callback")
    with pytest.raises(SignInError):
        acct.finish({"state": "forged", "code": "x"})
    assert post.calls == [] and vault.secrets == {}


def test_a_state_is_single_use():
    acct, _ = account()
    url = acct.begin("http://localhost:8765/oauth/microsoft/callback")
    state = parse_qs(urlsplit(url).query)["state"][0]
    acct.finish({"state": state, "code": "a"})
    with pytest.raises(SignInError):
        acct.finish({"state": state, "code": "a"})


def test_an_expired_access_token_is_refreshed_and_the_new_refresh_token_kept():
    now = [1000.0]
    post = FakeTokenEndpoint()
    acct, _ = account(post)
    acct.clock = lambda: now[0]
    sign_in(acct)
    now[0] += 4000
    post.reply = {"access_token": "AT-2", "refresh_token": "RT-2", "expires_in": 3600}
    assert acct.access_token() == "AT-2"
    assert post.calls[-1][1]["grant_type"] == "refresh_token"
    assert post.calls[-1][1]["refresh_token"] == REFRESH
    assert acct._saved() == {"refresh_token": "RT-2", "account": "kanit@contoso.com"}


def test_a_revoked_refresh_token_disconnects():
    now = [1000.0]
    post = FakeTokenEndpoint()
    acct, vault = account(post)
    acct.clock = lambda: now[0]
    sign_in(acct)
    now[0] += 4000
    post.reply = {"error": "invalid_grant", "error_description": "AADSTS700082: expired"}
    with pytest.raises(SignInError):
        acct.access_token()
    assert not acct.connected() and vault.secrets == {}


@pytest.mark.parametrize("code", ["AADSTS65001", "AADSTS90094", "AADSTS90095"])
def test_admin_consent_codes_ask_for_a_one_time_approval(code):
    acct, _ = account()
    url = acct.begin("http://localhost:8765/oauth/microsoft/callback")
    state = parse_qs(urlsplit(url).query)["state"][0]
    with pytest.raises(SignInError):
        acct.finish({"state": state, "error": "consent_required",
                     "error_description": f"{code}: The user or administrator has not consented."})
    status = acct.status()
    assert status["error"] == CONSENT_NEEDED
    assert status["adminConsentUrl"] == (
        "https://login.microsoftonline.com/organizations/adminconsent?client_id=" + CONFIG.client_id)


def test_disconnect_clears_the_keychain():
    acct, vault = account()
    sign_in(acct)
    acct.disconnect()
    assert vault.secrets == {} and not acct.connected()


def test_unconfigured_desks_say_so():
    acct, _ = account(config=None)
    with pytest.raises(SignInError, match="client ID"):
        acct.begin("http://localhost:8765/oauth/microsoft/callback")
    assert acct.status()["configured"] is False
    assert NOT_CONFIGURED


def test_the_config_reads_the_client_id_and_defaults_the_tenant():
    assert config_from_env({}) is None
    assert config_from_env({"AGENTDESK_MS_CLIENT_ID": "abc"}) == MicrosoftConfig("abc", "organizations")
    assert config_from_env({"AGENTDESK_MS_CLIENT_ID": "abc", "AGENTDESK_MS_TENANT": "contoso.com"}).tenant == "contoso.com"


# -- over the wire -----------------------------------------------------------

@pytest.fixture
def wired():
    acct, vault = account()
    booted = server_harness.Booted(microsoft=acct)
    try:
        yield booted, acct, vault
    finally:
        booted.close()


def _connect(booted, auth):
    status, headers, _ = booted.request("GET", "/sources/calendar-bridge/microsoft/connect", auth)
    assert status == 302
    return headers["Location"]


def test_connect_and_callback_store_the_token_and_never_echo_it(wired, caplog):
    booted, acct, vault = wired
    caplog.set_level(logging.DEBUG)
    auth = booted.exchange()
    location = _connect(booted, auth)
    query = parse_qs(urlsplit(location).query)
    assert query["redirect_uri"] == [f"http://localhost:{booted.port}/oauth/microsoft/callback"]
    # Microsoft sends the browser to localhost, without the 127.0.0.1 cookie.
    status, headers, body = booted.request(
        "GET", f"/oauth/microsoft/callback?code=c&state={query['state'][0]}",
        {"Host": f"localhost:{booted.port}"})
    assert status == 302
    assert headers["Location"] == f"http://127.0.0.1:{booted.port}/walkthrough/calendar"
    assert acct.connected()
    page = booted.request("GET", "/walkthrough/calendar", auth)[2].decode()
    dump = "\n".join(booted.server.audit_conn.iterdump())
    for secret in (ACCESS, REFRESH[:40]):
        assert secret not in body.decode() + json.dumps(headers) + page
        assert secret not in caplog.text
        assert secret not in dump
    deadline = time.time() + 3  # the background calendar pass settles
    while time.time() < deadline and booted.server.calendar._feeder_status is None:
        time.sleep(0.05)
    assert booted.server.calendar._feeder_status["collector"] == "microsoft"
    # Mail switched on and reads the account's header folder, not Settings'.
    assert booted.server.settings.get("mail_enabled") is True
    assert booted.server.mail.folder_provider().endswith("outlook-mail")


def test_a_callback_with_a_forged_state_connects_nothing(wired):
    booted, acct, vault = wired
    booted.exchange()
    status, headers, _ = booted.request(
        "GET", "/oauth/microsoft/callback?code=c&state=forged", {"Host": f"localhost:{booted.port}"})
    assert status == 302 and not acct.connected() and vault.secrets == {}


def test_the_callback_still_refuses_a_foreign_host(wired):
    booted, _, _ = wired
    status, _, _ = booted.request("GET", "/oauth/microsoft/callback?state=x", {"Host": "evil.example"})
    assert status == 403


def test_connect_without_a_client_id_lands_on_the_connect_page():
    acct, _ = account(config=None)
    booted = server_harness.Booted(microsoft=acct)
    try:
        assert _connect(booted, booted.exchange()) == "/walkthrough/calendar"
    finally:
        booted.close()


def test_disconnect_over_the_wire_clears_the_keychain(wired):
    booted, acct, vault = wired
    sign_in(acct)
    status, _, body = booted.post_json("/oauth/microsoft/disconnect", {}, booted.exchange())
    assert status == 200 and json.loads(body) == {"connected": False}
    assert vault.secrets == {}
