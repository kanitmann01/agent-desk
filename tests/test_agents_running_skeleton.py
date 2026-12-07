"""A running deck row on the Agents page is a skeleton, not a result."""

import json

import server_harness
from nexuusbot.server import pages


def _history(booted, auth):
    """The agents document: the SPA draws the skeleton from these rows."""
    status, _h, body = booted.request(
        "GET", "/agents", {**auth, "Accept": "application/json"})
    assert status == 200
    return json.loads(body)


def test_a_running_row_renders_a_skeleton_not_a_failure_or_an_ok():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        booted.server.agents.record(
            "presentation", "the Q3 review", "running",
            artifact={"kind": "presentation", "phase": "planning", "templateId": "starter",
                      "variant": "dark", "recipe": "briefing"},
        )
        history = _history(booted, auth)
        run = history["runs"][0]
        assert run["status"] == "running"
        assert run["artifact"]["phase"] == "planning"
        assert run["brief"] == "the Q3 review"
        assert history["live"] is True
    finally:
        booted.close()


def test_a_finished_row_is_not_a_skeleton():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        booted.server.agents.record(
            "presentation", "the Q3 review", "degraded", cause="the endpoint is off")
        history = _history(booted, auth)
        run = history["runs"][0]
        assert run["status"] == "degraded"
        assert run["cause"] == "the endpoint is off"
        assert history["live"] is False
    finally:
        booted.close()


def test_the_history_reload_script_is_in_the_shared_app_script():
    """The Agents page loads /static/app.js, which serves pages.APP_JS."""
    assert "fetch('/agents'" in pages.APP_JS
    assert "data-run-live" in pages.APP_JS
    assert "__nexuusDeckPoll" in pages.APP_JS
