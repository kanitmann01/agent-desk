"""The endpoint adapter's failure vocabulary (ticket #62).

Every cause the surfaces show is born here: a real loopback server
answers each failure shape (a redirect, a login page, a 401, a wrong
JSON body) over a real socket, so the classification is tested against
what urllib actually raises, and the transport causes that cannot be
produced hermetically (DNS, TLS) are tested against the classifier
directly. No redirect is ever followed: a 3xx is an answer to report,
not a hop to chase.
"""

import json
import socket
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.llm import (
    LlmUnavailable,
    auth_headers,
    chat,
    chat_client,
    chat_stream,
    settings_chat,
    transport_cause,
    uses_azure_api_key,
)

import server_harness


class GarbageEndpoint:
    """One raw socket that answers bytes which are not HTTP (TLS
    handshake bytes): the shape a https base pointed at a plain http
    listener, or a broken middlebox, produces. http.client raises
    BadStatusLine, which is the invariant to classify, not crash on."""

    PAYLOAD = b"\x16\x03\x01\x00\x0a\x01\x00\x00\x06\x00\x00"

    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.base_url = f"http://127.0.0.1:{self.sock.getsockname()[1]}"
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        conn, _addr = self.sock.accept()
        try:
            conn.recv(1024)
            conn.sendall(self.PAYLOAD)
        finally:
            conn.close()

    def close(self):
        self.sock.close()


