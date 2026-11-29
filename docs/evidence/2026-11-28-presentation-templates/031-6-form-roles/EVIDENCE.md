# 031-6: The form path fills every role

Issue: #342. Spec: `specs/031-three-presentation-templates.md`, ticket 031-6.

## Isolation

All runs used a temporary desk data folder, a temporary template folder, the loopback mock endpoint, an empty mock key, and a stand-in renderer that returns failure. No real desk folder, keychain, model key, PowerPoint render, or LibreOffice render was used.

## Prompt evidence

`prompts.txt` quotes the exact plan and fill prompts produced by the implementation for the qbr recipe on Executive review. Both carry the full role catalogue and caps, one idea per slide, conclusion titles, and the cited-number rule. The fill prompt also names the planned role and keeps untrusted web and Page watch text fenced.

## Form-path matrix

`matrix-runs.txt` is the captured output of:

```text
python -m pytest -q -s tests/test_presentation_pipeline.py::test_every_recipe_builds_through_the_form_path_on_each_new_template
```

Six runs passed: briefing, qbr, and competitor-brief on each of Executive review and Minimal. Each run used the real `/agents/run` route and loopback mock, built a deck, matched every written layout to the planned recipe role, carried Workbook tracker notes on every content slide, returned empty package problems, and stayed at two content slides per section inside the recipe's 2 to 4 limit.

PR #433 was still open and `origin/main` was unchanged at the final dependency check. The three Working session runs therefore land in a follow-up commit after #433 merges into main. Its branch was not merged into this ticket.

## Number guard

Five tests cover titles, bullets, table cells, key figures, and bar values. Each plants `999` and proves it becomes `[data needed]`, while the workbook-supplied `1234.5` survives. The title test covers both the deck cover and a content-slide title. `red-runs.txt` records the failing run for every placement.

The guard walks role bodies recursively, preserves citations and source notes, and leaves matrix coordinates untouched because they position shapes rather than state facts. The writer accepts exactly `[data needed]` as a zero-height bar so the visible gap does not fail the deck. The outline tool still refuses nonnumeric bar input at its trust boundary.

## Wrong-shape path

`test_a_wrong_shaped_slide_is_retried_once_then_falls_back_to_bullets` scripts two table-role answers that both carry bullets. It proves exactly two fill calls, a bullets fallback with the model's text, number guarding on that text, source notes, empty package checks, and a fit note naming the slide.

## Model-free outline

`test_the_model_free_outline_covers_every_role_in_the_recipe` runs through `presentation_outline` and `presentation_create`. It is parameterized over briefing, qbr, and competitor-brief, and over each template currently on main. Every declared role appears once in recipe order with a neutral body in the accepted shape, every content slide has source notes, and the created package has no problems.

## Mock model

The mock plans two deterministic roles per section from the recipe's allowed roles and returns one deterministic, role-shaped fill per planned slide. Its test covers all sixteen catalogue roles plus the starter's `content` role, checks repeatability for the same prompt, and normalizes comma-form source figures so bar values remain float-compatible.

## Targeted verification

```text
163 passed, 3 skipped, 1 warning
```

Command:

```text
python -m pytest -q tests/test_presentation_*.py tests/test_server_presentation_tools.py
```

The warning is the existing duplicate-name warning from the package-problem test that deliberately builds a duplicate ZIP entry.

## Gate-only test fix

The first full local gate on `cb9345ed` reached 6/7. The presentation-research failure passed serially. The calendar UI failure reproduced serially because its fixture placed an event two hours ahead of the wall clock; at 22:45 local time that event fell tomorrow, while the watcher correctly chooses only today's event. `tests/test_ui_feedback.py` now freezes that fixture at noon. No production calendar code changed.

## Skipped / smaller options

Skipped the three Working session matrix runs until PR #433 merges, and skipped all render passes because this ticket changes only the form path and mock. Smaller options not taken: no new plugin or registry pack, because ticket 031-7 owns that; no new role abstraction, because the existing recipe rules and outline validator own the shapes; no renderer changes.
