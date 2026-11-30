# 04: Dashboard learned strip

**What to build:** under "Learned from N interactions." the dashboard lists the three newest learned lines, each with Forget and a "See all" link to Settings Memory. Forget calls the existing remove route and drops the line. Empty learned: nothing extra.

**Blocked by:** None (independent of 01-03)

**Proof:** `cd frontend && npx vitest run src/test/brief-learned.test.tsx`

**Notes:**
- Files: `frontend/src/dashboard/Brief.tsx` (the learned line only), `frontend/src/test/brief-learned.test.tsx`.
- Skipped: refactoring the Settings memory card; its fetch and remove code is copied.
- Risk: the strip fetches on mount, one extra GET per dashboard load.
