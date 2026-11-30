# 036-3: The working surfaces render in the kit

**What to build:** Agents and Memory render in the SPA shell with the React kit at their
current URLs, keeping their behavior: Agents run cards/forms and run detail; Memory facts,
review controls, graph access and maintenance actions. Actions answer in place with the
F1–F7 rules; deep links and refresh work. Server views stay until the cleanup ticket.

**Build in:** the SPA route entries, sourced surface components reusing the kit, JSON read
documents and JSON branches of existing POST endpoints, and component suites.

**Blocked by:** 036-1 (route table, shell entry, JSON conventions).

- [ ] A failing pytest first: each URL serves the SPA shell and its JSON document.
- [ ] A failing component test first per surface: lists/cards render, actions work in
      place, waits and failures follow the feedback rules, no reload.
- [ ] Deep links and refresh work; the rail marks the surface current.
- [ ] Full local gate passes; bundle rebuilt once; evidence screenshots per surface
      (dark and light) under `docs/evidence/2026-11-29-one-surface/`.
