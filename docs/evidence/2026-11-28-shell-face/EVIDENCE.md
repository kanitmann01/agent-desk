# Spec 030, ticket 030-8: the walk measures it

The evidence for issue #336. The pending walk now records the face for
every control's wait, the selftest plants all three face verdicts, the
photographs cover every mood on the rail and a server-rendered page plus
the two working dialogs, and the whole spec is measured on the final
head.

All runs used an isolated desk only: a temporary data folder, a
file-backed stand-in keychain in that folder, and the loopback mock model
on an ephemeral port. No real desk, real keychain or real model key was
read. The exact commands are below.

## 1. The instrument

`tests/browser/layout_audit.py --pending-audit` (the ticket's
`tools/layout_audit.py` path is stale: main's restructure commit 226f517b
moved the browser instruments to `tests/browser/`).

- A watcher installed before the page loads observes `[data-face-slot]
  .face-box` and its `data-mood`. At the moment a control is marked
  (before activation) it records the face at rest; it then records every
  mood change until the control's state is read. A mood the face already
  held (waiting at rest, say) is the baseline and never counts as the
  control's light.
- Each activated control gains `face`: `lit` (a mood other than idle
  appeared), `idle` (a face was present but added no mood) or `absent`
  (no face slot in the document), with the mood, slot, title and the
  baseline.
- `face-missing` counts controls that showed a busy state (ARIA busy, a
  changed declared region, or a new in-scope busy indicator) while no
  face lit. A label-only state toggle (Collapse becoming Expand) has no
  wait window and is not counted. The `METRIC` line prints
  `face-missing=<n>`; `--fail-on` treats a missing face as a finding.
- Two measurement refinements became necessary for an honest zero:
  a control that started a request beside an instant page change is
  `instant` (the person saw the result; the request was a background
  save), and a control whose own read finished inside the window is
  `instant` (a same-query search refetch completes before the tenth of a
  second). A read still live with no feedback stays `silent`; a native
  validation wins over a background save.
- The selftest serves three planted pages: a wait whose face lights
  (`lit`), a wait whose face stays idle (`idle`) and a wait on a page
  with no face (`absent`).

Red and green records: `records/RED-RUNS.md` and the raw files beside it.

## 2. Commands

```bash
# Pending walk (final head), pending pass only
cd "D:/20-projects/Personal Agents/.worktrees/030-8-walk" &&
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tests/browser/layout_audit.py --pending-audit \
--conditions fresh,plugins,full --widths 1280 --themes unkey \
--no-stress --fail-on none --jobs 3 \
--continue-request-path /research --mock-delay-ms 4000 \
--out "D:/20-projects/Personal Agents/.scratch/030-8-walk/walks/pending"

# Feedback walk
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tests/browser/feedback_walkthrough.py \
--out "D:/20-projects/Personal Agents/.scratch/030-8-walk/walks/feedback"

# Layout matrix for the rail pages and overlays
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tests/browser/layout_audit.py \
--conditions fresh,plugins,full,long-values --widths 1280 --themes unkey \
--no-stress --fail-on none --jobs 3 \
--routes dashboard,marketplace,inbox,settings,overlay \
--out "D:/20-projects/Personal Agents/.scratch/030-8-walk/walks/matrix"

# Selftest
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python tests/browser/layout_audit.py --selftest

# Photographs: eight moods per theme on the rail and a server-rendered
# page, both dialogs in the moods each holds, reduced-motion still poses,
# and the rail column measured on every rail page.
UV_OFFLINE=1 PLAYWRIGHT_BROWSERS_PATH="$LOCALAPPDATA/ms-playwright" \
uv run --no-project --with playwright --with keyring --with cryptography \
python docs/evidence/2026-11-28-shell-face/run_shell_face.py
```

## 3. Pending walk numbers

Walked head: the ticket branch on `origin/main` `aedafa8c` (the PR #450
merge). Conditions `fresh,plugins,full`, 1280 px, unkey, no stress,
`--jobs 3`, the slow research path continued with the 4 s mock delay.
The pass ran alone: no other walk, test, build or gate ran during it.

```
OUT ...\.scratch\030-8-walk\walks\pending\20261129-050710
METRIC findings=96 groups=18 pages=132 skipped=1 box-changed=3 dead=0 face-missing=0
PENDING_EXIT=0
```

| verdict | previous wave (2026-11-28 AFTER, 1266 controls) | this walk | delta |
| --- | ---: | ---: | ---: |
| controls | 1266 | 1505 | +239 |
| instant | 727 | 897 | +170 |
| meets | 215 | 231 | +16 |
| native-dialog | 13 | 11 | -2 |
| native-validation | 11 | 13 | +2 |
| skipped | 282 | 353 | +71 |
| silent | 15 | 0 | -15 |
| dead | 3 | 0 | -3 |
| disabled-only | 0 | 0 | 0 |
| box-changed | 3 | 3 | 0 |

Face verdicts: `lit` 412, `idle` 737, `absent` 3, not activated 353
(the skipped controls). `face-missing` 0.

The deltas are named, not hidden:

- The +239 controls are the shell's rail controls now on every
  server-rendered page (the collapse toggle and three theme dots per
  page) plus the marketplace category CTA and the pages added to the
  plan since the audit-5 wave. A shell on a page is a new control set,
  so the count cannot be compared control for control.
