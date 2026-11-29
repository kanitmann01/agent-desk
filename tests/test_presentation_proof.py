"""The proof consolidation refuses a corrupted verdict row (ticket 031-8).

The consolidated table is the one place the 168 recorded verdicts are
counted, so its failure path is pinned: a copy of the evidence with one
row changed from PASS to FAIL must stop the command, not produce a table.
The copy touches no rendered image; `main` reads the verdict files and
checks that each image path exists.
"""

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONSOLIDATE = (ROOT / "docs" / "evidence"
               / "2026-11-28-presentation-templates"
               / "031-8-proof" / "consolidate.py")
EVIDENCE = CONSOLIDATE.parent.parent


def _module():
    """The evidence script as a module, by path (it is not a package)."""
    spec = importlib.util.spec_from_file_location("proof_consolidate", CONSOLIDATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _copied_evidence(module, root: Path) -> Path:
    """The three verdict files in a temp tree, with empty image files."""
    for template in module.TEMPLATES:
        source = EVIDENCE / template["dir"] / "image-verdicts.txt"
        folder = root / template["dir"]
        folder.mkdir(parents=True)
        shutil.copy2(source, folder / "image-verdicts.txt")
        for line in source.read_text(encoding="utf-8").splitlines():
            row = module._parts(line, template)
            if row is None:
                continue
            image = folder.joinpath(*row["image"].split("/"))
            image.parent.mkdir(parents=True, exist_ok=True)
            image.touch()
    return root


def test_consolidate_refuses_a_failed_verdict_row(tmp_path):
    """One corrupted row stops the command with a named exit."""
    module = _module()
    evidence = _copied_evidence(module, tmp_path / "evidence")
    out = tmp_path / "out"
    out.mkdir()
    assert module.main(evidence_root=evidence, out_dir=out) == 0

    verdict = evidence / "031-5-minimal" / "image-verdicts.txt"
    text = verdict.read_text(encoding="utf-8")
    changed = text.replace(" PASS  ", " FAIL  ", 1)
    assert changed != text
    verdict.write_text(changed, encoding="utf-8")

    with pytest.raises(SystemExit) as raised:
        module.main(evidence_root=evidence, out_dir=out)
    assert "FAIL" in str(raised.value)
