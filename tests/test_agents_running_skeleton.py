"""A running deck row on the Agents page is a skeleton, not a result."""

import server_harness
from nexuusbot.server import pages


def _history(booted, auth):
    status, _h, body = booted.request("GET", "/agents", auth)
    assert status == 200
    return body.decode("utf-8").split('id="agents-history"', 1)[1]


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
        assert 'data-run-state="running"' in history
        assert "Building your deck" in history
        assert 'class="wait-ph card"' in history
        assert "did not finish" not in history
        assert "Brief: the Q3 review" in history
    finally:
        booted.close()


def test_a_finished_row_is_not_a_skeleton():
    booted = server_harness.Booted()
    try:
        auth = booted.exchange()
        booted.server.agents.record(
            "presentation", "the Q3 review", "degraded", cause="the endpoint is off")
        history = _history(booted, auth)
        assert 'data-run-state="running"' not in history
        assert "did not finish: the endpoint is off" in history
    finally:
        booted.close()


def test_the_history_reload_script_is_in_the_shared_app_script():
    """The Agents page loads /static/app.js, which serves pages.APP_JS."""
    assert "fetch('/agents'" in pages.APP_JS
    assert "[data-run-state=\"running\"]" in pages.APP_JS
    assert "clearInterval(timer)" in pages.APP_JS
