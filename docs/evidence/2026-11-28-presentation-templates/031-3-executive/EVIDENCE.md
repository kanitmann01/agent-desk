# Evidence: the Executive review template complete (spec 031 ticket 031-3), 2026-11-28

Ticket: kanitmann01/agent-desk#339 (`031-3: Executive review: fourteen
roles, rendered and checked`), parent spec
`specs/031-three-presentation-templates.md` (#322). Branch
`ticket/031-3-executive`, cut from origin/main at `6dbde147`. All work
happened in the worktree
`D:/20-projects/Personal Agents/.worktrees/031-3-executive`, isolated
desk: the specimen runs used a fresh temp templates folder
(`AGENTDESK_TEMPLATES` pointed at a `mktemp -d` directory inside the
script), never the real data folder, the real keychain or a real model
key. Every render took the render lock
(`D:/20-projects/Personal Agents/.scratch/render.lock`, worktree name +
timestamp inside, deleted after), ran serially, and killed stray
POWERPNT processes first.

Machine: Windows 10.0.26300 x64, Python 3.14, PowerPoint COM registered,
LibreOffice at `C:/Program Files/LibreOffice/program` (not on `PATH`;
the LibreOffice legs prepend it), `pdftoppm` 1.87.

## 1. The fourteen roles, seam-tested first (TDD)

The tests went red first and the code followed; every run below was a
single test file while the walks were live, then the full suite after
GO.

- `tests/test_presentation_executive.py`:
  - the shell carries fourteen layouts, one per role, in order
    (`test_the_executive_shell_carries_the_fourteen_layouts`);
  - every box of every layout row, every content region and the footer
    inside the half-inch margin (`test_every_executive_box_stays_inside_the_half_inch_margin`);
  - no type below its floor: scale roles against the spec floors,
    every `sz` in both shells at 1200 or above
    (`test_no_executive_type_is_below_its_floor`);
  - no gradient (`gradFill`) and no underlined run anywhere in the
    shells (`test_no_executive_layout_uses_a_gradient_or_an_underlined_title`);
  - dark and light differ only in colour: recolouring dark's parts with
    light's six palette values reproduces light, box for box
    (`test_dark_and_light_differ_only_in_colour`);
  - colours only from the palette on the shell and on the fourteen
    written slides (`test_the_executive_shell_uses_palette_colours_only`,
    `test_a_written_deck_uses_palette_colours_only`);
  - each role laid out to its cap: a fourteen-slide deck (eight agenda
    items, five bullets, three columns of four points, five criteria
    against three options, a six-row table, four figures, one big
    number, eight bars, six milestones, six matrix items, four pillars,
    three asks) reads back from inspect exactly in order
    (`test_every_role_laid_out_to_its_cap_reads_back_in_order`);
  - the outline tool takes the new roles and refuses a body that misses
    its role's shape with a 422 that names the cap: agenda under three
    items, nine bars, and a role the recipe does not have
    (`test_create_refuses_an_agenda_under_its_floor`,
    `test_create_refuses_a_bar_exhibit_over_its_cap`,
    `test_create_refuses_a_role_the_recipe_does_not_have`), and a
    metrics slide goes through `presentation_create` and reads back
    whole (`test_create_through_the_tools_writes_a_new_role`);
  - the committed thumbnails are 320x180 and hash-match the render pass
    (`test_the_committed_thumbnails_are_fresh_renders_at_320_by_180`).
- `tests/test_presentation_fit.py`, one test per rule:
  - `test_a_table_one_row_too_long_continues_with_the_same_header`
    (eight rows: six stay, two move to a continuation slide with the
    same header; the note names the slide and what moved);
  - `test_a_text_role_shortens_once_then_continues` (an agenda is
    shortened once, then continued; the notes say so);
  - `test_an_exhibit_over_its_cap_drops_its_last_item` (ten bar values:
    eight stay, the last two are dropped, the note names the slide).
  Red runs recorded before the fit module grew the per-role rules: all
  three failed (`assert 1 == 2` continuations, missing notes, missing
  drops) before the change.
- `tests/test_presentation_render.py`: two product defects the render
  pass found, each fixed failing-first (see section 3).

Byte pins: the starter's two shells remain byte for byte what main
ships (`test_the_committed_starter_shells_are_byte_for_byte_main`). The
Executive review shells are pinned part by part in
`EXECUTIVE_PART_SHA256`; pins were regenerated after the layout table
grew from three rows to fourteen with:

    python -I -c "...build_executive_shell...hashlib.sha256 over read_parts..."   # see the pin block's comment in the test file

## 2. The specimen deck: created, inspected, rendered, 56 images

Command (from the worktree root, under the render lock, no other
PowerPoint running):

```bash
python -I docs/evidence/2026-11-28-presentation-templates/031-3-executive/specimen.py \
  > docs/evidence/2026-11-28-presentation-templates/031-3-executive/specimen-transcript.txt
