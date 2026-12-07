"""The Agents surface's document contract (tickets 037-12 and 037-14).

GET /agents answers three ways, like every migrated tab: the SPA shell
when the committed bundle exists, one JSON document to a fetch client
(Accept: application/json), and the rendered server page as the
no-bundle fallback. The document carries everything the page needs: the
roster, the recent runs (an in-flight run is a row with its status, and
`live` says to keep following), the run history's availability, the
presentation picker's packs and form memory, and the endpoint and
research readiness flags with their sentences.
"""

import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server_harness
from nexuusbot.agents.registry import ROSTER
from nexuusbot.agents.runner import ENDPOINT_OFF_CAUSE, STATUS_BUILDING

DOCUMENT_KEYS = [
    "version", "roster", "runs", "historyAvailable", "live", "packs",
    "endpointReady", "endpointSentence", "researchReady", "researchSentence",
    "deck", "notice", "noticeKind", "typedAgent", "typedBrief", "typedIdeas",
]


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


def _document(booted, path: str = "/agents") -> dict:
    status, headers, body = _get(booted, path, "application/json")
    assert status == 200, body
    assert headers["Content-Type"].startswith("application/json")
    return json.loads(body)


def _post_form(booted, path: str, fields: dict):
    headers = booted.exchange()
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    body = urlencode(fields).encode("utf-8")
    return booted.request("POST", path, headers, body)


# -- the shell, the document and the fallback -----------------------------


def test_agents_surface_serves_the_spa_shell(booted, spa_build):
    """With a build the address is the shell; without it the server page.

    The JSON answer rides the same address in both postures, so one test
    covers the three answers a migrated tab owes (spec 037).
    """
    server_harness.assert_tab_contract(
        booted, "/agents", DOCUMENT_KEYS,
        spa=spa_build, server_marker="<h1>Agents</h1>")


def test_agents_surface_answers_the_server_page_without_a_build(booted):
    status, headers, body = _get(booted, "/agents")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    page = body.decode("utf-8")
    assert "<h1>Agents</h1>" in page
    assert 'id="agents-history"' in page
    assert "The roster" in page

    document = _document(booted)
    for key in DOCUMENT_KEYS:
        assert key in document, f"/agents JSON is missing {key!r}"
    # The harness boots a working history and an empty run list.
    assert document["historyAvailable"] is True
    assert document["runs"] == []
    assert document["live"] is False


def test_the_roster_is_every_agent_kind(booted):
    document = _document(booted)
    assert [row["id"] for row in document["roster"]] == [
        agent.id for agent in ROSTER]
    assert all(row["name"] and row["blurb"] for row in document["roster"])


# -- runs, in flight and history availability -----------------------------


def test_an_in_flight_run_is_a_row_and_live_follows_it(booted):
    store = booted.server.agents
    running = store.record("worksheet-brief", "a brief", "running")
    document = _document(booted)
    row = next(row for row in document["runs"] if row["id"] == running)
    assert row["status"] == "running"
    assert document["live"] is True

    store.update_outcome(running, "ok", None)
    building = store.record("presentation", "a topic", STATUS_BUILDING)
    document = _document(booted)
    row = next(row for row in document["runs"] if row["id"] == building)
    assert row["status"] == STATUS_BUILDING
    assert document["live"] is True

    store.update_outcome(building, "ok", None)
    document = _document(booted)
    assert document["live"] is False
    # A finished run stays a row: the page can still show its receipt.
    assert {row["id"] for row in document["runs"]} == {running, building}


def test_history_unavailable_is_honest(booted):
    booted.server.agents = None
    document = _document(booted)
    assert document["historyAvailable"] is False
    assert document["runs"] == []


# -- packs, readiness and the deck form's memory --------------------------


