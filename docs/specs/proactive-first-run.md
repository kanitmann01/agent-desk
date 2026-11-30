# Spec: proactive loop on first run (deadline cards)

## Problem Statement
A manager saves a fact with a date, for example "The Initech renewal is due on Dec 3, 2026." The dashboard then shows a deadline card. Its only action is "Open Agents", which lands on a page with nothing about the deadline, so the loop dead-ends.

## Solution
A deadline card opens the Assistant with a prepared question about the subject and due date, the same way meeting prep cards already do with "Prep in Assistant".

## User Stories
1. As a manager, I want a deadline card to open the Assistant with a question already filled in, so that I can start preparing without retyping the subject and date.
2. As a manager, I want the prepared question to name the subject and the due date, so that the Assistant knows what the deadline is.
3. As a manager, I want the prepared question to quote the saved fact, so that the Assistant has the source wording.
4. As a manager, I want meeting prep cards to keep working exactly as they do now.

## Root Cause
`recommend/rules.py` hard-codes `href="/agents"` and `action_label="Open Agents"` in `deadline_candidates`. Meeting candidates already build an `/assistant?question=` href and label it "Prep in Assistant". The Assistant prefills its composer from the `question` query parameter.

## Implementation Decisions
- Only the href and action label of deadline candidates change. Keys, titles, why/body copy, due timestamps and ranking are unchanged.
- The href is `/assistant?question=` plus a URL-encoded question. The question names the subject and the due date ("Month Day") and quotes the fact text.
- The fact text is cut to 300 characters before encoding, so that the href stays under 4000 characters even for non-ASCII text.
- The action label is "Prep in Assistant".
- No new route, card, control, dependency, store or service. The change reuses the existing Assistant `?question=` seam.

## Testing Decisions
- One pytest module builds a deadline candidate from a fact dated 3 days after the reference time and checks: the href starts with `/assistant?question=`; the decoded question contains the subject and the due date; the href is 4000 characters or fewer; the action label is "Prep in Assistant".
- The existing `tests/test_recommend_rules.py` meeting and deadline tests stay as the guard that nothing else moved.
- The new test is shown failing on the old code once, then passing.

## Acceptance Criteria
1. A deadline candidate's href starts with `/assistant?question=`, and decodes to a question containing the subject and the date.
2. The href length is 4000 characters or fewer.
3. The action label is "Prep in Assistant".
4. Meeting candidates are unchanged.
5. The new pytest passes; it fails on the old code first.

## Out of Scope
- SetupStrip and first-run steps (`dashboard_state.py:44`, `SetupStrip.tsx`).
- New rules, ranking changes, and the Agents page.
- Themes, Marketplace, Studio, and any 401, `/auth/` or token handling.
- Frontend source and the SPA bundle (no change expected).

## Further Notes
Evidence: the card appears, but "Open Agents" does not answer the question the card raises. Root cause verified at base commit e24ea51e.
