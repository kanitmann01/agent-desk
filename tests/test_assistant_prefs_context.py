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
    assert "Replies: warm tone, one line." in prompt


def test_default_preferences_leave_the_prompt_byte_identical():
    assert _context(preferences=defaults()) == EMPTY_PROMPT
    assert _context(preferences={}) == EMPTY_PROMPT


def test_preferences_are_read_from_the_store_when_not_passed(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    (tmp_path / "preferences.json").write_text(
        json.dumps({"replyTone": "formal", "replyLength": "paragraph"}), encoding="utf-8")
    prompt = _context()
    assert "Replies: formal tone, a paragraph." in prompt


def test_missing_store_reads_as_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTDESK_DATA", str(tmp_path))
    assert _context() == EMPTY_PROMPT


class _CaptureLlm:
    """The stub model: records each prompt and answers in one line."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return '{"summary": "ok", "sources": ["your AI"]}'


def test_a_research_turn_prompt_carries_the_recalled_facts():
    import server_harness

    llm = _CaptureLlm()
    booted = server_harness.Booted(llm=llm)
    auth = booted.exchange()
    try:
        status, _h, _b = booted.post_json(
            "/memory/add", {"text": "The Berlin office has 40 people."}, auth)
        assert status == 201
        status, _h, _b = booted.post_json(
            "/research", {"question": "how many people work in Berlin?"}, auth)
        assert status == 200
        [prompt] = [p for p in llm.prompts if "Research request" in p]
        assert "The Berlin office has 40 people." in prompt
    finally:
        booted.close()


def test_an_answer_lists_the_recalled_facts_it_used():
    from nexuusbot.assistant.loop import assistant_reply

    facts = ("Known facts about the user (derived abstractions; review them on "
             "the memory page):\n- The Berlin office has 40 people.")
    context = build_context(None, None, facts_block=facts, preferences={})
    answer = assistant_reply("how many people work in Berlin?", context, llm=_CaptureLlm())
    assert answer.sources == ["The Berlin office has 40 people."]


def test_an_answer_without_facts_uses_no_sources():
    from nexuusbot.assistant.loop import assistant_reply

    context = build_context(None, None, preferences={})
    assert assistant_reply("hi", context, llm=_CaptureLlm()).sources == []


def test_a_stored_answer_keeps_the_facts_it_used_across_a_reload():
    import sqlite3

    from nexuusbot.assistant import threadlog
    from nexuusbot.assistant.sessions import ChatStore

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    chat = ChatStore(conn, clock=lambda: 1_000.0).create("Berlin")
    threadlog.append(conn, "user", "how many in Berlin?", chat=chat)
    threadlog.append(conn, "assistant", "Forty.", chat=chat,
                     used=["The Berlin office has 40 people."])
    threadlog.append(conn, "assistant", "Hello.", chat=chat)
    turns = threadlog.turns(conn, chat=chat)
    assert turns[1]["used"] == ["The Berlin office has 40 people."]
    assert "used" not in turns[0]
    assert "used" not in turns[2]
