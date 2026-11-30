# 035-20: Edit a source where the source is listed

**What to build:** Every place a source is listed carries its own Edit control, and
editing happens in place, not on another page. In Settings, the Workbook, Calendar and
Mail rows each expand an inline editor on the row itself (a native disclosure control
styled as a button, so it works with the script off): Workbook shows its change/pick
action and the data-mapping entry; Calendar shows its file path field plus pick, upload,
re-test and reset actions wired to the existing bridge endpoints; Mail shows its folder
and address fields directly, with no buried disclosure below the card. The
walkthrough/calendar page stays as documentation, but Settings no longer sends the owner
there to edit. On the Plugins page, every installed tracker row carries an Edit control
that opens the existing setup sheet for that instance in one click, without going through
the plugin detail page. Nothing else about these surfaces moves; the old deep paths stay
working.

**Build in:** the Settings tools card (three rows turn into inline editors reusing the
existing forms and endpoints; the separate mail disclosure folds into its row; the
calendar link becomes the inline editor plus a plain setup-guide link), the styles for
the in-row editor summary/panel (tokens only), the Installed page (an Edit control per
instance row opening the existing instance setup sheet in edit mode, with the instance
data read it needs), and the tests: server settings view pins (each row exposes the
editor and its fields, no-JS form posts intact) and marketplace component tests (Edit
opens the sheet in one click). No new dependencies.

**Blocked by:** none.

- [ ] A failing server-view test first: each of the three source rows renders an inline
      editor control with its fields/actions; the mail folder and address post from inside
      the row; the calendar path/upload/retest/reset post from inside the row.
- [ ] A failing component test first: an installed tracker row exposes Edit, and one click
      opens the setup sheet preloaded with that instance.
- [ ] With the script off, every editor opens and every form posts and returns with its
      notice, exactly as before.
- [ ] No source edit requires leaving the surface it is listed on; the walkthrough page
      remains reachable but is not the edit path.
- [ ] The full local gate passes; the committed bundle is rebuilt once from these sources.
- [ ] Evidence: screenshots of the three expanded inline editors (dark and light) and the
      one-click tracker edit from Installed, under `docs/evidence/2026-11-29-surgical/`.
