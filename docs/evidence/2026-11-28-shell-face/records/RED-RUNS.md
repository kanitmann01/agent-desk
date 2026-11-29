# Red and green runs for ticket 030-8

Every fix in this ticket shipped with a test that failed without it. The
commands were run from the worktree root (frontend commands from
`frontend/`). Raw outputs are beside this file.

## 1. Face verdict tests (instrument)

`python -m pytest tests/test_layout_audit.py -q --no-header -k face`

Before the implementation: `6 failed, 66 deselected`. The six failures
were the lit/idle/absent helper, the resting-mood rule, the watch
constant, `face-missing`, the `--fail-on` face finding, and the summary
lines. After: `6 passed`. File: `red-face-verdict-tests.txt`.

## 2. Server-page busy mapping (shell)

`cd frontend && npm test -- src/test/server-shell-signals.test.tsx`

Before the fix: `3 failed | 7 passed` (tests 1 to 10 of the file). The
three failures were: a plain busy control showed no mood, the phase line
did not win the label, and clearing `aria-busy` left the face working.
File: `red-shell-busy-mapping.txt`. After the fix: `10 passed`; file:
`green-shell-busy.txt`.

## 3. Island scoping (shell)

The first mapping fix followed every `aria-busy` node. Two regression
tests pinned the missing scope: an island region that draws its own mood
(the Memory graph's `.mg`) and an island button (`.ml-btn`) must not be
taken over by the page-script watcher. Before the scope: `2 failed |
11 passed`. After: `13 passed`. File: `red-shell-busy-scoping.txt`.

## 4. Instant change beside a request (instrument)

`python -m pytest tests/test_layout_audit.py -q --no-header -k
"instant_page_change or no_change_stays_silent"`

Before the change: `1 failed, 1 passed`: a started request with an
instant page change read `silent`. After: `2 passed`. File:
`red-instant-verdict.txt`.

## 5. Native validation and completed reads (instrument)

`python -m pytest tests/test_layout_audit.py -q --no-header -k
"invalid_control_wins or completed_read or empty_control_stays or
native_validation_names"`

Before the change: `3 failed, 1 passed`: a background save canceled the
browser's own refusal, and a completed same-query read had no verdict.
After: all pass, and the full file is `79 passed`. File:
`red-verdict-refinements.txt`.

## 6. The late-lit wait (instrument)

The first full walk at `20261129-044402` recorded six busy controls with
no lit face. Four were the Memory learning settings: the button reports
at pass rank from 100 ms, and the region line claims the face at 1 s,
after the walk's 700 ms read. The selftest's lit fixture was moved to
1.1 s and the selftest read at 500 ms failed first:

```
SELFTEST FAIL
  Wait with a lit face face verdict: expected lit, found {'verdict': 'idle', ...}
```

File: `red-selftest-late-face.txt`. The fix is `_pending_face_after`:
a busy control that has not lit the face gets until about 1.6 s. After:
`SELFTEST PASS 16 detector expectations, 4 box expectations, 10 pending
expectations, 3 face expectations`.

## 7. The hero retest (product)

The other two misses were the dashboard hero's Retest: unlike the cards'
retest it had no phase line and its busy claim was quiet, so it never
lit the face. A test pinned reading at request rank; before the fix:

```
1 failed | 17 passed
```

File: `red-brief-retest-face.txt`. After: `18 passed`, and the full
frontend suite is `792 passed`.

The targeted six-row walk after both fixes:
`METRIC ... dead=0 face-missing=0`, with all six rows lit. File:
`targeted-six-fixes.txt`.

## 8. Face source (review P1-1)

The review found `Close instant lit waiting`: the lit rule counted any
non-idle mood, including the Inbox count that arrived on its own. The new
regression asks for a background `waiting` mood in a busy control's
window and expects `_pending_face_missing == 1`; before the change the
face read `lit` and the test failed (`3 failed, 81 deselected` across the
three new source tests). File: `red-face-source.txt`. After: the 10 face
tests and the full file (`84 passed`) pass.

## 9. Quiet read (review P1-2)

A completed read with no visible change was labelled `instant`, which
the README defines as a visible change. The new test expects `quiet` and
the summary line; before the change it failed with `instant` and a
missing `_pending_quiet` (`3 failed, 81 deselected`). File:
`red-quiet-verdict.txt`. After: `84 passed`.

## 10. Hero retest failure (review P3f)

The `failed: retestNote` claim had no test. The new test waits for a
blocked face activity with the note words; with the prop removed it
failed (`1 failed | 18 passed`). File: `red-brief-failed.txt`. After:
`19 passed`.

## Selftest

`uv run --no-project --with playwright --with keyring --with cryptography
python tests/browser/layout_audit.py --selftest`

`SELFTEST PASS 16 detector expectations, 4 box expectations, 10 pending
expectations, 3 face expectations`. File: `selftest-pass.txt`.
