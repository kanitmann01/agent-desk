"""Scan the public tree for denylisted fingerprints.

The hash list is `tools/brand_leak_hashes.txt`: one sha256 per line, of a
lower-cased token or of a media file's raw bytes. Comments start with #.
The committed list holds the removed client theme fingerprints. To add a
token locally:

    python -c "import hashlib; print(hashlib.sha256(b'the-token').hexdigest())"

Paste that line into the hash file, or into the untracked
`tools/brand_leak.local.txt`, which this command also reads. Neither file
should hold the token itself.

    python tools/brand_leak.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from nexuusbot.presentations.leak import load_hashes, pack_roots, scan  # noqa: E402


def tracked_files(root: Path) -> list[Path]:
    """Every tracked file, so a removed client name cannot return anywhere."""
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return [root / name for name in result.stdout.split("\0") if name]


def main() -> int:
    """Exit 1 when a tracked file or a committed template pack hits the hash list."""
    hashes = load_hashes(
        ROOT / "tools" / "brand_leak_hashes.txt",
        ROOT / "tools" / "brand_leak.local.txt",
    )
    roots = pack_roots(ROOT / "registry") + tracked_files(ROOT)
    hits = scan(roots, hashes)
    if hits:
        print("BRAND-LEAK FAIL")
        for hit in hits:
            print(f"FAIL {hit}")
        return 1
    print(f"BRAND-LEAK PASS ({len(roots)} root(s), {len(hashes)} hash(es))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
