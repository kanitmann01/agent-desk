"""Compare this ticket's pending walk with the audit-5 AFTER row.

The two inputs are the committed extracts, so the comparison can be rerun
without the old run folder:

    python docs/evidence/2026-11-28-shell-face/records/compare_pending.py \\
        [docs/evidence/2026-11-28-shell-face/records/pending-verdicts.txt]

`prior-audit-5-pending-verdicts.txt` is the 1266-row extract of
`pending.json` from the audit-5 rewalk at
`.scratch/a5-rewalk/walks/pending-synced/20261128-141231`. The new extract
is written by the walk folder's own compact recorder; it carries the face,
background and busy columns as well as the verdict.
"""

from __future__ import annotations

import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIOR = HERE / "prior-audit-5-pending-verdicts.txt"
NEW = (Path(sys.argv[1]) if len(sys.argv) > 1
       else HERE / "pending-verdicts.txt")

KEY_FIELDS = ("condition", "width", "theme", "route", "state", "control")


def read_rows(path: Path) -> list[dict]:
    """Read one tab-separated extract; the first line names the columns."""
    with path.open(encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        rows = []
        for line in handle:
            if not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            rows.append(dict(zip(header, parts)))
    return rows


def key(row: dict) -> tuple:
    """The identity the two walks share; the control path is not stable."""
    return tuple(row.get(field, "") for field in KEY_FIELDS)


def counts(rows: list[dict]) -> dict[str, int]:
    """The verdict counts, sorted by name."""
    return dict(sorted(collections.Counter(
        row.get("verdict", "") for row in rows).items()))


def main() -> int:
    prior = read_rows(PRIOR)
    new = read_rows(NEW)
    print("prior", len(prior), counts(prior))
    print("new  ", len(new), counts(new))
    if "face" in new[0]:
        print("face ", dict(sorted(collections.Counter(
            row.get("face", "") or "none" for row in new).items())))
    if "busy" in new[0]:
        missing = [row for row in new
                   if row.get("verdict") == "meets"
                   and row.get("face") != "lit"
                   and row.get("busy") == "1"]
        print("face-missing", len(missing))
    prior_map = {key(row): row for row in prior}
    new_map = {key(row): row for row in new}
    added = [item for item in new_map if item not in prior_map]
    removed = [item for item in prior_map if item not in new_map]
    changed = [(item, prior_map[item].get("verdict"),
                new_map[item].get("verdict"))
               for item in new_map if item in prior_map
               and prior_map[item].get("verdict") != new_map[item].get("verdict")]
    print(f"common keys {len(set(prior_map) & set(new_map))}")
    print("added rows", len(added))
    for item in added[:40]:
        print("  +", item, "=", new_map[item].get("verdict"),
              new_map[item].get("face"))
    print("removed rows", len(removed))
    for item in removed[:40]:
        print("  -", item, "=", prior_map[item].get("verdict"))
    print("changed verdicts", len(changed))
    for item in changed[:40]:
        print("  ~", item)
    regressions = [item for item in changed
                   if item[2] in ("silent", "dead")
                   and item[1] not in ("silent", "dead")]
    print("new silent/dead on surviving controls", len(regressions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