```

The script drives the real tool surface: a synthetic Executive review
pack in a temp folder (shells from the layout-table builder, one recipe
per variant from `executive_recipe`, manifest declaring the deck tools;
the plugin itself ships in ticket 031-7), then for each variant
`presentation_create` from the hand-written fourteen-role cap outline,
`presentation_inspect`, `presentation_render` through PowerPoint COM
(the pipeline's own choice), and a second render through LibreOffice
entered via the runner seam. 14 slides x 2 variants x 2 renderers = 56
images. Transcript: `specimen-transcript.txt`.

- Deck (dark): `specimen/dark/deck.pptx`, 48,505 bytes, 14 slides;
  inspect `ok: true`, no problems; the read-back equals the outline in
  order (also asserted by the cap test);
  PowerPoint: `specimen/dark/preview/deck.pdf` + `slide-01.png` ..
  `slide-14.png`; LibreOffice: `specimen/dark/preview-libreoffice/`
  the same.
- Deck (light): `specimen/light/deck.pptx`, 48,494 bytes; identical
  outcome, both renderers.

## 3. Two product defects the LibreOffice legs caught (fixed failing-first)

The first full pass rendered both variants through PowerPoint but every
LibreOffice leg returned `"Previews are unavailable."` Bisecting by
hand (the same argv from Git Bash worked, from `subprocess.run` it
died) found the chain:

1. A bare `soffice` on PATH resolves through Windows PATHEXT to
   `soffice.COM`, which will not run headless. The command now asks for
   `soffice.exe` first
   (`test_the_libreoffice_command_prefers_the_exe`).
2. `soffice.exe` fast-fails with `0xC0000409` when CreateProcess'd with
   long or spaced paths: its own spaced install path, and this
   evidence tree's deep deck and output paths. This machine's D:
   volume has 8.3 alias generation disabled
   (`GetShortPathNameW` returns the long path unchanged), so
   shortening alone could not save the deep paths. The render now
   shortens every argv path to its 8.3 alias where one exists and
   stages the LibreOffice conversion through a short temp dir on the
   system drive: the deck is copied in, converted, and the PDF and
   images move back into the caller's folder
   (`test_libreoffice_renders_a_deck_from_a_deep_path`,
   `test_the_windows_libreoffice_command_uses_short_paths`).
   A `cmd.exe /c` wrapper was tried first and dropped: cmd's `/c`
   quote rules mangled the same argv differently per invocation shape.

After the fix the full pass was rerun clean; the transcript above is
from that rerun. Product hazard, recorded not coded: the pipeline's
PowerPoint choice is unaffected by any of this, and a failed render
still honestly reports "Previews are unavailable."

## 4. The checklist verdicts: 56/56 by the measuring instrument

The reviewer pass ran as a measuring instrument
(`check_images.py`, committed, repeatable) over the exact bytes each
renderer produced (2000x1125, 150 dpi; LibreOffice's raster is one
pixel wider and is cropped): margin ring, clipping, title/content band
disjointness, glyph heights against the point floors, per-layout item
counts (eight agenda items, five bullets, three columns, the accent
header band with readable header text, five or six grid rows, the
takeaway line, four accent figures, a 72 pt figure, eight bars and
labels over the baseline, the roadmap line with six dates and six
milestones, both matrix axes with six dots and labels, four pillar
bands, three asks). Transcript: `image-verdicts.txt`. All 56 images
pass every item; the exact contrast arithmetic:

- dark: text 16.12:1, accent 6.22:1, muted 7.06:1, header text 6.22:1
- light: text 15.28:1, accent 6.18:1, muted 7.06:1, header text 6.18:1
  (floor 4.5:1)

Honest note (the same pattern 031-2 recorded): the reviewing agent in
this session has no image input, so no literal eyeball pass happened.
The verdicts above come from the measuring instrument plus the exact
contrast arithmetic, not from vision. The vision pass stays open: a
vision-capable reviewer should look at the 56 committed PNGs before
merge; the repo's review step (an agent that did not write the code)
is the natural place.

## 5. Thumbnails

`regenerate_thumbs.py` is the one command: it downscales slide 8 of the
render pass (the metrics strip, a real content slide) to 320x180
through `thumbs.thumbnail_from_render`, whose bytes are a pure function
of the render, and writes `thumbs/dark.png` and `thumbs/light.png`.

    python -I docs/evidence/2026-11-28-presentation-templates/031-3-executive/regenerate_thumbs.py

The pin test re-derives the expected bytes from the committed render
and fails when a committed thumbnail differs (hash equality). When the
deck changes, `specimen.py` re-renders first, then the command
re-derives the thumbs; the pack's own thumbnail entry ships with the
plugin in ticket 031-7 and will serve these files.

## 6. Gates on the final head

Recorded in the PR body: `python tools/docstring_gate.py` (exit 0),
`python tools/naming_guard.py` (NAMING GUARD PASS), the full pytest
suite, and `python tools/ci_local.py` (7/7 gates passed, CI PASS).
