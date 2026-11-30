# 02: Hide sample data detaches the sample calendar

**What to build:** After Hide sample data, the calendar source no longer reports the sample path, and the calendar re-reads once so the commitments widget stops using the sample file.

**Blocked by:** None (can start immediately). Independent of 01.

**Status:** ready-for-agent

- [ ] After unwire_sample_sources, the calendar path is cleared.
- [ ] The calendar retest hook is called exactly once.
- [ ] A real calendar path is never cleared.
