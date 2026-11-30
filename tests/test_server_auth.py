"""Auth and hardening tests through the real HTTP seam.

Every test here drives the actual server over an actual socket: the
acceptance criteria for the walking skeleton are written against the API,
not against internals.
"""

import os
import socket
import stat
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.server.auth import SessionStore, session_id_from_cookie


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def test_request_without_session_cookie_is_rejected(booted):
    status, _headers, _body = booted.request("GET", "/", booted.host_header())
    assert status == 401


def test_token_bootstrap_yields_a_working_session_cookie(booted):
    headers = booted.exchange()
    status, _headers, _body = booted.request("GET", "/", headers)
    assert status == 200


def test_exchange_sets_the_hardened_cookie(booted):
    status, headers, _body = booted.request(
        "GET", f"/auth/{booted.token()}", booted.host_header()
    )
    assert status == 303
    cookie = headers["Set-Cookie"]
    assert cookie.startswith("agentdesk_session=")
    assert "HttpOnly" in cookie
    assert "SameSite=Strict" in cookie
    assert "Path=/" in cookie


def test_exchange_redirects_to_the_dashboard(booted):
    status, headers, _body = booted.request(
        "GET", f"/auth/{booted.token()}", booted.host_header()
    )
    assert status == 303
    assert headers["Location"] == "/"


def test_wrong_bootstrap_token_is_rejected_without_a_cookie(booted):
    status, headers, _body = booted.request(
        "GET", "/auth/not-the-token", booted.host_header()
    )
    assert status == 403
    assert "Set-Cookie" not in headers


def test_invalid_cookie_value_is_rejected(booted):
    headers = booted.host_header() | {"Cookie": "agentdesk_session=forged"}
    status, _headers, _body = booted.request("GET", "/", headers)
    assert status == 401


def test_session_required_page_recovers_to_the_requested_page(booted):
    requested = "/inbox?notice=hello%20there&kind=ok"
    status, headers, body = booted.request(
        "GET", requested, booted.host_header())
    assert status == 401
    assert "Cache-Control" not in headers or "no-store" in headers["Cache-Control"]
    page = body.decode("utf-8")
    action = f"/auth/{booted.token()}?{urlencode({'return_to': requested})}"
    assert f'href="{action}"' in page
    assert "Reconnect" in page
    assert "Open Nexuus Bot from its shortcut" not in page

    status, headers, _body = booted.request("GET", action, booted.host_header())
    assert status == 303
    assert headers["Location"] == requested
    cookie = headers["Set-Cookie"].split(";")[0]
    status, _headers, _body = booted.request(
        "GET", requested, booted.host_header() | {"Cookie": cookie})
    assert status == 200


def test_expired_form_post_recovers_to_a_page_not_the_post_endpoint(booted):
    status, _headers, body = booted.post_json(
        "/settings/toggle", {"key": "sample_data"}, booted.host_header())
    assert status == 401
    action = f"/auth/{booted.token()}?return_to=%2F"
    assert f'href="{action}"' in body.decode("utf-8")
    status, headers, _body = booted.request("GET", action, booted.host_header())
    assert status == 303
    assert headers["Location"] == "/"


def test_auth_recovery_rejects_an_external_return_address(booted):
    action = f"/auth/{booted.token()}?return_to=https%3A%2F%2Fevil.example"
    status, headers, _body = booted.request("GET", action, booted.host_header())
    assert status == 303
    assert headers["Location"] == "/"


def test_recovery_action_is_not_exposed_past_the_host_guard(booted):
    status, _headers, body = booted.request(
        "GET", "/inbox", {"Host": "evil.example:80"})
    assert status == 403
    assert booted.token() not in body.decode("utf-8")


def test_recovery_action_is_not_exposed_past_the_origin_guard(booted):
    status, _headers, body = booted.request(
        "GET", "/inbox", booted.host_header() | {"Origin": "https://evil.example"})
    assert status == 403
    assert booted.token() not in body.decode("utf-8")


