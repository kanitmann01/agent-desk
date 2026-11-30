# Deck runs survive a slow model and finish in the background

## Problem Statement

A presentation run fails when the AI provider takes more than 30 seconds to answer one call. The user sees "the AI provider did not answer within 30 seconds (timeout)". The Agents form POST holds the page until the whole deck is built, so leaving for another page aborts the run and no row exists while it works.

## Solution

- The presentation timeout defaults to 120 seconds. An environment variable, AGENTDESK_PRESENTATION_TIMEOUT_S, applies only when the user has never saved a value. A saved value always wins. The save range (5 to 300) does not change.
- A run is recorded as "running" as soon as its inputs are valid, and the plan and fill happen on a daemon thread. The request returns at once: a form gets a 303 to /agents with a "Building your deck..." notice, JSON gets 200 with the id and status "running".
- The Agents history shows a skeleton card for a running row, and reloads its history while any row is running. Home "Your decks" shows a non-clickable skeleton row for a running deck and polls the dashboard while one exists.
- On server start, a presentation row still "running" is marked degraded with the cause "the app was closed before the deck finished."

## User Stories

1. As a manager, I want a deck to finish even when my AI takes more than 30 seconds per call, so that the run does not fail on a slow answer.
2. As a manager, I want to set the presentation timeout once from the environment and keep my saved value over it, so that a deployment can choose a default.
3. As a manager, I want the Agents page to return at once with a "Building your deck" notice, so that I am not held on the form.
4. As a manager, I want to see a skeleton row for a deck that is being built, on Agents and on Home, so that I know it is in progress.
5. As a manager, I want the skeleton to become the download link when the file is ready, without a manual refresh on Home, so that the Home cell stays current.
6. As a manager, I want a run that was in progress when the app closed to show as degraded with a plain cause, so that it does not look like it is still building forever.
7. As a manager with JavaScript off, I want a manual refresh of Agents to show the progress or the result, so that the run is never lost.

## Implementation Decisions

- The presentation timeout is resolved per call: a saved settings row wins; an unset row falls back to the environment variable; an unusable or non-positive value falls back to 120 seconds. The helper lives beside the presentation timeout in the pipeline module.
- The settings store needs to tell "row unset" from "row saved with the default", so it exposes the raw stored text (or nothing) for that one key. Nothing else in the store changes.
- A running run is an agent_runs row with status "running" and an artifact in phase "planning". The worker moves it through "filling" to "ok", "awaiting-review" (research pause) or "degraded". Each step is written with the existing update_outcome, which also writes facts when given.
- The worker is started through the same daemon-thread helper the memory capture uses, swapped in tests the way the memory capture runner is swapped.
- The request thread keeps today's refusals (brief, template, variant, recipe, endpoint) and gathers sources. Only the model work moves to the worker.
- The worker never writes an HTTP response.
- The confirm-sources POST, the redo POST and the existing fill latch keep their behaviour. The latch is reused for the worker so one id cannot fill twice.
- deck_rows includes a running presentation with no file and still omits a degraded one without a file.
- No new endpoint, route, store, dependency or background service. No retry of a timed-out or malformed plan call.

## Testing Decisions

- Test external behaviour: the timeout value a model call receives, the response to POST /agents/run for a presentation, the row status after the worker finishes, startup recovery, deck_rows output, and the rendered Agents row and Home cell.
- Pytest uses a stub LLM and an inline or controllable worker. No real provider is called.
- Vitest renders DecksCell with a running fixture and a finished fixture.
- Prior art: tests/test_presentation_pipeline.py (timeout and stub llm), tests/test_server_agents.py (run route), tests/test_dashboard_decks.py (deck_rows), frontend/src/test/decks-cell.test.tsx.

## Out of Scope

- Malformed-plan or timeout retries.
- A completion toast.
- A new GET /agents/runs/<id> JSON status route.
- Raising the 300 second save cap or changing the Assistant timeout.
- Making non-presentation agents async.
- Marketplace and Studio, title overlap, [data needed] titles, Connect Outlook.
- Screenshots and a browser walk (no LLM key on this machine).

## Further Notes

- Other open PRs touch pipeline.py (#520, #556). This change touches only the timeout constant and its resolver there.
- The Installed page decks section reuses the same row component, so a running row shows the skeleton there too.
