# 035-22: Waits give up at 30 seconds, not 10

**What to build:** Every user-facing 10-second limit becomes 30 seconds, in one pass:
the default model request timeout, the web-research fetch timeout, the probe
reachability timeout, the server-page "taking longer than usual" watchdog, and every
SPA slow-state threshold (the shared feedback hook's default and each call site, the
dashboard pending line, the dashboard skeleton, the plugin card press/stage lines, and
the memory feedback timer). The design-language rule F4 and the docstrings that name the
old 10-second cap say 30. The presentation pipeline keeps its own explicit longer
timeout, unchanged. No other behavior changes; the thresholds only move.

**Build in:** the request-timeout constants in the LLM client, the presentation research
fetcher and the probe adapter; the server page script's taking-longer constant; the SPA
feedback hook default plus its call sites and the memory timer; the design-language rule;
and the pins that assert the old values (Python and vitest), moved to 30 seconds with
their intent kept.

**Blocked by:** none.

- [ ] A failing Python pin first: the three request-timeout constants read 30 and the
      server script's taking-longer constant reads 30000.
- [ ] A failing vitest pin first: the slow state appears after 30 seconds, not 10, at the
      shared hook and at each call site (the timer advances prove it).
- [ ] The design-language F4 text and the docstrings that named the 10-second cap say 30.
- [ ] The full local gate passes; the committed bundle is rebuilt once from these sources.
- [ ] Evidence: captured test output plus a note listing every changed limit with its
      file and new value, under `docs/evidence/2026-11-29-surgical/`.
