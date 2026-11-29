# 035-15: The collapsed rail reads at a glance

**What to build:** In the collapsed rail, every entry shows a distinct mark: no two
entries share a letter pair or glyph, in both the SPA rail and the server rail (the two
copies stay in sync and pinned). The theme footer that overflows the narrow column today
collapses cleanly: its label hides and its three swatches stack and center inside the
rail width. Tooltips, accessible names, the active accent edge, the count badge, the
brand face and the phone strip behavior are unchanged. If the marks need a little more
room, the collapsed width may grow by a few pixels with the design tokens and geometry
pins updated in the same commit.

**Build in:** both rail renderers (distinct marks per entry), both stylesheets' collapsed
blocks (kept in sync per the design contract; the tokens test enforces the sync), and the
pinning tests that assert the current duplicate marks.

**Blocked by:** None. Can start immediately.

- [ ] A failing test first: no two rail entries share a mark (both renderers).
- [ ] A failing test first: with the rail collapsed, the theme footer renders without
      overflow (label hidden, swatches stacked and centered).
- [ ] The collapsed rail keeps tooltips and accessible names on every entry, and the
      active entry keeps its accent edge.
- [ ] The shell, face-rail and tokens test families pass; the layout audit fixtures
      still pass if geometry moved.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of the collapsed rail at normal width (dark and light)
      showing distinct marks and a clean theme footer, under
      `docs/evidence/2026-11-29-surgical/`.
