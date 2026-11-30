# Learns you: answers use what the desk knows, and the dashboard shows what it learned

## Problem Statement

The desk learns: it builds profile lines, picks up focus topics, auto-saves facts and proposes skills. The manager never sees any of it. Saved reply preferences do not shape assistant answers, research answers drop recalled facts, answers do not say what they drew on, and the dashboard shows only "Learned from N interactions."

## Solution

Answers visibly use saved preferences and recalled facts. An assistant answer that used recalled facts shows a "Used:" line. The dashboard shows up to three of the newest learned lines under the existing count, each with Forget, and a "See all" link to Settings Memory.

## User Stories

1. As a manager, I want my saved preferences to shape assistant answers, so that I do not repeat them.
2. As a manager, I want research answers to use the facts the desk knows, so that they match my context.
3. As a manager, I want to see which facts an answer used, so that I can judge it.
4. As a manager, I want to see the newest things the desk learned on the dashboard, so that I know what it holds.
5. As a manager, I want to forget a learned line from the dashboard, so that I control what it keeps.
6. As a manager, I want a link from the dashboard to every learned line, so that I can review all of them.
7. As a manager with nothing learned, I want the dashboard to look as it does today.

## Implementation Decisions

- The assistant context gains a "User preferences:" block built from the stored preference document through the same reader and prompt-line function the digest uses. An empty block adds nothing.
- Research turns receive the recalled-facts block as assistant turns do. The research store save and the conversation exclusion are unchanged.
- The recalled fact texts an assistant turn used travel in the existing answer `sources` field. The assistant view renders them as "Used:".
- The dashboard reads the learned document from the existing learned GET route and removes a line through the existing learned remove route, copying the fetch and remove code from the Settings memory section.
- No new route, endpoint, store, dependency or background service.

## Testing Decisions

- A pytest builds context from a stub preference file and a stub memory recall, with no LLM.
- A Vitest renders the Assistant conversation with and without used sources.
- A Vitest renders the dashboard Brief with zero, and with four, learned lines, with fetch mocked.
- Prior art: `tests/test_learned_profile.py`, `frontend/src/test/settings-surface.test.tsx`.

## Out of Scope

Ranking or retrieval changes, new preference types, the Settings Preferences or Memory pages, the digest, ledger undo, a "noticed" card, proactive return-visit behaviour, the Ask bar, Marketplace, Studio, themes, and any auth or token handling. Decisions awaiting Kanit: defaulting memory auto-approve to off for new data folders, and lowering PROPOSAL_THRESHOLD from 5 to 3.

## Further Notes

Persisting used facts per saved turn would need a store change outside the allowed files; the "Used:" line therefore appears on the answer as it arrives, not after a reload.
