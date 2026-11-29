# Evidence: one new slide role end to end (spec 031 ticket 031-2), 2026-11-28

Ticket: kanitmann01/agent-desk#338 (`031-2: one new slide role end to end`),
parent spec `specs/031-three-presentation-templates.md` (#322). Branch
`ticket/031-2-tracer-role`, cut from origin/main at `507e6c9c`. All work
happened in the worktree
`D:/20-projects/Personal Agents/.worktrees/031-2-tracer`, isolated desk:
every run below used a fresh temp templates folder
(`AGENTDESK_TEMPLATES=$(mktemp -d)` where the tool path was driven), never
the real data folder, the real keychain or a real model key. No walk ran.

Machine: Windows 10.0.26300 x64, Python 3.14.5, PowerPoint COM registered
(`POWERPNT.EXE` at `C:/Program Files/Microsoft Office/root/Office16/`),
LibreOffice at `C:/Program Files/LibreOffice/program/soffice.exe` (not on
`PATH`; the LibreOffice legs below prepend it), `pdftoppm` 1.87 at
`C:\Users\mannk\.zcode\preinstalled-tools\production\bin`.

## 1. The render pipeline, proved (and one real bug found first)

Command (from the worktree root):

```bash
python -I docs/evidence/2026-11-28-presentation-templates/render_proof.py
```

The script builds one deck with `presentation_create` (starter template,
deterministic outline, no model), then renders the same deck twice:
through `render_deck` (the pipeline picks PowerPoint COM on this machine)
and through the same `render_deck` entered via its runner seam with the
real `subprocess.run`, which forces the LibreOffice command. Transcript:
`render-proof-transcript.txt`.

First run, 12:36: LibreOffice leg passed (PDF + 11 PNGs). **The PowerPoint
leg failed**: `{"renderer": "powerpoint", "pdf": "", "images": [],
"note": "Previews are unavailable."}`. Recorded before any workaround, per
the ticket.

Cause, found by running the pipeline's exact COM command by hand and
bisecting package parts:

```
The file or directory is corrupted and unreadable. (Exception from
HRESULT: 0x80070570)
```

- The committed starter shell opens in PowerPoint (`slides=1`).
- A deck written from it without notes opens (`slides=3`).
- The same deck with notes is refused as corrupt.
- The offender was the notes master the writer adds in
  `_ensure_notes_master`: its theme relationship pointed at the slide
  master's `theme1.xml`. PowerPoint keys theme parts to masters one to
  one, so the shared theme makes it refuse the whole package. Its
  `notesMasterId id="2147483647"` was a second, independent defect
  (ECMA-376's ST_SlideMasterId floor is 2147483648). LibreOffice accepts
  both, which is why only the PowerPoint leg failed.
- Fix (failing-first, one test per defect):
  `tests/test_presentation_writer.py::test_the_notes_master_id_is_in_the_schema_range`
  and `::test_the_notes_master_gets_its_own_theme_part`; the writer now
  gives the notes master its own `theme2.xml` and a legal id.

Re-run after the fix, both legs pass:

- Deck: `docs/evidence/2026-11-28-presentation-templates/render-proof/tool-faeb3907bcaf3d5b/deck.pptx`
- PowerPoint: `render-proof/render-powerpoint/deck.pdf` and `slide-01.png` .. `slide-11.png`
- LibreOffice: `render-proof/render-libreoffice/deck.pdf` and `slide-01.png` .. `slide-11.png`

Second finding, recorded as a hazard, not a code change: two PowerPoint COM
automations that overlap leave a lingering `POWERPNT.EXE`; while it
lingers, later opens fail with bogus `0x80070002` / `0x80004005` errors
even for files that open fine once the state clears. The render scripts
below run serially and kill stray `POWERPNT` processes first. Product code
must not kill a user's PowerPoint, so `render.py` stays as it is: a failed
or hung render honestly reports "Previews are unavailable."

## 2. The specimen deck: created, inspected, rendered, read

Command (from the worktree root, no other PowerPoint running):

```bash
python -I docs/evidence/2026-11-28-presentation-templates/specimen.py
python -I docs/evidence/2026-11-28-presentation-templates/check_images.py
PATH="/c/Program Files/LibreOffice/program:$PATH" python -I -c "...render_deck(deck, deck.parent / 'preview-libreoffice', runner=subprocess.run)..."
```

`specimen.py` drives the real tool surface: a synthetic Executive review
pack in a temp folder (shells from the layout-table builder, one recipe
per variant, manifest declaring the deck tools; the plugin itself ships in
ticket 031-7), then `presentation_create` from a hand-written three-slide
outline (title, table, closing), `presentation_inspect`, and
`presentation_render` for dark and light. LibreOffice rendered both decks
again afterwards. Transcript: `specimen-transcript.txt`,
`specimen-libreoffice-transcript.txt`.

- Deck (dark): `specimen/dark/deck.pptx`; inspect `ok: true`, no problems;
  PowerPoint PDF + `preview/slide-1.png` .. `slide-3.png`;
  LibreOffice PDF + `preview-libreoffice/slide-1.png` .. `slide-3.png`.
- Deck (light): `specimen/light/deck.pptx`; same, both renderers.
- Round-trip: the inspect read-back of the table slide equals the
  outline's title, header and cells in order (also asserted by
  `tests/test_presentation_executive.py::test_an_executive_deck_round_trips_through_the_tools`).

During the specimen work PowerPoint refused the table slide
(`0x80004005`): the writer's table had its `<a:gridCol>` elements as
direct children of `<a:tbl>` because the required `<a:tblGrid>` wrapper
was missing. LibreOffice and the package checks tolerated it; PowerPoint
did not. Fixed failing-first
(`test_a_written_executive_table_is_a_real_table` asserts the wrapper and
one grid column per header cell).

### The checklist verdicts

The reviewer pass on this machine ran as a measuring instrument,
`check_images.py`, over the exact bytes PowerPoint rendered (2000x1125,
150 dpi): the checklist's items become pixel and colour measurements, and
the contrast item is exact palette arithmetic. Transcript:
`image-verdicts.txt`. All six images pass every item:

- dark: body text 16.12:1, header text 6.22:1 (floor 4.5:1)
- light: body text 15.28:1, header text 6.18:1 (floor 4.5:1)
- `slide-1.png [dark]` PASS: nothing outside the half-inch margin; title present; title glyphs reach 40 pt
- `slide-2.png [dark]` PASS: margin; 28 pt heading; accent header band with readable header text; no title/table overlap; cell text band inside the margin (span checked against the 12 pt floor, not a per-glyph read)
- `slide-3.png [dark]` PASS: margin; closing text at 32 pt
- `slide-1.png [light]` PASS: same four checks
- `slide-2.png [light]` PASS: same nine checks
- `slide-3.png [light]` PASS: same four checks

Instrument checks per image: the outer half-inch holds background pixels
only (margin and clipping); title/table/closing bands carry text of the
expected colour with glyph spans consistent with their point sizes (40/28/32
pt, floor 28); the cell check measures the first-to-last cell-text row span,
not a per-glyph size, so it bounds the band's height against the 12 pt floor
rather than reading any glyph as "14 pt" (the 14 pt table sizes are asserted
in the written XML by the tests); the title band and the
table band are disjoint (no overlap); the accent header band carries
background-coloured glyph pixels inside it (readable header on the fill).
The instrument is committed at `check_images.py` so the pass is repeatable.

Honest note: the reviewing agent in this session has no image input (the
provider drops images for this model), so no literal eyeball pass happened.
The verdicts above come from the measuring instrument plus the exact
contrast arithmetic, not from vision. A vision-capable reviewer should
look at the six committed PNGs before merge; the repo's review step (an
agent that did not write the code) is the natural place.

## 3. Byte pinning

- The starter's two shells are byte for byte what main ships, pinned by
  sha256 in `test_the_committed_starter_shells_are_byte_for_byte_main`:
  - `starter-dark.pptx` `361a81351521eb3dc29a0b104245300a9e0c018dba3c01b70fdf54bab56970a2`
  - `starter-light.pptx` `f3edb6767bed90b288a0de1e091457d80de23f7ef9e78fa6bf2063ed926aef7e`
  and the table-driven builder still reproduces their parts exactly
  (`test_the_starter_still_comes_from_its_layout_table`).
- The Executive review shells are pinned part by part
  (`EXECUTIVE_PART_SHA256` in the same test file): part bytes are stable
  everywhere, the zip container's deflate stream is not (see
  `test_presentation_packs.py`'s `_same_parts` note on zlib-ng).

## 4. Gates on the final head

Recorded in the PR body: `python tools/docstring_gate.py` (exit 0),
`python tools/naming_guard.py` (exit 0), and
`python tools/ci_local.py` (7/7 gates passed, CI PASS).
