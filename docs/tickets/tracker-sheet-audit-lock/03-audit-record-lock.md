# 03: Audit writes are serialized

**What to build:** concurrent `audit.record` calls on one shared connection no longer raise sqlite transaction errors, and every call's row is stored.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] 8 threads x 50 `record` calls on one `check_same_thread=False` in-memory connection: no exceptions, 400 rows.
- [ ] The test fails on the code before the lock, shown once.
