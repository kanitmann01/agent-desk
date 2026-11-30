"""The presentation timeout: 120 seconds by default, env only when unsaved."""

import sqlite3

import pytest

from nexuusbot.presentations.pipeline import presentation_timeout
from nexuusbot.settings import SettingsStore

ENV = "AGENTDESK_PRESENTATION_TIMEOUT_S"


def _store():
    return SettingsStore(sqlite3.connect(":memory:", check_same_thread=False))


def test_no_row_and_no_env_is_120_seconds(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    assert presentation_timeout(_store()) == 120.0
    assert presentation_timeout(None) == 120.0


def test_env_applies_when_no_row_is_saved(monkeypatch):
    monkeypatch.setenv(ENV, "90")
    assert presentation_timeout(_store()) == 90.0


def test_a_saved_row_wins_over_env(monkeypatch):
    monkeypatch.setenv(ENV, "90")
    store = _store()
    store.set("presentation_timeout_s", "45")
    assert presentation_timeout(store) == 45.0


@pytest.mark.parametrize("raw", ["abc", "0", "-5", ""])
def test_an_unusable_env_value_falls_back_to_120(monkeypatch, raw):
    monkeypatch.setenv(ENV, raw)
    assert presentation_timeout(_store()) == 120.0


def test_the_settings_form_shows_120_when_no_timeout_is_known():
    from nexuusbot.server.settings_view import _esc_timeout

    assert _esc_timeout({}) == "120"
    assert _esc_timeout({"presentationTimeout": "45"}) == "45"
