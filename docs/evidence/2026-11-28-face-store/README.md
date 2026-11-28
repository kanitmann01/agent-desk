# 2026-11-28: one face store, and every app wait drives it (030-1)

Evidence for ticket #329 (branch `ticket/030-1-face-store`).

## The behaviours, driven red once each

Each file below is one vitest run with one line of the implementation
inverted, then restored. Every inverted run fails the test that pins the
real behaviour; the green suite is the branch as committed.

Command for each: `cd frontend && npx vitest run <suite>` with the flip
named in the file's first line.

| file | suite | inverted behaviour |
|---|---|---|
| `inverted-runs/gate-inverted.txt` | `src/test/face-wait.test.tsx` | the tenth-of-a-second gate removed: a wait registers at once |
| `inverted-runs/mood-ignored.txt` | `src/test/face-wait.test.tsx` | every claim reports `working`, so `thinking`/`reading` never show |
| `inverted-runs/failed-ignored.txt` | `src/test/face-wait.test.tsx` | the failure text is dropped, so blocked never holds |
| `inverted-runs/done-never-fires.txt` | `src/test/face-rail.test.tsx` | no wait marks a real end, so done never shows |
| `inverted-runs/quiet-ignored.txt` | `src/test/face-wait.test.tsx` | `quiet` no longer silences the end, so a quiet wait gives done |
| `inverted-runs/unmount-keeps-activity.txt` | `src/test/face-wait.test.tsx` | unmounting leaves the activity behind |
| `inverted-runs/every-primitive-its-own-activity.txt` | `src/test/face-wait.test.tsx` | claim merging removed: one wait from several primitives becomes several activities |

## The outcome contract, planted red twice

| file | planted call site |
|---|---|
| `inverted-runs/contract-plant-usebusy.txt` | `useBusy(busy)` in `SkillsCard.tsx` with neither `failed` nor `quiet` |
| `inverted-runs/contract-plant-button.txt` | `<Button pending={retestShown} pendingLabel="Re-testing...">` in `SalesCard.tsx` with neither |

The contract suite is `frontend/src/test/primitive-outcomes.test.ts`;
both plants fail it, and neither survives in the branch.

## Review round (PR #408)

| file | red run |
|---|---|
| `inverted-runs/review-p2-instance-setup-red.txt` | the marketplace instance-setup create and confirm buttons carried neither `pending` nor `failed` and `LeadCtx` had no `failed`, so the instance-setup wait never reached the face. Test: `marketplace-manage-instances.test.tsx`, "lights the face during the create wait and holds blocked when the create is refused (030-1)". |

## Green suite and gates

- `cd frontend && npm test -- --run` (vitest, the full suite)
- `cd frontend && npm run build` (twice: the committed bundle and the
  reproducibility check, recorded in the PR)
- `python tools/ci_local.py` (7/7 gates, CI PASS)
