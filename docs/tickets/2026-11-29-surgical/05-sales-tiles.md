# 035-5: Pipeline and moves tiles can connect and change their workbook

**What to build:** The Pipeline and Moves tiles are selectable surfaces. While the get
started strip is hidden, an unconfigured Pipeline tile offers Connect a workbook and an
unconfigured Moves tile offers the same, wired to the existing pick flow with its typed
path fallback. A configured Pipeline tile head offers Change workbook using the same flow
(registering a new path re-points the watch, so change needs no new endpoint). The Moves
tile shares the control rather than duplicating it. No new backend route; no behavior
change for the strip, Settings row, customize mode or the no-JS page.

**Build in:** the dashboard brief composition's existing workbook connect hook (already
instantiated but only passed to the strip), the pipeline and moves cell renderers for both
states, and the cell head if it needs an action slot. Follow the digest cell's rule: the
cell keeps its own way in only while the strip is out of the way. No Python changes.

**Blocked by:** None. Can start immediately.

- [ ] A failing component test first: with no workbook connected and the strip dismissed,
      the Pipeline tile renders a Connect a workbook control that opens the picker flow;
      the Moves tile renders the same or shares it.
- [ ] With a workbook connected, the Pipeline head renders a Change workbook control that
      reopens the same flow; a re-test follows a successful change.
- [ ] With the strip visible, the tiles render as today (no duplicated entry point).
- [ ] The TypeScript check and the brief/dashboard vitest files pass.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of unconfigured tiles with the connect control, configured
      head with change, both dark theme, under `docs/evidence/2026-11-29-surgical/`.
