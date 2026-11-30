# 02: Research turns use recalled facts

**What to build:** a research (summary-mode) turn's prompt includes the same recalled-facts block an assistant turn gets. The research store save and the conversation-block exclusion stay as they are.

**Blocked by:** None (can start immediately)

**Proof:** `python -m pytest tests/test_assistant_prefs_context.py -q`

**Notes:**
- Files: `src/nexuusbot/server/app.py` (the single `facts_block=` line in `_run_llm_turn`).
- Skipped: the summary-mode save is not changed.
- Risk: research answers, which are saved for the plugin card, may now carry recalled fact text in their summary.
