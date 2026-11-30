# 03: Assistant answers show what they used

**What to build:** an assistant answer that drew on recalled facts returns their texts as `sources`, and the conversation renders a "Used: ..." line under that message. No used facts, no line.

**Blocked by:** 02 (the facts block must reach the turn)

**Proof:** `cd frontend && npx vitest run src/test/assistant-sources.test.tsx`

**Notes:**
- Files: `src/nexuusbot/assistant/context.py` (fact-text reader), `src/nexuusbot/assistant/loop.py` (`assistant_reply`), `frontend/src/assistant/types.ts`, `frontend/src/assistant/Conversation.tsx`, `frontend/src/test/assistant-sources.test.tsx`.
- Skipped: carrying the used list onto the saved turn (needs threadlog and AssistantApp changes, not allowed here).
- Risk: until that wiring lands, "Used:" shows only on the answer as it arrives, not after reload.
