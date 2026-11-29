# 034-5: The desk makes its own plugin

**What to build:** The consolidation pass that creates desk-made skills also authors
plugins. When a repeated ask reaches the proposal threshold and reads as a tile ask, and
the settings switch for self-authored plugins is on (default on, mirroring the skills
switch), the desk compiles the pattern's representative text through the wizard engine
(with the deterministic fill from 034-2 so this works without AI), validates through the
shared validator, and installs through the plugin runtime with source "desk" and desk
provenance on the install record. One ledger entry records it with an undo that
uninstalls; one audit row rides along; an unrecordable ledger entry un-installs, exactly
like an unrecordable skill creation un-creates. A compile or validate failure keeps
today's proposal card. Desk-made plugins are marked in the Installed list and start in
pilot mode like any new plugin. No new agent loop step: the branch rides the existing
skills/consolidation step, and the step-order pins stay untouched.

**Build in:** the consolidator's direct path (the plugin branch beside the skill
branch), the loop wiring (switch read per pass, ledger callback), the settings page
(the new switch beside the skills switches), the plugin runtime's install record (an
optional maker field whose absence reads as manager-made, no migration), the Installed
list (the made-by line), and the repetition, server wizard, plugins and settings tests.

**Blocked by:** 034-1 (the build must resolve) and 034-2 (the desk compiles from
description words with no model).

**Status:** ready-for-agent

Red-first acceptance criteria:

- [ ] Failing repetition tests first: with the switch on, a repeated tile ask past the
      threshold installs a desk-made plugin whose record names the desk as maker; one
      ledger entry with undo true and one audit row exist; the undo uninstalls and the
      ledger marks it undone.
- [ ] With the switch off, or the ask unbuildable (out of vocabulary), today's proposal
      card behavior is byte-identical; a compile or validate failure never installs and
      never fails silently.
- [ ] An unrecordable ledger entry results in no installed plugin (the un-install
      mirrors the skills' un-create).
- [ ] Existing installs come forward unchanged (maker absent reads as manager-made); no
      migration runs.
- [ ] The Installed list shows the made-by line for desk-made plugins only; pilot mode
      applies as for any new plugin; removal works like any plugin's removal.
- [ ] The settings page carries the switch, its form post saves it, and the settings
      tests pass; the loop step-order pins pass untouched.
- [ ] Evidence: a screenshot of a desk-made plugin in the Installed list with the
      made-by line, and the ledger entry with its undo, under
      `docs/evidence/2026-11-28-plugins-door/`.
