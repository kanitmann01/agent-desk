# 01: The answer renders directly under the Ask bar and takes focus

**What to build:** After a question is asked, the answer block appears as the next element after the Ask bar, and it receives focus when the answer arrives. The block is moved, not rewritten.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] In DOM order the answer region comes after the Ask bar and before the Brief.
- [ ] After a successful ask, the answer region has focus.
- [ ] A failing ask (degraded or refused) does not steal focus.
