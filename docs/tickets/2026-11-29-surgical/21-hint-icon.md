# 035-21: The hint mark is an icon from the kit, not selectable text

**What to build:** The little "i" beside a hinted settings label becomes a proper mark:
one shared kit primitive that renders an inline SVG info icon (a stroked circle with the
dot-and-stem i), sized to the text, inheriting `currentColor`, marked `aria-hidden`, and
styled with the design tokens. It is not selectable (`user-select: none`), it shows a
help cursor, and it keeps the existing hover/focus tooltip behavior (the label's `title`
and `aria-label` carry the sentence). Every hinted toggle row uses the one primitive;
no row hand-writes the mark. This is the UI-kit answer for a server-rendered page: the
kit's `hint_mark()` helper beside `toggle_row`, styled by one rule in the shared
stylesheet, the same way the SPA components are the kit for the React surfaces.

**Build in:** the settings kit (a `hint_mark()` helper emitting the inline SVG; the toggle
row uses it), the shared server stylesheet (replace the current bordered text-box rule
with a quiet icon rule using tokens; add `user-select:none`; keep the text-fit contract),
and the pins: the kit/view tests assert the SVG mark is present, no bare `i` text renders,
and the hint sentence stays on the label's title/accessible name. No SPA change and no
bundle rebuild unless a SPA file is touched (it should not be).

**Blocked by:** none.

- [ ] A failing kit/view test first: a hinted row renders the SVG mark (aria-hidden,
      not the character i), and the label still exposes the full hint sentence.
- [ ] The mark is not selectable and does not inherit the row's text selection styling;
      it sits on the baseline without moving wrap or the text-fit contract.
- [ ] Every hinted row (including the cadence choice row) renders through the one helper.
- [ ] The full local gate passes.
- [ ] Evidence: zoomed screenshots of hinted rows (dark and light) showing the icon mark,
      under `docs/evidence/2026-11-29-surgical/`.