def test_open_desk_recovers_after_a_real_server_restart():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    first = server_harness.Booted(port=port)
    try:
        old_path = first.server.sessions.auth_path()
        old_cookie = first.exchange()
        assert old_path.startswith("/auth/")
        status, _headers, _body = first.request("GET", "/", old_cookie)
        assert status == 200
    finally:
        first.close()

    restarted = server_harness.Booted(port=port)
    try:
        assert restarted.server.sessions.auth_path() == old_path
        status, headers, _body = restarted.request(
            "GET", old_path, restarted.host_header())
        assert status == 303
        assert headers["Location"] == "/"
        assert "agentdesk_session=" in headers["Set-Cookie"]

        status, _headers, body = restarted.request("GET", "/inbox", old_cookie)
        assert status == 401
        page = body.decode("utf-8")
        action = f"{old_path}?{urlencode({'return_to': '/inbox'})}"
        assert f'href="{action}"' in page

        status, headers, _body = restarted.request(
            "GET", action, restarted.host_header())
        assert status == 303
        assert headers["Location"] == "/inbox"
        fresh_cookie = headers["Set-Cookie"].split(";")[0]
        assert fresh_cookie != old_cookie["Cookie"]
        status, _headers, _body = restarted.request(
            "GET", "/inbox", restarted.host_header() | {"Cookie": fresh_cookie})
        assert status == 200
    finally:
        restarted.close()


def test_expired_session_is_refused_and_the_page_can_recover(booted):
    now = 1_000.0
    store = SessionStore(max_age=60, clock=lambda: now)
    booted.server.sessions = store
    sid = store.exchange(store.bootstrap_token())
    assert sid is not None
    now += 61

    status, _headers, body = booted.request(
        "GET", "/settings", booted.host_header() | {
            "Cookie": f"agentdesk_session={sid}"})
    assert status == 401
    page = body.decode("utf-8")
    action = f"/auth/{store.bootstrap_token()}?return_to=%2Fsettings"
    assert f'href="{action}"' in page
    status, headers, _body = booted.request("GET", action, booted.host_header())
    assert status == 303
    assert headers["Location"] == "/settings"


def test_foreign_origin_is_rejected_even_with_a_valid_session(booted):
    headers = booted.exchange() | {"Origin": "https://evil.example"}
    status, _headers, _body = booted.request("GET", "/", headers)
    assert status == 403


def test_foreign_host_is_rejected_even_with_a_valid_session(booted):
    headers = booted.exchange() | {"Host": "evil.example:80"}
    status, _headers, _body = booted.request("GET", "/", headers)
    assert status == 403


def test_localhost_host_is_accepted(booted):
    headers = booted.exchange() | {"Host": f"localhost:{booted.port}"}
    status, _headers, _body = booted.request("GET", "/", headers)
    assert status == 200


# -- the rejection page and the settings-controlled extension (issue #61) --


def test_rejected_host_gets_a_page_naming_the_addresses_that_work(booted):
    status, _headers, body = booted.request("GET", "/", {"Host": f"deskpc:{booted.port}"})
    assert status == 403
    page = body.decode("utf-8")
    # Plain words: where the app runs, where it was opened instead.
    assert f"http://127.0.0.1:{booted.port}" in page
    assert f"http://localhost:{booted.port}" in page
    assert f"deskpc:{booted.port}" in page
    assert "runs on your machine" in page
    # No scary wording, no tracebacks.
    assert "Traceback" not in page
    assert "<h1>Blocked</h1>" not in page


def test_rejected_origin_gets_the_same_plain_page(booted):
    headers = booted.exchange() | {"Origin": "https://evil.example"}
    status, _headers, body = booted.request("GET", "/", headers)
    assert status == 403
    page = body.decode("utf-8")
    assert f"http://127.0.0.1:{booted.port}" in page
    assert "https://evil.example" in page


def test_settings_extra_hosts_are_admitted_by_the_guard(booted):
    booted.server.settings.set(
        "extra_allowed_hosts", f"deskpc:{booted.port}, 192.168.1.20:{booted.port}")
    headers = booted.exchange()
    # A sanctioned Host passes...
    status, _h, _b = booted.request(
        "GET", "/", headers | {"Host": f"deskpc:{booted.port}"})
    assert status == 200
    # ...and so does its Origin (a page opened there can fetch).
    status, _h, _b = booted.request("GET", "/", headers | {
        "Host": f"192.168.1.20:{booted.port}",
        "Origin": f"http://192.168.1.20:{booted.port}"})
    assert status == 200
    # Anything else is still refused.
    status, _h, _b = booted.request(
        "GET", "/", headers | {"Host": "other.example:8765"})
    assert status == 403


