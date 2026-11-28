# 034-6: Proof: gate, evidence and pull request

**What to build:** The whole flow reviewed in a real browser on a fresh desk, with
screenshots as the only accepted proof: the describe door from Discover and from Search
results; the no-AI deterministic fill with reasons; a previously-dead walk finishing to
"Added"; a custom typed pattern reaching preview; the desk-made plugin appearing with
its ledger entry and undo; the no-connection invitation. The local gate green
end to end. One draft PR per ticket's merged branch cited against its spec items, this
ticket's PR carrying the evidence pack.

**Build in:** nothing in product code. Evidence under
`docs/evidence/2026-11-28-plugins-door/`, the PR bodies, and the tracking issue's
completion table.

**Blocked by:** 034-1, 034-2, 034-3, 034-4, 034-5.

**Status:** ready-for-agent

Acceptance criteria:

- [ ] `ci_local.py` reports all gates green on the final stack.
- [ ] Every ticket's evidence screenshot exists, shows what it claims, and is cited in
      its PR body next to the spec items it fixed.
- [ ] The browser review walks every flow above on a fresh data folder and records the
      outcome in the tracking issue (what was clicked, what was seen).
- [ ] The tracking issue's table names each ticket, its PR, its gate result and its
      evidence path.
