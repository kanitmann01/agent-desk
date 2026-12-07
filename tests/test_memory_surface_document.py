"""The Memory surface's JSON document (ticket 037-3, issue #601).

GET /memory answers a fetch client (Accept: application/json) with one
document: the memory loop payload plus the page's encryption, embeddings
and forget-all state. Without the header the server page is unchanged,
and no new route is added.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness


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


# The keys the document promises by name: the whole loop payload the
# island reads, then the page state around it.
LOOP_KEYS = [
    "status", "capture", "extractor", "lastCapture", "undoWindowS",
    "counts", "candidates", "facts", "entities", "sources", "observations",
]
PAGE_KEYS = ["encryption", "embeddings", "confirmForgetAll"]


def test_memory_json_read_carries_the_loop_payload_and_page_state(booted):
    status, headers, body = _get(booted, "/memory", "application/json")
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    document = json.loads(body)
    for key in LOOP_KEYS + PAGE_KEYS:
        assert key in document, f"/memory JSON is missing {key!r}"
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


def test_memory_page_without_the_header_is_unchanged(booted):
    status, headers, body = _get(booted, "/memory")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "<h1>Memory</h1>" in page
    assert "/memory/add" in page
    assert "/memory/recall" in page
