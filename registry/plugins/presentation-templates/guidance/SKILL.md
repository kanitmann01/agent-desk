# Building with the Nexuus Bot presentation templates

This pack adds four brand-free templates to the presentation starter:
Executive review, Working session, Minimal and Deck Kit. Each has a dark
shell and a light shell. The host runs the four declared deck tools; this plugin contains
no executable code.

## Choose a template and recipe

| Template | Best fit | Character |
| --- | --- | --- |
| Executive review | Decisions and performance reviews | Action titles, quiet colour, tables and a metrics strip |
| Working session | Analysis with a team | Structured grids, process steps, pillars and a 2x2 matrix |
| Minimal | A focused talk | Large type, open space, one big number and a quotation |
| Deck Kit | A mixed-role argument | One layout per role, one type scale, a quiet paper ground |

Every template carries these roles: `title`, `agenda`, `section`, `bullets`,
`columns`, `comparison`, `table`, `metrics`, `bars`, `timeline`, `matrix` and
`closing`. Executive review adds `bignum` and `pillars`. Working session adds
`steps` and `pillars`. Minimal adds `bignum` and `quote`. Deck Kit carries
every role, including `content`, `steps` and `quote`.

The recipe id names the template and variant, for example `executive-dark` or
`minimal-light`. Keep the recipe paired with that variant: its colour slots
are written for that shell.

## Use the host tools

1. Call `presentation_outline` to review the story before writing.
2. Call `presentation_create` with a brief or a hand-written outline.
3. Call `presentation_inspect` and resolve every package problem.
4. Call `presentation_render` when a PDF and slide images are needed.

The HTTP list at `GET /api/presentation/tools` carries the live input schemas.
The CLI uses the same host implementation:

```
python -m nexuusbot.presentations.cli create --brief "the Q3 review" --out q3.pptx
python -m nexuusbot.presentations.cli inspect q3.pptx
```

## Write the slides

- Give each slide one job. Put the conclusion in the title.
- Use the role that matches the content. Do not force a table into bullets or
  a process into paragraphs.
- Keep titles at 28 pt or larger, prose at 16 pt or larger, and table cells,
  captions and footers at 12 pt or larger.
- Keep content inside the half-inch margin. Let the layout provide the focal
  point; do not add title underlines, edge bars, gradients or decorative icons.
- Use the template fonts. They come from Windows or Office so the deck does
  not depend on a font installed only on the author's machine.
- Put the source of every figure in its slide notes. A number without a cited
  source becomes a visible `data needed` marker. Never invent a number.
- If text does not fit, shorten it once or continue it on the next slide. Do
  not shrink it below the role's floor.

## Check the deck

Inspect the written package, then look at every rendered slide. Check for
clipped text, overlapping boxes, broken tables, missing source notes and
leftover placeholder words. Dark and light variants must keep the same geometry.
