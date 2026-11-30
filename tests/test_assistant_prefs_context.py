"""The assistant prompt carries saved reply preferences (learns-you, ticket 01).

The stub is the preference file itself: a data folder holding a
preferences.json, read through the same store the digest reads. No LLM.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.assistant.context import build_context
from nexuusbot.insight.preferences import defaults

EMPTY_PROMPT = "Connected widget context (derived, read-only):\n(no sources connected yet)"


def _context(**kwargs) -> str:
    return build_context(None, None, question="What is the pipeline?", **kwargs)


def test_saved_reply_preferences_reach_the_prompt():
    prefs = defaults()
    prefs.update(replyTone="warm", replyLength="one-line")
    prompt = _context(preferences=prefs)
    assert "User preferences:" in prompt
    assert "Replies: warm tone, one-line." in prompt


def test_default_preferences_leave_the_prompt_byte_identical():
    assert _context(preferences=defaults()) == EMPTY_PROMPT
    assert _context(preferences={}) == EMPTY_PROMPT


def test_preferences_are_read_from_the_store_when_not_passed(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    (tmp_path / "preferences.json").write_text(
        json.dumps({"replyTone": "formal", "replyLength": "paragraph"}), encoding="utf-8")
    prompt = _context()
    assert "Replies: formal tone, paragraph." in prompt


def test_missing_store_reads_as_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    assert _context() == EMPTY_PROMPT
