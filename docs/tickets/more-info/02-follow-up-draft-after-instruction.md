# 02: Instruction produces a follow-up draft

Depends on: 01 (same handler).

Change: after `inbox.more_info` saves, compose through `draft_reply` with the thread's last line "Ask them: <instruction>" plus the card body. Stage into the draft box only when the card is waiting, the draft is empty, and it is not a sample card. No model configured: keep the save, show the no-model message on form posts, return the card on JSON. Never fail.

Acceptance: with a stubbed model, the draft box holds a follow-up containing the instruction. A typed draft is kept.
