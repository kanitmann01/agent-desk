"""Microsoft sign-in: authorization code with PKCE over plain urllib.

The desk is a public client (no secret ships): the browser signs in at
login.microsoftonline.com, Microsoft redirects to the desk's loopback
callback with a code, and the desk trades it for tokens with the PKCE
verifier only it holds. The refresh token goes to the OS keychain; the
access token lives in memory for its hour. No token ever reaches a
response, a log line or the activity log: errors carry the AADSTS code
and a sentence, nothing Microsoft sent back verbatim.
"""

import base64
import hashlib
import json
import logging
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from nexuusbot.microsoft.graph import urllib_get_json

LOG = logging.getLogger(__name__)

SCOPES = "openid offline_access User.Read Calendars.Read Mail.ReadBasic"
CALLBACK_PATH = "/oauth/microsoft/callback"
CONNECTION_ID = "microsoft-graph"
STATE_TTL_S = 600.0
# Windows Credential Manager caps one secret near 1280 characters, and a
# refresh token can be longer, so the secret is stored in pieces.
CHUNK = 1000
CONSENT_CODES = ("AADSTS65001", "AADSTS90094", "AADSTS90095")

NOT_CONFIGURED = (
    "Outlook sign-in is not set up on this desk yet: it needs the app's"
    " client ID (AGENTDESK_MS_CLIENT_ID in ~/.agent-desk/config.env)."
)
CONSENT_NEEDED = "Your organisation needs to approve this app once."
STALE_STATE = "That sign-in did not start here or took too long. Press Connect Outlook again."
NOT_CONNECTED = "No Microsoft account is connected."
NO_KEYCHAIN = "The sign-in worked, but this computer's keychain refused to keep it."


@dataclass(frozen=True)
class MicrosoftConfig:
    client_id: str
    tenant: str = "organizations"

    @property
    def authority(self) -> str:
        """The v2.0 endpoint root for this tenant."""
        return f"https://login.microsoftonline.com/{self.tenant}/oauth2/v2.0"

    @property
    def admin_consent_url(self) -> str:
        """The link an admin opens to approve this app for the organisation."""
        return f"https://login.microsoftonline.com/{self.tenant}/adminconsent?" + urlencode(
            {"client_id": self.client_id})


def config_from_env(environ=None) -> MicrosoftConfig | None:
    """The app registration from AGENTDESK_MS_CLIENT_ID / AGENTDESK_MS_TENANT, or None."""
    environ = os.environ if environ is None else environ
    client_id = environ.get("AGENTDESK_MS_CLIENT_ID", "").strip()
    if not client_id:
        return None
    return MicrosoftConfig(client_id, environ.get("AGENTDESK_MS_TENANT", "").strip() or "organizations")


class SignInError(Exception):
    """A sign-in or refresh that did not work, in words safe to show."""


