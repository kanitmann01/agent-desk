# 035-8: Settings sub-tabs share one kit and Activity joins the page

**What to build:** One small kit renders the Settings vocabulary, and the Activity sub-tab
uses it, so it reads as part of the Settings page: the six-link sub-tab bar with Activity
marked current (works without script), stamped cards with live-state stamps instead of
bare headings, notices through the shared status line with its role and length cap, the
shared link-group and table wrappers, and no dangling back link (the shell crumb and rail
own navigation). Content, filters, forms and behavior stay identical: every existing
visible word, the filter chips, the CSV link, the undo forms. The main Settings page
adopts the kit for its own duplicated table wrappers and its card scaffolding where the
conversion is mechanical; its pinned markers stay intact.

**Build in:** a new small kit module beside the views (card with header and stamp, bar
with an active entry, table wrapper, link group, toggle row moved here so the tooltip
ticket has one home), the Activity page converted onto it, and the mechanical conversions
inside the main settings view. Import direction must avoid the existing cycle between the
two views. Update the markup-pinning tests in the same commit, per the house rule.

**Blocked by:** None. Can start immediately.

- [ ] A failing kit test first: the kit emits the card, bar (with `aria-current` on the
      active entry), table and link-group markup the settings stylesheet already styles.
- [ ] A failing Activity test first: the page renders the bar with Activity current, its
      sections as stamped cards, its notice through the shared status line, and no back
      link; every pre-existing visible word still renders.
- [ ] The undo failure path lands as an alert-kind notice; filter chips and CSV survive.
- [ ] The main Settings page renders identically where its conversion is mechanical
      (existing section pins pass unchanged; the bar anchors pin extended in the same
      commit if anchors gain attributes).
- [ ] The activity, settings sections, settings API and route-table test families pass.
- [ ] Evidence: screenshots of the Activity sub-tab (bar, stamped cards, notice) and the
      main Settings page in dark and light, under `docs/evidence/2026-11-29-surgical/`.
