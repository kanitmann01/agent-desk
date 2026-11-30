# Final surgical audit, 2026-11-29

Auditor: HungerG
Worktree: `D:\20-projects\Personal Agents\agent-desk\.worktrees\036-audit`
Branch: `audit/final-035`
Base: `main` at `00cbda7c`

Method: decisive source and targeted tests only. No fixes, full-suite runs, CI helper runs, pushes, or production-data access. Findings are committed incrementally.

## Verdicts

| # | Item | Status | Proof personally verified |
|---|---|---|---|
| 1 | Deck form invalid submission returns alert notice and JSON 400 for valid IDs | PASS | `src/nexuusbot/server/app.py:3813-3947` routes missing/bad template, variant and recipe through `refuse`: form gets `_send_agents_page(... notice_kind="alert")`, JSON gets 400 and the template/recipe choices for the choose failure. `tests/test_server_agents.py:445-469` passed in my targeted run. Evidence: `02-deck-form-tests.txt`, `audit-final-batch-01-tests.txt`. |
| 2 | Deck memory relevance floor and empty unrelated receipt | PASS | `app.py:4224-4253` discards recalled facts with no meaningful brief-token overlap before the cap of five. `tests/test_presentation_memory_filter.py:102-127` asserts unrelated facts leave `facts: []`, no memory lines, `(no sources)` and `used nothing`. All 4 tests passed. Evidence: `03-deck-memory-filter-tests.txt`, `audit-final-batch-01-tests.txt`. |
| 3 | Deck form expandable Ideas field, prompt propagation, refusal round-trip | PASS | `tests/test_ui_feedback.py:240-255` proves the native `<details>` Ideas field; `app.py:3858-3875` appends `Direction` to the brief used by both prompts; `tests/test_presentation_pipeline.py:891-949` verifies plan/fill propagation and unchanged no-ideas prompts; `tests/test_server_agents.py:472-481` verifies refusal round-trip. Targeted tests passed. Evidence: `02-deck-form-ideas-light.png`, `02-deck-form-ideas-dark.png`, `02-deck-form-tests.txt`. |
| 4 | Number guard normalization, citations, header union, old denials | PASS | `pipeline.py:185-220` canonicalizes numeric tokens; `pipeline.py:359-381` coerces citation IDs individually; `pipeline.py:489-519` unions section-row citations for the header. `tests/test_presentation_pipeline.py:599-670` explicitly passes 220/220.0 both ways, padded/float citations, header union, and denies 22.0/22/220,000 false matches. Passed. Evidence: `01-guard-and-packs-tests.txt`, `audit-final-batch-01-tests.txt`. |
| 5 | Plugin lockfile filters disabled packs and tolerates malformed lockfiles | PASS | `packs.py:121-176` reads disabled plugin IDs tolerantly and filters in the shared `_packs_under` walker (`packs.py:204-230`). Picker/run call `app.py:3786-3788`; CLI calls `cli.py:95,178`; catalog/run tools call `tools.py:137,189`, all through `load_packs`. `tests/test_presentation_packs.py:436-487` covers disabled/enabled, absent/malformed/junk, installed packs and plugin-ID matching. Passed. Evidence: `01-guard-and-packs-tests.txt`, `audit-final-batch-01-tests.txt`. |
| 6 | Decks on Home and Plugins | PARTIAL | Backend proof passed: `dashboard_state.py:150-188` emits `decks`; `marketplace/api.py:625-643` serves the same projection; `frontend/src/dashboard/DecksCell.tsx:84-101` and `Installed.tsx:683-688` render the two cells/sections. `tests/test_dashboard_decks.py`: 6 passed. Frontend Vitest could not be rerun because `frontend/node_modules` is absent, as the audit method requires a PARTIAL when that suite is skipped. Evidence: `04-decks-evidence.md`, `04-decks-tests.txt`, `audit-final-batch-02-tests.txt`. |
| 7 | Pipeline/Moves workbook connection, five-column mapping, byte-identical defaults | PARTIAL | `frontend/src/dashboard/Brief.tsx:639,702,780` has Change/Connect controls; `components/SalesMappingSheet.tsx:124-148` persists sheet plus deal/region/stage/amount/close; `tests/test_excel_mapping.py:158-200` proves projected reads and byte-identical restoration after clearing, and all 21 tests passed. Frontend suites `brief-sales-connect` and `sales-mapping-sheet` could not be rerun because `frontend/node_modules` is absent. Evidence: `05-sales-tiles-tests.txt`, `06-sales-mapping-tests.txt`, `audit-final-batch-02-tests.txt`. |
| 8 | Calendar reminder feeder, collector, bridge, Settings caveat, candidate precedence | PASS | `collectors/wpn_reminders.py:42-128` reads only Outlook Reminder toasts and skips/counts unreadable times; `calendar_writer.py:26-58` writes the bridge's calendar_sync shape atomically. `tests/test_feeder_calendar.py:367-432` proves feeder is last after both OneDrive candidates, while flow and explicit choice win; `:482-518` proves false-default toggle and the exact Settings caveat "Reminders only, not a calendar". All 43 tests passed. Evidence: `07-calendar-reminders-feeder-document.txt`, `07-calendar-reminders-tests.txt`. |
| 9 | Settings Activity sub-tab, bar, cards, notice, no back link | PASS | `settings_kit.py:127-164` supplies stamped cards and the six-entry bar with one `aria-current`; `pages.py:1867-1887` is the shared escaped, capped `status_line`. `tests/test_activity_page.py:232-288` proves current Activity link, three stamped cards, alert notice and no "Back to settings". All targeted Activity/settings tests passed. Evidence: `08-settings-kit-tests.txt`, `08-settings-kit-activity-dark.png`. |
| 10 | Settings hints and shared SVG info mark | PASS | `settings_kit.py:78-121` has one hint per accepted toggle; `:190-201` returns the shared decorative SVG; `:204-236` places its sentence in label `title` and `aria-label`. `tests/test_server_settings_sections.py:284-297` checks all 31 rendered switch rows; `tests/test_settings_kit.py:184-196` pins non-selection and pointer behavior. Targeted tests passed. Evidence: `09-toggle-tooltips-tests.txt`, `21-hint-icon-tests.txt`, `21-hint-icon-selection-dark.png`. |
| 11 | Field guide sentence lint, quotes preserved, fact-audit evidence | PENDING | PENDING |
| 12 | Wizard ready state, marketplace modal flow, one-question Next, refusals | PENDING | PENDING |
| 13 | Agentic define sanitizer/validator/repair, ledger/undo, engine tool spec | PENDING | PENDING |
| 14 | Excel malformed answer recovery, refused confirm state, retry | PENDING | PENDING |
| 15 | Excel choose-line layout, proposal buttons/reasons, decline stays | PENDING | PENDING |
| 16 | Assistant sidebar, bubbles, composer, mobile drawer, deep links | PENDING | PENDING |
| 17 | Distinct collapsed rail icons, flipped toggle, SPA and server | PENDING | PENDING |
| 18 | Attached agent digest ordering, suggestions, changed card/undo, mood | PENDING | PENDING |
| 19 | Settings source inline disclosures, old mail disclosure removed, tracker setup shortcut | PENDING | PENDING |
| 20 | No-script rule retired, spec 036 and tickets, owner-flagged surfaces, server rendering | PENDING | PENDING |

## Batch log

- Initial artifact committed before verification.
- Batch 1, items 1–5: decisive source and named tests read. `python -m pytest tests/test_server_agents.py tests/test_ui_feedback.py tests/test_presentation_pipeline.py tests/test_presentation_memory_filter.py tests/test_presentation_packs.py -q`: **174 passed in 73.55s**. Full output: `audit-final-batch-01-tests.txt`.
- Batch 2, items 6–10: decisive source, named tests and prior evidence read. `python -m pytest tests/test_dashboard_decks.py tests/test_excel_mapping.py tests/test_feeder_calendar.py tests/test_settings_kit.py tests/test_activity_page.py tests/test_server_settings_sections.py -q`: **118 passed in 30.46s**. `frontend/node_modules` is absent, so frontend suites were not run and frontend-dependent items 6–7 are PARTIAL. Full output: `audit-final-batch-02-tests.txt`.
