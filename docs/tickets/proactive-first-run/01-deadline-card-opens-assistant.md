# 01: Deadline card opens a prepared Assistant question

**What to build:** a saved fact with a date ("The Initech renewal is due on Dec 3, 2026.") produces a deadline card whose action is "Prep in Assistant". Clicking it opens `/assistant?question=...` with a question naming the subject and due date and quoting the fact.

**Blocked by:** None (can start immediately).

**Acceptance:** spec `docs/specs/proactive-first-run.md`, criteria 1 to 5.

**Files:** `src/nexuusbot/recommend/rules.py` (`deadline_candidates`, href and action_label only); new `tests/test_recommend_deadline_href.py`.
