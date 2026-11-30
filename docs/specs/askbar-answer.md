# Ask bar answer shows under the Ask bar, with its sources

## Problem Statement

A manager asks a question in the dashboard Ask bar and an answer arrives, but it renders far below the fold, under the Brief, Decks and What changed. From the manager's side nothing happened. The answer's sources are also kept in state and never shown.

## Solution

The answer appears directly under the Ask bar, is focused when it arrives so keyboard and screen-reader users land on it, and lists its sources as "From: ..." lines when the response carries any.

## User Stories

1. As a manager, I want my answer to appear right under the Ask bar, so that I can see it without scrolling.
2. As a manager, I want the answer to take focus when it arrives, so that keyboard and screen-reader users reach it without hunting.
3. As a manager, I want to see the sources behind an answer, so that I can check where it came from.
4. As a manager, I want no empty "From:" line when an answer has no sources, so that the answer stays clean.

## Implementation Decisions

- The existing answer block JSX moves to render directly after the Ask bar. It is moved, not rewritten.
- The answer region is focusable (tab index -1) and takes focus when a new answer is set.
- Sources are read from the answer state already set by the ask flow. Each renders as one "From: <source>" line in a short list. No backend change.
- No new route, card, control, store or dependency.

## Testing Decisions

- A new Vitest file renders the Dashboard with a mocked ask response carrying two sources.
- It asserts DOM order (answer before the Brief heading), that both sources are listed, and that focus lands on the answer.
- It asserts no "From:" list renders when the response has no sources.
- Prior art: `src/test/setup-strip.test.tsx` and `src/test/review-dashboard.test.tsx` render Dashboard directly and stub fetch.

## Out of Scope

- The ask backend, answer formatting, the Assistant page, and the layout of other cells.
- Themes, brand assets, Marketplace, Studio, and any 401 or token handling.

## Further Notes

Proof for this change is the rendered dashboard after an ask, not only the test; see the ticket notes.
