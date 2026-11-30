# Tracker sheet selection and audit sqlite lock

## Problem Statement

A manager sets up a tracker from a workbook with several sheets. The tracker always reads the first sheet, and the setup sheet never shows the other sheets, so the manager cannot pick the one with the numbers.

Separately, slide previews and agent downloads return HTTP 500 under concurrent requests, with `sqlite3.OperationalError: cannot commit - no transaction is active`.

## Solution

1. The preview of a workbook reads the sheet the manager chose, not the first one.
2. The tracker setup columns step offers one sheet select when the workbook has two or more sheets. Changing it shows that sheet's preview.
3. Audit writes are serialized so concurrent requests sharing one sqlite connection no longer interleave transactions.

## User Stories

1. As a manager, I want a tracker to read the sheet I chose, so that the numbers come from the right tab.
2. As a manager, I want to see a sheet select when my workbook has several sheets, so that I can switch tabs without starting over.
3. As a manager, I want the select hidden for a single-sheet workbook, so that the step stays as simple as before.
4. As a manager, I want slide previews and downloads to stop failing under concurrent use, so that the audit trail never breaks a request.

## Implementation Decisions

- `preview_table` passes the chosen sheet to the workbook parse. The parse already accepts a sheet name.
- The tracker setup gets one sheet select. It is shown only when the preview reports two or more sheets.
- The select re-requests the existing preview endpoint with the sheet name. No new route, endpoint, store or dependency.
- `audit.record` holds a module-level lock around its write transaction. Readers and call sites are unchanged.
- The shared connection is kept as it is (`check_same_thread=False`, one connection).

## Testing Decisions

- Backend: a two-sheet workbook built in the test with the existing xlsx fixture helper. `preview_table` with `sheet="Second"` returns Second's headers and rows.
- Audit: 8 threads x 50 `record` calls on one shared in-memory connection. No exceptions and 400 rows.
- Frontend: a Vitest that checks the select appears only for two or more sheets and that changing it requests `?sheet=Second`. Blocked, see the frontend ticket.
- Prior art: `tests/test_plugin_config.py` (preview test), `tests/excel_fixtures.py`, `frontend/src/test/sales-mapping-sheet.test.tsx`.

## Out of Scope

- Locking readers (`entries`, `count`, `csv_bytes`), a connection pool, WAL mode, the `_audit` call sites in app.py.
- Other setup-flow steps, header-row or range UI.
- Themes, brand assets, Marketplace, Studio, auth and token handling.

## Further Notes

- The frontend select needs the walk to replace its preview state. That state lives in `InstanceWalk.tsx`, which is outside the files this task may touch. See the frontend ticket.
