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
| 6 | Decks on Home and Plugins | PENDING | PENDING |
| 7 | Pipeline/Moves workbook connection, five-column mapping, byte-identical defaults | PENDING | PENDING |
| 8 | Calendar reminder feeder, collector, bridge, Settings caveat, candidate precedence | PENDING | PENDING |
| 9 | Settings Activity sub-tab, bar, cards, notice, no back link | PENDING | PENDING |
| 10 | Settings hints and shared SVG info mark | PENDING | PENDING |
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
