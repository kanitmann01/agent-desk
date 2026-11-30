# 03: fit_outline shortens over-long titles at a word boundary

**What to build:** `fit_outline` leaves titles that fit alone and cuts over-long content titles at a word boundary, with an ellipsis only when a cut happens.

**Blocked by:** 02 (reuses the shared title helper from `pipeline.py`)

**Status:** ready-for-agent

- [ ] An over-long content title comes out at most 60 characters
- [ ] It ends at a word boundary, and only then carries an ellipsis
- [ ] A short title is returned unchanged

Files: `src/nexuusbot/presentations/fit.py` (`fit_outline` only).
