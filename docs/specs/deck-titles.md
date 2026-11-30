# Spec: deck titles stop showing `[data needed]` on period labels and stop overflowing

Base: `main` @ e24ea51e. Branch: `fix/deck-titles`.

## Problem Statement

A deck titled "Acme Q4 Pipeline Review" renders as "Acme Q[data needed] Pipeline Review". A manager reading the deck sees a data-gap marker where a plain quarter label belongs. Separately, long slide titles run into the slide body because nothing caps planned-slide titles and the cap on other titles is a raw character slice.

## Solution

Calendar and period tokens (`Q1`-`Q4`, `H1`/`H2`, `FY` plus two to four digits, and years 1900 to 2100) are not data and pass through the number guard unchanged. Every other unsourced number is still guarded. Every planned or content slide title is capped at 60 characters at a word boundary. The planning prompt tells the model the same limit. Fitting an outline also shortens over-long titles at a word boundary.

## Root cause (verified at e24ea51e)

- `guard_numbers` (`src/nexuusbot/presentations/pipeline.py:185-206`) treats every digit run as an unsourced number, including the digit in quarter, year and version labels. It runs on the deck title (`pipeline.py:497`) and section titles (`:509`).
- Section titles are cut with `[:40]` (`:509`) and content titles with `[:60]` (`:530`). Planned-slide titles (`:516`) are never capped. `plan_prompt` (`:224-245`) never states a limit.
- The recipe `slots.title.maxChars` (60/40) in `ooxml.py:479-526` is declared but never read. Left alone here.
- `fit_outline` (`src/nexuusbot/presentations/fit.py:57-80`) fits bodies but not titles.

## Change

1. `guard_numbers`: leave `Q[1-4]`, `H[12]`, `FY\d{2,4}` and four-digit years 1900-2100 alone. Keep guarding every other unsourced number as now.
2. Cap planned-slide titles at `pipeline.py:516` the same way as `:530`, using one shared 60-character constant. Add one sentence to `plan_prompt` telling the model to keep titles to 60 characters or fewer.
3. `fit_outline` shortens over-long titles at a word boundary: no mid-word cut, an ellipsis only when a cut happens.

## User Stories

1. As a manager, I want "Q4" in a deck title to show as "Q4", so that the title reads as I wrote it.
2. As a manager, I want "FY2026" and "H1 2027" to pass unchanged, so that period labels are not marked as missing data.
3. As a manager, I want "37%" in a sentence to still show `[data needed]` when no source has it, so that unsourced figures stay visible.
4. As a manager, I want no slide title longer than 60 characters, so that titles stay clear of the body.
5. As a manager, I want titles cut at a word, so that no title ends mid-word.

## Acceptance Criteria

- `guard_numbers("Acme Q4 Pipeline Review", [], [])` returns the title unchanged. `"FY2026 plan"` and `"H1 2027"` also return unchanged.
- `guard_numbers("Revenue up 37%", [], [])` returns `"Revenue up [data needed]%"`, as now.
- A year outside 1900-2100 (for example `2200`) is still guarded.
- In a built outline, no planned or content slide title is longer than 60 characters, and none ends mid-word.
- `fit_outline` caps an over-long content title at 60 characters at a word boundary.
- `plan_prompt` contains the phrase "60 characters or fewer".
- New tests: `tests/test_deck_titles.py`, pure function calls, no LLM and no server. Each new test fails on the old code once, then passes.

## Testing Decisions

- Only external behaviour: return values of `guard_numbers`, `outline_from_fill`, `fit_outline` and `plan_prompt`.
- Modules under test: `nexuusbot.presentations.pipeline`, `nexuusbot.presentations.fit`.
- Prior art: `tests/test_presentation_pipeline.py::test_the_digit_guard_replaces_only_unsourced_numbers` and `_guarded_outline`.
- Guards run by name after the change: `tests/test_presentation_pipeline.py`. Two existing assertions pin the bug (see Further Notes).

## Out of Scope

- The deck "wrong shape" fix: `fill_prompt` (`pipeline.py:296-319`) and the retry block (`:573-576`). That work is on `fix/deck-fill-role-shape` (PR #520).
- `ooxml.py`, recipes, themes and slide layout. The recipe `maxChars` values are not wired up here.
- Themes (Coforge, Momentuum Blue) and brand assets.
- Marketplace and Studio. Any 401, `/auth/` or token handling.
- Any frontend change, so no SPA rebuild.

## Further Notes

- Two existing tests assert the old behaviour and will fail once the guard exempts `Q4`:
  - `tests/test_presentation_pipeline.py:272`: `assert "Q[data needed] Review" in texts`
  - `tests/test_presentation_writer.py:253`: `assert slide_texts(blob)[0]["texts"] == ["The Q[data needed] Review"]`
  These are pinned by the task rules. They are not edited here. Their update needs a decision from Kanit.
