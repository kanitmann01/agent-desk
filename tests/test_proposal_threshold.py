"""A skill is proposed after three similar asks, not five (learns-you, 3b)."""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.repetition.service import PROPOSAL_THRESHOLD
from test_repetition import NOW, SIMILAR_ASKS, make_setup


def test_the_proposal_threshold_is_three():
    assert PROPOSAL_THRESHOLD == 3


def test_three_similar_asks_propose_once():
    clock, activity, inbox, skills, consolidator = make_setup()
    for text in SIMILAR_ASKS[:3]:
        activity.record("research", text)
    assert consolidator.consolidate(NOW)["proposed"] is True
    assert len([c for c in inbox.waiting() if c.kind == "skill_proposal"]) == 1
