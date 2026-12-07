"""The Memory surface's JSON document (ticket 037-3, issue #601).

GET /memory answers a fetch client (Accept: application/json) with one
document: the memory loop payload plus the page's encryption, embeddings
and forget-all state. Without the header the server page is unchanged,
and no new route is added.
"""

import json
import sqlite3
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.memory.crypto import load_key
from nexuusbot.memory.store import MemoryStore
from nexuusbot.server.memory_view import HOW_MEMORY_WORKS

KEY = load_key(bytes(range(32)))


@pytest.fixture()
def booted():
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


def _get(booted, path: str, accept: str = ""):
    headers = booted.exchange()
    if accept:
        headers["Accept"] = accept
    return booted.request("GET", path, headers)


def _form_post(booted, path: str, body: bytes):
    headers = booted.exchange()
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    headers["Content-Length"] = str(len(body))
    return booted.request("POST", path, headers, body)


# The keys the document promises by name: the whole loop payload the
# island reads, then the page state around it.
LOOP_KEYS = [
    "status", "capture", "extractor", "lastCapture", "undoWindowS",
    "counts", "candidates", "facts", "entities", "sources", "observations",
]
PAGE_KEYS = ["encryption", "embeddings", "confirmForgetAll", "explanation"]


def test_memory_json_read_carries_the_loop_payload_and_page_state(booted):
    status, headers, body = _get(booted, "/memory", "application/json")
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    document = json.loads(body)
    for key in LOOP_KEYS + PAGE_KEYS:
        assert key in document, f"/memory JSON is missing {key!r}"
    assert document["explanation"] == HOW_MEMORY_WORKS
    assert document["status"] == "ok"
    assert document["encryption"] == {"sealed": False, "counts": None}
    assert document["embeddings"] == {"embedded": 0, "remaining": 0}
    assert document["confirmForgetAll"] is False


def test_memory_json_read_is_the_live_loop(booted):
    headers = booted.exchange()
    status, _h, body = booted.post_json(
        "/memory/add", {"text": "revenue is 220"}, headers)
    assert status == 201
    status, _h, body = _get(booted, "/memory", "application/json")
    assert status == 200
    document = json.loads(body)
    assert [fact["text"] for fact in document["facts"]] == ["revenue is 220"]
    assert document["counts"]["facts"] == 1


def test_memory_json_read_of_a_locked_store_is_423_with_the_cause(tmp_path):
    """A locked store answers a JSON client 423 with the documented body,
    and still the HTML page (banner and cause) without the header."""
    db = tmp_path / "memory.sqlite3"
    key_path = tmp_path / "memory.key"
    first = sqlite3.connect(str(db), check_same_thread=False)
    seeded = MemoryStore(first, time.time, key=KEY)
    seeded.add("revenue is 220", source="page")
    first.close()
    conn = sqlite3.connect(str(db), check_same_thread=False)
    store = MemoryStore(conn, time.time, key_path=key_path)
    assert store.locked_cause is not None
    booted = server_harness.Booted(memory_store=store)
    original_close = booted.close

    def close():
        original_close()
        conn.close()

    booted.close = close
    try:
        status, headers, body = _get(booted, "/memory", "application/json")
        assert status == 423
        assert headers["Content-Type"].startswith("application/json")
        assert json.loads(body) == {"status": "locked", "error": store.locked_cause}

        status, headers, body = _get(booted, "/memory")
        assert status == 200
        assert headers["Content-Type"].startswith("text/html")
        page = body.decode("utf-8")
        assert "The memory database is encrypted" in page
        assert store.locked_cause in page
    finally:
        booted.close()


class _Embedder:
    """The scripted embeddings client: one fixed vector per text."""

    model = "fake-embed"

    def embed(self, text: str):
        return [1.0, 0.0]