def test_rejection_page_names_the_extra_addresses_too(booted):
    booted.server.settings.set("extra_allowed_hosts", f"deskpc:{booted.port}")
    status, _h, body = booted.request("GET", "/", {"Host": "other.example:8765"})
    assert status == 403
    page = body.decode("utf-8")
    assert f"http://deskpc:{booted.port}" in page
    assert f"http://127.0.0.1:{booted.port}" in page
    assert "other.example:8765" in page


def test_default_boot_still_refuses_non_loopback_hosts(booted):
    # The default (empty) setting keeps today's loopback-only behaviour.
    headers = booted.exchange() | {"Host": f"deskpc:{booted.port}"}
    status, _h, _b = booted.request("GET", "/", headers)
    assert status == 403


def test_server_binds_loopback_only(booted):
    assert booted.server.server_address[0] == "127.0.0.1"


def test_non_loopback_bind_is_refused():
    from nexuusbot.server import app

    with pytest.raises(ValueError):
        app.create_server(host="0.0.0.0")
    with pytest.raises(ValueError):
        app.create_server(host="192.168.1.10")


def test_expired_sessions_stop_validating():
    now = 1_000.0
    store = SessionStore(max_age=60, clock=lambda: now)
    sid = store.exchange(store.bootstrap_token())
    assert sid is not None
    assert store.validate(sid)
    now += 61
    assert not store.validate(sid)


def test_bootstrap_token_survives_a_new_store(tmp_path):
    token_path = tmp_path / "session-bootstrap.token"
    first = SessionStore(token_path=token_path)
    second = SessionStore(token_path=token_path)
    assert first.bootstrap_token() == second.bootstrap_token()
    assert token_path.read_text(encoding="ascii") == first.bootstrap_token()
    if os.name != "nt":
        assert stat.S_IMODE(token_path.stat().st_mode) == 0o600


def test_concurrent_first_boots_publish_one_complete_token(tmp_path, monkeypatch):
    from nexuusbot.server import auth

    token_path = tmp_path / "session-bootstrap.token"
    real_fdopen = auth.os.fdopen
    first_opened = threading.Event()
    release_first = threading.Event()
    calls = 0
    calls_lock = threading.Lock()

    def delayed_first_fdopen(fd, *args, **kwargs):
        nonlocal calls
        with calls_lock:
            calls += 1
            delay = calls == 1
        if delay:
            first_opened.set()
            assert release_first.wait(timeout=5)
        return real_fdopen(fd, *args, **kwargs)

    monkeypatch.setattr(auth.os, "fdopen", delayed_first_fdopen)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(auth.SessionStore, token_path=token_path)
        assert first_opened.wait(timeout=5)
        second = pool.submit(auth.SessionStore, token_path=token_path)
        try:
            second_store = second.result(timeout=5)
        finally:
            release_first.set()
        assert first.result(timeout=5).bootstrap_token() == second_store.bootstrap_token()
    assert token_path.read_text(encoding="ascii") == first.result().bootstrap_token()


def test_invalid_persisted_bootstrap_token_fails_closed(tmp_path):
    token_path = tmp_path / "session-bootstrap.token"
    token_path.write_text("not-a-bootstrap-token", encoding="ascii")
    with pytest.raises(ValueError, match="invalid bootstrap token"):
        SessionStore(token_path=token_path)
    assert token_path.read_text(encoding="ascii") == "not-a-bootstrap-token"


def test_cookie_header_parsing_pulls_the_session_id():
    header = "other=1; agentdesk_session=abc123; extra=2"
    assert session_id_from_cookie(header) == "abc123"


def test_missing_or_empty_cookie_header_yields_no_session():
    assert session_id_from_cookie(None) is None
    assert session_id_from_cookie("other=1") is None
    assert session_id_from_cookie("agentdesk_session=") is None


def test_a_null_origin_form_post_with_a_session_reaches_the_handler(booted):
    """The exact inbuilt-browser click (#60 stress F2): a native form
    post from the app's own page in a webview that reports its origin
    as opaque "null". With the SameSite=Strict session cookie present
    and the Host loopback, the guard must let it through to the
    handler, not answer the Wrong-address page."""
    auth = booted.exchange()
    headers = {**auth, "Origin": "null",
               "Content-Type": "application/json"}
    import json as _json
    body = _json.dumps({"key": "sample_data"}).encode()
    headers["Content-Length"] = str(len(body))
    status, _h, resp = booted.request(
        "POST", "/settings/toggle", headers, body=body)
    assert status == 200, resp[:200]
    assert _json.loads(resp) == {"key": "sample_data", "value": True}