class ScriptedEndpoint:
    """A minimal loopback endpoint scripted per test: one status,
    content type, body and header set for every request, recorded.
    http.server only, the same shape as the research stub, so every
    failure shape is answered by a real socket."""

    def __init__(self, status=200, content_type="application/json",
                 body=b"{}", extra_headers=None, delay=0.0) -> None:
        outer = self
        self.requests: list[dict] = []
        self.status = status
        self.content_type = content_type
        self.body = body
        self.extra_headers = extra_headers or {}
        self.delay = delay

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                outer.requests.append(
                    {"path": self.path, "body": self.rfile.read(length)}
                )
                if outer.delay:
                    time.sleep(outer.delay)
                self.send_response(outer.status)
                self.send_header("Content-Type", outer.content_type)
                self.send_header("Content-Length", str(len(outer.body)))
                for name, value in outer.extra_headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(outer.body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class StreamingEndpoint:
    """A loopback endpoint that answers one request with SSE deltas.

    Every delta is one `data:` line written and flushed on its own, so a
    reader that consumes the stream sees the first one long before the
    last. `pad` adds an ignorable comment line per delta, which fills the
    socket buffer so a reader that closes is detected by the next write;
    `broken` is that detection.
    """

    def __init__(self, deltas, delay=0.0, pad=0, status=200,
                 content_type="text/event-stream", initial_delay=0.0,
                 usage=None) -> None:
        self.deltas = list(deltas)
        self.usage = usage
        self.delay = delay
        self.pad = pad
        self.status = status
        self.content_type = content_type
        self.initial_delay = initial_delay
        self.requests: list[str] = []
        self.sent = 0
        self.broken = threading.Event()
        self.done = threading.Event()
        self.finished_at: float | None = None
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.base_url = f"http://127.0.0.1:{self.sock.getsockname()[1]}"
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        try:
            conn, _addr = self.sock.accept()
        except OSError:
            return
        try:
            request = b""
            while b"\r\n\r\n" not in request:
                piece = conn.recv(4096)
                if not piece:
                    return
                request += piece
            head, _, body = request.partition(b"\r\n\r\n")
            length = 0
            for header in head.split(b"\r\n"):
                if header.lower().startswith(b"content-length:"):
                    length = int(header.split(b":", 1)[1])
            while len(body) < length:
                piece = conn.recv(4096)
                if not piece:
                    break
                body += piece
            self.requests.append(
                (head + b"\r\n\r\n" + body).decode("latin-1"))
            conn.sendall(
                f"HTTP/1.1 {self.status} OK\r\n"
                f"Content-Type: {self.content_type}\r\n"
                "Connection: close\r\n\r\n".encode("latin-1"))
            if self.initial_delay:
                time.sleep(self.initial_delay)
            for delta in self.deltas:
                if self.pad:
                    conn.sendall((": " + " " * self.pad + "\n\n").encode("latin-1"))
                line = "data: " + json.dumps(
                    {"choices": [{"delta": {"content": delta}}]}) + "\n\n"
                conn.sendall(line.encode("utf-8"))
                self.sent += 1
                if self.delay:
                    time.sleep(self.delay)
            if self.usage is not None:
                conn.sendall(
                    b"data: " + json.dumps(
                        {"choices": [], "usage": self.usage}).encode("utf-8")
                    + b"\n\n")
            conn.sendall(b"data: [DONE]\n\n")
        except OSError:
            self.broken.set()
        finally:
            self.finished_at = time.monotonic()
            self.done.set()
            try:
                conn.shutdown(socket.SHUT_WR)
            except OSError:
                pass
            time.sleep(0.05)
            try:
                conn.close()
            except OSError:
                pass

    def close(self):
        self.sock.close()


def chat_answer(base: str, **kwargs) -> str:
    """chat() or the raised cause, so each case is one assert pair."""
    try:
        return chat(base, "test-key", "test-model", "ping", **kwargs)
    except LlmUnavailable as exc:
        return str(exc)


def chat_cause(base: str, **kwargs) -> str:
    with pytest.raises(LlmUnavailable) as raised:
        chat(base, "test-key", "test-model", "ping", **kwargs)
    return str(raised.value)


def valid_body(content: str = "pong") -> bytes:
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")


def test_a_valid_answer_returns_the_message_content():
    stub = ScriptedEndpoint(body=valid_body("pong"))
    try:
        assert chat(stub.base_url, "k", "m", "ping") == "pong"
        assert stub.requests[0]["path"] == "/chat/completions"
    finally:
        stub.close()


def test_a_reply_carries_the_usage_the_provider_sent():
    """A provider that reports usage puts the counts beside the text, under
    the desk's own names, and the text itself is unchanged."""
    body = json.dumps({
        "choices": [{"message": {"content": "pong"}}],
        "usage": {"prompt_tokens": 11, "completion_tokens": 7,
                  "total_tokens": 18},
    }).encode("utf-8")
    stub = ScriptedEndpoint(body=body)
    try:
        reply = chat(stub.base_url, "k", "m", "ping")
        assert reply == "pong"
        assert reply.usage == {"input_tokens": 11, "output_tokens": 7}
    finally:
        stub.close()


def test_a_reply_without_usage_carries_none():
    """A gateway that sends no usage is not an error and not a zero: the
    reply is still the text, with nothing to count."""
    stub = ScriptedEndpoint(body=valid_body("pong"))
    try:
        reply = chat(stub.base_url, "k", "m", "ping")
        assert reply == "pong"
        assert reply.usage is None
    finally:
        stub.close()


def test_the_stream_asks_for_streamed_deltas_and_yields_them_as_they_arrive():
    """The first delta reaches the reader before the provider finishes
    sending the rest: the whole point of the stream is that the words
    start early."""
    stub = StreamingEndpoint(["One ", "Two ", "Three."], delay=0.25)
    try:
        started = time.monotonic()
        first_at = None
        deltas = []
        for delta in chat_stream(stub.base_url, "k", "m", "ping"):
            if first_at is None:
                first_at = time.monotonic() - started
            deltas.append(delta)
        assert "".join(deltas) == "One Two Three."
        sent = json.loads(stub.requests[0].split("\r\n\r\n", 1)[1])
        assert sent["stream"] is True
        assert first_at is not None and first_at < 0.2
        assert stub.done.wait(2)
        assert stub.finished_at is not None
        assert first_at < (stub.finished_at - started) - 0.3
    finally:
        stub.close()


def test_closing_the_stream_closes_the_provider_call():
    """Stop closes the reader; the next provider write fails, so no late
    text is produced for an answer nobody is reading."""
    stub = StreamingEndpoint(["x" * 4096] * 64, delay=0.01, pad=65536)
    try:
        stream = chat_stream(stub.base_url, "k", "m", "ping", timeout=10)
        assert next(stream).startswith("x")
        stream.close()
        assert stub.broken.wait(5), "the provider kept writing after the reader closed"
        sent = stub.sent
        time.sleep(0.2)
        assert stub.sent == sent
    finally:
        stub.close()


def test_a_stream_reads_a_provider_that_ignores_stream():
    stub = ScriptedEndpoint(body=valid_body("pong"))
    try:
        assert list(chat_stream(stub.base_url, "k", "m", "ping")) == ["pong"]
    finally:
        stub.close()


def test_a_stream_asks_for_usage_and_carries_the_final_counts():
    """The stream asks for usage (a provider only sends the terminal chunk
    when asked) and the counts ride beside the deltas once it ends."""
    stub = StreamingEndpoint(
        ["One ", "Two"], usage={"prompt_tokens": 3, "completion_tokens": 2})
    try:
        deltas = chat_stream(stub.base_url, "k", "m", "ping")
        assert "".join(deltas) == "One Two"
        assert deltas.usage == {"input_tokens": 3, "output_tokens": 2}
        sent = json.loads(stub.requests[0].split("\r\n\r\n", 1)[1])
        assert sent["stream_options"] == {"include_usage": True}
    finally:
        stub.close()


def test_a_stream_without_usage_carries_none():
    """A provider that answers without a usage chunk leaves the stream with
    no counts, and the words are still all there."""
    stub = StreamingEndpoint(["One ", "Two"])
    try:
        deltas = chat_stream(stub.base_url, "k", "m", "ping")
        assert "".join(deltas) == "One Two"
        assert deltas.usage is None
    finally:
        stub.close()


def test_a_stream_keeps_the_pinned_causes():
    cases = [
        (ScriptedEndpoint(status=401, body=b"{}"), "rejected the API key"),
        (ScriptedEndpoint(status=302, body=b"",
                          extra_headers={"Location": "/sso/login"}),
         "redirect"),
        (ScriptedEndpoint(content_type="text/html",
                          body=b"<html>Sign in</html>"), "web page"),
    ]
    for stub, phrase in cases:
        try:
            with pytest.raises(LlmUnavailable) as raised:
                next(chat_stream(stub.base_url, "k", "m", "ping"))
            assert phrase in str(raised.value)
        finally:
            stub.close()
    with pytest.raises(LlmUnavailable) as raised:
        next(chat_stream("", "k", "m", "ping"))
    assert "no AI connection is saved" in str(raised.value)


def test_a_stream_honours_the_explicit_timeout():
    stub = StreamingEndpoint(["late"], initial_delay=1.5)
    try:
        with pytest.raises(LlmUnavailable) as raised:
            next(chat_stream(stub.base_url, "k", "m", "ping", timeout=0.25))
        assert "did not answer within" in str(raised.value)
        assert "0.25" in str(raised.value)
    finally:
        stub.close()


def test_a_redirect_is_never_followed_and_is_named_as_a_login_page():
    stub = ScriptedEndpoint(status=302, body=b"",
                            extra_headers={"Location": "/sso/login"})
    try:
        cause = chat_cause(stub.base_url)
        assert "redirect" in cause
        assert "not an API" in cause
        # One request only: the redirect was reported, not chased.
        assert len(stub.requests) == 1
    finally:
        stub.close()


def test_an_html_login_page_is_named_as_a_web_page():
    stub = ScriptedEndpoint(content_type="text/html",
                            body=b"<html><body>Sign in to continue</body></html>")
    try:
        cause = chat_cause(stub.base_url)
        assert "web page" in cause
        assert "portal" in cause
    finally:
        stub.close()


def test_an_html_body_is_detected_even_when_the_content_type_lies():
    stub = ScriptedEndpoint(content_type="application/json",
                            body=b"<html>Sign in</html>")
    try:
        assert "web page" in chat_cause(stub.base_url)
    finally:
        stub.close()


def test_a_401_or_403_means_the_key_was_rejected():
    for code in (401, 403):
        stub = ScriptedEndpoint(status=code, body=b'{"error": "bad key"}')
        try:
            cause = chat_cause(stub.base_url)
            assert "rejected the API key" in cause
            assert str(code) in cause
        finally:
            stub.close()


def test_a_404_means_the_path_is_not_an_api_base():
    stub = ScriptedEndpoint(status=404, body=b"not found")
    try:
        cause = chat_cause(stub.base_url)
        assert "404" in cause
        assert "API base" in cause
    finally:
        stub.close()


def test_a_5xx_is_named_as_the_providers_side():
    stub = ScriptedEndpoint(status=503, body=b"")
    try:
        cause = chat_cause(stub.base_url)
        assert "503" in cause
        assert "AI provider" in cause
    finally:
        stub.close()


def test_a_200_with_the_wrong_json_shape_is_named():
    stub = ScriptedEndpoint(body=b'{"ok": true}')
    try:
        cause = chat_cause(stub.base_url)
        assert "not an OpenAI chat reply" in cause
        assert "/v1" in cause
    finally:
        stub.close()


def test_a_refused_connection_names_the_address():
    # A closed port on the loopback: nothing is listening there.
    assert "refused" in chat_cause("http://127.0.0.1:9/v1")


def test_a_silent_endpoint_is_a_timeout():
    stub = ScriptedEndpoint(delay=1.5, body=valid_body())
    try:
        cause = chat_cause(stub.base_url, timeout=0.25)
        assert "did not answer within" in cause
        assert "0.25" in cause
    finally:
        stub.close()


def test_a_base_without_a_scheme_or_host_is_refused_before_any_call():
    assert "must start with http" in chat_cause("llm.corp.example/v1")
    assert "missing its host" in chat_cause("https://")
    assert "must start with http" in chat_cause("ftp://llm.corp.example/v1")


def test_no_base_is_still_the_documented_unconfigured_cause():
    assert "no AI connection is saved" in chat_cause("")


def test_dns_failure_names_the_host(monkeypatch):
    def no_such_host(*args, **kwargs):
        raise socket.gaierror("name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", no_such_host)
    cause = chat_cause("http://llm.nowhere.example/v1")
    assert "could not resolve" in cause
    assert "llm.nowhere.example" in cause


def test_transport_causes_for_failures_a_stub_cannot_produce():
    dns = transport_cause(socket.gaierror("no address"), host="llm.x.example")
    assert "could not resolve" in dns and "llm.x.example" in dns
    tls = transport_cause(ssl.SSLError("certificate verify failed"))
    assert "secure connection" in tls and "TLS" in tls
    timed_out = transport_cause(socket.timeout(), host="llm.x.example", timeout=10)
    assert "did not answer within" in timed_out and "10" in timed_out
    unknown = transport_cause(OSError("strange"), host="h")
    assert "AI provider" in unknown and "strange" in unknown


def test_a_malformed_ipv6_literal_is_refused_not_crashed():
    # A bracket that never closes used to raise ValueError out of
    # urlsplit and escape as a 500; it is a named refusal instead.
    assert "must start with http" in chat_cause("https://[::1/v1")


def test_a_non_http_answer_is_classified_not_crashed():
    """A TLS answer on an http base makes http.client raise
    BadStatusLine; every failure stays an LlmUnavailable with a cause
    (the pinned invariant the surfaces rely on)."""
    stub = GarbageEndpoint()
    try:
        cause = chat_cause(stub.base_url)
        assert "AI provider" in cause
        assert "did not answer" in cause
    finally:
        stub.close()


def test_causes_never_echo_url_credentials():
    # user:pass@ riding in the base URL must not leak into causes. The
    # failure class is whatever the resolver says; the pinned part is
    # that the host is named without the credentials.
    cause = chat_cause("http://user:secret@127.0.0.1:9/v1")
    assert "127.0.0.1:9" in cause
    assert "secret" not in cause
    assert "user" not in cause


def test_uses_azure_api_key_matches_foundry_and_azure_hosts():
    assert uses_azure_api_key("https://my-resource.openai.azure.com/openai/v1")
    assert uses_azure_api_key("https://my-resource.services.ai.azure.com/openai/v1")
    assert uses_azure_api_key("https://my-resource.cognitiveservices.azure.com/openai/v1")
    assert uses_azure_api_key("https://my-gateway.azure-api.net/openai/v1")
    assert uses_azure_api_key("https://openai.azure.com/openai/v1")  # apex
    assert uses_azure_api_key("https://MY-RESOURCE.OPENAI.AZURE.COM/openai/v1")  # case
    assert uses_azure_api_key("https://my-resource.openai.azure.com:443/openai/v1")  # port


def test_uses_azure_api_key_rejects_non_azure_and_empty():
    assert not uses_azure_api_key("https://api.openai.com/v1")
    assert not uses_azure_api_key("https://llm.corp.example/v1")
    assert not uses_azure_api_key("https://api.anthropic.com/v1")
    assert not uses_azure_api_key("")
    assert not uses_azure_api_key("not-a-url")


def test_auth_headers_name_the_client_and_session_only_opencode():
    """OpenCode answers 403 to urllib's user agent and 400 when chat
    omits x-opencode-session. Other providers stay on bearer alone."""
    go = auth_headers("https://opencode.ai/inference/go/v1", "oc_sk_x")
    assert go["User-Agent"] == "agentdesk/0.1"
    assert go["Authorization"] == "Bearer oc_sk_x"
    assert go["x-opencode-session"].startswith("ses_")

    other = auth_headers("https://api.openai.com/v1", "sk")
    assert other["User-Agent"] == "agentdesk/0.1"
    assert "x-opencode-session" not in other


def test_auth_headers_send_api_key_for_azure_and_bearer_otherwise():
    azure = auth_headers("https://x.openai.azure.com/openai/v1", "secret")
    assert azure["Content-Type"] == "application/json"
    assert azure["api-key"] == "secret"
    assert "Authorization" not in azure

    other = auth_headers("https://api.openai.com/v1", "secret")
    assert other["Content-Type"] == "application/json"
    assert other["Authorization"] == "Bearer secret"
    assert "api-key" not in other


# -- the client contract (spec 018 #233) -------------------------------------


class RecordingSettings:
    """The settings-store shape the adapter reads: three rows in a dict."""

    def __init__(self, values: dict) -> None:
        """Hold the rows the test wants the adapter to see."""
        self._values = values

    def get(self, key: str, default: str = "") -> str:
        """One row, or the caller's default when it is unset."""
        return self._values.get(key, default)


def test_settings_chat_honours_an_explicit_timeout():
    """The settings-bound closure takes the seconds itself (spec 018's
    veto point, resolved yes): a caller that passes a short cap really
    waits only that long, with the adapter's own timeout sentence."""
    stub = ScriptedEndpoint(delay=1.5, body=valid_body())
    try:
        settings = RecordingSettings(
            {"llm_base": stub.base_url, "llm_key": "sk-x", "llm_model": "m"})
        client = settings_chat(settings)
        with pytest.raises(LlmUnavailable) as raised:
            client("ping", timeout=0.25)
        assert "did not answer within" in str(raised.value)
        assert "0.25" in str(raised.value)
    finally:
        stub.close()


def test_settings_chat_and_chat_client_default_to_the_thirty_second_cap():
    """Omitting the keyword keeps the adapter's 30 second cap: the default
    is on the closure's signature, which is exactly the contract the
    introspection-free presentation calls rely on."""
    import inspect

    from nexuusbot.llm import REQUEST_TIMEOUT_S, env_chat

    settings = RecordingSettings({})
    for client in (settings_chat(settings),
                   chat_client("http://127.0.0.1:9/v1", "k", "m"),
                   env_chat()):
        default = inspect.signature(client).parameters["timeout"].default
        assert default == REQUEST_TIMEOUT_S == 30


def test_gateway_headers_ride_on_top_of_the_auth_headers():
    """A connection's corporate-gateway headers (spec 018) travel with the
    chat call and win over the adapter's own, so a gateway that replaces
    Authorization is served as written."""
    seen = {}

    class HeaderEcho(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            seen["Authorization"] = self.headers.get("Authorization")
            seen["X-Gateway"] = self.headers.get("X-Gateway")
            reply = valid_body("pong")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), HeaderEcho)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        client = chat_client(
            base, "sk-x", "m",
            extra_headers={"X-Gateway": "corp", "Authorization": "GatewayToken t"},
        )
        assert client("ping") == "pong"
        assert seen["Authorization"] == "GatewayToken t"
        assert seen["X-Gateway"] == "corp"
    finally:
        server.shutdown()
        server.server_close()


