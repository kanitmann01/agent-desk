# Evidence: the Minimal template, fourteen roles, rendered and checked (spec 031 ticket 031-5), 2026-11-28

Ticket: kanitmann01/agent-desk#341 (`031-5: Minimal: fourteen roles,
rendered and checked`), parent spec `specs/031-three-presentation-templates.md`
(#322). Branch `ticket/031-5-minimal`, cut from origin/main and merged
with origin/main twice along the way (the Executive review template's
fourteen roles, #411, landed mid-flight and is kept side by side; the
Working session template had not landed by the time this branch was
pushed). All work happened in the worktree
`D:/20-projects/Personal Agents/.worktrees/031-5-minimal`, isolated desk:
the specimen pass used a fresh temp templates folder
(`AGENTDESK_TEMPLATES` pointed at a `tempfile.mkdtemp` dir inside
`specimen.py`), never the real data folder, the real keychain or a real
model key. No walk ran while work was under way; the render lock in
`D:/20-projects/Personal Agents/.scratch/render.lock` was taken for every
render and released after.

Machine: Windows 10.0.26300 x64, Python 3.14, PowerPoint COM registered,
LibreOffice at `C:/Program Files/LibreOffice/program/soffice.exe`
(prepended to `PATH` for the LibreOffice legs), `pdftoppm` 1.87.

## 1. The shell: fourteen layouts, both variants, from one builder

The Minimal template is added to the layout-table system as its own
constants and one builder call, exactly the way ticket 031-3 added the
Executive review: `MINIMAL_LAYOUT_TABLE` (fourteen rows, one per role),
`MINIMAL_REGIONS`, `MINIMAL_PALETTE` (warm graphite ground, one
terracotta accent; five colour roles, dark and light two value sets of
the same roles), `MINIMAL_TYPE_SCALE`, `MINIMAL_FONTS` (Segoe UI Light
for display, Segoe UI for text, per the spec), `MINIMAL_TEMPLATE`,
`build_minimal_shell`, and `minimal_recipe` (the writer's rule per role).
The builder gained one line: a layout-table row may name its own title
face, so the statement cover draws in the display face while the other
titles draw in the heading face.

The template's character, and where the ticket's display floors live:

- Statement cover: the Title Slide layout's title placeholder carries
  44 pt in Segoe UI Light (`sz="4400"`, asserted in tests).
- Section divider with one oversized number: the writer draws the
  section's order in the deck, zero padded (`01`, `02`, ...), in the box
  the recipe's `slots.num` names, at 96 pt (`sz="9600"`) in Segoe UI
  Light, in the accent: the slide's one accent element. A template whose
  section rule names no `num` box (the Executive review, the starter)
  draws nothing, so their decks are unchanged (the Executive suite still
  passes untouched).
- One figure that fills a slide: the `bignum` role draws its value at
  72 pt in Segoe UI Light and the accent over the label in muted and one
  sentence.
- A quote: the `quote` role (new in the tool surface's role list) draws
  the quotation at 32 pt in Segoe UI Light and the attribution under it
  at 16 pt in the accent.
- Few elements: the fourteen layouts carry placeholders only (no mark,
  no rule, no accent element; asserted by
  `test_minimal_layouts_carry_no_rule_and_no_accent_element`), and the
  written cap deck carries at most one rule and one accent element per
  slide (asserted by
  `test_a_slide_draws_at_most_one_rule_and_one_accent_element`: a rule
  is a flat rectangle, the exhibits draw exactly their own, the accent
  sits on one named element per slide).

## 2. Structural tests, one per rule, both variants

`tests/test_presentation_minimal.py` (24 tests, all green). They were
written first and failed before the implementation (the import of
`MINIMAL_FONTS` was the first red):

- Fourteen layouts in order, both variants
  (`test_the_minimal_shell_carries_the_fourteen_layouts`).
- Every box inside the half-inch margin: all fourteen rows' boxes, the
  body placeholders, every region the recipe names, the footer
  (`test_every_minimal_box_stays_inside_the_half_inch_margin`).
- No type below its floor: the scale against the spec's floors and the
  ticket's own (cover 44, divider number 96), and every `sz` in every
  shell part at 12 pt or more; the cover's 44 pt and Segoe UI Light
  asserted in the XML
  (`test_no_minimal_type_is_below_its_floor`).
- No gradient, no underlined title
  (`test_no_minimal_layout_uses_a_gradient_or_an_underlined_title`).
- Colours only from the palette, in the shells
  (`test_the_minimal_shell_uses_palette_colours_only`) and on the written
  cap deck (`test_a_written_deck_uses_palette_colours_only`).
- Dark and light differ only in colour: recolouring dark with light's
  six palette values gives light, part for part
  (`test_dark_and_light_differ_only_in_colour`).
- Contrast floor: text, muted, and header-text-on-accent each at least
  4.5:1 in both variants
  (`test_the_minimal_palette_meets_the_contrast_floor`).
- The shells are deterministic and pinned part by part
  (`test_the_minimal_shells_are_deterministic_and_pinned`;
  `MINIMAL_PART_SHA256`, regenerated with the one-liner recorded at the
  pins' comment in the test file).
- The package is sound apart from the sample slide the writer drops
  (`test_the_minimal_shell_is_a_sound_package`).

## 3. The cap deck reads back whole

`test_every_role_laid_out_to_its_cap_reads_back_in_order` writes a
fourteen-slide deck with every role at its cap from the spec (eight
agenda items, five bullets, three columns of four points, five criteria
against three options, a six-row table with a takeaway, four figures,
one big number, eight bars, six milestones, six matrix items, one quote
with its attribution, three asks) and asserts the inspect read-back
equals the outline, slide by slide, in order. The divider reads back
`["Where the quarter landed", "01"]`. The written divider carries
`sz="9600"` and Segoe UI Light
(`test_a_written_divider_carries_the_oversized_number`).

## 4. Fit for the roles this template adds (bignum, quote)

Fit was extended with the one-paragraph roles
(`SINGLE_LINE_FITS` in `src/nexuusbot/presentations/fit.py`): a sentence
too long for its box is shortened once (the shorten seam is called once;
the fit note names the slide), and what the box still cannot hold moves
to continuation slides that keep the body's context (the figure and its
label for `bignum`, the attribution for `quote`), the way a table's
continuation repeats its header. The budget prefers the rule's drawn
size (`body.minPt`) over the caller's generic floor, then falls back to
the caller and finally 18 pt, so the tool path's 14 pt floor cannot make
a 32 pt quote or an 18 pt bignum sentence look smaller on paper than it
draws. One test per rule, each failing before the change:

- `test_a_long_bignum_sentence_shortens_once_then_moves_to_the_next_slide`
- `test_a_long_quote_shortens_once_then_moves_to_the_next_slide`
- plus the guards: a fitting sentence is left alone
  (`test_a_bignum_sentence_that_fits_is_left_alone`) and a fitted pair
  still validates and reads back whole
  (`test_a_written_continuation_still_validates`).

## 5. The tool seam for `quote`

`quote` joined `ROLES` and the body cleaner in
`src/nexuusbot/presentations/tools.py`: a quote slide needs a quote (the
attribution optional), else a named 422. Tests:
`test_create_through_the_tools_writes_a_quote` (create through
`presentation_create`, inspect reads the quote and its attribution
back), `test_create_fits_a_300_character_quote_at_the_rule_size` (the
review's tool-seam regression: exactly 300 characters, two quote slides,
shorten and continuation notes, clean package),
`test_create_refuses_a_quote_without_its_text`,
`test_create_refuses_a_role_the_minimal_recipe_does_not_have` (pillars
against Minimal is a named refusal).

## 6. The specimen pass: 56 images, each with a verdict

Command (from the worktree root; the script takes the render lock, kills
stray POWERPNT processes, and runs every render serially):

```bash
python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/specimen.py \
  | tee docs/evidence/2026-11-28-presentation-templates/031-5-minimal/specimen-transcript.txt