def test_packs_carry_what_the_picker_reads():
    booted = server_harness.Booted(registry_root=str(ROOT / "registry"))
    try:
        packs = _document(booted)["packs"]
        status, headers, body = _get(booted, "/agents")
    finally:
        booted.close()
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    # The picker's order, not the loader's alphabetical one, and the same
    # order in the rendered page and the document: one source, no drift.
    assert [pack["id"] for pack in packs] == [
        "starter", "executive", "working", "minimal", "deck-kit"]
    assert re.findall(r'name="template" value="([^"]+)"', body.decode("utf-8")) == [
        pack["id"] for pack in packs]
    by_id = {pack["id"]: pack for pack in packs}
    starter = by_id["starter"]
    assert starter["name"] == "Starter"
    # The shipped starter really has both preview images on disk.
    assert starter["variants"] == ["dark", "light"]
    assert starter["thumbs"] == ["dark", "light"]
    # Recipe ids are ids, never file names, and each carries its label.
    assert starter["recipes"]
    assert all(not recipe.endswith(".json") for recipe in starter["recipes"])
    assert set(starter["recipeLabels"]) == set(starter["recipes"])
    assert starter["recipeLabels"]["qbr"] == "QBR"
    for pack in packs:
        assert set(pack["variants"]) <= {"dark", "light"}
        assert set(pack["thumbs"]) <= set(pack["variants"])


def test_readiness_flags_carry_their_sentences(booted):
    server = booted.server
    server.settings.set("endpoint_enabled", False)
    document = _document(booted)
    assert document["endpointReady"] is False
    assert document["endpointSentence"] == ENDPOINT_OFF_CAUSE
    assert document["researchReady"] is False
    assert document["researchSentence"]

    server.settings.set("endpoint_enabled", True)
    server.settings.set("llm_base", "http://127.0.0.1:9/v1")
    server.settings.set("research_provider_url", "http://127.0.0.1:9/research")
    document = _document(booted)
    assert document["endpointReady"] is True
    assert document["endpointSentence"] == ""
    assert document["researchReady"] is True
    assert document["researchSentence"] == ""


def test_deck_form_memory_comes_from_the_newest_run_and_typed_words(booted):
    booted.server.agents.record(
        "presentation", "Quarterly review\nDirection: five slides", "ok",
        artifact={"topic": "Quarterly review", "ideas": "five slides",
                  "templateId": "starter", "recipe": "briefing",
                  "variant": "dark"})
    document = _document(booted)
    assert document["deck"] == {
        "topic": "Quarterly review", "ideas": "five slides",
        "template": "starter", "recipe": "briefing", "variant": "dark",
    }

    document = _document(
        booted, "/agents?agent=presentation&brief=Typed+topic&ideas=Short")
    assert document["deck"]["topic"] == "Typed topic"
    assert document["deck"]["ideas"] == "Short"
    assert document["deck"]["template"] == "starter"


def test_a_form_run_still_redirects_and_its_notice_rides_both_answers(booted):
    """A plain form post keeps its 303; the notice it lands on is in the
    server page and in the JSON document, and the run it made is a row."""
    booted.server.settings.set("endpoint_enabled", False)
    status, headers, _body = _post_form(
        booted, "/agents/run",
        {"agent": "worksheet-brief", "brief": "a short brief"})
    assert status == 303
    location = headers["Location"]
    assert location.startswith("/agents?")
    query = parse_qs(urlsplit(location).query)
    notice = query["notice"][0]
    assert notice
    assert query["notice_kind"] == ["alert"]

    document = _document(booted, location)
    assert document["notice"] == notice
    assert document["noticeKind"] == "alert"
    assert document["runs"][0]["agentId"] == "worksheet-brief"
    assert document["runs"][0]["status"] == "degraded"

    status, headers, body = _get(booted, location)
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert notice in body.decode("utf-8")


def test_notice_and_typed_words_ride_the_document(booted):
    document = _document(
        booted, "/agents?notice=Kept.&notice_kind=alert&agent=presentation"
                "&brief=typed+brief&ideas=typed+ideas")
    assert document["notice"] == "Kept."
    assert document["noticeKind"] == "alert"
    assert document["typedAgent"] == "presentation"
    assert document["typedBrief"] == "typed brief"
    assert document["typedIdeas"] == "typed ideas"
