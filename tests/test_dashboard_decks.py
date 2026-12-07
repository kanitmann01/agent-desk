"""Decks reach the surfaces that were never told about them (035-4).

The dashboard payload gains one `decks` key: the recent presentation runs
that produced a file, projected small. The marketplace API gains one read
row, /api/marketplace/decks, so the Installed page can put decks beside
the pack that made them. These tests pin the projection and both reads
over the real HTTP seam.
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
def booted(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path / "data"))
    server = server_harness.Booted()
    try:
        yield server
    finally:
        server.close()


@pytest.fixture()
def auth(booted):
    return booted.exchange()


def get_json(booted, auth, path) -> tuple[int, dict]:
    status, headers, body = booted.request("GET", path, auth)
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    return status, json.loads(body)


def deck_run(brief: str = "the Q3 review", title: str | None = "The Q3 Review"):
    """The artifact a written deck stores: template identity plus the file."""
    artifact = {
        "kind": "presentation",
        "templateId": "starter",
        "templateVersion": "0.1.0",
        "digest": "sha256:abc",
        "variant": "dark",
        "recipe": "briefing",
        "phase": "written",
        "file": "abc123/deck.pptx",
        "pdf": "abc123/deck.pdf",
        "renderer": "soffice",
        "previewNote": "",
    }
    if title is not None:
        artifact["title"] = title
    return artifact


def test_the_dashboard_payload_carries_recent_decks_with_a_file(booted, auth):
    booted.server.agents.record(
        "presentation", "the Q3 review", "ok", artifact=deck_run())
    booted.server.agents.record(
        "presentation", "the failed deck", "degraded", cause="Web research failed.")
    booted.server.agents.record(
        "worksheet-brief", "the sheet brief", "ok",
        artifact={"kind": "worksheet", "file": "sheet/x.xlsx"})
    booted.server.agents.record(
        "presentation", "the fileless deck", "ok",
        artifact={**deck_run(), "file": ""})

    _status, payload = get_json(booted, auth, "/api/dashboard")
    decks = payload["decks"]
    assert len(decks) == 1, f"a deck list carries written decks only, got {decks}"
    row = decks[0]
    assert row["title"] == "The Q3 Review"
    assert row["template"] == "starter"
    assert row["variant"] == "dark"
    assert row["status"] == "ok"
    assert row["file"] == "abc123/deck.pptx"
    assert isinstance(row["createdAt"], float) and row["createdAt"] > 0
    assert isinstance(row["id"], int)


def test_the_dashboard_payload_carries_a_running_deck_without_a_file(booted, auth):
    booted.server.agents.record(
        "presentation", "the running deck", "running",
        artifact={"kind": "presentation", "phase": "planning",
                  "templateId": "starter", "variant": "dark"})
    _status, payload = get_json(booted, auth, "/api/dashboard")
    assert len(payload["decks"]) == 1, payload["decks"]
    row = payload["decks"][0]
    assert row["title"] == "the running deck"
    assert row["status"] == "running"
    assert row["file"] == ""
    assert row["template"] == "starter"


def test_a_deck_without_its_own_title_names_the_brief(booted, auth):
    booted.server.agents.record(
        "presentation", "the Q3 review", "ok", artifact=deck_run(title=None))
    _status, payload = get_json(booted, auth, "/api/dashboard")
    assert payload["decks"][0]["title"] == "the Q3 review"


def test_decks_are_newest_first(booted, auth):
    first = booted.server.agents.record(
        "presentation", "the first deck", "ok", artifact=deck_run())
    second = booted.server.agents.record(
        "presentation", "the second deck", "ok",
        artifact=deck_run(title="The Second Deck"))
    _status, payload = get_json(booted, auth, "/api/dashboard")
    assert [row["id"] for row in payload["decks"]] == [second, first]


def test_a_store_less_desk_projects_an_empty_deck_list(booted, auth):
    booted.server.agents = None
    _status, payload = get_json(booted, auth, "/api/dashboard")
    assert payload["decks"] == []


def test_the_marketplace_decks_endpoint_serves_the_same_rows(booted, auth):
    booted.server.agents.record(
        "presentation", "the Q3 review", "ok", artifact=deck_run())
    booted.server.agents.record(
        "presentation", "the failed deck", "degraded", cause="Web research failed.")
    status, body = get_json(booted, auth, "/api/marketplace/decks")
    assert status == 200
    dashboard_status, dashboard_payload = get_json(booted, auth, "/api/dashboard")
    assert body == {"decks": dashboard_payload["decks"]}
    assert len(body["decks"]) == 1
    assert body["decks"][0]["title"] == "The Q3 Review"
    assert body["decks"][0]["template"] == "starter"


def test_the_marketplace_decks_endpoint_answers_an_empty_list_without_a_store(
        booted, auth):
    booted.server.agents = None
    status, body = get_json(booted, auth, "/api/marketplace/decks")
    assert status == 200
    assert body == {"decks": []}
