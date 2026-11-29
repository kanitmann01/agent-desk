# 035-10: The field guide speaks in plain words

**What to build:** The static website (the Nexuus Bot field guide: the four HTML pages
overview, architecture, plugins, setup) is rewritten sentence by sentence under
ASD-STE100: one idea per sentence, active voice, no semicolons, length caps (20 words for
instructions, 25 for descriptions), lists for sequences, no phrasal verbs, paragraphs on
one topic. Every fact, number, path, condition and hedge is preserved; quoted product
sentences stay byte-identical to the product; mermaid and shell blocks are not prose and
are not touched. One verb per concept across the site (a single word for launching, for
checking, for confirming; "validate" only for the validator). The folder is outside this
repo at ../nexuus-guide; edit it in place.

**Build in:** the four guide pages only, using the investigation note's 28 worked rewrites
as the style anchor and the linter to verify. The skill's lint script re-runs at baseline
zero afterwards; the only permitted residue is the named deliberate departures (quoted
product sentences, adjectival states, code blocks).

**Blocked by:** None. Can start immediately.

- [ ] The linter (the asd-ste100 skill's script) exits clean at baseline zero on all four
      pages, with each remaining finding either fixed or listed as a named deliberate
      departure in the evidence note.
- [ ] A fact audit: every number, path, command and hedge in the before text exists in the
      after text; the two quoted product sentences are byte-identical before and after.
- [ ] Synonym rotation is resolved site-wide (one launch verb, one check verb, one confirm
      verb, validate only for the validator).
- [ ] Each page still opens correctly in a browser (nav marker, theme, mermaid render).
- [ ] Evidence: before/after screenshots of each page's densest section plus the linter
      output, saved under this repo's `docs/evidence/2026-11-29-surgical/`.
