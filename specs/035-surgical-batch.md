# Spec 035: The surgical batch, 2026-11-29

Status: ready-for-agent, 2026-11-29. Tickets: docs/tickets/2026-11-29-surgical/.
Investigation notes (read-only, kept outside the repo): orchestration-notes/2026-11-29/01 through 08.
One batch spec, seventeen tickets, one integration branch (`integration/2026-11-29-surgical`).

## Problem Statement

Eighteen reported defects and gaps, from the desk owner's seat:

1. Asking for a deck navigates to a raw error page that says "choose a template, a variant and a recipe".
2. Deck building pulls memory facts with no relevance filter, so unrelated facts ride into the deck and its receipt.
3. There is no way to tell the agent how the deck should read: no direction field anywhere on the deck form.
4. The number guard still turns real numbers into `[data needed]`.
5. `load_packs` keeps serving a template pack after its plugin was disabled in the marketplace.
6. Decks appear nowhere on Home or Plugins.
7. The pipeline and moves data is not selectable anywhere: the tiles carry no connect or change control, and the sheet and columns that feed them are hard-wired.
8. Calendar items still require the Power Automate cloud flow, although the local automatic mechanism (Outlook reminder toasts in the OS notification store) was discovered and proven with fixtures under spec 028 and then deferred.
9. The Settings Activity sub-tab does not follow the Settings page layout, and every sub-tab hand-writes its own markup.
10. Setting toggles carry no tooltip explaining what each does.
11. The static website (the Nexuus Bot field guide) is written in long marketing sentences, not plain words.
12. The plugin wizard's describe-to-plugin flow fails: a successful but empty fill is shown as a failure, and the web-page walk dead-ends.
13. The wizard walk leaves the website for a server-rendered page instead of staying in a modal on the current surface.
14. The walk shows an Ask button per question (three at once), blocks without explaining what is missing, and still reads as failing.
15. Defining a plugin is static: the AI only preselects radios; the user cannot have the agent actually build the tile, and plugins do no jobs.
16. Selecting new data in the Excel watch crashes the modal and forces reselecting everything twice.
17. In that modal, the "choosing the columns" working line hides at the bottom, and the column proposal has no options to pick from and no decline.
18. The assistant has one global conversation with no way to start a new chat.
19. The collapsed rail is unreadable: duplicate letters (Assistant/Agents, Memory/Mail) and an overflowing theme footer.
20. The autonomous loop feels detached: no autosuggestions, no auto digest, no what-changed surface, and the face never shows a background pass.

## Solution

Fix what is broken at its root, build what is missing at the smallest honest size, and wire what exists but was never connected. All within the existing architecture: server-rendered pages keep their no-JS commitment, the SPA keeps owning only the dashboard and the marketplace, plugins stay declarative Class D, and every AI-authored artifact stays behind the existing validator, ledger and undo paths.

## User Stories

1. As a desk owner, I want a missing picker choice to send me back to the deck form with a plain notice, so I never land on a raw error page.
2. As a desk owner, I want only memory facts that match my brief to feed a deck, so the receipt lists facts the deck could honestly use.
3. As a desk owner, I want an expandable ideas field on the deck form, so I can give the agent direction like "five slides, end with the ask".
4. As a desk owner, I want a deck run to accept my direction, so the plan and fill honor it.
5. As a desk owner, I want `220` in deck text to pass when the source says `220.0`, so real numbers stop dying in the guard.
6. As a desk owner, I want a float citation like `[1.0]` to keep its source, so a cited slide never degrades to `[data needed]`.
7. As a desk owner, I want a disabled plugin's template pack to leave the picker, its run route and its deck tools, so the marketplace switch means off.
8. As a desk owner, I want my decks listed on Home, so I can open the latest deck without visiting the runs history.
9. As a desk owner, I want decks listed on the Plugins page beside the pack that made them, so artifacts live with their maker.
10. As a desk owner, I want Connect and Change workbook controls on the Pipeline and Moves tiles themselves, so the source is selectable where I read it.
11. As a desk owner, I want to choose which sheet and which columns feed pipeline and moves, so a workbook that does not match the fixed layout still works.
12. As a desk owner, I want the calendar to read Outlook reminders from the local notification store automatically, so calendar items arrive without a cloud flow.
13. As a desk owner, I want the reminder feed described honestly ("Reminders only, not a calendar"), so I never mistake a signal for a mirror.
14. As a desk owner, I want the Activity sub-tab to use the same cards, stamps, bar and notices as the rest of Settings, so the surface reads as one page.
15. As a desk owner, I want one shared kit behind the Settings sub-tabs, so future tabs stop hand-rolling markup.
16. As a desk owner, I want a tooltip beside every settings toggle, so each switch explains itself before I flip it.
17. As a reader of the field guide, I want its sentences within the plain-language limits (one idea, active voice, no semicolons, length caps), so the site reads in one pass.
18. As a desk owner, I want an empty autofill to show "your questions are ready", so a successful start never reads as a failure.
19. As a desk owner, I want the wizard walk inside a modal on the Plugins surface, so the site around me never disappears.
20. As a desk owner, I want one question at a time in the walk with a Next button, so the flow is legible and refusals are unmissable.
21. As a desk owner, I want the agent to draft the whole plugin from my description through the validator, so define actually builds.
22. As a desk owner, I want the walk to survive a refused confirm and a malformed open answer, so one failure never costs the whole selection.
23. As a desk owner, I want the choosing-the-columns line at the top of the setup sheet, so I know the desk is working while I scan headers.
24. As a desk owner, I want two or three column proposals as buttons plus a way to decline, so I pick instead of accept-or-fight.
25. As a desk owner, I want to start a new chat in the assistant and switch between chats, so topics stay separate.
26. As a desk owner, I want each chat to keep its own history, so an old thread never bleeds into a new one.
27. As a desk owner, I want a collapsed rail with a distinct mark per entry and a theme footer that fits, so the narrow rail reads at a glance.
28. As a desk owner, I want the desk's suggestions and its latest digest on the assistant page, so the agent feels attached to the desk it runs.
29. As a desk owner, I want a what-changed feed on Home with undo, so the desk's own actions are visible where I look.
30. As a desk owner, I want the face to show a background pass while it runs, so "the desk is working" is visible.

