# Inbox "Ask for more info" produces a follow-up draft

## Problem Statement

On a waiting inbox card, "Ask for more info" is the place a manager tells the agent what to clarify. Two things go wrong today:

- An empty box returns a bare JSON 400 page to a plain form post.
- With text, the card says the request was saved, and then nothing happens. No draft, no follow-up.

## Solution

- An empty instruction from a form post goes back to `/inbox` with a readable error notice. JSON callers keep the 400.
- After the instruction is saved, the card gets a follow-up draft in its draft box, composed by the same composer "Draft a reply" uses, with the instruction added to the matter as "Ask them: <instruction>".

## User Stories

1. As a manager, I want an empty "Ask for more info" to tell me what is missing, so that I am not left on a raw JSON page.
2. As a manager, I want "Ask for more info" with text to produce a follow-up draft on the card, so that the agent acts on what I asked.
3. As a manager, I want a draft I typed myself to stay exactly as I wrote it, so that the agent never overwrites my words.
4. As a manager on a desk with no model configured, I want my instruction saved and the existing no-model message shown, so that nothing fails.

## Implementation Decisions

- `_inbox_more_info` (server app) is the only handler that changes. `_inbox_draft_reply` is reused as it is: the follow-up uses the same `draft_reply` composer, the same model resolution, the same audit row kind, and the same "never overwrite a typed draft" check.
- The press thread is built as in draft-reply: subject = card title, sender = the card's latest sender, last = "Ask them: <instruction>" followed by the card body. The instruction goes first so the composer's length bound never cuts it.
- The follow-up is composed only for a card still waiting, and it stages into the draft box only when the draft is empty and the card is not a labelled sample card.
- Store: `inbox.more_info` already saves `meta["instruction"]`. It is not changed.
- No new route, control, store, dependency or background job.

## Testing Decisions

- Test external behavior through the HTTP harness: form post and JSON post to `/inbox/cards/<id>/more-info`, then the card's draft box in the store.
- Model is stubbed with the existing `Booted(llm=...)` pattern from `tests/test_server_inbox_draft_reply.py`.
- Prior art: `tests/test_server_inbox_draft_reply.py`, `tests/test_inbox_approvals.py` (more-info endpoint tests).

## Out of Scope

- Sending mail, new UI controls, inbox page layout, and any change to `inbox/store.py` beyond what already exists.
- Marketplace, Studio, themes, brand assets, 401 / `/auth/` / token handling.
- Making the draft-reply handler itself take an instruction.

## Further Notes

- Acceptance: a form post with an empty instruction lands on `/inbox` with a readable error; with text and a stubbed model, the draft box holds a follow-up containing the instruction; a hand-typed draft is not overwritten.
- Open question for Kanit: the ticket says "leave sample cards alone", while draft-reply replaces a sample card's seeded draft. This branch follows the ticket literally (no follow-up staged on sample cards).
