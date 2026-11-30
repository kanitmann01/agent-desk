# 04: Home Your decks skeleton and poll

**What to build:** A running deck appears in Your decks as a non-clickable skeleton row without a file. When the poll sees the finished file, the row becomes the existing download link. Degraded runs without a file stay hidden.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] deck_rows includes a running presentation with no file and omits a degraded one with no file.
- [ ] DecksCell renders a non-link skeleton for a running deck and the link for a finished deck.
- [ ] The dashboard poll is sped up to 2 seconds while a running deck is present.
