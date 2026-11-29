# 035-3: Deck memory facts earn their place

**What to build:** When the deck run reads memory, only facts with a real content match to
the brief are eligible: a fact whose recall score comes only from time priors (no keyword
overlap with the brief) is dropped before the existing cap of five. The recall query is the
brief alone. The receipt ("This run used these facts from memory") lists exactly the facts
that were eligible and kept, so an unrelated memory bank contributes zero facts instead of
five strangers. Cap, source shape and artifact contract unchanged; the memory package
itself is untouched.

**Build in:** the presentation fact selection in the server run path only: after ranked
recall, require a non-zero keyword leg against the brief before applying the cap. The
keyword tokenizer is importable from the existing hybrid scorer. No pipeline change, no
prompt change, no new store or settings key.

**Blocked by:** None. Can start immediately.

- [ ] A failing server test first: a memory bank of facts sharing no words with the brief
      yields an empty fact list on the deck run and an empty receipt; one fact sharing a
      meaningful token survives.
- [ ] The cap of five still applies when more than five matching facts exist.
- [ ] A brief mentioning a deadline keeps deadline facts that name the same topic.
- [ ] The receipt rows equal the injected sources, one to one.
- [ ] The server agents and presentation pipeline test families pass; the memory test
      family is untouched and green.
- [ ] Evidence: captured harness output showing an unrelated bank yielding an empty
      receipt and a related bank yielding matched facts, under
      `docs/evidence/2026-11-29-surgical/`.
