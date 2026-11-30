# Spec 037: the MVP audit floor

Status: ready for agents. Base: `main` at `9a449ff8`. Audit: 91 pointers, tracked in `docs/evidence/mvp-audit-2026-11-30/coverage.md`. It is the counter: a row closes only when its test or recorded proof is on the integration branch.

## Problem Statement

A manager installs Nexuus Bot on a fresh machine and tries to do their job. The workbook cannot be opened, because the native file dialog fails and there is no other way in, so Pipeline, Moves and the proactive loop never see real data. The Ask bar returns an answer that nobody sees. A deck ships ten placeholder slides out of seventeen. An empty form posts a raw JSON page. The screen contradicts itself: two clocks, a working environment key shown as NONE SAVED, sample counts beside real rows. Junk facts are saved and then cited in customer-facing runs.

The walk that defines done passes anyway, because it fakes the file dialog and asserts that the path fallback is gone.

## Solution

Wave 0 makes the instrument honest and removes client themes. Wave 1 makes the three core jobs work for a real user on a fresh install, including the failure path; every action ends in a visible state; every displayed value is true; the model gets a contract for slides and facts.

Done means the walk passes on a fresh data folder in the dialog-unavailable variant, plus a fresh-eyes pass by an agent that has not seen the code.

Waves 2 to 4 (the agent feels alive, it learns you, it connects and proves it) are assigned in the counter and get their own specs. This spec is the floor they stand on.

## User Stories

1. As a manager whose file dialog will not open, I want to upload my workbook, so that I can start in the first two minutes.
2. As a manager, I want to type the workbook path when the dialog is unavailable, so that a broken dialog never blocks my job.
3. As a manager, I want the sentence I read when the dialog fails to be the same sentence everywhere, so that the product does not sound like two products.
4. As a manager, I want the new workbook to open its column mapping, so that a change of workbook is not silently misread.
5. As a manager, I want Pipeline, Moves and Tracker to use the one workbook I connected, so that they never disagree.
6. As a manager, I want the tracker setup to list every sheet, so that the Moves sheet is reachable.
7. As a manager, I want Continue to say what is missing, so that a disabled button is not a dead end.
8. As a manager, I want a text column to be refused for Value with a sentence, so that a misclick cannot silently swap my numbers.
9. As a manager, I want the tracker's file control to look like the rest of the desk, so that it does not feel like a different app.
10. As a manager, I want the answer to my question under the bar where I asked it, so that a successful call never looks like nothing happened.
11. As a manager, I want Snooze to say when the card returns, so that the action confirms itself.
12. As a manager, I want an empty "Ask for more info" refused inline, never as a JSON page, so that I stay in the app.
13. As a manager, I want "Ask for more info" to show what came back, so that the action is more than an acknowledgement.
14. As a manager without an AI key, I want the action to say to add my key and take me there, so that I know the next step.
15. As a manager, I want every error to say what failed, why, what next, with Retry and Copy details, so that I can act without guessing.
16. As a manager, I want the 404 to keep the app navigation, so that a wrong address is not a dead end.
17. As a manager, I want a bad calendar file to get a plain sentence, so that a parser trace never reaches me.
18. As a manager, I want the HTTP Server header to say Nexuus Bot, so that the product names itself.
19. As a manager, I want an environment key shown as in use, with one keychain sentence and a live check, so that I can trust the key state.
20. As a manager, I want the Get started strip to tick on real events, so that progress is real.
21. As a manager, I want the sample data to tell the truth: one clock, SAMPLE tags that survive, no fake meters, no counts that contradict the rows.
22. As a manager, I want the Memory empty state to disappear once a fact exists, so that the page does not contradict me.
23. As a manager, I want the README to work on a stock Linux box from one recipe, including `AGENTDESK_DATA`, so that install matches the walk.
24. As a manager, I want no client brand assets or names in the public tree, so that the public repo is ours alone.
25. As a manager, I want a deck with no placeholder slides and no title over a bullet, so that I can show it to a customer.
26. As a manager, I want a failed slide named with its reason and a redo, so that one bad slide does not waste the deck.
27. As a manager, I want junk facts neither saved nor cited in decks, so that the agent does not poison its own output.
28. As a manager, I want no feedback form under a failed run, so that the product does not ask me to rate a failure.
29. As a reviewer, I want the walk to exercise the dialog-unavailable path, so that the gate cannot pass over a dead end again.

## Implementation Decisions

- One workbook walk: pick, then upload, then path. The fallback is one shared component used by the strip and both tiles. The server stores an uploaded workbook in the data folder and registers it through the same path seam the picker uses. The sentence the person reads comes from the server, not a second copy in the UI.
- A picker that cannot open answers with its code and its sentence. A cancelled pick is not an error and shows no fallback.
- Walk step 4 runs the dialog-unavailable variant first, then the dialog variant on the same data folder.
- Tracker setup lists every sheet; a non-numeric column is refused for Value with a sentence; the file control is the house control.
- One workbook: the tracker's own workbook counts as the desk's workbook for the strip and the tiles.
- The Ask bar's answer is mounted directly under the bar and focused when it arrives.
- Form posts never answer JSON to a browser. One server helper carries a notice; Snooze and more-info use it. A blank more-info is refused inline. Without an AI, the action says to add the key and links to the form.
- One error note everywhere: what failed, why, what next, Retry and Copy details.
- Deck fill asks for one concrete JSON example per role, accepts body-shaped replies, retries with the validation reason quoted, never writes the placeholder sentence, records each failed slide as index, role and reason, and offers a redo. Titles clamp to the recipe's declared title limit.
- Memory never stores a refusal, a request or a definition; preferences are first person.
- The default theme stays. Client themes leave the tracked tree, including the committed bundle, tests and docs. The registry reads one optional file outside the tree for a private overlay. The brand-leak gate asserts zero client names.
- The committed SPA bundle is rebuilt once on the integration branch after merges, not per implementer, so parallel branches do not fight over the same assets. Deliberate deviation from the brief's per-implementer rule; the one exception is the theme ticket, whose gate needs the rebuilt bundle.
- Settings truth rows wait for spec 036's one-surface Settings (issue #488). That ticket is blocked by it.

## Testing Decisions

- Test external behaviour only: what a person sees and does. Highest seam possible: the browser walk for flows, the server HTTP seam for form posts, component tests for placement and copy.
- The walk gains the dialog-unavailable variant. A walk step may never contradict `MVP.md`; a change to one changes the other and says why.
- Every form post with bad input is answered with a page carrying a sentence, never JSON.
- The fresh-eyes gate: fresh clone, fresh data folder, a machine that is not the builder's, a read-only agent that has not seen the code, the three jobs in ten minutes.
- Prior art: the sales-connect component test, the no-script feedback tests, the presentation pipeline tests, the memory auto-save tests.

## Out of Scope

Waves 2 to 4: streaming and tools, the learning loop (spec 038), calendar, mail, the Activity log, marketplace. The Settings truth rows (blocked by 036). Client names in git history. #498.

## Further Notes

- Counter: `docs/evidence/mvp-audit-2026-11-30/coverage.md`, one row per pointer, 91 rows. A row closes only with a test or a recorded proof.
- Known pre-existing Windows failures: the notification collectors, a venv test, the calendar startup poll, and thumbnail zlib byte pins. Do not fix them in these tickets; report them.
- The research notes with file:line causes live outside the repo at `D:\20-projects\Personal Agents\orchestration-notes\2026-11-30\mvp-audit-fixing-guide.md`. Tickets point at their section; implementers read it there.
