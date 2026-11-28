# 034-2: The fill works without AI

**What to build:** The desk fills what it can tell from the description's own words,
deterministically, whenever the model is absent or its answer unusable: a workbook or
file named fills source and detail, a mail or calendar or page named fills source, a
schedule named ("every morning", "each hour", "when it changes") fills update, and a
show named ("moved", "lately", "rows behind") fills show. What the words do not support
stays open. The session still records `autofilled` and per-field reasons, the walk
renders the filled choices as selected, and the fill dialog's rows carry the reason
"matched the words in your description" for the deterministic fields. With an AI
connection the model's answers still win on fields the description did not itself
determine.

**Build in:** a pure description-reading function in the wizard engine (selecting
vocabulary members, never inventing them), the describe/start path that layers model
answers over the deterministic fill, and the engine plus server harness tests. The SPA
fill dialog needs no change; it already renders answers with reasons.

**Blocked by:** 034-1 (the walk must be able to finish for a filled walk to be worth
anything).

**Status:** ready-for-agent

Red-first acceptance criteria:

- [ ] A failing engine test first: the deterministic reader maps "sales workbook",
      "my mail", "my calendar", "a pricing page", and named file patterns or web
      addresses in a description to their vocabulary members; schedule words map to the
      matching update choice; unrelated descriptions fill nothing.
- [ ] The reader never fills a field the words do not support, and never produces a
      label outside the vocabulary tables.
- [ ] A harness test: `POST /wizard/start` (form and JSON) on a desk with no AI
      connection returns a session whose answers carry the deterministic fill, with
      `autofilled` true and a reason per filled field; the walk page shows those choices
      selected.
- [ ] With an AI connection present and answering, the model's fields win where the
      words were silent; a model failure or an illegal model label degrades to the
      deterministic fill, never to nothing.
- [ ] The wizard engine tests, harness tests and the describe-door component tests pass.
- [ ] Evidence: a screenshot of the fill dialog on a no-AI desk showing filled rows with
      reasons under `docs/evidence/2026-11-28-plugins-door/`.