def test_gateway_headers_really_arrive_on_the_wire():
    seen = {}

    class HeaderEcho(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            seen.update({name: self.headers.get(name)
                         for name in ("Authorization", "X-Gateway", "api-key")})
            reply = valid_body("pong")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), HeaderEcho)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        client = chat_client(base, "sk-x", "m",
                             extra_headers={"X-Gateway": "corp"})
        assert client("ping") == "pong"
        assert seen["Authorization"] == "Bearer sk-x"
        assert seen["X-Gateway"] == "corp"
        assert seen.get("api-key") is None
    finally:
        server.shutdown()
        server.server_close()


# -- the ask path's per-chat semantics (ticket 035-14) -----------------------
#
# Chats change where a turn is stored, never how it is answered: the
# degraded answer, the memory capture offer and the audit rows keep
# exactly the semantics they had on the one global thread.


@pytest.fixture()
def booted(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def auth(booted):
    return booted.exchange()


def _new_chat(booted, auth) -> int:
    status, _h, body = booted.post_json("/assistant/new", {}, auth)
    assert status == 201
    return int(json.loads(body)["id"])


def test_a_degraded_ask_stores_its_turn_in_its_own_chat(booted, auth):
    """The endpoint is down: every chat still carries its own question
    and the degraded cause, and no turn bleeds between chats."""
    from nexuusbot.llm import chat as real_chat

    booted.server.llm = lambda prompt: real_chat("http://127.0.0.1:9", "k", "m", prompt)
    chat_a = _new_chat(booted, auth)
    chat_b = _new_chat(booted, auth)
    booted.post_json("/assistant/ask",
                     {"question": "the A question", "chat": chat_a}, auth)
    booted.post_json("/assistant/ask",
                     {"question": "the B question", "chat": chat_b}, auth)

    page_a = booted.request("GET", f"/assistant?chat={chat_a}", auth)[2].decode("utf-8")
    page_b = booted.request("GET", f"/assistant?chat={chat_b}", auth)[2].decode("utf-8")
    # The chat list above the thread shows every chat's title, so the
    # whose-turn-is-whose assertions read the thread region alone.
    thread_a = page_a.split('id="assistant-thread"', 1)[1]
    thread_b = page_b.split('id="assistant-thread"', 1)[1]
    assert "the A question" in thread_a and "[not answered]" not in thread_a
    assert "the B question" not in thread_a
    assert "the B question" in thread_b and "[not answered]" not in thread_b
    assert "the A question" not in thread_b


def test_the_ask_audit_rows_are_unchanged_by_chats(booted, auth):
    """One llm.assistant row per ask, whatever chat it landed in; the
    row names the endpoint, never the question."""
    from nexuusbot.llm import chat as real_chat

    booted.server.llm = lambda prompt: real_chat("http://127.0.0.1:9", "k", "m", prompt)
    chat_a = _new_chat(booted, auth)
    chat_b = _new_chat(booted, auth)
    booted.post_json("/assistant/ask",
                     {"question": "secret words one", "chat": chat_a}, auth)
    booted.post_json("/assistant/ask",
                     {"question": "secret words two", "chat": chat_b}, auth)

    status, _h, body = booted.request("GET", "/audit/tail", auth)
    entries = json.loads(body)["entries"]
    assert status == 200
    rows = [e for e in entries if e["action"] == "llm.assistant"]
    assert len(rows) == 2
    assert all(e["status"] == "error" for e in rows)
    for entry in entries:
        assert "secret words" not in json.dumps(entry)
