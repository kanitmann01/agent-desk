# 01: The number guard leaves period labels alone

**What to build:** A deck title or heading with `Q1`-`Q4`, `H1`/`H2`, `FY26`/`FY2026`, or a year 1900-2100 keeps its text. Every other unsourced number is still replaced with `[data needed]`.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `guard_numbers("Acme Q4 Pipeline Review", [], [])` is unchanged; so are `"FY2026 plan"` and `"H1 2027"`
- [ ] `guard_numbers("Revenue up 37%", [], [])` is `"Revenue up [data needed]%"`
- [ ] A year outside 1900-2100 is still guarded

Files: `src/nexuusbot/presentations/pipeline.py` (`guard_numbers` only).
