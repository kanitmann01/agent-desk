"""The copy check from GLOSSARY.md, over the strings a person reads.

The words a reader sees never call the agent "the assistant", never say
"degraded" or "model on", never carry the old product name, and never
show an address as bare text that could have been a link. These read the
same constants and renderers the surfaces use, so the check cannot drift
from the screen.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot import llm
from nexuusbot.assistant import LEGACY_UNANSWERED_MARKER, UNANSWERED_MARKER
from nexuusbot.insight import press
from nexuusbot.server import agents_view, dashboard_state, research, settings_view

BANNED = (
    r"\bdegraded\b",
    r"\bmodel on\b",
    r"\bthe assistant\b",
    r"AgentDesk",
    r"Contacts example\.com",
)


def _text(html: str) -> str:
    """The words a person reads, with the markup taken away."""
    return re.sub(r"<[^>]+>", " ", html)


def test_a_failed_run_row_says_what_happened_without_the_word_degraded():
    page = agents_view._run_html({
        "id": "run-1",
        "agentId": "worksheet-brief",
        "createdTs": 0,
        "status": "degraded",
        "cause": "your AI is not answering right now",
        "brief": "the Q3 review",
        "facts": [],
        "feedback": None,
    })
    text = _text(page)
    assert "did not finish" in text
    assert "your AI is not answering right now" in text
    for banned in BANNED:
        assert not re.search(banned, text, re.I), (banned, text)


def test_the_press_refusals_use_your_ai_and_never_model_on():
    for sentence in (press.MODEL_OFF, press.MODEL_OFF_EXPLAIN, press.MODEL_OFF_COUNTER):
        assert "your AI" in sentence
        for banned in BANNED:
            assert not re.search(banned, sentence, re.I), (banned, sentence)


def test_a_failed_turn_is_not_drawn_on_the_assistant_page():
    page = research.render_assistant_page([
        {"role": "user", "text": "what changed"},
        {"role": "assistant", "text": f"{UNANSWERED_MARKER} the host refused"},
        {"role": "assistant", "text": f"{LEGACY_UNANSWERED_MARKER} an old refusal"},
    ], "1.0")
    text = _text(page)
    assert "what changed" in text
    assert UNANSWERED_MARKER not in text
    assert LEGACY_UNANSWERED_MARKER not in text
    assert "the host refused" not in text
    assert "an old refusal" not in text
    for banned in BANNED:
        assert not re.search(banned, text, re.I), (banned, text)


def test_the_base_url_refusals_never_show_a_bare_url():
    for cause in (llm.NO_SCHEME_CAUSE, llm.NO_HOST_CAUSE):
        assert "://" not in cause
        for banned in BANNED:
            assert not re.search(banned, cause, re.I), (banned, cause)


def test_the_get_started_reasons_name_nexuus_bot_and_never_the_assistant():
    """The strip's reasons are rendered copy: the agent is Nexuus Bot."""
    for _step_id, title, reason, _page, _form in dashboard_state.SETUP_STEPS:
        for text in (title, reason):
            for banned in BANNED:
                assert not re.search(banned, text, re.I), (banned, text)


def test_the_update_share_placeholder_carries_no_client_name():
    """The Settings update field's example path is copy a person reads."""
    page = settings_view._update_section({}, {})
    assert "placeholder=" in page
    for banned in BANNED:
        assert not re.search(banned, page, re.I), (banned, page)


def test_the_memory_island_never_calls_the_agent_the_assistant():
    """The Memory island's header and empty state are rendered copy, so
    its source may not carry the banned name either; the code's wire
    value `degraded` is a protocol literal, not words on screen."""
    source = (
        ROOT / "frontend" / "src" / "memory" / "loop" / "MemoryLoop.tsx"
    ).read_text(encoding="utf-8")
    assert not re.search(r"\bthe assistant\b", source, re.I)
    assert not re.search(r"AgentDesk", source, re.I)
