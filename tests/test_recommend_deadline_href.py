"""A deadline card opens the Assistant with a prepared question.

The card's action carries the subject, the due date and the saved fact into
the Assistant composer, the same way meeting prep cards do.
"""

import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nexuusbot.memory.core import Fact
from nexuusbot.recommend.rules import deadline_candidates

NOV_20 = datetime(2026, 11, 20, 9, 0)


def test_deadline_card_opens_a_prepared_assistant_question():
    fact = Fact(
        id=41,
        text="The Initech renewal is due on Nov 23, 2026.",
        source="page",
        created_ts=datetime(2026, 11, 3, 12, 0).timestamp(),
    )
    candidates = deadline_candidates([fact], set(), {}, NOV_20, 30)
    assert len(candidates) == 1
    candidate = candidates[0]

    assert candidate.href.startswith("/assistant?question=")
    assert len(candidate.href) <= 4000
    assert candidate.action_label == "Prep in Assistant"

    question = parse_qs(urlsplit(candidate.href).query)["question"][0]
    subject = candidate.title.split(": ")[0]
    assert subject in question
    assert "November 23" in question
    assert "The Initech renewal is due on Nov 23, 2026." in question
