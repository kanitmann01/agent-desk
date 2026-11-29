# 035-16: The desk's own agent shows up where the owner looks

**What to build:** The autonomous pass becomes visible as the desk, not a buried
timestamp. The assistant page shows what the desk is doing: the waiting suggestion cards
(2-3, linking into the inbox where accept and dismiss live) and the latest digest line
above the thread. A new digest pass step builds one daily summary from what a pass
already knows (step notes, inbox counts, ledger entries since the last digest, upcoming
meetings): deterministic text, no model call, stored as one row in its own tiny store,
surfaced by the Digest tile when fresher than the calendar-only view and by the assistant
page. Home gains a What changed card reading the action ledger (recent rows with time,
action, why, and an Undo button posting to the existing undo endpoint); a count since
last visit rides the dashboard payload. One face activity reports a running background
pass (the mood machinery already exists; nothing reads the loop's running flag today).
When the learning engine is absent, one plain sentence on the assistant page or brief
says the desk runs its fixed checks and the learning engine is not installed. Nothing on
screen is named anything but the product.

**Build in:** the loop's declared step order (a new step slot in the existing gap), the
digest store and step body beside the other steps in the server wiring, the assistant
page (suggestions block, digest line, engine-honesty sentence) building on ticket
035-14's page, the dashboard payload (digest freshness, ledger count), a new What changed
card component mounted beside the other cards (do not edit the brief composition; another
ticket owns it), the undo wiring the audit page already uses, and one face activity hook
call beside the existing two. New payload keys are additive.

**Blocked by:** 035-14 (the assistant page this ticket adds blocks to).

- [ ] A failing loop test first: the digest step runs in its declared order slot, writes
      one row, and a second pass the same day replaces rather than duplicates it.
- [ ] A failing payload test first: the dashboard payload carries the digest freshness
      and the ledger change count; the card component renders ledger rows with undo
      buttons and the honest empty state.
- [ ] A failing view test first: the assistant page renders up to three waiting
      suggestions linking to the inbox, the latest digest line when fresher than the
      tile's view, and the engine-absent sentence when the side-car is not installed.
- [ ] A failing face test first: while a pass runs, the reported activity uses the
      background-pass source and clears when it ends.
- [ ] Undo from the card works and the ledger reflects it.
- [ ] The agentloop, server agent-loop, chat, dashboard and face test families pass; the
      TypeScript check passes.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of the What changed card with rows and undo, the assistant
      suggestions and digest line, and the face in its pass state, under
      `docs/evidence/2026-11-29-surgical/`.
