# 02: Research turns use recalled facts

**What to build:** a research (summary-mode) turn's prompt includes the same recalled-facts block an assistant turn gets. The research store save and the conversation-block exclusion stay as they are.

**Blocked by:** None (can start immediately)

**Proof:** `python -m pytest tests/test_assistant_prefs_context.py -q`

**Notes:**
- Files: `src/nexuusbot/server/app.py` (the single `facts_block=` line in `_run_llm_turn`).
- Skipped: the summary-mode save is not changed.
- Risk: research answers, which are saved for the plugin card, may now carry recalled fact text in their summary.

**Decision (Kanit, final):** in this code "summary mode" and "research" are the same path. `_research_ask` (POST /research) is the only `summary_mode=True` caller, and the assistant route is `summary_mode=False`. So research turns get the facts block and there is no separate summary-mode restore. The facts block condition stays removed. The test `test_research_prompt_gains_no_facts_block` in `tests/test_server_memory_api.py` pins the old behaviour and is red for this reason.
