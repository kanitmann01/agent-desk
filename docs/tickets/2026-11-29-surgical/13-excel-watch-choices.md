# 035-13: The setup sheet survives, explains itself, and offers choices

**What to build:** Selecting new data in the Excel watch never costs the selection. A
malformed open answer (a 200 without a preview) shows the honest failure instead of
wedging the sheet; a failed column-suggestion call shows its failure and a retry instead
of silently succeeding; a refused confirm (stale rows, bad tracking) can go back to the
choose step with the preview, columns and row picks intact. The "Choosing the columns"
working line renders at the top of the sheet, above the grid, while the suggestion runs.
The suggestion flow returns two or three validated proposals: with a connection, variants
of the model's answer; without one, variants of the offline heuristic, so a model-less
desk still gets options. Each proposal renders as a button labelled with its reading
("value by label, summed") with its reason as the sub-line; the disclosure sentence stays
above them. Declining keeps the user on the choose step with their grid and manual
assignment; a single proposal no longer auto-advances.

**Build in:** the shared walk component (open-answer shape guard; a back control from the
confirm step that preserves state), the tracker setup sheet (working line into the lead
slot above the grid; proposals list, option buttons, decline; suggestion failure
passthrough), the column-suggestion module (a proposals list in the prompt and per-entry
validation; heuristic variants as the offline fallback), the setup flow's return shape
(keep the existing single-proposal key for contract compatibility alongside the list), and
the styles. No route changes.

**Blocked by:** None. Can start immediately.

- [ ] A failing component test first: an open response without a preview renders the
      failure state with a working retry, and the sheet stays mounted.
- [ ] A failing component test first: a refused confirm (not the outside-workspace case)
      renders a working back control that returns to the choose step with the same
      preview, columns and picks.
- [ ] A failing component test first: while suggesting, the working line renders above the
      grid (before the grid in document order) and disappears after.
- [ ] A failing component test first: two proposals render as two buttons with reasons;
      clicking one adopts and advances; decline stays on the choose step without jumping;
      a failed suggestion shows the failure card with retry.
- [ ] A failing backend test first: the suggestion endpoint returns two or three
      validated proposals (every entry checked against the headers) and keeps the legacy
      single-proposal key equal to the first entry; the offline heuristic returns variants
      too.
- [ ] The tracker setup, setup sheet, setup HTTP, config and suggest test families pass;
      the TypeScript check passes.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of the top working line, two option buttons with reasons, the
      decline state, and the back-from-confirm state, under
      `docs/evidence/2026-11-29-surgical/`.
