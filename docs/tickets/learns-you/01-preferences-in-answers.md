# 01: Saved reply preferences shape assistant answers

**What to build:** an assistant question with a saved preference (for example a non-default reply tone or length, or a focus topic) gets a "User preferences:" block in its prompt. With no saved preference the prompt is byte-identical to before.

**Blocked by:** None (can start immediately)

**Proof:** `python -m pytest tests/test_assistant_prefs_context.py -q`

**Notes:**
- Files: `src/nexuusbot/assistant/context.py` (`build_context`), `tests/test_assistant_prefs_context.py`.
- Skipped: the learned lines are not added to the prompt here (stated preferences only).
- Risk: `build_context` reads `preferences.json` from the data folder when no preferences are passed, one small read per turn.
