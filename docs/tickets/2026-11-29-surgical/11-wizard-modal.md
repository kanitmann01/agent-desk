# 035-11: The wizard is a modal on the website, and its flow is legible

**What to build:** Defining a plugin stays on the Plugins surface. A successful start with
an empty autofill shows "your questions are ready, nothing was preselected" and opens the
walk; only a transport failure shows the failure state. The walk itself runs inside a
modal sheet mounted in the current SPA document (scrim, focus trap, escape, history
intact): steps questions, preview, added, driven by the session document. The answer
endpoint returns the session document to JSON clients; form posts keep their exact
redirect behavior and the server-rendered pages remain the no-JS path. Inside the walk,
one question shows at a time with the honest button label, and a refusal renders beside
the typed input with the field marked invalid; a post that leaves the choice incomplete
names the open question instead of silently re-rendering. The web-page question carries
the full-URL hint as its placeholder; the schedule refusal lists its legal choices.

**Build in:** the describe dialog's success-but-empty branch, a new walk sheet component
following the existing multi-step-in-sheet pattern (requests as an adapter; ModalSheet as
the shell), the describe flow's handoff into the sheet, the answer endpoint's JSON branch
(form-or-JSON with the session document), the server-rendered walk's one-question-at-a-time
render, button copy and refusal placement, and the styles for the sheet's steps. The
no-JS walk must complete end to end exactly as today.

**Blocked by:** None. Can start immediately.

- [ ] A failing dialog test first: a 201 with zero filled fields renders the ready state
      (not failed) with a working open-walk control; a network failure still renders the
      failure state.
- [ ] A failing server test first: a JSON answer returns the session document (state,
      questions, answers, reasons, draft when present); a form answer redirects exactly as
      pinned today.
- [ ] A failing sheet test first: the sheet opens over the marketplace surface, shows one
      question with its choices and reason rows, advances on answer, renders the preview
      lines and the added state, and never navigates the document.
- [ ] A failing server-view test first: the no-JS walk renders one question per page with
      the new button label; a refused custom answer marks the input invalid and places the
      alert beside it; an incomplete choice names the open question.
- [ ] The describe-plugin, wizard view, server wizard and route-table test families pass;
      the TypeScript check passes.
- [ ] Do not commit the rebuilt SPA bundle; the integrator rebuilds once.
- [ ] Evidence: screenshots of the ready state, the modal walk (question, preview, added),
      and a refusal beside its input, under `docs/evidence/2026-11-29-surgical/`.
