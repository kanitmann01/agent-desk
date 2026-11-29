# Evidence: the Working session template, fourteen roles, rendered and checked (spec 031 ticket 031-4), 2026-11-28

Ticket: kanitmann01/agent-desk#340 (`031-4: Working session: fourteen
roles, rendered and checked`), parent spec
`specs/031-three-presentation-templates.md` (#322). Branch
`ticket/031-4-working`, cut from origin/main at `6dbde147`, later merged
with origin/main (the audit-5 re-walk docs). All work happened in the
worktree `D:/20-projects/Personal Agents/.worktrees/031-4-working`,
isolated desk: every run below used a fresh temp templates folder, never
the real data folder, the real keychain or a real model key. Renderer
work took the lock at `D:/20-projects/Personal Agents/.scratch/render.lock`
(worktree name + timestamp inside, 30-minute staleness takeover, poll
every 30 s), shared with the parallel 031-3 worktree per the ticket's
coordination rules.

Machine: Windows 10.0.26300 x64, Python 3.14.5, PowerPoint COM
registered, LibreOffice at `C:/Program Files/LibreOffice/program/`
(off `PATH`; the LibreOffice facts below pin the binary by path),
`pdftoppm` 1.87 on `PATH`.

## 1. The shells: fourteen layouts from one table

`build_working_shell` builds both variants from `WORKING_LAYOUT_TABLE`:
the twelve shared roles plus `steps` and `pillars`, one layout per role,
in role order (Title Slide, Agenda, Section, Bullets, Columns,
Comparison, Table, Metrics, Bars, Timeline, Matrix, Steps, Pillars,
Closing). Character, as built: a kicker label (WORKING SESSION, 12 pt,
tracked caps, muted) above every content title; thin muted rules under
the header band and between columns and pillars, never filled boxes; the
matrix field drawn on the layout itself, IMPACT reading up the left
edge (vert270), EFFORT right-aligned under the field, and the muted
cross dividing the quadrants. Franklin Gothic Medium headings, Arial
text (Georgia is declared for quotes and unused: this template has no
quote layout). The palette is warm where the Executive review is cool;
text 15.99:1 and 14.82:1, muted 7.05:1 and 5.10:1, header-on-accent
8.26:1 and 5.38:1 against the 4.5:1 floor.

Tests: `tests/test_presentation_working.py` (structural, both variants:
margins, floors, palette-only, dark equals light modulo colour, no
underline, no gradient, kicker label, matrix axes, starter bytes
unchanged, round trip through the tool surface, cap refusals, steps
order, matrix placement, pillar rules, thumbnails).

## 2. Two real defects found by the render pass, both fixed failing-first

1. **The subtitle placeholder's spelling.** The first PowerPoint render
   refused every deck built from the shell with `0x80070570` (the file
   or directory is corrupted and unreadable). Bisection against a
   known-good Executive deck: the raw shell was refused, LibreOffice and
   the package checks were not. Cause: the cover's subtitle placeholder
   wrote `<p:ph type="subtitle"/>`; the schema's enumeration value is
   `subTitle`, capital T. One wrong letter and PowerPoint rejects the
   whole package. Fix: `test_the_cover_subtitle_uses_the_schema_spelling`
   (fails on the old bytes), the builder and the writer's lookup now
   spell `subTitle`, the part pins were regenerated.

2. **The cover subtitle's drawn size.** With the shell opening, the
   rendered cover still failed the instrument: the subtitle wrapped to a
   second line at roughly display size and slid under its own box. The
   writer inherits placeholder sizes when the layout declares 14 pt or
   more, which works for titles; PowerPoint does not carry a layout's
   run size into a subTitle placeholder the same way, so the run drew at
   the viewer's default. Fix: the writer now writes the resolved size on
   the subtitle's run explicitly (the round-trip test asserts
   `sz="1800"` on the cover), and the deck was re-rendered.

## 3. Renderer state on this machine, recorded for the next pass

- The lingering-POWERPNT hazard from the parent evidence pack fired
  once: the first thumbnail render after the parallel agent's session
  produced no PDF. The evidence scripts now check for and end stray
  `POWERPNT.EXE`, and this week's second hazard: a stray `soffice.bin`
  makes every LibreOffice launcher die with `0xC0000409` until it exits.
  Both guards run under the render lock, so no concurrent automation is
  disturbed; the product's `render.py` stays honest and unchanged.
- `shutil.which("soffice")` resolves to `soffice.COM`, which exits
  `0xC0000409` under captured output; this soffice build also fail-fasts
  when its `-env:UserInstallation` profile sits on the long, spaced
  worktree path. The specimen's LibreOffice leg therefore enters
  `render_deck` through its runner seam and keeps the profile in a
  fresh, short, space-free temp folder. Verified: the same deck
  converts in seconds with a short profile path and fail-fasts with the
  worktree one, repeatedly.

## 4. The specimen: created, inspected, rendered, 56 verdicts

Commands (from the worktree root, renderer lock held):

```bash
python -I docs/evidence/2026-11-28-presentation-templates/working-session/specimen.py
python -I docs/evidence/2026-11-28-presentation-templates/working-session/check_working_images.py
```

`specimen.py` drives the real tool surface: a synthetic Working session
pack in a temp folder (builder shells, one recipe per variant carrying
that variant's palette in its slots, a manifest declaring the deck
tools; the plugin itself ships in ticket 031-7), then
`presentation_create` from a hand-written fourteen-slide outline, one
slide per role, every role at its spec cap (agenda 8 items, bullets 5,
columns 3 by 4 bullets, comparison 5 criteria against 3 options,
table 6 rows of 5 cells, metrics 4, bars 8, timeline 6 milestones,
matrix 6 items on two named axes, steps 6, pillars 4 by 3 bullets), then `presentation_inspect` (ok, no problems, every item
present in the read back), `presentation_render` (PowerPoint COM), and a
second render of the same decks through LibreOffice via the runner
seam. Transcripts: `specimen-console.txt`, `specimen-transcript.txt`,
`specimen-libreoffice-transcript.txt`. Decks and renders are committed:
`specimen/<variant>/deck.pptx`, `specimen/<variant>/preview/` and
`preview-libreoffice/`, 14 PNGs plus a PDF each: 56 images.

`check_working_images.py` is the reviewer pass on this machine: a
measuring instrument over the exact bytes each renderer produced, one
verdict line per image, exit non-zero on any failure. The committed
`image-verdicts.txt` holds all 56: **56 images, 56 PASS, 0 FAIL**.
Checks per image: the outer half-inch ring holds background only
(LibreOffice's page box is one pixel wider than the slide; the
instrument measures the slide's own 2000-pixel frame and says so); the
kicker is present, muted, and its glyphs sit under the title's floor
(label, not a second title); the title's glyphs reach its point's floor;
the thin rule is where the header band ends; and per role, every expected
item region carries text: 8 agenda lines and 5 bullet lines; all 3 column
headings and all 12 point lines (4 per column); every comparison header
cell (4) and data cell (20); every table header cell (5) and data cell
(30); 4 figures with labels and muted changes; 8 bars on a muted baseline
with captions and categories; the timeline's line, 6 markers, 6 dates and
6 milestones; the matrix's two arms and 6 placed items (counted as
connected blobs, since two specimen items share an x range) with IMPACT
and EFFORT named; the steps' line, 6 markers, 6 muted numbers in ascending
left-to-right order and 6 texts; all 4 pillar headings and all 12 lines
(3 per pillar) with 3 thin rules between; and the closing at 32 pt with
the slide quiet below. These are pixel-presence and count checks in each
expected item region, not OCR of the wording. Contrast is exact palette
arithmetic (the lines at the top of the verdicts file).

Honest note, as in the parent pack: the reviewing agent in this session
has no image input, so no literal eyeball pass happened. The verdicts
above come from the measuring instrument plus the exact contrast
arithmetic, not from vision. A vision-capable reviewer should look at
the 56 committed PNGs before merge; the repo's review step (an agent
that did not write the code) is the natural place. The vision pass stays
open.

## 5. Thumbnails: real renders, one command, pinned

```bash
python -I docs/evidence/2026-11-28-presentation-templates/working-session/thumbs.py
```

`thumbs.py` writes a real single-slide `steps` deck per variant through
the writer, renders it through the pipeline's renderer (PowerPoint COM
on this machine), and rasterizes the page at 320 by 180 with pdftoppm
into `thumbs/working-dark.png` and `thumbs/working-light.png`. The two
variants render into separate folders (a shared folder made the second
leg re-report the first leg's PDF, which is how the first pair came out
byte-identical and wrong). Transcript: `thumbs-transcript.txt`. Pinned
by sha256 in
`test_the_working_thumbnails_are_pinned_320_by_180_renders`:

- `working-dark.png`
  `6551a60b3f16ba33ece2e8c56ea8f240ac7acd10f6a40b49bb16d3434d6b8cf0`
- `working-light.png`
  `151b8e67f93b8693f47728891d4549a1885e14cb58d611b0eb206b6f02108132`

The pin pins this machine's render (PowerPoint 16, pdftoppm 1.87);
regenerating on another renderer or version may differ, and the command
is the sanctioned way to move the pin.

## 6. Fit and caps for the roles added here

- Fit (the model-path net): `fit_outline` drops an exhibit over its cap
  and says so. Red runs before the implementation, recorded in the PR:
  `test_steps_over_the_cap_drop_their_last_step_and_the_notes_say_so`
  and `test_pillars_over_the_cap_drop_their_last_pillar_and_the_notes_say_so`
  failed against the unmodified `fit.py` (the seventh step survived, no
  note); `test_a_steps_slide_inside_the_cap_passes_through_untouched`
  pins the no-op. The notes name the slide and the drop, matching the
  fit notes' existing voice.
- Caps at the tool (the agent contract): the outline cleaner refuses an
  over-cap or wrong-shaped body with a 422 and a named reason for every
  new role (`test_an_outline_over_a_role_cap_is_refused_with_the_cap_named`
  for the seven-steps case; the comparison, columns, metrics, bars,
  timeline, matrix and pillars cleaners follow the table cleaner's
  031-2 pattern and its exact message voice).

## 7. Design decisions a reviewer should know

- The kicker is art on the layout (a tracked 12 pt muted label, never a
  placeholder), so it is literally part of every content layout and the
  outline schema needs no new field. The cover and closing carry none.
- The matrix's axes are named on the layout (IMPACT and EFFORT as art),
  matching the criterion's wording: the layout names both axes. The
  body carries each item's label and position; the writer clamps labels
  into the field so no item crosses the margin.
- Steps read left to right with their order visible twice over: muted
  numbers one to six above the markers, and ascending x positions
  (asserted on the written XML and visible in the renders).
- Comparison draws through the shared table frame (options as
  columns, criteria as rows) with the comparison's own caps, keeping
  one table implementation.
- The template's type scale uses the smaller floor the spec allows for
  tables: 12 pt header and cells; prose and list items stay at 16 pt and
  up; matrix labels are the label class at 14 pt; nothing in any shell
  or written deck is below 12 pt (asserted).

## 8. Byte pinning

- The starter's two shells remain byte for byte what main ships
  (`test_the_committed_starter_shells_are_byte_for_byte_main`, shared
  with the executive file).
- The Working session shells are pinned part by part
  (`WORKING_PART_SHA256`), 38 parts per variant, deterministic across
  runs (`test_the_working_shells_are_deterministic_and_pinned`).
- The thumbnails are pinned by sha256 (section 5).

## 9. Gates on the final head

Recorded in the PR body: `python tools/docstring_gate.py` (exit 0),
`python tools/naming_guard.py` (pass), `python tools/brand_leak.py`
(pass), and `python tools/ci_local.py` (7/7 with `TZ=PST8PDT` pinned;
default-TZ status is tracked by #432).

## 10. Independent review round (PR #433)

- **P2-1, shell validity.** The new per-part unique-ID assertion failed
  on the current cover with
  `AssertionError: ('dark', 'ppt/slideLayouts/slideLayout1.xml', [b'1', b'2', b'2'])`.
  The subtitle now has `id="4"` and `name="Subtitle"`, matching the
  writer's subtitle naming convention, and `WORKING_PART_SHA256` was
  regenerated. The schema-spelling test also asserts that exact id and
  name.
- **P2-2, evidence claims.** The old four-bullet specimen failed the
  tightened instrument on all four Bullets images with
  `five bullet lines visible: FAIL`. The fixture now carries the fifth
  bullet, and the specimen was rendered again through both renderers.
  The verdict summary subtracts the two contrast lines, so it reports
  56. For the roles the review named, the instrument now checks each
  expected item region rather than any ink: four point lines in each of
  three columns, three lines in each of four pillars, and every header
  and data cell in the comparison and table. The evidence scopes these
  as pixel-presence and count checks, not OCR of the wording.
- **P2-3, assertions that could not fail.** The kicker test now asserts
  the kicker's own emitted `sz` and `a:off`. The matrix test finds each
  axis by its exact name and asserts that name in the emitted XML. The
  prose test parses each run and asserts 16 pt on every column point,
  pillar line and step text; agenda and bullets are covered by their
  layout placeholders' 16 pt declaration.
- **P3.** The vision pass remains open and recorded. The gate qualifier
  in section 9 is explicit: 7/7 with `TZ=PST8PDT` pinned, with the
  default-TZ calendar fixture status tracked by #432.
