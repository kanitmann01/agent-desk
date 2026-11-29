# 035-4: Decks show up on Home and Plugins

**What to build:** Recent decks appear where the owner looks. Home gains a Decks cell in
the bento listing the most recent deck runs that produced a file: title, template and
variant, status, when, and an open/download link using the existing run download route.
The Plugins page (the installed list) gains a decks section beside the pack that made
them, fed by the same data through a small read endpoint, so artifacts live with their
maker. An empty desk shows the honest empty state, not a blank box. No deck data appears
anywhere it did not before, and nothing else on either surface moves.

**Build in:** the dashboard state builder (a decks projection over recent presentation runs
with a file, added to the JSON payload contract), the SPA types, a small Decks cell
component mounted in the dashboard composition (a new component; do not edit the brief
composition this ticket), a decks read row on the marketplace API for the Installed page,
and the Installed page section. The bento cell follows the existing cell contract and the
glossary tile vocabulary.

**Blocked by:** None. Can start immediately.

- [ ] A failing payload test first: the dashboard payload carries decks with id, title,
      template, variant, status, file and created fields for recent presentation runs, and
      omits runs without a file; a store-less desk yields an empty list.
- [ ] A failing component test first: the Home cell renders deck rows with their download
      links and the honest empty state when none exist.
- [ ] A failing marketplace test first: the Installed page renders the decks section from
      the new endpoint.
- [ ] The TypeScript check and the touched vitest files pass; the dashboard poll test
      fixture gains the new key.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of the Home cell with decks and empty (dark theme) and the
      Plugins decks section, under `docs/evidence/2026-11-29-surgical/`.