- The +170 instant rows carry those new shell controls, and the 13
  dashboard actions that read `silent` in the prior wave now read
  `instant`: each had an immediate visible change (theme, strip, menu,
  sheet) beside a background `/api/dashboard/view` save.
- The two prior `Save` rows now read `native-validation`: the browser's
  own "Please fill out this field" was there all along, and a
  background save had canceled it.
- The three prior `dead` rows (Search on the same query) now read
  `instant`: the read refetches and finishes inside the window, so it is
  an instant quiet read, not a dead control.
- `native-dialog` 13 to 11 and `skipped` +71 are the plan's marketplace
  changes (two file-picker controls and more already-selected theme
  entries), not a verdict change on a surviving control.

A per-control comparison over the 871 keys present in both walks found
zero new `silent` or `dead` verdicts and 18 prior `silent`/`dead` keys
resolved: 15 to `instant`, 2 to `native-validation`, and one duplicate
`Not now` row whose `meets` instance survived.

The per-control verdict and face list is `records/pending-verdicts.txt`
(1505 rows); the tool's own summary, including the face table, is
`records/pending-summary.md`; the run's command log is
`records/pending-command.log`.

## 4. Feedback walk

```
OUT ...\.scratch\030-8-walk\walks\feedback\20261129-052102
METRIC actions=7 met=7 not-met=0 absent=0
FEEDBACK_EXIT=0
```

All seven model-backed actions met (dashboard research, explain and
reply, assistant ask, agents presentation, wizard describe, inbox
draft), three photographs each, 21 of 21 planned.

## 5. Layout matrix

```
OUT ...\.scratch\030-8-walk\walks\matrix\20261129-052433
METRIC findings=82 groups=15 pages=120 skipped=1 box-changed=0 dead=0 face-missing=0
MATRIX_EXIT=0
```

82 findings, 15 root-cause groups, exactly the prior wave's shape: 80
tiny-type findings, all 10 or 10.5 px (the 11 px class) under real and
long strings, and 2 runtime console errors (the documented 403 pair on
`/marketplace/admin`). Zero findings mention the rail. One overlay state
was skipped with its reason (the widget-menu overflow trigger, as in the
prior wave). Zero new findings outside the 11 px class.

## 6. Photographs and the rail column

`SHELL FACE PROOF PASS`, exit 0. 72 planned records, 96 PNG files:

- 24 rail photographs, one face crop per mood per theme (all eight moods
  on a real desk);
- 24 server-rendered page photographs, one per mood per theme;
- 24 dialog photographs (the plugin description in listening, working,
  done and blocked; the tracker setup in thinking, done, blocked and
  idle with no model), plus 24 dialog face crops.

Every photograph was taken under `prefers-reduced-motion: reduce`, and
every mood was checked as a still pose: the face's inline pose signature
(box and both eyes) was read twice 400 ms apart and was identical for
all 72 records. Each photo also asserts the mood attribute, the
`Nexuus Bot: ...` tooltip and the reduced-motion media query.

The rail column, measured on all eight pages the rail reaches, expanded
and collapsed:

```
page          expanded rail   main x   collapsed rail   main x
/             200px           217      68px             85
/inbox        200px           217      68px             85
/assistant    200px           217      68px             85
/agents       200px           217      68px             85
/memory       200px           217      68px             85
/mail         200px           217      68px             85
/marketplace  200px           217      68px             85
/settings     200px           217      68px             85
```

`photographs.json` and `photographs.txt` hold the record and listing;
the `photos/` tree holds the images. The runner's source state is the
working tree with this ticket's changes on the ticket branch from
`aedafa8c` (no commit yet when the photographs were taken).

The mood labels and their real causes are recorded per photo in
`photographs.json`; nothing was posed by writing `data-mood` by hand.

## 7. The documents

- `docs/design-language.md` gains "The shell and the face": one
  component draws the navigation everywhere and owns the face; every
  wait lights it; the two written no-face exceptions are the phone strip
  and the procedural dialogs; the two working dialogs take the face
  over.
- `DESIGN.md` says the same in the rail rule.
- `GLOSSARY.md` gains shell, rail, island, wait, phase line, mood and
  Nexuus Bot (the agent).
- `README.md` names the wait and face verdicts, the `face-missing`
  metric, the `--fail-on` rule and the exact selftest line.

## 8. Isolation

Every run booted its own temporary data folder and a file-backed
stand-in keychain inside it, with the loopback mock model on an
ephemeral port. The photograph run's record names them:

```
data_folder  C:\Users\mannk\AppData\Local\Temp\agentdesk-shell-face-zlk3nr7_\data
keychain     C:\Users\mannk\AppData\Local\Temp\agentdesk-shell-face-zlk3nr7_\keychain.json
model_base   http://127.0.0.1:56526/v1
real_desk_read / real_keychain_read / real_model_key_read: false
external_requests: []
```

The walk and matrix boot their own folders the same way through
`layout_audit._pin_environment`; the feedback walk and the photograph
run use the same helpers. No run read `C:\Users\mannk\.agent-desk`, a
real OS keychain or a real model key.
