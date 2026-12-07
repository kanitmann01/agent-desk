# #607 - Inbox: served, walk parity, proof

Recorded 2026-12-07 on main `0544a5ee`.

## What was proven

- `/inbox` is served by the SPA shell (`server/app.py` `_send_inbox_page`); the
  no-bundle fallback is unchanged (`tests/test_inbox_surface_document.py`, 10 passed).
- The eight-step browser walk passes unchanged, including its inbox step. The
  walk's inbox selectors are the SPA's own: `article.widget`, `#card-<id>`,
  `details.card-secondary`, the Dismiss button, and restore after restart.
- Frontend gate on main: `tsc --noEmit` clean, `inbox-surface.test.tsx` 21/21,
  `brief-decisions.test.tsx` 22/22.

## How the walk was run

```
uv run --no-project --with playwright --with openpyxl --with keyring \
  --with cryptography python tests/browser/walk.py
```

Result: `METRIC walk=8/8`, every step passed.

## Inbox step (`08-dismiss-and-learn`) assertions

- learned before dismiss: 3
- dismissed card sample-update
- learned after dismiss: 4
- activity has the dismiss row for card sample-update
- learned after restart: 4

Screenshots: `inbox-before.png`, `inbox-after.png`,
`inbox-after-restart.png` (restore), `learned-line.png`,
`activity-before.png`, `activity-after.png`.

Each step's raw `result.json` is kept as `result-<step>.json`.

Note: a stale `08-dismiss-and-learn/failure.png` from an earlier 15:46 run exists
in the scratch bundle; it was deliberately not copied here.
