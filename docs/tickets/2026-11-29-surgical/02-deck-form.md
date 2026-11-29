# 035-2: The deck form never dumps raw errors and takes direction

**What to build:** Choosing a missing template, variant or recipe sends a form post back to
the deck page with a plain alert notice, exactly like every other refusal on that form;
JSON callers keep their 400, now naming the valid template and recipe ids so scripts can
self-correct. The deck card gains an expandable ideas field: a disclosure with a textarea
where the owner gives the agent direction ("keep it to five slides, end with the hiring
ask, audience is the board"). The server reads the ideas, trims and caps them like the
brief, folds them into the plan and fill prompts, and a refusal round-trips the typed ideas
beside the typed brief. With no ideas typed, prompts are byte-identical to today.

**Build in:** the run handler's template/variant/recipe refusal branch (the one refusal on
the deck form without a form-submit branch), the deck card renderer (a disclosure reusing
the card's existing deck-tools disclosure styling, a labelled textarea above the run
button), and the run path's ideas read and fold. The plan prompt stays the smallest seam:
ideas ride with the brief, no pipeline signature change.

**Blocked by:** None. Can start immediately.

- [ ] A failing server test first: a form post with an unknown template lands on the deck
      page with the alert notice and the typed brief preserved; a JSON post with an unknown
      template gets a 400 whose body lists the valid ids.
- [ ] A failing form-shape test first: the deck card renders the ideas disclosure and
      textarea; the run form carries the ideas field.
- [ ] A harness test: a run with ideas composes them into the request the model sees; a
      run without ideas sends the same prompt text as before the ticket.
- [ ] A refusal with ideas typed re-renders the page with both brief and ideas preserved.
- [ ] The server agents, UI feedback and pipeline test families pass.
- [ ] Evidence: screenshots of the notice state and the expanded ideas field (dark and
      light), under `docs/evidence/2026-11-29-surgical/`.
