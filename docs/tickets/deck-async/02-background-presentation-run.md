# 02: Presentation runs in the background

**What to build:** A valid presentation run is recorded as "running" and returns at once. The plan and fill run on a daemon worker that writes "ok", "awaiting-review" or "degraded" to the same row. Server start marks orphan running rows degraded.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] POST /agents/run for a presentation returns before the model finishes, with a running row already present.
- [ ] After the worker succeeds, the same id is ok with a file.
- [ ] After a simulated timeout, the same id is degraded with the existing timeout sentence.
- [ ] A research run stops at awaiting-review without the request waiting for the plan call.
- [ ] A running row present at startup becomes degraded with "the app was closed before the deck finished."
- [ ] Facts are written on success when the run has them.