## Implementation Decisions

Backend is `src/nexuusbot/` (the `agentdesk` import path is a compatibility alias). Compat contracts stay: `AGENTDESK_` prefix, `.agent-desk` folder, `agentdesk_session` cookie, `agentdesk.railCollapsed` key. Glossary rules hold: never "Hermes" on screen, "tile" not "widget", "Learn automatically", "Your AI", "Your tools".

- **Deck form (1, 3)**: the template/variant/recipe refusal in the run path gains the same form-submit branch its siblings use (redirect with notice); JSON callers keep the 400 with valid ids in the body. The ideas field is a `<details>` disclosure with a textarea on the deck card; the server folds trimmed, capped ideas into the brief before planning, and a refusal round-trips the typed ideas.
- **Deck memory filter (2)**: the presentation fact selection drops facts whose recall score shows no content match (a non-zero keyword leg against the brief) before the existing cap of five. Query simplifies to the brief alone. Receipt shape unchanged.
- **Guard truth (4)**: the number key canonicalizes numerically (`str(float(cleaned))`, keeping the old 22.0-vs-220 denial), and citation parsing coerces per item (`int(float(item))` in a try/except). The section header guard uses the union of its rows' citations.
- **Disabled packs (5)**: `load_packs` reads the plugin lockfile tolerantly (absent or malformed means none disabled), matches on the manifest plugin id, and filters disabled packs at the single choke point every consumer shares. Filter covers `disabled` only; `uninstalled` parity is out of scope.
- **Decks on Home and Plugins (6)**: one `decks` projection in the dashboard state builder (recent presentation runs with a file), rendered as a Home cell with the existing download route, and a decks section on the marketplace Installed page fed by the same data via a small API addition.
- **Pipeline and moves selection (7)**: the tiles gain Connect and Change workbook controls wired to the existing pick/register endpoints (the digest cell's pattern). Data selection adds a persisted mapping (sheet plus the five columns) with defaults equal to today's behavior (first sheet, positional), a sheet list from the existing workbook XML parsing, mapping save/retest routes, and a mapping sheet over the already-shipped bounded grid preview, reusing the walk component unmodified.
- **Calendar reminders (8)**: a reminder collector on the existing Windows notification-store reader (reminder toasts: "Reminder: <subject>" plus "<start time>, <date>"), a `calendar_sync.json`-shaped atomic writer into the data folder, the feeder file added to the bridge's candidates after the OneDrive paths, a `calendar_feeder` toggle defaulting off, a Settings status block beside the Outlook alerts block, a fetch-now action, a touches disclosure line, and the standing caveat "Reminders only, not a calendar". Unparsable reminders are skipped, never invented. The cloud flow stays supported as the full-fidelity source.
- **Settings kit and tooltips (9, 10)**: one small kit module (card with header and stamp, bar with `aria-current`, table wrapper, link group, toggle row) shared by Settings and Activity; Activity converts first (notice through `status_line`, the bar with its own entry current, stamped cards, no back link). Every toggle row gains an optional hint rendered as the native `title` plus an accessible label, with copy in one `HINTS` dict beside the labels; the hand-rolled cadence row gets the same treatment. Every accepted toggle key has a label and a hint, pinned by test.
- **Plain words (11)**: the four field-guide pages are rewritten sentence by sentence under ASD-STE100 (structure enforced in full, lexical rules advisory), preserving every fact, number, path and hedge; quoted product sentences stay byte-identical; the linter re-runs at baseline zero with only named deliberate departures.
- **Wizard modal and flow (12, 13, 14)**: an empty-but-successful autofill is a "questions ready" state, failure reserved for transport errors. The walk is hosted in a modal sheet on the SPA surface (the existing multi-step-in-sheet pattern), driven by the session document; the answer endpoint returns the session document to JSON clients while form posts keep their redirect; the no-JS server pages stay and gain one-question-at-a-time rendering, an honest button label, and refusals beside the input.
- **Agentic define (15)**: with an AI connection, a model-driven build branch proposes the field labels and manifest suggestion from the description; the proposal goes through the existing manifest sanitizer, the shared validator and the bounded repair budget, then installs with ledger and undo exactly like desk-made plugins. Without a connection, today's deterministic behavior is unchanged. "Does jobs" lands on the engine boundary as a new declared tool spec that authors a tile through the same compiler and installs nothing without the ledger; no new plugin class.
- **Excel watch choices (16, 17)**: the open answer shape is guarded, a failed suggestion returns its failure, a refused confirm can go back with the selection intact, the choosing line moves to the top of the sheet, and the suggestion flow returns two or three validated proposals (model variants, or heuristic variants without a connection) rendered as option buttons with reasons plus a decline that keeps the user on the choose step.
- **Assistant chats (18)**: sessions in the audit store beside the existing log (old rows fold into one previous conversation), a session-aware thread log with the per-session cap kept, form routes for new/rename/delete/select following the form-or-JSON pattern, and the page gains a session list with a new-chat control; memory capture and degraded handling unchanged per session.
- **Rail collapse (19)**: distinct marks per entry in both rails, collapsed rules for the theme footer in both stylesheets kept in sync, pinning tests updated with the markup.
- **The attached agent (20)**: surface before build. The assistant page shows the waiting suggestions and the latest digest; a new digest pass step (deterministic, no background model calls) stores one summary row surfaced by the Digest tile and the assistant page; Home gains a what-changed card reading the ledger with undo; one face activity reports a running pass; the absent learning engine gets one plain sentence instead of a buried settings row.

## Testing Decisions

- Seams are the existing ones, no new seams: server harness HTTP tests (form and JSON paths), pytest unit seams per module (pipeline, packs, feeder, wizard core, calendar bridge, thread log, engine vocab), and vitest component tests for every SPA change. New tables and routes follow the harness patterns already in the repo.
- Red-first: each ticket names the test that fails before the fix, in the repo's red-first acceptance style.
- The SPA bundle is not rebuilt per ticket. One integration ticket rebuilds the committed bundle once after every SPA-touching ticket has merged, then runs the frontend gates and a built-bundle screenshot pass. This keeps eight branches from fighting over hashed asset names.
- The full gate (`tools/ci_local.py`) runs on the integration branch after the last merge; per-ticket gates are the targeted suites plus `tsc --noEmit` and the touched vitest files.
- Evidence: every ticket saves screenshots (or captured output for headless surfaces) under `docs/evidence/2026-11-29-surgical/`. No proof, no done.

## Out of Scope

- Shipping the second and third template packs (spec 031 ticket 07 remains open), marketplace-installed pack discovery, per-section prompt trimming in the fill step.
- A Class C action plugin (steps that write or call), manifest schema changes, wizard vocabulary growth.
- macOS calendar reminder parity (the Windows reader ships; the macOS cause stays honest), Windows Search / COM / Spotlight history collectors.
- Rewriting the product README or SPA copy beyond what tickets already touch; the pinned product sentences quoted by the guide stay byte-identical.
- Any new background model call: the digest step and the agent surfaces stay deterministic.
- Removing the cloud flow path: it remains the full-fidelity calendar source.

## Further Notes

- Seams were chosen by the eight read-only investigations of 2026-11-29 (notes 01-08 beside this spec); per the batch instruction, the highest existing seam was taken in every case and no new seam is introduced. The one structural choice: SPA bundles rebuild once at integration, not per ticket.
- Ticket order encodes the only real file conflicts: tooltips follow the settings kit; agentic define follows the modal; the mapping sheet follows the tiles; the attached agent follows assistant chats; bundle integration follows everything with SPA changes.
- The guide (issue 11) lives outside this repo at `../nexuus-guide`; its ticket edits those files directly and stores its proof in this repo's evidence folder.
