# Evidence: the proof for the three presentation templates (spec 031, ticket 031-8), 2026-11-29

Ticket: kanitmann01/agent-desk#344 (`031-8: Proof: readiness check, render
pass, evidence and pull request`), parent spec `#322`. Branch
`ticket/031-8-proof`, worktree
`D:/20-projects/Personal Agents/.worktrees/031-8-proof`, cut from
origin/main at `5b53fc2d` (the merge of #437). All work ran in an
isolated desk: the readiness walk pins its own temp data folder, the
render scripts use a synthetic pack or the checkout's registry in a temp
folder, and no real keychain, model key or data folder was touched. The
render lock `D:/20-projects/Personal Agents/.scratch/render.lock` was
taken for every PowerPoint or LibreOffice render and released after.

Machine: Windows 10.0.26300 x64, Python 3.14, PowerPoint COM registered,
LibreOffice at `C:/Program Files/LibreOffice/program/soffice.exe`,
`pdftoppm` 1.87.

## 1. The readiness check: R30, and the honest metric

The walk gains one numbered check. R30 builds a deck from each of the
three shipped templates through the real deck tools
(`presentation_create` and `presentation_inspect`) and requires the
package checks to come back clean. It uses the shipped registry and an
empty temporary installed-templates directory, so a person's own packs
never affect the walk.

`CHECK_COUNT` goes from 27 to 28 and the frozen number list gains 30
(the numbers 24 and 25 belong to the sibling slices, so the walk already
jumps there). The ticket says `ready=28`; that is the honest number:
27 checks before this ticket, plus R30. The command moved in main's
restructure (`226f517b`): the walk is now
`python tests/browser/demo_readiness.py`. The ticket's
`tools/demo_readiness.py` path no longer exists, and this branch does
not add a shim for it.

Command (from the worktree root):

```bash
python tests/browser/demo_readiness.py \
  | tee docs/evidence/2026-11-28-presentation-templates/031-8-proof/readiness-output.txt
```

Final lines of the recorded run:

```
PASS R29 the pass pays the ledger toll
PASS R30 each presentation template builds a sound deck
METRIC ready=28
```

Every one of the 28 lines is PASS.

## 2. The render pass: 168 images, one verdict table

The matrix is fourteen layouts x three templates x two variants x two
renderers: 168 images.

| Template | Evidence | PowerPoint | LibreOffice | Total |
|---|---|---:|---:|---:|
| Executive review | `031-3-executive/` | 28 PASS | 28 PASS | 56 |
| Working session | `working-session/` | 28 PASS | 28 PASS | 56 |
| Minimal | `031-5-minimal/` | 28 PASS | 28 PASS | 56 |
| **All three** | | **84 PASS** | **84 PASS** | **168** |

`verdicts.md` is the one consolidated table, one row per image, with the
layout name and the number of recorded checks. `verdicts.csv` carries
the full per-image checklist. The consolidation exits non-zero on a
missing image, a duplicate matrix cell, an incomplete variant or
renderer, or a FAIL.

```bash
python -I docs/evidence/2026-11-28-presentation-templates/031-8-proof/consolidate.py
```

### Gap fill

`031-5-minimal` and `working-session` each already held the full 56
committed images on main; their pixel instruments were re-run against
the committed bytes and returned 56 PASS each. The restructure commit
`226f517b` removed the Executive review evidence (it kept only
`slide-08.png`, which the thumbnail test reads, and the two thumbnails).
Those 56 images were re-rendered at `fdc04683` (the branch head when the
render ran) through the same tool path, so the deck they show includes
#437's explicit text ink:

```bash
python -I docs/evidence/2026-11-28-presentation-templates/031-3-executive/specimen.py \
  | tee docs/evidence/2026-11-28-presentation-templates/031-3-executive/specimen-transcript.txt
python -I docs/evidence/2026-11-28-presentation-templates/031-3-executive/check_images.py \
  > docs/evidence/2026-11-28-presentation-templates/031-3-executive/image-verdicts.txt
```

The same instruments for the two already-committed templates:

```bash
python -I docs/evidence/2026-11-28-presentation-templates/031-5-minimal/check_images.py \
  > docs/evidence/2026-11-28-presentation-templates/031-5-minimal/image-verdicts.txt
python -I docs/evidence/2026-11-28-presentation-templates/working-session/check_working_images.py
```

`working-session/check_working_images.py` writes its own `image-verdicts.txt`
and prints the summary, so it is run without a redirect.
`working-session/check_working_images.py` was inherited with local copies
of the three helpers and three constants it used to import from the
deleted Executive checker (`_hex_rgb`, `_near`, `_far`, `DPI`,
`MARGIN_PX`, `WIDTH`). `_near` keeps the Executive checker's tolerance of
14; the local copy had drifted to 12 and is corrected here. That is the
only change to the two older passes.

## 3. Contact sheets and the one-brief before and after

Six contact sheets, one per template and variant, each showing the
PowerPoint render above and the LibreOffice render below. The ticket text
names `docs/evidence/2026-11-25-presentation-templates/`; the repository's
folder is dated 2026-11-28, and the proof sits beside the three template
passes there.

```bash
python docs/evidence/2026-11-28-presentation-templates/031-8-proof/contact_sheets.py
```

`contact-sheets/executive-dark.png`, `executive-light.png`,
`working-dark.png`, `working-light.png`, `minimal-dark.png`,
`minimal-light.png`.

One brief goes through all four templates (the starter and the three new
ones), same words, same four shared roles, dark variant, each template's
own dark recipe. The starter calls the prose role `content` and the new
templates call it `bullets`; the outline is otherwise identical. Every
deck is rendered through PowerPoint COM in one serial run under the
render lock:

```bash
python docs/evidence/2026-11-28-presentation-templates/031-8-proof/before_after.py \
  | tee docs/evidence/2026-11-28-presentation-templates/031-8-proof/before-after-transcript.txt
```

`before-after/one-brief.png` is the 4 x 4 panel (four templates by four
slides); `before-after/one-brief-bullets.png` is the closest comparison,
the same bullets slide in each template. The decks themselves are under
`before-after/<template>/deck.pptx` with PowerPoint's PDF and PNGs.
Both compositing scripts use Pillow for the image grid; Pillow is not a
product dependency, only an evidence tool on this machine. The render
step retries one deck once if PowerPoint leaves an instance behind
between decks, which it did on this machine.

## 4. Vision honesty

No image in this chain was read by a model. The verdicts come from the
committed pixel instruments beside each template's images, measuring the
rendered bytes (margin, presence, glyph height, overlap, palette
arithmetic), and from exact WCAG ratio arithmetic recorded in each
verdict file's header. `verdicts.md` records the arithmetic for all six
palette and variant pairs:

- Executive review: dark 16.12:1 text, 6.22:1 accent, 7.06:1 muted; light 15.28:1, 6.18:1, 5.17:1.
- Working session: dark 15.99:1 body, 7.05:1 muted, 8.26:1 header; light 14.82:1, 5.10:1, 5.38:1.
- Minimal: dark 16.74:1 text, 7.84:1 accent, 6.88:1 muted; light 15.97:1, 5.55:1, 5.44:1.

Every value is above the 4.5:1 floor. The vision pass stays open: a
person has not looked at every image; the instrument measures what it
was written to measure, and the contact sheets are there for that
person's pass.

## 5. Docs

- `README.md` names the `presentation-templates` plugin and the three
  templates, and says what they add.
- `docs/presentation-packs.md` names the plugin and the three templates,
  and keeps the instructions for a person's own pack.
- `MVP.md` and `docs/known-limitations.md` move the readiness number from
  27 to 28.

Deviation: the ticket asks for the status line of Spec 021. Main's
restructure (`226f517b`) deleted every file under `specs/`, including
`specs/021-presentation-tools.md`; there is no status line left to edit,
and this branch does not restore a spec file the repository removed.
The two docs that describe the presentation packs are updated instead.

## 6. Follow-up issues

- #445: draw bar exhibits as native chart objects.
- #446: marketplace-installed template packs are not discovered by the
  deck builder. Verified still true on main at `5b53fc2d` with a temp
  install: `install_from_registry` writes
  `<destination>/presentation-starter-0.1.0`, the manifest contributes
  `presentationTemplates`, and `load_packs` returns no installed pack.

## 7. Gates

```bash
python tools/ci_local.py
```

```
Nexuus Bot local CI  (data dir: C:\Users\mannk\AppData\Local\Temp\agentdesk-ci-mnkvp5bs)
checkout: D:\20-projects\Personal Agents\.worktrees\031-8-proof
------------------------------------------------------------------------
PASS  py-grammar          2.7s  499 files parse under 3.10
PASS  pytest            122.4s  parallel -n 8: 4200 passed, 4 skipped, 13 warnings in 117.36s (0:01:57)
PASS  frontend-check      5.2s  tsc --noEmit clean
PASS  frontend-tests     13.0s  Tests 725 passed (725)
PASS  licenses            0.5s  sbom, license gate and notices all clean
PASS  registry-ci         0.2s  REGISTRY-CI PASS
PASS  brand-leak          0.1s  BRAND-LEAK PASS (2 pack(s), 0 hash(es))
------------------------------------------------------------------------
7/7 gates passed in 144s
CI PASS
```

Gate provenance. The first full run of this branch overlapped two other
worktrees' full local suites on this machine (`030-5-memory-waits` and
`h3-plugins`). It failed the pytest gate with 98 failed, 4083 passed, 5
skipped and 17 errors in 143.75s. The failures were server tests under
CPU load and ephemeral-port pressure (thousands of loopback sockets in
TIME_WAIT), not assertions in the code this branch changes; the same
tests pass one at a time and in their own files. A quiet rerun with no
other suite running passed 4199 tests with 4 skipped and printed
`7/7 gates passed` / `CI PASS`. A second quiet rerun, after the
readiness temp-folder race fix, also printed `7/7 gates passed` /
`CI PASS` with 4199 passed and 4 skipped in 120.55s. The review round
hit the same shared-machine variance twice: one run passed pytest (4200
passed, 4 skipped) but the Vitest leg reported 1 failed of 725 while
another full suite ran; Vitest passed 725/725 when run alone. Another
run passed Vitest but one presentation pipeline test
(`test_every_recipe_builds_through_the_form_path_on_each_new_template`)
failed while a foreign suite ran with two workers; the same test passed
alone in 2.14s. The final run above had no other full suite running;
the only foreign process was a targeted server test. It ran on the code
and test content this commit contains; the only edits after it are this
paragraph and the quoted tail.

## Skipped, and the smaller option

The smaller option was a single template and a single renderer. It was
skipped because the acceptance criterion is explicit about 168 images and
because the LibreOffice leg is what catches renderer-specific clipping.
No image got a verdict from a model. The one thing this evidence cannot
say is that a person has looked at all 168 images; that pass remains open
and the contact sheets exist for it.
