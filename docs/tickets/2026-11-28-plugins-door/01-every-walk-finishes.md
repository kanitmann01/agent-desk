# 034-1: Every walk finishes

**What to build:** The wizard walk completes for every source and show the vocabulary
offers. Today the question builder folds a path step with exactly one legal answer (the
look is never asked when only one look fits the chosen source and show), but the choice
resolver still demands that folded value before it builds, so 19 of the 24 walks loop on
the same questions forever and never reach a preview. After this ticket, answering
exactly the questions the walk asks always advances the session to preview (or an honest
escalation), and a previously-dead combo (workbook, "How it moved", "Each morning at 8")
walks end to end in a real browser to an installed plugin.

**Build in:** the wizard engine (question building, choice resolution), the server
wizard answer path, and the three wizard test modules. No SPA change; no vocabulary
change; the approved and escalation screens are untouched.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

Red-first acceptance criteria:

- [ ] A failing test first reproduces the dead walk at the engine seam: for every source
      and show the vocabulary offers, answering exactly the questions the walk asks (each
      with its offered default or a chosen option) leaves no open field in choice
      resolution. This property fails before the fix on 19 of 24 combos and passes after.
- [ ] The fold rule is stated once: a field with exactly one legal value on the chosen
      path and no explicit answer resolves to that value. An explicit answer still wins,
      and an answer outside the legal set still leaves the field open (the honest-skip
      behavior is unchanged).
- [ ] A server harness HTTP test walks a previously-dead combo over real form posts
      (describe, answer every asked question) and reaches the preview state; approval
      installs and the approved screen renders. Prior art: the spec-006 harness tests.
- [ ] The engine tests, server wizard tests, wizard view tests and the repetition tests
      all pass unchanged except where a pin named a now-changed resolution.
- [ ] Evidence: a screenshot of the dead combo reaching "Added" in the browser under
      `docs/evidence/2026-11-28-plugins-door/` (no screenshot, not done).
