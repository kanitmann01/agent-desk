# 035-18: The collapsed rail is icons, and the toggle points the way out

**What to build:** The collapsed rail stops using letter marks. Every rail entry shows a
small stroke icon instead (16px, currentColor, no filled tiles), in both the SPA shell and
the server-rendered rail, drawn from the one navigation definition so the two cannot
split. Labels, tooltips and accessible names stay as today for expanded and collapsed
states. The collapse control's arrow tells the truth: while expanded it points toward
closing; while collapsed it flips to point toward expanding, in both renderers and in the
server script that toggles the state. The design-language note that said the rail is
words only is updated to record the owner decision: labels are words, the collapsed rail
may carry icons.

**Build in:** the server navigation definition (an icon path per entry replacing the
letter mark), both rail renderers (inline SVG from that data, aria-hidden, sized by CSS),
both collapsed stylesheets plus the server toggle script (arrow rotation tied to the
collapsed state, reduced-motion aware), the design-language note, and the tests that pin
navigation, rail marks, shell markup and the server fallback. Rebuild the committed SPA
bundle once and prove the built desk from the Python server alone.

**Blocked by:** none (follows 035-15, superseded marks only).

- [ ] A failing test first: both navigation consumers expose one unique icon path per
      entry and no letter marks remain.
- [ ] A failing test first: the collapsed state rotates the toggle glyph in the SPA
      stylesheet and the server sheet/script, with the accessible label still naming the
      next action.
- [ ] The collapsed rail renders icons at 68px without overflow in dark and light, SPA
      and server.
- [ ] The expanded rail is unchanged (labels, tooltips, active edge, count badge).
- [ ] The full local gate passes; the committed bundle is rebuilt once from these sources.
- [ ] Evidence: screenshots of expanded/collapsed rails with icons and correct arrow
      direction (dark and light, SPA and server), under `docs/evidence/2026-11-29-surgical/`.
