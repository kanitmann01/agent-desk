# Evidence pack: audit-5, the re-walk after the fix round

Issue: #327 (audit-5: fix round for P0 and P1), re-walk criteria. The fix
round itself is PR #396 (merged into main). This pack records the walks
taken after it on this branch: the pending walk, the feedback walk (with
the two documented instrument fixes), and the layout matrix for the pages
the fix round touched. Parent pack:
`docs/evidence/2026-11-25-main-audit/EVIDENCE.md`.

## Pinned commits

| What | Commit |
| --- | --- |
| Walked application source | this branch `docs/audit-5-rewalk`, cut from main at the PR #396 merge `1e88c5aa` |
| Instrument head at walk time | `6360038f` (the two instrument fixes; `layout_audit.py` unchanged from main) |
| Walked head (pending and feedback) | the main-sync merge `87e29f16`: `1e88c5aa` + `6360038f` + the PR #398 sync |
| Matrix head | `69a90981`, the pre-sync head (see the matrix record's head note) |
| Audited worktree | `D:/20-projects/Personal Agents/.worktrees/a5-rewalk` |

The two instrument fixes on this branch touch only
`tools/feedback_walkthrough.py`, its tests, the new fixture
`tools/layout_fixtures/reply-digest/`, and this evidence folder. The
pending walk and the layout matrix run `tools/layout_audit.py`, which this
branch does not change, so their numbers are main's numbers measured by
main's instrument.

Main moved while this branch was out: PR #398 (spec 031-2, the
presentations module and its tests) merged after the branch was cut. The
branch main-synced origin/main (`87e29f16`, disjoint files, no content
added on either side) and the pending and feedback walks were re-run on
the synced head; both printed the identical METRIC lines to their
pre-sync runs and the per-control verdict diff changed zero rows, so the
sync moved nothing the walks measure. The touched-pages matrix keeps its
pre-sync run: PR #398 touches none of its selected pages, and the synced
pending pass re-measured every one of those pages with zero verdict
changes (the matrix record's head note carries the reasoning).

## Isolation

Every walk ran on the isolated desk the instrument itself pins: a
temporary data folder (`AGENTDESK_DATA` and every other `AGENTDESK_*`
variable pinned by `_pin_environment` before `nexuusbot` is imported), a
loopback mock model (`AGENTDESK_LLM_BASE` on an ephemeral 127.0.0.1
port), and the file-backed stand-in keychain the instrument installs.
`C:\Users\mannk\.agent-desk` was never read; no real keychain and no real
model key was touched. The feedback walk's own seed additionally writes a
one-message .eml fixture into its temp folder (never a real mail folder).

Walks ran serially: no test, gate, build or second walk ran while a walk
was running. The browser lock file is created and deleted by the
instrument itself around each walk.

## Walks and exact commands

Walk output bases live outside the repository, under
`D:/20-projects/Personal Agents/.scratch/a5-rewalk/walks/`; the records
below are the committed text of what they printed.

### 1. Fixture verification (feedback walk, dashboard-reply only)

Before the pending walk, the new reply fixture was proven on its own:
`dashboard-reply` came back met with three photographs, exit 0. Record:
`records/fixture-verify-run-record.txt`.

### 2. Pending walk

Command (mirrors the audit-4 AFTER run record's pending re-run shape):

```
cd "D:/20-projects/Personal Agents/.worktrees/a5-rewalk" && \
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tools/layout_audit.py --pending-audit --conditions fresh,plugins,full \
  --widths 1280 --themes unkey --no-stress --fail-on none --jobs 3 \
  --out "D:/20-projects/Personal Agents/.scratch/a5-rewalk/walks/pending-synced"
```

METRIC and verdict table: `records/pending-metric.txt`,
`records/pending-verdicts.txt`. Comparison against audit-4 and against the
post-PR-370 re-runs: see the table in the PR body and
`records/pending-run-record.txt`. The same command ran once before the
main-sync with `--out .../walks/pending` (head `6360038f`) and printed the
identical METRIC line; both runs' artifacts stay in the scratch walks
folder.

### 3. Feedback walk

Command (the audit-4 AFTER feedback walk's invocation, unchanged apart
from the output base):

```
cd "D:/20-projects/Personal Agents/.worktrees/a5-rewalk" && \
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tools/feedback_walkthrough.py \
  --out "D:/20-projects/Personal Agents/.scratch/a5-rewalk/walks/feedback-synced"
```

METRIC, verdicts and photograph list: `records/feedback-metric.txt`,
`records/feedback-verdicts.txt`, `records/feedback-photographs.txt`.
Photographs themselves: `photographs/` (three per action, seven actions,
from the synced-head run). The same command ran once before the main-sync
with `--out .../walks/feedback` and printed the identical METRIC line.

### 4. Layout matrix for the pages the fix round touched

Command (the tool's `--routes` substring filter is the narrowest
selection covering those pages: dashboard, every marketplace page and its
overlays, inbox, the settings pages and sections, plus the dashboard's
overlay states, which carry `overlay-` state names rather than the
dashboard path):

```
cd "D:/20-projects/Personal Agents/.worktrees/a5-rewalk" && \
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tools/layout_audit.py \
  --conditions fresh,plugins,full,long-values --widths 1280 --themes unkey \
  --no-stress --routes dashboard,marketplace,inbox,settings,overlay \
  --fail-on none --jobs 3 \
  --out "D:/20-projects/Personal Agents/.scratch/a5-rewalk/walks/matrix"
```

`long-values` is one of the tool's standard base conditions, so the
matrix covers each selected page with and without long values. METRIC and
counts: `records/matrix-metric.txt`, `records/matrix-run-record.txt`.

## The instrument fixes (red first, TDD)

Both fixes are the documented instrument/fixture gaps from the audit-4
feedback review (`reviews/AFTER-feedback-nonpass-review.md` in the parent
pack). No product code was changed by them.

1. `dashboard-research` verdict mislabel: the result verdict required
   `result.idle`, but a successful ask clears the question field and the
   command bar correctly disables Research for empty input, so the honest
   result state is `busy=false, idle=false` and the old rule read it as
   "still busy". Fix: require `not result.busy`
   (`tools/feedback_walkthrough.py`, `_verdict`).
2. `dashboard-reply` fixture gap: the full seed installs no digest card,
   so no dashboard card ever carried the `reply-draft` press and the
   action was absent before a click. Fix: the walkthrough's own seed path
   turns the mail digest on over a one-message .eml fixture folder and
   installs the `reply-digest` fixture plugin
   (`tools/layout_fixtures/reply-digest/`), whose `outlook-brief` card
   renders the active threads and carries the press. The shared
   `layout_audit._seed` is untouched, so the pending walk's numbers
   cannot move.

Red run on the unmodified code (5 failed, 26 passed; both fixes' tests
fail without them): `records/red-run-feedback-instrument-fixes.txt`.
Green run after the fixes (31 passed):
`records/green-run-feedback-instrument-fixes.txt`.

`inbox-draft` needed no instrument change: PR #395 built the waiting
card's model-backed draft, and the walk finds it met.

## Comparison against audit-4

See `records/pending-run-record.txt` for the row-by-row table and the
named documented expectations. The bar: zero new findings; every non-zero
count is a documented expectation (the same-query repeat dead rows, the
15 expected-feedback silent rows, the instrument limits named in the
parent pack's closeout record). Issue #327's literal "dead 0, silent 0"
wording stands under the dropped-criteria decision recorded in
`docs/evidence/2026-11-25-main-audit/reviews/CLOSEOUT-328-record.md`,
section 9; this re-walk is measured against that decision.
