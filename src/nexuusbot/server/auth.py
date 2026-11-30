"""Session bootstrap: one install-lifetime token exchanged for a hardened cookie.

The start command opens the browser at /auth/<token>; exchanging it sets an
HttpOnly, SameSite=Strict session cookie that every later request must
carry (research A9.2 rule 8). The bootstrap token is kept in the local data
folder so the original link and the 401 page's recovery action still work
after a server restart. Sessions remain process-local and expire after 12
hours. The cookie carries no Secure flag on purpose: the surface is
plain-http loopback by design, and some browsers drop Secure cookies
received over http:// even for 127.0.0.1.
"""

import os
import re
import secrets
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from nexuusbot.server.core import BOOTSTRAP_TOKEN_FILE, COOKIE_NAME, SESSION_MAX_AGE

SESSION_LIFETIME_ERROR = "session expired"
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


def _new_token() -> str:
    """256 bits of entropy, URL-safe by construction."""
    return secrets.token_urlsafe(32)


def _valid_token(token: str) -> bool:
    """Whether a value has the exact shape of a generated bootstrap token."""
    return bool(_TOKEN_PATTERN.fullmatch(token))


def _read_token(path: Path) -> str:
    """Read and validate a saved token without ever replacing a bad one."""
    token = path.read_text(encoding="ascii").strip()
    if not _valid_token(token):
        raise ValueError(f"invalid bootstrap token in {path}")
    return token


def bootstrap_token_path(data_dir: Path | str) -> Path:
    """The install's persistent bootstrap token, beside its other local data."""
    return Path(data_dir) / BOOTSTRAP_TOKEN_FILE


def _load_or_create_token(path: Path) -> str:
    """Load the install token, creating it owner-only if this is the first boot.

    A complete owner-only temporary file is published atomically without replacing
    an existing token, so two starting processes agree and never read a partial
    write. A malformed or unreadable file fails startup instead of silently rotating
    a link the user may still need. POSIX mode 0600 protects the bearer token; Windows
    inherits the user profile's ACL, as the app's other local key file does.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        token = _read_token(path)
    except FileNotFoundError:
        token = _new_token()
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=path.parent,
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(token.encode("ascii"))
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if os.name == "nt":
                    os.rename(temporary, path)
                else:
                    os.link(temporary, path)
            except FileExistsError:
                pass
            token = _read_token(path)
        finally:
            temporary.unlink(missing_ok=True)
    os.chmod(path, 0o600)
    return token


class SessionStore:
    """Mints and validates sessions behind a mutex.

    The bootstrap token belongs to the install, not the process. Sessions are
    opaque random ids with a wall-clock expiry; the clock is injectable so tests
    can freeze or advance time without sleeping.
    """

    def __init__(
        self,
        max_age: int = SESSION_MAX_AGE,
        clock: Callable[[], float] = time.time,
        token_path: Path | str | None = None,
    ) -> None:
        """Start with the install's bootstrap token and no live sessions.

        max_age and clock are per-instance so a test can freeze or advance time; the
        real process keeps the 12-hour session lifetime. Without token_path the token
        stays process-local, which keeps isolated unit stores independent.
        """
        self._max_age = max_age
        self._clock = clock
        self._bootstrap_token = (
            _load_or_create_token(Path(token_path))
            if token_path is not None else _new_token()
        )
        self._sessions: dict[str, float] = {}
        self._lock = threading.Lock()

    def bootstrap_token(self) -> str:
        """The token the auth URL carries for the life of this install.

        It is never rotated and never expires: reopening auth_path is the recovery
        when the cookie is lost or the server restarts, so the token has to outlive
        every session it mints.
        """
        return self._bootstrap_token

    def auth_path(self) -> str:
        """The path the start command opens the browser at."""
        return f"/auth/{self._bootstrap_token}"

    def exchange(self, token: str) -> str | None:
        """Exchange the bootstrap token for a fresh session id, or None."""
        if (
            not _valid_token(token)
            or not secrets.compare_digest(token, self._bootstrap_token)
        ):
            return None
        sid = _new_token()
        with self._lock:
            self._prune()
            self._sessions[sid] = self._clock() + self._max_age
        return sid

    def validate(self, session_id: str | None) -> bool:
        """True when the cookie value names a live, unexpired session."""
        if not session_id:
            return False
        with self._lock:
            expiry = self._sessions.get(session_id)
            if expiry is None:
                return False
            if self._clock() >= expiry:
                del self._sessions[session_id]
                return False
        return True

    def _prune(self) -> None:
        """Drop expired sessions; caller holds the lock."""
        now = self._clock()
        expired = [sid for sid, exp in self._sessions.items() if now >= exp]
        for sid in expired:
            del self._sessions[sid]

    def cookie_header(self, session_id: str) -> str:
        """The Set-Cookie line for a minted session."""
        return (
            f"{COOKIE_NAME}={session_id}; HttpOnly; SameSite=Strict; "
            f"Path=/; Max-Age={self._max_age}"
        )


def session_id_from_cookie(cookie_header: str | None) -> str | None:
    """Pull the session id out of a request's Cookie header, if any."""
    if not cookie_header:
        return None
    for part in cookie_header.split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE_NAME and value:
            return value
    return None
