# 035-22: 30-second limits

All changes move a product wait or slow-state boundary from 10 seconds to 30 seconds. Milliseconds are used only by browser timers.

## Runtime limits

| File | Limit | Old | New |
| --- | --- | --- | --- |
| `src/nexuusbot/llm.py` | `REQUEST_TIMEOUT_S`, default model request timeout | `10` seconds | `30` seconds |
| `src/nexuusbot/presentations/research.py` | `FETCH_TIMEOUT_S`, web-research fetch timeout | `10` seconds | `30` seconds |
| `src/nexuusbot/probe/adapters.py` | `REACH_TIMEOUT_S`, probe reachability timeout | `10` seconds | `30` seconds |
| `src/nexuusbot/server/pages.py` | `TAKING_LONGER_MS`, server-page watchdog | `10000` ms | `30000` ms |
| `frontend/src/components/feedback.tsx` | `usePhase` `slowMs` default | `10000` ms | `30000` ms |
| `frontend/src/components/feedback.tsx` | `PhaseLine` `usePhase` call | `10000` ms | `30000` ms |
| `frontend/src/dashboard/pending.tsx` | `PendingShape` `usePhase` call | `10000` ms | `30000` ms |
| `frontend/src/dashboard/DashboardSkeleton.tsx` | first-load `usePhase` call | `10000` ms | `30000` ms |
| `frontend/src/dashboard/Dashboard.tsx` | research and saved-ask `usePhase` call | `10000` ms | `30000` ms |
| `frontend/src/dashboard/PluginCardView.tsx` | press-placeholder `usePhase` call | `10000` ms | `30000` ms |
| `frontend/src/dashboard/PluginCardView.tsx` | stage-wait `usePhase` call | `10000` ms | `30000` ms |
| `frontend/src/memory/feedback.tsx` | `useWaitPhase` slow timer | `10000` ms | `30000` ms |

## Product-facing walkthrough timing

| File | Timing | Old | New |
| --- | --- | --- | --- |
| `tests/browser/feedback_walkthrough.py` | `DEFAULT_DELAY_MS`, held mock answer | `12000` ms | `32000` ms |
| `tests/browser/feedback_walkthrough.py` | `LATE_MS`, photograph after the slow line appears | `11000` ms | `31000` ms |

The mock answer remains two seconds longer than the late photograph, so the walkthrough still captures early wait, slow wait, then result.

## Test boundary pins

| File | Pin | Old | New |
| --- | --- | --- | --- |
| `tests/test_llm_chat.py` | default timeout | `10` seconds | `30` seconds |
| `tests/test_presentation_pipeline.py` | worksheet-brief request timeout | `10` seconds | `30` seconds |
| `tests/test_presentation_research.py` | research fetch timeout | `10` seconds | `30` seconds |
| `tests/test_probe_adapters.py` | probe reach timeout, new pin | absent | `30` seconds |
| `tests/test_ui_feedback.py` | server-page `TAKING_LONGER_MS` | `10000` ms | `30000` ms |
| `frontend/src/test/face-wait.test.tsx` | explicit `usePhase` arguments | `10000` ms | `30000` ms |
| `frontend/src/test/face-wait.test.tsx` | new exact boundary test | absent | no slow sentence at `29999` ms; slow sentence at `30000` ms |
| `frontend/src/test/feedback-dashboard.test.tsx` | research slow-state advance | `10000` ms | `30000` ms |
| `frontend/src/test/feedback-dashboard.test.tsx` | first-load slow-state advance | `10000` ms | `30000` ms |
| `frontend/src/test/review-dashboard.test.tsx` | manual-save slow-state advance | `10000` ms | `30000` ms |
| `frontend/src/test/feedback-memory.test.tsx` | slow-memory-wait advance | `10000` ms | `30000` ms |

The memory `flush(30000)` is a slow-threshold assertion, not a generic flush: the test holds the observation request open and asserts the longer-than-usual sentence, so it must cross the new 30-second boundary.

## Product prose and fixtures

- `docs/design-language.md` F4: "After 10 seconds" to "After 30 seconds".
- `GLOSSARY.md`, Phase line: "After ten seconds" to "After thirty seconds".
- `src/nexuusbot/llm.py`: `chat_client` docstring says the 30 second cap.
- Frontend feedback, pending, skeleton, and memory comments now name the thirty-second boundary.
- `tests/test_probe_gates.py`: the timeout-cause fixture now says 30 seconds.
- `tests/browser/feedback_walkthrough.py`: prose now names the thirty-second line and socket cap.

## Deliberately unchanged at 10 seconds

- Playwright selector waits in `tests/browser/rail.py` and `tests/browser/face_walkthrough.py` remain `10000` ms. These are harness waits, not product limits.
- `ASSISTANT_TIMEOUT_S = 60.0` and the `assistant_timeout_s` default remain 60 seconds.
- The presentation pipeline's explicit longer model timeout remains unchanged.
- Historical tickets and specs retain their original wording as history.
- Unrelated numeric values such as token budgets, data thresholds, and the 100 ms busy gate are unchanged.

## Rebuilt bundle

`npm run build` ran once after the source changes. The committed SPA bundle is in separate commit `b054d377`, "build(spa): rebuild the committed bundle for the 30 second limits".
