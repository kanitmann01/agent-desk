# One clock on the dashboard, and Hide sample data unwires the sample calendar

## Problem Statement

The manager sees two clocks on the dashboard. The Brief shows correct times, but the What changed card shows entries like "1:12 AM Jan 21 1970". Separately, after pressing Hide sample data, the dashboard still shows sample commitments, and the commitments widget still reads the sample calendar file.

## Solution

Every timestamp on the dashboard renders as the real time of day. Hide sample data detaches the sample calendar exactly as it detaches the sample workbook, so the commitments widget stops reading the sample file.

## User Stories

1. As a manager, I want the What changed times to match the Brief times, so that I can trust the desk's clock.
2. As a manager, I want a What changed entry from 2026 to show a 2026 time, so that old changes are not shown as 1970.
3. As a manager, I want Hide sample data to remove the sample commitments, so that the dashboard shows only my real data.
4. As a manager, I want the commitments widget to stop reading the sample calendar file after I hide sample data, so that the dashboard is consistent with the switch.
5. As a manager, I want a real calendar file I chose to survive Hide sample data, so that turning off samples never removes my own source.

## Implementation Decisions

- The What changed card converts ledger timestamps from epoch seconds to milliseconds before formatting, as the Brief already does.
- Unwiring the sample sources, when it clears the sample calendar path, also asks the calendar to re-read, as the restore path already does.
- No change to the Hide sample data control, the sample-data seeding, or the activity ledger format.

## Testing Decisions

- A What changed entry with a seconds timestamp renders its 2026 clock time, not a 1970 time.
- After unwiring sample sources, the calendar no longer reports the sample path, and its re-read hook is called once. Tests use the same in-memory calendar and excel fakes as tests/test_sample_wiring.py.
- Prior art: frontend/src/test/brief-decisions.test.tsx for the dashboard card rendering; tests/test_sample_wiring.py for the server wiring.

## Out of Scope

- Other timestamp sites on the dashboard or elsewhere.
- Sample-data content.
- The Hide sample data UI.
- Themes, brand assets, Marketplace, Studio, and any 401, /auth/ or token handling.

## Further Notes

Evidence from retest T6b and R5. Root cause verified at e24ea51e: WhatChanged.tsx passes epoch seconds straight to a Date, and unwire_sample_sources never calls the calendar re-read.
