# Agent rules

This repository is one screen for one manager, not a platform.

1. The product is the eight-step walk in `MVP.md`. Anything not on the walk is not work.
2. Do not add a route, nav item, dashboard card or control without asking. If you think you need one, stop and ask.
3. You may delete anything not on the walk, except marketplace, Studio, the ticketed shell, face, presentation and bug surfaces, and files the gate pins.
4. Done means the walk passes on a fresh data directory, not that a test passes or a screenshot exists.
5. One branch, merged the same day. No worktree older than 48 hours.
6. The proof is the walk's screenshots and JSON in `.scratch/defluff-hermes-2026-11-28/proof/`. A ticket without proof is not merged.
7. Keep the existing gate green: pytest, tsc, Vitest, licenses, registry, brand-leak.
8. No new dependency, store, router or background service. Use the existing seam.
9. Marketplace and Studio are out of scope for this wave.
10. Read the spec (#419) and the ticket before you change code. Cite the ticket in the PR.
11. If a ticket conflicts with these rules, stop and ask.
