# 035-1: The guard admits real numbers and a disabled pack means off

**What to build:** Deck text keeps real numbers. A source that says `220.0` admits deck text
`220` and the reverse; the old denial (`22.0` vs `220`) stays denied. A citation the model
writes as `[1.0]` or `[" 1 "]` keeps its source instead of vanishing (a vanished citation
turns every number on that slide into `[data needed]`). The section header title is guarded
with the union of its section's citations, not the first row alone. Separately, a template
pack whose plugin was disabled in the marketplace disappears everywhere the loader feeds:
the `/agents` picker, the run route, the CLI list/outline/create, and the deck tool catalog.
An absent or malformed lockfile disables nothing. Filtering matches the plugin manifest id
(`presentation-starter`), not the template id (`starter`).

**Build in:** the presentation pipeline module (the number key canonicalization, per-item
citation coercion, header-citation union) and the pack loader (a tolerant lockfile reader
plus an optional lockfile parameter defaulting from the environment, filtering child dirs in
the one shared walker). Every consumer inherits the pack filter through the single loader.
Fit-side re-guarding inherits the pipeline fix through its import.

**Blocked by:** None. Can start immediately.

- [ ] A failing pipeline test first: `220` passes against source `220.0`, `220.0` passes
      against source `220`, `1,200` still passes, and the standing denials stay denied
      (`22` vs `22.0` as prefix-style mismatch, planted numbers, scale mismatches).
- [ ] A failing citation test first: float citations, padded string citations and junk
      entries coerce or drop without raising; a bool never becomes a citation.
- [ ] The end-to-end harness cases where a stubbed model emits float citations keep their
      figures (no `[data needed]` on the slide).
- [ ] A failing packs test first: a lockfile marking `presentation-starter` disabled makes
      `load_packs` return no starter pack; enabled or absent lockfile returns it; a
      disabled user-dir pack is also filtered; a malformed lockfile disables nothing.
- [ ] The pipeline, packs, fit, tools and CLI test families pass.
- [ ] Evidence: captured test output naming the new cases, plus a picker screenshot with
      the pack disabled versus enabled, under `docs/evidence/2026-11-29-surgical/`.
