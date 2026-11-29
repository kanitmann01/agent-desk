# 035-9: Every settings toggle explains itself

**What to build:** Every settings toggle row carries a tooltip: hovering (or focusing)
the row's label explains what the switch does in one plain sentence, using the native
title mechanism the design system names (server pages must work with no script, so no
script-only popover). The hint text lives in one dictionary beside the toggle labels, with
glossary vocabulary ("Learn automatically", never "capture"; "Your AI", never "endpoint").
The hand-rolled cadence row gets the same hint. A completeness pin guarantees every
accepted toggle key has both a label and a hint. A small quiet hint glyph marks rows that
carry one, styled from tokens only, and the row's text-fit contract holds.

**Build in:** the toggle row in the settings kit (an optional hint parameter: title
attribute plus an accessible label on the row), the hints dictionary beside the existing
labels (the settings registry's inline comments are the copy source), the cadence row's
conversion, one stylesheet rule for the glyph, and the pins.

**Blocked by:** 035-8 (the toggle row lives in the kit this ticket creates).

- [ ] A failing completeness test first: every accepted toggle key renders a row whose
      label exposes the hint text (title plus accessible name), and the hand-rolled
      cadence row carries its hint.
- [ ] A failing view test first: at least the desk, recommendations, learning, mail,
      alerts, memory and skills rows each render their specific hint sentence.
- [ ] Hints use glossary words and never the avoided ones; no hint exceeds one sentence.
- [ ] The text-fit pins for settings rows still pass with the glyph present.
- [ ] The settings sections and API test families pass.
- [ ] Evidence: screenshots of hover tooltips on at least four rows across two cards
      (dark and light), under `docs/evidence/2026-11-29-surgical/`.
