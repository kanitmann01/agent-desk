# 036-1: Settings is one React surface

**What to build:** `/settings` renders in the SPA shell with the React kit, with the same
URL, the same six sections (Your AI, Your tools, Memory, Preferences, Activity, Advanced)
and the same behavior: every toggle, choice, text field, key form and sub-tab action works
in place with the F1–F7 feedback rules, no page reload, optimistic where the operation is
reversible. The Activity sub-tab renders in the same surface at `/settings/activity`
instead of a separate page. Deep links and the rail entry keep working; refresh on
`/settings` and `/settings/activity` works. The existing POST endpoints stay the contract;
one JSON document feeds the surface. Hint marks render through the kit's info component,
not letters.

**Build in:** the SPA route table and shell entry for Settings, a Settings surface
composing the kit (sections, stamped cards, toggle rows, choice rows, tables, notices,
inline source editors from 035-20), the JSON read document and the JSON branches of the
existing POST endpoints the surface calls, and the component tests that drive every
section. Server view stays in place until the cleanup ticket.

**Blocked by:** 035-20 and 035-21 (their server-page behavior is the spec this surface
must reproduce; starting before they land would reproduce stale behavior).

- [ ] A failing pytest first: `GET /settings` serves the SPA shell; a JSON read returns
      the settings document (toggles, choices, values, section states).
- [ ] A failing component test first: each section renders; every toggle posts and flips
      in place with its busy state; choices, text fields and key forms submit with the
      inline result; Activity renders as a sub-tab with its cards, filters and undo.
- [ ] Deep links and refresh work for `/settings` and `/settings/activity`; the rail marks
      Settings current; the theme, text-fit and reduced-motion rules hold.
- [ ] No navigation leaves the surface for a settings action; the old server page is no
      longer served for `/settings` when the bundle exists.
- [ ] Full local gate passes; bundle rebuilt once; evidence screenshots (all six sections,
      dark and light, a toggle in flight, an Activity undo) under
      `docs/evidence/2026-11-29-one-surface/`.
