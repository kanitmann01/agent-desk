# 035-17: Rebuild the committed bundle once and prove the built desk

**What to build:** After every SPA-touching ticket has merged to the integration branch,
the committed SPA bundle is rebuilt exactly once (the built bundle is the product users
run), the full local gate runs green on the integration branch, and the built desk is
photographed through the Python server alone (no dev server): Home with its new cells,
Plugins with its decks section, the wizard modal, the setup sheet with its choices, the
collapsed rail, the assistant chats, Settings with tooltips and the Activity sub-tab, and
the deck form with its ideas field.

**Build in:** the frontend build into the served static folder, committed as its own
bundle commit; then the full gate (the seven local gates, the frontend typecheck and the
vitest suite among them). If a gate fails, fix forward on the integration branch with the
smallest change, naming the failing ticket.

**Blocked by:** 035-4, 035-5, 035-6, 035-11, 035-13, 035-15, 035-16 (every ticket that
changes SPA sources).

- [ ] The bundle commit contains the rebuilt static folder and nothing else.
- [ ] The full local gate passes on the integration branch.
- [ ] The built desk screenshots listed above exist under
      `docs/evidence/2026-11-29-surgical/`, taken from the Python server serving the
      committed bundle.
