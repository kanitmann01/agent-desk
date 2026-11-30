# 036-2: The list surfaces render in the kit

**What to build:** Mail, Inbox, Activity (if not covered by 036-1), Skills and Peers
render in the SPA shell with the React kit at their current URLs. Each keeps its current
behavior: lists, filters, empty states, row actions, notices, and any POST actions answer
in place with the F1–F7 rules. Deep links and refresh work. The server views stay until
the cleanup ticket.

**Build in:** the SPA route entries for each list surface, one surface component per page
reusing the kit (cards, rows, empty states, buttons, notices), JSON read documents and the
JSON branches of existing POST endpoints, and component suites per surface.

**Blocked by:** 036-1 (the route table, shell entry pattern and JSON conventions it
establishes).

- [ ] A failing pytest first: each URL serves the SPA shell and its JSON read document.
- [ ] A failing component test per surface first: rows render from real data shapes,
      filters and actions work in place, empty and error states are honest, no reload.
- [ ] Deep links and refresh work for every migrated URL; the rail marks the surface
      current.
- [ ] Full local gate passes; bundle rebuilt once; evidence screenshots per surface
      (dark and light) under `docs/evidence/2026-11-29-one-surface/`.
