# 035-12: Define lets the AI build the plugin

**What to build:** With an AI connection, describing a plugin can produce the plugin: a
model-driven build branch proposes the field labels and the manifest suggestion from the
description, and the proposal goes through the existing manifest sanitizer, the shared
validator and the bounded repair budget before it can exist. The authored tile installs
with ledger and undo exactly like desk-made plugins, in pilot mode, so every AI-authored
plugin is reversible. Without a connection, today's deterministic wizard is byte-identical:
the word tables decide, and the empty-fill behavior matches ticket 035-11's honest states.
Beyond authoring, the desk's engine boundary gains one declared tool (authoring a tile
through the same compiler and validator) so the loop's model can propose a plugin as a
job, installing nothing without the ledger; an unknown or illegal proposal is refused at
the boundary. No new plugin class, no widened permissions, no vocabulary escape: the
sanitizer floors identity, permissions, vocabulary and activation events exactly as
today.

**Build in:** the wizard core (the model-driven branch beside the existing autofill
layering, reusing the sanitizer, validator and repair budget), the describe/answer path's
branch selection by connection availability, the engine vocabulary's new tool spec with
its ledger undo kinds and its handler through the compiler, and the audit rows for the new
model call. The modal from ticket 035-11 renders the authored result; the no-JS pages
render it too.

**Blocked by:** 035-11 (the modal flow and the JSON session document this branch feeds).

- [ ] A failing core test first: with a connection answering, a description produces a
      complete draft whose permissions, sources and vocabulary members are exactly what
      the sanitizer allows (an attempted wider permission or unknown source is floored);
      without a connection, the deterministic draft is identical to today's bytes.
- [ ] A failing server test first: the authored path validates through the shared
      validator with the bounded repair budget, installs with source and maker recorded,
      writes one ledger entry, and undo uninstalls; a validator failure escalates to the
      existing feature-request card.
- [ ] A failing engine test first: the new tool spec appears in the declared list; an
      illegal proposal is refused with its cause; a legal proposal produces the same draft
      the wizard path would.
- [ ] The audit trail records the new model call kind.
- [ ] The wizard core, server wizard, engine and repetition test families pass.
- [ ] Evidence: screenshots of an AI-authored plugin built from a plain description (draft,
      preview, added, undo in the ledger) under `docs/evidence/2026-11-29-surgical/`.