def test_memory_json_read_carries_non_default_encryption_and_embeddings():
    """A sealed store with an embedded fact reports those live values by
    name, not the plaintext/zero defaults the other tests pin."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    store = MemoryStore(conn, time.time, key=KEY, embedder=_Embedder(),
                        embeddings_active=True)
    store.add("revenue is 220", source="page")
    assert store.is_sealed is True
    assert store.embedding_counts() == {"embedded": 1, "remaining": 0}
    booted = server_harness.Booted(memory_store=store)
    original_close = booted.close

    def close():
        original_close()
        conn.close()

    booted.close = close
    try:
        status, _h, body = _get(booted, "/memory", "application/json")
        assert status == 200
        document = json.loads(body)
        assert document["encryption"] == {"sealed": True, "counts": None}
        assert document["embeddings"] == {"embedded": 1, "remaining": 0}
    finally:
        booted.close()


def test_memory_page_without_the_header_is_unchanged(booted):
    status, headers, body = _get(booted, "/memory")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "<h1>Memory</h1>" in page
    assert "/memory/add" in page
    assert "/memory/recall" in page


def test_memory_tab_contract(booted, monkeypatch, tmp_path):
    """The three answers /memory owes: the SPA shell with a build, one JSON
    document for a fetch client, and the server page without a build
    (037-4, issue #602)."""
    spa = server_harness.install_spa(monkeypatch, tmp_path)
    server_harness.assert_tab_contract(
        booted, "/memory", LOOP_KEYS + PAGE_KEYS,
        spa=spa, server_marker="<h1>Memory</h1>",
    )


def test_memory_subpages_stay_server_rendered_with_the_spa_build(
        booted, monkeypatch, tmp_path):
    """Only /memory itself is the shell (037-4): the encrypt and sweep
    pages, and the forms that answer with the memory page, keep their
    server answers even with a build present."""
    server_harness.install_spa(monkeypatch, tmp_path).serve()
    headers = booted.exchange()
    status, _h, _b = booted.post_json(
        "/memory/add",
        {"text": "I do not have any information about that."}, headers)
    assert status == 201
    status, _h, _b = booted.post_json(
        "/memory/add", {"text": "revenue is 220"}, headers)
    assert status == 201

    for path, marker in (
        ("/memory/encrypt", "name='confirm'"),
        ("/memory/sweep", "action='/memory/sweep'"),
    ):
        status, response_headers, body = _get(booted, path)
        assert status == 200, path
        assert response_headers["Content-Type"].startswith("text/html"), path
        page = body.decode("utf-8")
        assert marker in page, path
        assert '<div id="root">' not in page, path

    status, _h, body = _form_post(booted, "/memory/recall", b"query=revenue")
    assert status == 200
    page = body.decode("utf-8")
    assert "Here is what the assistant would recall" in page
    assert '<div id="root">' not in page

    status, _h, body = _form_post(booted, "/memory/encrypt", b"")
    assert status == 400
    assert b"Tick the confirm checkbox" in body
    assert b'<div id="root">' not in body

    status, _h, body = _form_post(booted, "/memory/sweep", b"")
    assert status == 400
    assert b"expected" in body
    assert b'<div id="root">' not in body


def test_memory_tab_contract_of_a_locked_store_with_the_spa_build(
        tmp_path, monkeypatch):
    """The locked banner keeps priority over the SPA shell (037-4): /memory
    still explains the lock and a fetch client still gets 423, with or
    without a build."""
    db = tmp_path / "memory.sqlite3"
    key_path = tmp_path / "memory.key"
    first = sqlite3.connect(str(db), check_same_thread=False)
    seeded = MemoryStore(first, time.time, key=KEY)
    seeded.add("revenue is 220", source="page")
    first.close()
    conn = sqlite3.connect(str(db), check_same_thread=False)
    store = MemoryStore(conn, time.time, key_path=key_path)
    assert store.locked_cause is not None
    booted = server_harness.Booted(memory_store=store)
    original_close = booted.close

    def close():
        original_close()
        conn.close()

    booted.close = close
    try:
        server_harness.install_spa(monkeypatch, tmp_path).serve()

        status, headers, body = _get(booted, "/memory")
        assert status == 200
        assert headers["Content-Type"].startswith("text/html")
        page = body.decode("utf-8")
        assert "The memory database is encrypted" in page
        assert store.locked_cause in page
        assert '<div id="root">' not in page

        status, headers, body = _get(booted, "/memory", "application/json")
        assert status == 423
        assert headers["Content-Type"].startswith("application/json")
        assert json.loads(body) == {
            "status": "locked", "error": store.locked_cause}
    finally:
        booted.close()


def test_memory_recall_answers_a_fetch_client_with_ranked_json(booted):
    """The SPA's recall check reads the same ranked list the server page
    renders, as one document, while a form post keeps its page."""
    headers = booted.exchange()
    status, _h, _b = booted.post_json(
        "/memory/add", {"text": "revenue is 220"}, headers)
    assert status == 201

    status, response_headers, body = booted.post_json(
        "/memory/recall", {"query": "revenue"}, headers)
    assert status == 200
    assert response_headers["Content-Type"].startswith("application/json")
    document = json.loads(body)
    assert document["query"] == "revenue"
    assert [row["fact"]["text"] for row in document["results"]] == ["revenue is 220"]
    assert isinstance(document["results"][0]["score"], float)

    form = booted.exchange()
    form["Content-Type"] = "application/x-www-form-urlencoded"
    status, response_headers, body = booted.request(
        "POST", "/memory/recall", form, b"query=revenue")
    assert status == 200
    assert response_headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "Here is what the assistant would recall" in page
    assert "revenue is 220" in page
