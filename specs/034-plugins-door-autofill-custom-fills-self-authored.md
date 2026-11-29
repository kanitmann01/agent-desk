# Spec 034: The plugins door that always opens

**Status:** delivered 2026-11-28 (tickets #401-406, PRs #410, #412, #413, #414, #415, #417; gate 7/7; browser evidence under docs/evidence/2026-11-28-plugins-door/).
`GLOSSARY.md` is the vocabulary. Builds on Spec 006 (wizard finish line, file selection
capability), Spec 016 ticket 016-10 (self-improving skills), and Spec 025 (executive
plugin choices).

## Problem Statement

The founder asked for the plugins feature to work: "the autofill, the custom fills, I am
getting no wizard available a lot of time. Where the app makes its own plugin (how hermes
auto improves its skills)."

Walking the real app on a fresh desk (2026-11-28) shows why it feels dead:

1. **The wizard walk cannot finish on most paths.** A manager describes a tile ("last
   week's sales by region from my sales workbook every morning"), answers every question
   the walk asks, and the walk asks the same questions again. Forever. The engine folds a
   question whose path has one legal answer (a look with a single member is never asked),
   but the choice resolver still demands that folded field's value before it builds. 19
   of the 24 source-and-show walks can never reach a preview. Only "The rows behind it"
   (table or list look) and the notes-file walks finish. This is the "no wizard
   available" the founder keeps hitting.
2. **The fill only exists behind an AI connection.** With no AI connection saved, the
   describe door silently downgrades to the plain walk: nothing is ever filled in, and
   the desk's own reading of the description (a workbook named in the words, a schedule
   named in the words) is thrown away.
3. **The walk accepts only the offered choices.** A manager who wants her own file
   pattern, her own web address, or her own schedule has nowhere to type it. The offered
   radio vocabulary is the whole world.
4. **The desk never makes plugins for itself.** It makes skills for itself (spec 016):
   a repeated ask becomes a desk-made skill, ledgered and undoable. A repeated tile ask
   produces nothing of the kind; the desk cannot turn "I keep asking for this tile" into
   a tile.

## Solution

One wave, four deliverables, all on the existing seams:

1. **Every walk finishes.** The resolver mirrors the fold rule: a field the walk never
   asks cannot block the build. Answering exactly the questions the walk asks must always
   reach a preview (or an honest escalation), for every source and show in the
   vocabulary. This is the P1.
2. **A fill that works without AI.** The desk fills what it can tell from the
   description's own words, deterministically, whenever AI is absent or the model fails:
   a workbook or file named fills source and detail, a schedule named fills update, a
   show named fills show. What it cannot tell stays open. The fill dialog, the
   "filled in from your description" note, and the per-field reasons all work the same
   with and without AI.
3. **Custom fills.** Every question whose composer can legally honor a typed value
   (file pattern, web address, update schedule) gains a "Something else" answer: a
   free-text field checked against the same bounds the composer already enforces. An
   illegal custom value is refused on the page with the reason, never silently dropped,
   and never widened past what the validator allows.
4. **The desk makes its own plugin.** The same consolidation pass that creates desk-made
   skills now also authors plugins: a repeated tile ask that the wizard engine can build
   becomes an installed, desk-made plugin, ledgered and undoable, gated by its own
   switch. Compile failure keeps today's proposal-card behavior; nothing installs
   broken, nothing fails silently.

## User Stories

1. As a manager, I want the wizard to reach a preview after I answer every question it asks, so that describing a tile actually produces a tile.
2. As a manager who picked "How it moved" for a workbook tile, I want the walk to build from the three answers I gave, so that the most natural ask is not a dead end.
3. As a manager on a fresh desk with no AI connection, I want the desk to fill in what it can tell from my own words, so that the walk opens part-answered instead of blank.
4. As a manager with an AI connection, I want the fill to still work when the model is unreachable, so that a network failure does not blank my walk.
5. As a manager reading the fill dialog, I want one short reason under each filled choice, so that I can check the desk's reading against my intent.
6. As a manager whose description names no schedule, I want the update question left open, so that the desk never invents a refresh time I did not ask for.
7. As a manager who wants a tile to read `reports/*.xlsx` instead of the offered pattern, I want to type my own file pattern as the answer, so that the tile watches my files.
8. As a manager who wants a web tile on a specific address, I want to type the address instead of settling for the placeholder, so that the tile reads the page I care about.
9. As a manager who wants a refresh every thirty minutes, I want to type that schedule, so that the tile updates when I need it, not only at the offered times.
10. As a manager who types an unbuildable custom value, I want the page to refuse it with the reason in plain language, so that I understand what the tile can never watch.
11. As a manager searching or browsing a category, I want the describe door present there too, so that the wizard is reachable wherever I am in the Plugins surface.
12. As a manager whose desk has no AI connection, I want the door to say "add an AI connection to fill these in" instead of silently downgrading, so that I know the walk still works without it.
13. As a manager, I want my own answers to win over any fill, so that correcting a filled choice is never undone by the desk.
14. As the desk, when the same tile ask reaches the repeat threshold and it can be built inside the vocabulary, I want to build and install it myself, so that the manager finds the tile already made.
15. As a manager, I want every plugin the desk made for itself recorded in the ledger with an undo, so that autonomy is always reversible.
16. As a manager, I want desk-made plugins marked as made by the desk in the Installed list, so that I know which tiles I asked for and which the desk authored.
17. As a manager, I want a switch that turns self-authored plugins off, so that the desk only ever makes tiles when I say so.
18. As a manager, I want the desk to keep today's proposal card when it cannot build the repeated ask, so that a refusal never becomes a silent nothing.
19. As a technical owner, I want the desk-made plugin judged by the same validator as every other plugin, so that the desk never vouches for its own output.
20. As a manager, I want the desk-made plugin to start in pilot mode like any other new plugin, so that nothing new is trusted before I have seen it.
21. As a no-JS visitor, I want the whole walk, the custom answers and the filled choices to work with plain form posts, so that the wizard never depends on JavaScript.
22. As a manager reading the approved screen, I want the same consolidated summary as any wizard install (what it does, what it reads, what it can never do), so that desk-made and manager-made plugins are held to the same honesty.

## Implementation Decisions

- **The fold rule is one rule, stated once.** The question builder folds a path step
  with a single legal answer; the resolver must accept the same fold: when a field has
  exactly one legal value on the chosen path and no explicit answer, the fold's value is
  the answer. The walk-completion invariant is a property at the engine seam: for every
  source and every show the vocabulary offers, answering exactly the questions
  `questions_for_answers` asks leaves no open field in `resolve_choice`.
- **No new loop step.** Plugin self-authoring rides the existing consolidation pass in
  the skills step. The step order stays seven steps; the step-order pins are untouched
  (spec 016 lesson: inserting steps breaks every pin).
- **Self-authoring mirrors the skills pattern exactly.** The consolidator's direct path
  gains a plugin branch gated by its own settings switch, default on, read per pass.
  The branch compiles the pattern's representative text through the wizard engine with
  the same connection resolution the wizard surface uses, validates through the shared
  validator, installs through the plugin runtime with source "desk" and desk provenance
  on the record, then records one ledger entry whose undo uninstalls the plugin, plus
  one audit row. An unrecordable ledger entry un-installs, exactly like an unrecordable
  skill creation un-creates. A compile or validate failure leaves today's behavior
  (proposal card) untouched.
- **Provenance rides the install record, not the lockfile format.** The lockfile's
  recorded shape gains an optional maker field; absent values read as manager-made, so
  existing installs come forward unchanged and no migration runs.
- **The deterministic fill is a pure function over the description.** It runs before the
  model is consulted; when a model answer exists it wins only on fields the description
  itself did not determine. Its reasons carry "matched the words in your description" so
  the fill screen never implies a model was asked when one was not. It never fills a
  field the description does not support, and it never widens beyond the vocabulary
  tables: it selects members, it does not invent them.
- **Custom answers use the composer's existing bounds.** A typed file pattern must be a
  clean workspace-relative glob of the same shape the composer accepts; a typed web
  address must be an absolute http(s) URL and becomes the one-host optional permission
  the consent sheet already shows; a typed schedule must resolve to a clock update the
  activation-event composer already accepts. Refusals name the bound in plain language
  and stay on the page with the typed value kept. A custom value is still checked
  through `resolve_choice` and the validator; the wizard never vouches for its own
  output.
- **Availability explains itself.** The availability answer gains a reason next to the
  flag: no AI connection saved, or connection present. The door renders the
  no-connection case as an honest invitation ("add an AI connection to fill these in")
  with the walk one click away, instead of a silent downgrade; the deterministic fill
  still runs for the walk itself in both cases.
- **The describe door is on every catalog route.** Discover, Search results and each
  category page render the same door; the wizard is reachable from wherever the manager
  is in the Plugins surface.
- **Backward compatibility is exact.** Existing sessions load unchanged (the document
  reader already tolerates absent keys); the JSON contract for `/wizard/start` keeps its
  201 shape with the reason field added; the approved screen, escalation screen and
  consent flow are untouched.

## Testing Decisions

- **A good test pins behavior at the highest existing seam**, not internals: what the
  walk asks, what a completed walk builds, what the desk installs, what the ledger
  records. Nothing asserts on private helpers.
- **Engine seam:** the walk-completion property across the whole source-and-show table,
  plus custom-answer acceptance and refusal cases. Prior art: the wizard engine tests.
- **Server harness HTTP seam:** a full walk over real HTTP for a previously-dead combo
  reaches preview and approval installs; the availability answer shape for both
  connection states; the custom-answer form and JSON contracts; the desk-made install
  and its ledger entry and undo. Prior art: the server wizard tests and the
  spec-006 harness tests.
- **Consolidation seam:** with the switch on, a repeated tile ask installs a desk-made
  plugin with ledger and audit rows and an undo that removes it; with the switch off,
  today's card; with an unbuildable ask, today's card. Prior art: the repetition tests
  from the self-improving-skills ticket.
- **SPA component seam:** the door on all three catalog routes, the no-connection
  invitation, the custom-answer field's refusal copy, the fill rows with reasons.
  Prior art: the describe-door component tests.

## Out of Scope

- New vocabulary members (sources, shows, looks, update modes). The wave moves choices,
  it does not add them.
- Class A-C plugins, marketplace structure, publisher studio, signed policy: untouched.
- Escalation triage (the feature-request inbox card) beyond today's behavior.
- Peer sharing of desk-made plugins.
- Any change to the agent loop's step list, interval, or lock discipline.

## Further Notes

- The dead-walk reproduction and the 19/24 measurement were taken live on a fresh desk
  on 2026-11-28; the engine-level property test reproduces it without a browser.
- The desk-made default (switch on) mirrors the skills precedent (its switch shipped
  on); the manager can turn it off in Settings, and the ledger keeps every autonomy
  action reversible. This is the point to veto if the founder wants self-authored
  plugins opt-in instead.
- The consolidation pass may add one model-free build attempt per run; a build that
  needs repairs uses at most the existing repair budget and never blocks the pass.
