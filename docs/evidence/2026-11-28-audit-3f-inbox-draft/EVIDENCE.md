# Evidence: a waiting card offers the model-backed reply draft (audit 3f, issue #380)

Run date: 2026-11-28. Branch: `feat/audit-3f-inbox-draft`, head: the commit
that adds this evidence folder (its exact SHA is quoted in the pull request
body; worktree
`D:/20-projects/Personal Agents/.worktrees/a3f-inbox-draft`). The walk ran on
this branch's tree, and the head carries the same product and instrument
files this document names. The older verdict this ticket answers is
`docs/evidence/2026-11-25-main-audit/after-feedback-verdicts.txt:10`
(`inbox-draft=absent reason=no waiting card offers a model-backed reply
draft`), which landed on main in the audit evidence pack (PR #391) after
this branch was cut; the verdict file in this folder supersedes it for
this action.

## What was built

- Every Inbox waiting card draws a "Draft a reply" control
  (`src/nexuusbot/server/inbox_view.py`, the card's forms grid). It posts to
  the new `POST /inbox/cards/<id>/draft-reply` route
  (`src/nexuusbot/server/routes.py`, `src/nexuusbot/server/app.py`
  `_inbox_draft_reply`), which calls the one composer the dashboard press
  uses, `draft_reply` with the handler's `_insight_complete` model client:
  no new model call path. The card's own matter (title, body, a mail
  follow-up's latest sender) is the thread the draft answers.
- The produced draft stages into the card's own draft box through the
  existing `inbox.edit_draft` seam, so the card flow owns it: a mail card's
  acceptance writes the outbox .eml from that field. A draft a person typed
  is never overwritten; a labelled sample card's seeded words give way so
  the round trip stays demonstrable. The press is audited as the same
  `insight.press` row the dashboard's draft writes.
- With script the answer lands on the card itself
  (`src/nexuusbot/server/pages.py` APP_JS `showCardDraft`): the shared busy
  vocabulary (`data-wait`, `data-wait-shape='answer'`,
  `data-wait-label`, `data-busy`) drives the wait, and the drafted text
  renders as a `.w-body-inner .w-note` on the card, with the source named.
  Without script the same form posts and the redirect says the outcome.
- One instrument repair was required for the action to be findable at all
  (`tools/feedback_walkthrough.py`): the `inbox-draft` trigger repeated
  `article.widget` inside a search whose scope already anchors
  `article.widget`, and a chained locator resolves its second selector
  inside the first's match, so the old selector could only match a widget
  nested in a widget and no page could ever satisfy it. A probe on the
  seeded desk measured the chained selector at 0 matches while the same
  controls matched 31 times without the re-anchor. The trigger now reads
  `button, a` and the search stays scoped to the card. Pinned by
  `tests/test_feedback_walkthrough.py::test_inbox_draft_searches_inside_the_card_without_re_anchoring_it`
  (fails on the old selector).

## The walk

Command (the instrument's own invocation, one action, nothing else running):

```
uv run --no-project --with playwright --with keyring --with cryptography \
  python tools/feedback_walkthrough.py --only inbox-draft \
  --out "D:/20-projects/Personal Agents/.scratch/wave-2026-11-28-a3f/walks/after-feedback"
```

Run folder: `walks/after-feedback/20261128-125400` in this folder (copied
unchanged from the scratch run: `manifest.json` and the three photographs).

Command log excerpt (the mock model call for the action; the loopback mock
delays 12000 ms):

```
run D:\20-projects\Personal Agents\.scratch\wave-2026-11-28-a3f\walks\after-feedback\20261128-125400
mock delay 12000 ms; full condition; 1280 px
mock endpoint: 399-char prompt -> 60-char reply
[met] inbox-draft: Inbox waiting card: Draft a reply
inbox-draft: met
METRIC actions=1 met=1 not-met=0 absent=0
```

Verdict file: `inbox-draft-verdicts.txt` (`inbox-draft=met`, where the older
file records the absent line). Manifest record:

- trigger: `button.btn.btn-secondary.btn-stack`, text "Draft a reply",
  form shape `answer`, wait label "Drafting the reply...".
- early: busy true, placeholder visible, 3 wire rows, phase line "Drafting
  the reply...", slow false.
- late: still busy, still shaped, slow line "This is taking longer than
  usual; you may leave this page.".
- result: idle, placeholder gone, answer on the card: "The mock endpoint
  answers a plain prompt with this sentence." and "Source: model; the draft
  is in the card draft box.".
- photographs: `inbox-draft-early.png`, `inbox-draft-late.png`,
  `inbox-draft-result.png`.

## Tests

New: `tests/test_server_inbox_draft_reply.py` (11 tests: the card's control
and its wait attributes, the route's model-backed answer and staging, the
kept typed draft, the model-off refusal with its error row, the empty
context refusal, the form redirect, the decided-card and unknown-card
refusals, and the `insight.press` audit row). The instrument fix is pinned
in `tests/test_feedback_walkthrough.py`. The frozen route table gained the
one new route (`tests/test_route_table.py`).

## Gate

`python tools/ci_local.py` on the final head: 7/7 gates passed, CI PASS
(the tail is quoted in the pull request body).

## Smallest-scope note

`git diff --name-only` names four product files (the inbox card, the route
table, the app handler, the shared client script), one instrument file, the
frozen-route test, and the new tests: no new page, no new model call path.
The smaller option not taken: staging the draft as a separate suggestion
card the way the dashboard's mail press stages (press.py `_stage`). That
needs a resolved mail thread for the outbox write, and a card that has no
thread would mint a dead-end card; the pressing card's own draft box is the
inbox card flow this ticket names, and the walk's seeded desk (mail off)
exercises exactly that. Not checked here: the browser flow for the
no-script form post beyond the redirect notice (the route's form branch is
covered by a server test).