def post_form(url: str, fields: dict) -> dict:
    """POST a form and return the JSON reply; an error reply is returned, not raised."""
    request = Request(url, data=urlencode(fields).encode("ascii"),
                      headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            return json.load(exc)
        except ValueError:
            return {"error": f"http_{exc.code}"}
    except URLError as exc:
        raise SignInError(f"Microsoft sign-in could not be reached ({exc.reason}).") from None


def _challenge(verifier: str) -> str:
    """The PKCE S256 challenge for a verifier."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _account_name(id_token: str) -> str:
    """preferred_username from the id token, for display only (not verified)."""
    try:
        payload = id_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return str(claims.get("preferred_username") or claims.get("name") or "")
    except (IndexError, ValueError, AttributeError):
        return ""


class MicrosoftAccount:
    """One connected Microsoft account: begin, finish, refresh, disconnect."""

    def __init__(self, keychain, config=config_from_env, post=post_form, clock=time.time,
                 get_json=None):
        """Every side effect is injected: keychain, config, token POST, clock, Graph GET."""
        self.keychain = keychain
        self.config = config
        self.post = post
        self.clock = clock
        self._pending: dict[str, tuple[str, str, float]] = {}
        self._access = ("", 0.0)
        self._lock = threading.Lock()
        self.error = ""
        self.consent_url = ""
        # Graph reads ride this account's token; tests replay pages instead.
        self.get_json = get_json or urllib_get_json(self.access_token)

    # -- keychain ------------------------------------------------------
    def _saved(self) -> dict | None:
        """The saved refresh token and account name, or None when not connected."""
        head = self.keychain.fetch(CONNECTION_ID)
        if not head:
            return None
        try:
            parts = [self.keychain.fetch(f"{CONNECTION_ID}/{i}") or "" for i in range(int(head))]
            return json.loads("".join(parts))
        except ValueError:
            return None

    def _save(self, saved: dict) -> bool:
        """Store the secret in pieces, count last, so a half write reads as absent."""
        text = json.dumps(saved)
        parts = [text[i:i + CHUNK] for i in range(0, len(text), CHUNK)]
        ok = all(self.keychain.store(f"{CONNECTION_ID}/{i}", part) for i, part in enumerate(parts))
        return ok and self.keychain.store(CONNECTION_ID, str(len(parts)))

    def configured(self) -> bool:
        """Whether a client ID is set on this desk."""
        return self.config() is not None

    def connected(self) -> bool:
        """Whether a refresh token is saved."""
        return self._saved() is not None

    # -- the sign-in -----------------------------------------------------
    def begin(self, redirect_uri: str) -> str:
        """The Microsoft authorize URL for one sign-in; remembers its state and verifier."""
        config = self.config()
        if config is None:
            raise SignInError(NOT_CONFIGURED)
        now = self.clock()
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
        with self._lock:
            self._pending = {k: v for k, v in self._pending.items() if now - v[2] < STATE_TTL_S}
            self._pending[state] = (verifier, redirect_uri, now)
        return f"{config.authority}/authorize?" + urlencode({
            "client_id": config.client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "response_mode": "query",
            "scope": SCOPES,
            "state": state,
            "code_challenge": _challenge(verifier),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        })

    def finish(self, query: dict) -> None:
        """Complete a sign-in from the callback's query; raises SignInError."""
        with self._lock:
            pending = self._pending.pop(str(query.get("state", "")), None)
        if pending is None or self.clock() - pending[2] >= STATE_TTL_S:
            raise SignInError(STALE_STATE)
        if query.get("error"):
            self._fail(f"{query.get('error')} {query.get('error_description', '')}")
        config = self.config()
        if config is None:
            raise SignInError(NOT_CONFIGURED)
        verifier, redirect_uri, _ = pending
        reply = self.post(f"{config.authority}/token", {
            "client_id": config.client_id,
            "grant_type": "authorization_code",
            "code": str(query.get("code", "")),
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
            "scope": SCOPES,
        })
        self._accept(reply, account=_account_name(str(reply.get("id_token", ""))))

    def access_token(self) -> str:
        """A live access token, refreshed with the saved refresh token when due."""
        with self._lock:
            token, expires = self._access
            if token and self.clock() < expires:
                return token
            saved, config = self._saved(), self.config()
            if saved is None or config is None:
                raise SignInError(NOT_CONNECTED if config else NOT_CONFIGURED)
            reply = self.post(f"{config.authority}/token", {
                "client_id": config.client_id,
                "grant_type": "refresh_token",
                "refresh_token": saved.get("refresh_token", ""),
                "scope": SCOPES,
            })
            if reply.get("error") == "invalid_grant":
                # Revoked or expired for good: forget it so the card offers Connect again.
                self._forget()
            return self._accept(reply, account=saved.get("account", ""))

    def _accept(self, reply: dict, account: str) -> str:
        """Keep the tokens from a token reply and return the access token."""
        token = reply.get("access_token")
        if not token:
            self._fail(f"{reply.get('error', '')} {reply.get('error_description', '')}")
        refresh = reply.get("refresh_token")
        if refresh and not self._save({"refresh_token": refresh, "account": account}):
            self.error = NO_KEYCHAIN
            raise SignInError(NO_KEYCHAIN)
        self._access = (token, self.clock() + float(reply.get("expires_in", 3600)) - 60)
        self.error = self.consent_url = ""
        return token

    def _fail(self, detail: str):
        """Record a safe sentence (and the consent link when due) and raise it."""
        codes = re.findall(r"AADSTS\d+", detail)
        config = self.config()
        if any(code in CONSENT_CODES for code in codes) and config is not None:
            self.error, self.consent_url = CONSENT_NEEDED, config.admin_consent_url
        else:
            first = codes[0] if codes else (detail.split() or ["unknown"])[0][:40]
            self.error, self.consent_url = f"Microsoft sign-in did not finish ({first}).", ""
        LOG.warning("microsoft sign-in failed: %s", codes or "no AADSTS code")
        raise SignInError(self.error)

    # -- disconnect and status ---------------------------------------------
    def _forget(self) -> None:
        """Remove every keychain piece and the cached access token."""
        head = self.keychain.fetch(CONNECTION_ID)
        count = int(head) if head and head.isdigit() else 0
        for i in range(count):
            self.keychain.forget(f"{CONNECTION_ID}/{i}")
        self.keychain.forget(CONNECTION_ID)
        self._access = ("", 0.0)

    def disconnect(self) -> None:
        """Forget the account and any pending error."""
        with self._lock:
            self._forget()
            self.error = self.consent_url = ""

    def status(self) -> dict:
        """What a card may show: never a token."""
        saved = self._saved()
        return {
            "configured": self.configured(),
            "connected": saved is not None,
            "account": (saved or {}).get("account", ""),
            "error": self.error,
            "adminConsentUrl": self.consent_url,
        }
