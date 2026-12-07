# 039-4 Role-based deck design (#631)

The Deck Kit template: one layout for every role in `ROLE_BODY_FIELDS`, one
type scale shared by all of them, and a mixed-role specimen that writes
without a package problem.

- `specimen.py` writes `sample-deck.pptx` and prints `sample-deck.txt`.
- `sample-deck.txt` is the read-back: 17 roles, no package problems.
- `thumbs/` holds the two 320x180 tile previews shipped with the template.

Regenerate from the repo root:

```bash
PYTHONPATH=src python docs/evidence/2026-12-07-039-4-role-design/specimen.py
```
