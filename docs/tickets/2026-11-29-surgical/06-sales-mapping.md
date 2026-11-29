# 035-6: The sheet and columns that feed pipeline and moves are selectable

**What to build:** The desk owner can choose which sheet of the sales workbook and which
columns feed the pipeline figure and the moves table. A persisted mapping (sheet name plus
the five roles: deal, region, stage, amount, close date) defaults to today's behavior
(first sheet, positional columns), so an unmapped desk is byte-identical. A Change data
control on the configured Pipeline tile opens a mapping sheet over the already-shipped
bounded grid preview: pick the sheet from the workbook's declared sheets, assign each role
by clicking a column header, save, and the watch re-tests and re-diffs. Column names are
validated against the chosen sheet's headers; an unsaved change never re-tests.

**Build in:** the Excel parser (a sheet argument beside the existing first-sheet default,
sheet names from the workbook XML it already parses), the watch (persist and apply the
mapping from the store meta before computing the delta; the grid preview already exists),
two small routes (read mapping, save mapping with re-test), the mapping sheet as a new SPA
component over the grid preview (reusing the shared walk component unmodified; this ticket
must not edit the walk component, another ticket owns it), and the Pipeline tile control
that opens it.

**Blocked by:** 035-5 (the tiles own the entry point this sheet opens from).

- [ ] A failing parser test first: a sheet argument reads the named sheet; the default
      stays the first sheet; sheet names list from a real fixture workbook.
- [ ] A failing watch test first: a saved mapping changes the parsed columns and the
      delta; removing the mapping restores positional behavior byte-for-byte.
- [ ] A failing route test first: saving a mapping validates column names against the
      sheet headers and refuses unknown ones; reading returns the current mapping.
- [ ] A failing component test first: the mapping sheet lists sheets, renders the grid,
      assigns roles on header clicks, and saves; decline leaves everything unchanged.
- [ ] The TypeScript check and the touched vitest files pass.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of the mapping sheet over a real grid (sheet picked, roles
      assigned) and the re-tested tile, under `docs/evidence/2026-11-29-surgical/`.