```

Fourteen slides, both variants, through the real tool surface
(`presentation_create`, `presentation_inspect`, `presentation_render`)
from a synthetic Minimal pack in a temp folder. Both inspects returned
`ok: true` with empty problems and 14 slides. The pipeline rendered each
deck through PowerPoint COM (its own choice on this machine); each deck
was rendered again through LibreOffice via the runner seam.

- Deck (dark): `specimen/dark/deck.pptx`; PowerPoint PDF + PNGs in
  `specimen/dark/preview/`; LibreOffice PDF + PNGs in
  `specimen/dark/preview-libreoffice/`.
- Deck (light): `specimen/light/deck.pptx`; same, both renderers.
- 14 slides x 2 variants x 2 renderers = 56 images, all committed here.

(The transcript's LibreOffice blocks print their image paths relative to
the variant folder rather than the specimen root; the files themselves
sit under `specimen/<variant>/preview-libreoffice/`, as committed.)

### The checklist verdicts

The reviewer pass ran as the measuring instrument `check_images.py` over
all 56 images (2000x1125, 150 dpi): per image the outer half-inch holds
background pixels only (margin and clipping); the title band carries
text with glyph spans at or above its floor (44 pt cover, 32 pt
headings, 40 pt closing); the divider's number is drawn in the accent
and stands 96 pt tall; the grids show their accent header band with
readable header text inside it, their five or six rows, and the takeaway
line; the metrics show four accent values with labels and changes; the
big number stands 72 pt in the accent with its label and sentence; the
bars show a muted baseline, eight accent bars, numbers over and eight
labels under; the timeline shows its line, six dates, six milestones;
the matrix shows both axes, six accent dots and their labels; the quote
stands large with its accent attribution; the closing shows three asks.
Title and content bands are disjoint on every slide. Exit code 0, no
FAIL. Transcript: `image-verdicts.txt` (58 lines: two contrast lines,
56 verdicts). The independent review's P2 fix changed the bignum value
to the display face, so the specimen pass, all 56 images and both
thumbnails were regenerated; the verdict stayed 56/56 PASS.

Contrast arithmetic (exact, from the palette):
- dark: text 16.74:1, accent 7.84:1, muted 6.88:1, header text 7.84:1
- light: text 15.97:1, accent 5.55:1, muted 5.44:1, header text 5.55:1
(floor 4.5:1)

Honest note: the reviewing agent in this session has no image input (the
provider drops images for this model), so no literal eyeball pass
happened. The verdicts above come from the measuring instrument plus the
exact contrast arithmetic, not from vision. The vision pass stays open:
a vision-capable reviewer should look at the 56 committed PNGs before
merge; the repo's review step (an agent that did not write the code) is
the natural place, as tickets 031-2 and 031-3 recorded before this one.

## 7. Thumbnails, pinned

Slide 9 of the specimen pass (the big number, a real content slide) is
the thumbnail source. One command regenerates both committed thumbs:

```bash
python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/regenerate_thumbs.py
```

`thumbs/dark.png` and `thumbs/light.png` are 320x180 (asserted), and
`test_the_committed_thumbnails_are_fresh_renders_at_320_by_180` re-derives
them from the committed render and compares sha256, so a stale thumb
fails the test.

## 8. Side-by-side with the siblings

The Executive review's constants, recipe, writer roles and tests are
untouched; its suite passes on this branch unchanged. The writer's
section numeral and quote branches are guarded by their recipe slots, so
the starter and the Executive review draw nothing new. The Working
session template had not landed on origin/main when this branch was
pushed; its ticket can add `steps` beside `quote` the same way.

## 9. Independent review round, 2026-11-28

The independent review returned "fix first" on PR #420 with two P1/P2
items and three P3 suggestions. Fix commit:
`f3e2d045c95ba05d2902b36e3496e39bdd8283c0` (`031-5 review: fit at the
drawn size and use the display face`). The evidence refresh is the
following commit.

### P1: the rule's drawn size wins

Before the fix, `_fit_single` let the caller's generic `min_pt=14` win
over the quote rule's 32 pt, so the tool path kept a 300-character quote
on one slide. Red run (recorded in `review-red.txt`):

```text
FAILED tests/test_presentation_minimal.py::test_create_fits_a_300_character_quote_at_the_rule_size
E       AssertionError: assert 1 == 2
FAILED tests/test_presentation_minimal.py::test_a_written_bignum_value_uses_the_display_face
```

The fix is the reviewer's precedence, exactly:
`min_pt = int(box.get("minPt") or min_pt or 18)`. It applies to both
single-line roles, so the bignum sentence's named 18 pt box also wins.
The new tool-seam test drives `run_tool("presentation_create")` with a
300-character quote and asserts the original plus continuation, the
shorten and continuation notes, and `package_problems == []`. Green run
(recorded in `review-green.txt`): `2 passed in 0.22s`. The existing
bignum fit test now passes the caller's 14 pt floor explicitly, proving
the rule's 18 pt size still wins.

### P2: the bignum value uses the display face

The Minimal recipe's `bignum` slot now names `display_face`, so the value
run carries `<a:latin typeface="Segoe UI Light"/>`. The written slide 9
assertion failed red with Segoe UI and passes green. The 72 pt size was
approved by the reviewer and is unchanged.

Commands, from the worktree root:

```bash
python -m pytest tests/test_presentation_minimal.py::test_a_written_bignum_value_uses_the_display_face tests/test_presentation_minimal.py::test_create_fits_a_300_character_quote_at_the_rule_size -q
python -m pytest tests/test_presentation_minimal.py tests/test_presentation_fit.py tests/test_presentation_tools.py tests/test_presentation_executive.py tests/test_presentation_packs.py tests/test_presentation_pipeline.py tests/test_presentation_writer.py -q
python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/specimen.py
python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/check_images.py
python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/regenerate_thumbs.py
```

Targeted suites: 117 passed. Minimal suite: 24 passed. Regenerated
specimen: exit 0, 56 images. Regenerated verdicts: exit 0, 56/56 PASS,
no verdict flipped. Regenerated thumbnails: dark 5326 bytes, light 5346
bytes; the hash pin passes.

### P3 decisions

- The generated `src/nexuus_bot.egg-info/SOURCES.txt` line is removed
  from the branch diff; it is build output, not part of this change.
- The quote refusal now says `role quote needs a quote`, matching the
  writer's optional attribution (the smaller fix).
- The pre-existing `_split_bullet` unbroken-token tail-drop edge is
  unchanged and skipped, as the reviewer suggested.
