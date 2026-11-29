#!/usr/bin/env python3
"""Build the Nexuus Bot exe-free portable Windows bundle.

The bundle carries no application executable. The only binary is the Python
Software Foundation signed python.exe from the python.org Windows embeddable
package; application code ships as source (the canonical package beside its
compatibility alias) and runtime dependencies ship as Windows wheels unpacked
into python/Lib/site-packages. The embeddable's python313._pth is patched so
those locations import: a ._pth file makes the interpreter ignore PYTHONPATH,
so every import must resolve through the patched path lines alone.

Commands:
    python scripts/build_portable.py build [--output DIR] [--force] [--dry-run]
    python scripts/build_portable.py verify [--output DIR]
    python scripts/build_portable.py smoke [--output DIR] [--port N] [--timeout S] [--keep]

Exit codes: 0 success, 1 failure, 3 deliberate skip (offline, pip missing,
support files missing, non-Windows host, unowned non-empty output, no built
bundle). A skip is printed as SKIP and never reported as a build.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "dist" / "nexuus-bot-portable"
MARKER_NAME = "manifest.json"
SKIP_EXIT = 3
SMOKE_REPORT = REPO_ROOT / "build" / "portable-smoke-report.json"
SMOKE_LOG = REPO_ROOT / "build" / "portable-smoke.log"
PIP_LOG = REPO_ROOT / "build" / "portable-pip.log"
DOWNLOAD_CACHE = REPO_ROOT / "build" / "portable-downloads"

# The pinned interpreter. 3.13.17 is the newest 3.13.x that ships Windows
# binaries (3.13.18 and later security releases are source-only). The sha256
# is the authoritative value published on the release page
# https://www.python.org/downloads/release/python-31317/ under "Windows
# embeddable package (64-bit)"; it was re-checked here against the bytes
# python.org actually served. Any later mismatch fails the build.
EMBEDDABLE_VERSION = "3.13.17"
EMBEDDABLE_URL = "https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip"
EMBEDDABLE_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"

RUNTIME_DEPS = ["cryptography>=44", "keyring>=25"]
VENDOR_PLATFORM = "win_amd64"
VENDOR_PYTHON_VERSION = "3.13"
SITE_PACKAGES_RELATIVE = "Lib/site-packages"
PTH_NAME = "python313._pth"
LAUNCHER_NAME = "NexuusBot.cmd"
PYTHON_LICENSE_NAME = "PYTHON-LICENSE.txt"

# The ._pth rewrite. Each line is a path relative to python/ (the file's own
# directory) or an import statement: python313.zip is the stdlib, "." is the
# interpreter directory, ".." puts the bundle root (both source packages) on
# sys.path, and Lib/site-packages holds the vendored wheels. "import site" is
# uncommented so site.main() runs and the vendored packages behave like a
# normal install.
PTH_PATCHED = """\
python313.zip
.
..
Lib/site-packages

# Run site.main() at startup, so the vendored packages under
# Lib/site-packages import like a normal install.
import site
"""

LAUNCHER_TEXT = """\
@echo off
REM Nexuus Bot portable: double-click me. The dashboard opens in your browser.
REM No elevation, ever. The only executable here is the PSF-signed python.exe
REM in python\\; the app itself runs from source beside it, windowless.
setlocal
if exist "%~dp0python\\pythonw.exe" (
  start "" "%~dp0python\\pythonw.exe" -m nexuusbot.server
  goto :end
)
start "Nexuus Bot" /min "%~dp0python\\python.exe" -m nexuusbot.server
:end
endlocal
"""

# The PSF License Version 2 text, quoted verbatim from the LICENSE.txt that
# ships inside the pinned interpreter itself. It is embedded rather than
# fetched during builds: the text is stable across CPython releases, and an
# offline machine must still be able to ship its interpreter licence.
PSF_LICENSE_TEXT = """\
PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2
--------------------------------------------

1. This LICENSE AGREEMENT is between the Python Software Foundation
("PSF"), and the Individual or Organization ("Licensee") accessing and
otherwise using this software ("Python") in source or binary form and
its associated documentation.

2. Subject to the terms and conditions of this License Agreement, PSF hereby
grants Licensee a nonexclusive, royalty-free, world-wide license to reproduce,
analyze, test, perform and/or display publicly, prepare derivative works,
distribute, and otherwise use Python alone or in any derivative version,
provided, however, that PSF's License Agreement and PSF's notice of copyright,
i.e., "Copyright (c) 2001-2024 Python Software Foundation; All Rights Reserved"
are retained in Python alone or in any derivative version prepared by Licensee.

3. In the event Licensee prepares a derivative work that is based on
or incorporates Python or any part thereof, and wants to make
the derivative work available to others as provided herein, then
Licensee hereby agrees to include in any such work a brief summary of
the changes made to Python.

4. PSF is making Python available to Licensee on an "AS IS"
basis.  PSF MAKES NO REPRESENTATIONS OR WARRANTIES, EXPRESS OR
IMPLIED.  BY WAY OF EXAMPLE, BUT NOT LIMITATION, PSF MAKES NO AND
DISCLAIMS ANY REPRESENTATION OR WARRANTY OF MERCHANTABILITY OR FITNESS
FOR ANY PARTICULAR PURPOSE OR THAT THE USE OF PYTHON WILL NOT
INFRINGE ANY THIRD PARTY RIGHTS.

5. PSF SHALL NOT BE LIABLE TO LICENSEE OR ANY OTHER USERS OF PYTHON
FOR ANY INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES OR LOSS AS
A RESULT OF MODIFYING, DISTRIBUTING, OR OTHERWISE USING PYTHON,
OR ANY DERIVATIVE THEREOF, EVEN IF ADVISED OF THE POSSIBILITY THEREOF.

6. This License Agreement will automatically terminate upon a material
breach of its terms and conditions.

7. Nothing in this License Agreement shall be deemed to create any
relationship of agency, partnership, or joint venture between PSF and
Licensee.  This License Agreement does not grant permission to use PSF
trademarks or trade name in a trademark sense to endorse or promote
products or services of Licensee, or any third party.

8. By copying, installing or otherwise using Python, Licensee
agrees to be bound by the terms and conditions of this License
Agreement.
"""


class Skip(Exception):
    """A deliberate skip: the environment cannot attempt the build right now."""


class Fail(Exception):
    """A real failure: the build was attempted and cannot continue honestly."""


def _run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
    """Run one command with its output captured as text.

    A non-zero exit code comes back in the result instead of raising, and the
    extra keyword arguments go straight to subprocess.run.
    """
    return subprocess.run(cmd, text=True, capture_output=True, **kwargs)


def _app_version(root: Path) -> str:
    """The product version the bundle is stamped with.

    Read from pyproject.toml, then src/nexuusbot/__init__.py, then "0.0.0": an
    unversioned build still gets a manifest.
    """
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    if match:
        return match.group(1)
    init = (root / "src" / "nexuusbot" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init)
    return match.group(1) if match else "0.0.0"


def _padded_version(version: str) -> str:
    """The version padded to four numeric parts, the Windows resource form.

    The bundle carries no version resource, but the manifest records the
    four-part form anyway so it lines up with the Nuitka bundle's stamp.
    """
    return ".".join((version.split(".") + ["0", "0", "0", "0"])[:4])


def _sha256(path: Path) -> str:
    """The hex sha256 of one file's bytes, read in chunks so size does not matter."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _display(path: Path) -> str:
    """A readable path for console output: repo-relative when possible."""
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _pip_version() -> str | None:
    """The host pip version line, or None when pip is missing.

    None is the skip signal: wheels cannot be vendored without pip, so the
    build prints SKIP and claims no artifact.
    """
    result = _run([sys.executable, "-m", "pip", "--version"])
    if result.returncode != 0:
        return None
    text = (result.stdout or "").strip()
    return text.splitlines()[0] if text else "unknown"


def _missing_support_inputs(root: Path) -> list[str]:
    """The required legal and SBOM inputs that are absent, as repo-relative paths.

    An empty list means the build may proceed; each name is exactly what the
    caller prints, so the fix is named rather than guessed.
    """
    required = [
        root / "LICENSE",
        root / "LICENSE-SDK",
        root / "THIRD-PARTY-NOTICES.md",
        root / "licenses" / "third-party",
        root / "frontend" / "public" / "licenses",
        root / "build" / "sbom.cdx.json",
    ]
    return [path.relative_to(root).as_posix() for path in required if not path.exists()]


def _download_embeddable(dest: Path) -> None:
    """Fetch the pinned embeddable zip into dest.

    Transport-level failures (DNS, refused, timeout) raise Skip: an offline
    machine cannot attempt the build and no artifact is claimed. An HTTP
    error status raises Fail instead, because a 404 on the pinned URL means
    the pin is wrong, which is a real failure rather than an environment gap.
    """
    try:
        with urllib.request.urlopen(EMBEDDABLE_URL, timeout=60) as response:
            data = response.read()
    except urllib.error.HTTPError as exc:
        raise Fail(
            f"python.org returned HTTP {exc.code} for the pinned embeddable "
            f"URL {EMBEDDABLE_URL}; the pin no longer matches the site"
        ) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise Skip(
            f"python.org is unreachable ({exc}); the pinned embeddable zip is "
            "required, so no build was attempted"
        ) from exc
    dest.write_bytes(data)


def _cached_embeddable(cache: Path) -> Path | None:
    """The cached zip when its bytes still match the pin, else None.

    A verified cache lets a build run fully offline; an unverified or absent
    cache sends the caller to the network.
    """
    zip_path = cache / Path(EMBEDDABLE_URL).name
    if zip_path.is_file() and _sha256(zip_path) == EMBEDDABLE_SHA256:
        return zip_path
    return None


def _extract_embeddable(zip_path: Path, python_dir: Path) -> None:
    """Extract the verified embeddable zip into python_dir.

    The archive is trusted because its bytes matched the pinned sha256 before
    this ran, so no path sanitisation is needed here. A missing python.exe
    afterwards means the archive layout changed and the build fails.
    """
    python_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(python_dir)
    if not (python_dir / "python.exe").is_file():
        raise Fail(f"the embeddable archive did not produce python.exe in {python_dir}")


def _patch_pth(python_dir: Path) -> None:
    """Rewrite the embeddable's ._pth so vendored packages import.

    The stock file lists only python313.zip and ".": with it untouched, the
    interpreter ignores PYTHONPATH and cannot see site-packages or the bundle
    root at all, which is why the patch adds Lib/site-packages and ".." and
    uncomments "import site".
    """
    pth = python_dir / PTH_NAME
    if not pth.is_file():
        raise Fail(f"the embeddable archive contains no {PTH_NAME}; the pinned "
                   "layout may have changed upstream")
    pth.write_text(PTH_PATCHED, encoding="utf-8", newline="\n")


def _vendor_command(site_target: Path) -> list[str]:
    """The pip command that fills python/Lib/site-packages.

    Cross-platform vendoring needs --platform, --python-version and
    --only-binary together, and works from any host Python with pip on
    Windows: it resolves the Windows wheels with their transitive
    dependencies for the embedded interpreter. --no-compile keeps the host
    interpreter from writing bytecode the embedded Python cannot use.
    """
    return [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--target",
        str(site_target),
        "--platform",
        VENDOR_PLATFORM,
        "--python-version",
        VENDOR_PYTHON_VERSION,
        "--only-binary=:all:",
        "--no-compile",
        *RUNTIME_DEPS,
    ]


def _copy_package_tree(source: Path, dest: Path) -> int:
    """Copy one source package into the bundle; return the file count.

    __pycache__ and compiled leftovers are left out: the bundle ships source,
    and stale host bytecode would be dead weight at best.
    """
    shutil.copytree(
        source,
        dest,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info"),
    )
    return sum(1 for path in dest.rglob("*") if path.is_file())


def _launcher_bytes() -> bytes:
    """The NexuusBot.cmd launcher as bytes, CRLF-spelled for cmd.exe.

    pythonw.exe is preferred because it runs the app windowless with no
    console at all; the python.exe fallback starts minimized. The embedded
    interpreter's ._pth already puts the bundle root on sys.path, so the
    launcher sets no environment of its own.
    """
    return LAUNCHER_TEXT.replace("\n", "\r\n").encode("ascii")


def _python_license_text() -> str:
    """The PYTHON-LICENSE.txt document for the bundled interpreter.

    The header names the pinned version, the source URL and the pinned hash;
    the body is the embedded PSF-2 text, unchanged.
    """
    header = (
        f"PYTHON-LICENSE.txt for the Nexuus Bot portable bundle.\n"
        "\n"
        f"The only executable in this bundle is the official CPython "
        f"{EMBEDDABLE_VERSION} Windows embeddable interpreter published by "
        f"the Python Software Foundation at {EMBEDDABLE_URL} (sha256 "
        f"{EMBEDDABLE_SHA256}). Its terms are the PSF License Version 2 "
        "below, quoted verbatim from the LICENSE.txt that ships inside that "
        "interpreter (the same terms docs.python.org/3/license.html "
        "publishes). The PSF-2 text is stable across CPython releases; this "
        "copy is embedded in the build script and is not fetched during "
        "builds.\n"
        "\n"
    )
    return header + PSF_LICENSE_TEXT


def _copy_support_files(root: Path, output: Path) -> None:
    """Copy the licences, third-party texts and SBOM into the bundle.

    The build skips earlier when an input is absent, so the SystemExit here
    is a backstop that a healthy tree never reaches.
    """
    for name in ("LICENSE", "LICENSE-SDK", "THIRD-PARTY-NOTICES.md"):
        source = root / name
        if not source.is_file():
            raise SystemExit(f"build: missing required legal file {source}")
    shutil.copy2(root / "LICENSE", output / "LICENSE")
    shutil.copy2(root / "LICENSE-SDK", output / "LICENSE-SDK")
    shutil.copy2(root / "THIRD-PARTY-NOTICES.md", output / "THIRD-PARTY-NOTICES.md")
    shutil.copytree(
        root / "licenses" / "third-party",
        output / "licenses" / "third-party",
    )
    shutil.copytree(
        root / "frontend" / "public" / "licenses",
        output / "licenses" / "fonts",
    )
    sbom = root / "build" / "sbom.cdx.json"
    if not sbom.is_file():
        raise SystemExit(
            "build: missing build/sbom.cdx.json; run python scripts/sbom.py first"
        )
    shutil.copy2(sbom, output / "sbom.cdx.json")


def _self_check(python_dir: Path, output: Path, log_path: Path) -> None:
    """Run the bundled interpreter once and confirm the app imports.

    This is the build's own proof that the patched ._pth, the vendored wheels
    and the copied source tree fit together. The check runs with -B so it
    writes no bytecode: the bundle the manifest describes must be exactly the
    bundle as extracted and copied. A failure here is a real failure: the
    bundle would not start for its user either.
    """
    script = "import cryptography, keyring, nexuusbot, agentdesk; print('import ok')"
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(
            [str(python_dir / "python.exe"), "-I", "-B", "-c", script],
            cwd=str(output),
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
        )
    if result.returncode != 0:
        tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
        print("build: FAIL the bundled interpreter failed its import check", file=sys.stderr)
        print("\n".join(tail), file=sys.stderr)
        raise Fail(f"bundled python.exe exited {result.returncode} on the import check")


def _manifest(
    root: Path,
    output: Path,
    *,
    command: list[str],
    pip_version: str,
    duration: float,
    static_count: int,
    static_index_sha: str,
    embeddable_size: int,
) -> dict[str, Any]:
    """The manifest.json document describing one built bundle.

    Every file under the output directory is hashed here except the manifest
    itself, so verify can catch both a changed file and an added one. Paths
    are relative to the output root and POSIX-spelled, so a manifest written
    on Windows verifies anywhere.
    """
    files = []
    for path in sorted(output.rglob("*")):
        if not path.is_file() or path.name == MARKER_NAME:
            continue
        relative = path.relative_to(output).as_posix()
        files.append(
            {"path": relative, "size": path.stat().st_size, "sha256": _sha256(path)}
        )
    sbom_path = output / "sbom.cdx.json"
    return {
        "schema_version": 1,
        "product": "Nexuus Bot",
        "version": _app_version(root),
        "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "build": {
            "mode": "embeddable-source-portable",
            "chosen_because": (
                "there is no application executable to sign or allowlist: the "
                "only binary is the PSF-signed CPython interpreter, and "
                "application code ships as readable source"
            ),
            "command": command,
            "pip_command": _vendor_command(output / "python" / SITE_PACKAGES_RELATIVE),
            "host_python": platform.python_version(),
            "host_pip": pip_version,
            "platform": platform.platform(),
            "duration_seconds": round(duration, 1),
            "version_numeric": _padded_version(_app_version(root)),
            "entrypoint": LAUNCHER_NAME,
            "admin_required": False,
            "admin_note": (
                "Nothing in the bundle requires elevation. The launcher sets "
                "no environment beyond its own paths; the app writes only to "
                "AGENTDESK_DATA or the user profile."
            ),
            "signing": {
                "status": "psf-signed-interpreter",
                "publisher": "Python Software Foundation",
                "note": (
                    "the only executable is the Python Software Foundation "
                    "signed python.exe; application code ships as source"
                ),
            },
            "sbom": "sbom.cdx.json",
            "sbom_sha256": _sha256(sbom_path),
        },
        "python": {
            "distribution": "windows-embeddable-amd64",
            "version": EMBEDDABLE_VERSION,
            "url": EMBEDDABLE_URL,
            "sha256": EMBEDDABLE_SHA256,
            "size_bytes": embeddable_size,
            "pth": {
                "name": PTH_NAME,
                "lines": PTH_PATCHED.splitlines(),
                "note": (
                    "a ._pth file makes the interpreter ignore PYTHONPATH, so "
                    "all imports resolve through these lines alone"
                ),
            },
            "site_packages": "python/" + SITE_PACKAGES_RELATIVE,
            "runtime_dependencies": RUNTIME_DEPS,
            "license": PYTHON_LICENSE_NAME,
        },
        "frontend": {
            "source": "src/nexuusbot/server/static/spa",
            "files": static_count,
            "index_sha256": static_index_sha,
            "note": "committed Vite bundle; no node needed at runtime",
        },
        "licenses": {
            "core": "LICENSE",
            "plugin_sdk": "LICENSE-SDK",
            "notices": "THIRD-PARTY-NOTICES.md",
            "python": PYTHON_LICENSE_NAME,
            "third_party_texts": sorted(
                p.relative_to(output).as_posix()
                for p in (output / "licenses").rglob("*")
                if p.is_file()
            ),
        },
        "files": files,
    }


def build(args: argparse.Namespace) -> int:
    """Assemble the portable bundle into the output directory and write its manifest.

    Returns 0 on success, 1 on a real failure, and SKIP_EXIT when the
    environment cannot attempt the build at all: offline, pip missing,
    support files missing, a non-Windows host, or an unowned non-empty output
    directory. A skip claims no artifact. --dry-run prints the plan and runs
    nothing, before any prerequisite is enforced.
    """
    root = REPO_ROOT
    output = args.output.resolve()
    static = root / "src" / "nexuusbot" / "server" / "static" / "spa"
    index = static / "index.html"
    if not index.is_file():
        print(
            "build: FAIL missing frontend bundle "
            f"{index.relative_to(root).as_posix()}; run 'npm ci && npm run build' "
            "in frontend/ (it writes the committed static bundle)",
            file=sys.stderr,
        )
        return 1
    static_files = [p for p in static.rglob("*") if p.is_file()]
    static_count = len(static_files)
    static_sha = _sha256(index)
    pip = _pip_version()
    command = [sys.executable, "scripts/build_portable.py", "build"]
    if args.dry_run:
        pip_state = f"host pip {pip}" if pip else "host pip NOT found (build would SKIP)"
        print(f"build: embeddable CPython {EMBEDDABLE_VERSION}; host python {platform.python_version()}; {pip_state}")
        print("build: would fetch:")
        print(f"  url: {EMBEDDABLE_URL}")
        print(f"  pinned sha256: {EMBEDDABLE_SHA256}")
        print("build: vendoring command (not executed, --dry-run):")
        print("  " + " ".join(_vendor_command(output / "python" / SITE_PACKAGES_RELATIVE)))
        print(f"build: frontend bundle {static_count} files, index sha256 {static_sha}")
        print(f"build: output {output}, launcher {LAUNCHER_NAME}")
        return 0

    if os.name != "nt":
        print(
            f"SKIP: build_portable assembles a Windows bundle and this host is "
            f"{sys.platform}. Run it on Windows.",
            file=sys.stderr,
        )
        return SKIP_EXIT
    if pip is None:
        print(
            "SKIP: pip is not available for this interpreter "
            f"({sys.executable}). No bundle was built and no artifact is "
            "claimed: the runtime wheels cannot be vendored without it.",
            file=sys.stderr,
        )
        return SKIP_EXIT

    missing = _missing_support_inputs(root)
    if missing:
        print(
            "SKIP: missing support inputs: " + ", ".join(missing) + "\n"
            "Run: python scripts/sbom.py && python scripts/third_party_notices.py",
            file=sys.stderr,
        )
        return SKIP_EXIT

    if output.exists() and not output.is_dir():
        print(f"build: FAIL output path is a file: {output}", file=sys.stderr)
        return 1
    if output.is_dir() and any(output.iterdir()):
        if (output / MARKER_NAME).is_file() or args.force:
            shutil.rmtree(output)
        else:
            print(
                f"SKIP: refusing to touch non-empty {output} without a prior "
                "manifest.json; pass --force if that directory is yours",
                file=sys.stderr,
            )
            return SKIP_EXIT
    output.parent.mkdir(parents=True, exist_ok=True)

    cache = DOWNLOAD_CACHE
    cache.mkdir(parents=True, exist_ok=True)
    zip_path = _cached_embeddable(cache)
    if zip_path is not None:
        print(f"build: using cached embeddable zip {_display(zip_path)} (sha256 matches the pin)")
    else:
        zip_path = cache / Path(EMBEDDABLE_URL).name
        print(f"build: fetching {EMBEDDABLE_URL}")
        try:
            _download_embeddable(zip_path)
        except Skip as skip:
            print(f"SKIP: {skip}", file=sys.stderr)
            return SKIP_EXIT
        except Fail as fail:
            print(f"build: FAIL {fail}", file=sys.stderr)
            return 1
        if _sha256(zip_path) != EMBEDDABLE_SHA256:
            print(
                "build: FAIL the downloaded embeddable zip does not match the "
                f"pinned sha256 {EMBEDDABLE_SHA256}; refusing to build from "
                "unverified bytes",
                file=sys.stderr,
            )
            return 1

    started = time.monotonic()
    python_dir = output / "python"
    print(f"build: extracting {zip_path.name} into {_display(python_dir)}")
    try:
        _extract_embeddable(zip_path, python_dir)
        _patch_pth(python_dir)
    except Fail as fail:
        print(f"build: FAIL {fail}", file=sys.stderr)
        return 1

    site_target = python_dir / SITE_PACKAGES_RELATIVE
    vendoring = _vendor_command(site_target)
    (root / "build").mkdir(parents=True, exist_ok=True)
    print(
        f"build: vendoring {', '.join(RUNTIME_DEPS)} for {VENDOR_PLATFORM} "
        f"python {VENDOR_PYTHON_VERSION}; log {_display(PIP_LOG)}"
    )
    with PIP_LOG.open("w", encoding="utf-8") as log:
        result = subprocess.run(
            vendoring, cwd=root, stdout=log, stderr=subprocess.STDOUT, text=True
        )
    if result.returncode != 0:
        tail = PIP_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
        print("build: FAIL pip exited " + str(result.returncode), file=sys.stderr)
        print("\n".join(tail), file=sys.stderr)
        return 1

    print(f"build: copying source packages nexuusbot/, agentdesk/ into {_display(output)}")
    nexuusbot_files = _copy_package_tree(root / "src" / "nexuusbot", output / "nexuusbot")
    agentdesk_files = _copy_package_tree(root / "src" / "agentdesk", output / "agentdesk")
    (output / LAUNCHER_NAME).write_bytes(_launcher_bytes())
    (output / PYTHON_LICENSE_NAME).write_text(
        _python_license_text(), encoding="utf-8", newline="\n"
    )
    _copy_support_files(root, output)

    try:
        _self_check(python_dir, output, root / "build" / "portable-selfcheck.log")
    except Fail as fail:
        print(f"build: FAIL {fail}", file=sys.stderr)
        return 1

    duration = time.monotonic() - started
    manifest = _manifest(
        root,
        output,
        command=command,
        pip_version=pip,
        duration=duration,
        static_count=static_count,
        static_index_sha=static_sha,
        embeddable_size=zip_path.stat().st_size,
    )
    (output / MARKER_NAME).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        f"build: wrote {_display(output)} "
        f"({len(manifest['files'])} files, {duration:.0f}s, psf-signed interpreter)"
    )
    print(f"build: source packages {nexuusbot_files + agentdesk_files} files, SPA {static_count} files")
    print(f"build: interpreter sha256 {_sha256(python_dir / 'python.exe')}")
    return 0


def _http_health(port: int) -> tuple[int, str]:
    """GET /health on loopback: the status and the start of the body.

    Status 0 with the failure text means no HTTP response arrived at all,
    which is how the smoke loop tells a dead process from a live one.
    """
    url = f"http://127.0.0.1:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status, response.read(2000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(2000).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, str(exc)


def _free_port() -> int:
    """An ephemeral loopback port, bound and released, for the smoke run."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _stop(pid: int) -> None:
    """Kill a process and its children, so a smoke run leaves nothing behind.

    Best effort: a process that is already gone is not an error.
    """
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            text=True,
        )
    else:  # pragma: no cover - the product target is Windows
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def _verify_manifest(output: Path) -> list[str]:
    """Every mismatch between the bundle and its manifest, as readable lines.

    An empty list means the bundle verifies: listed files exist at the
    recorded size and hash, and nothing unlisted sits in the directory.
    """
    manifest_path = output / MARKER_NAME
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read {manifest_path}: {exc}"]
    errors: list[str] = []
    listed: set[str] = set()
    for item in manifest.get("files") or []:
        relative = str(item.get("path"))
        listed.add(relative)
        path = output / relative
        if not path.is_file():
            errors.append(f"missing: {relative}")
            continue
        if path.stat().st_size != item.get("size"):
            errors.append(f"size mismatch: {relative}")
        if _sha256(path) != item.get("sha256"):
            errors.append(f"sha256 mismatch: {relative}")
    for path in output.rglob("*"):
        if not path.is_file() or path.name == MARKER_NAME:
            continue
        relative = path.relative_to(output).as_posix()
        if relative not in listed:
            errors.append(f"unlisted file: {relative}")
    return errors


def verify(args: argparse.Namespace) -> int:
    """Check the bundle on disk against its manifest.json.

    Returns 0 and prints PASS when every listed file matches its recorded
    size and sha256 and no unlisted file is present; otherwise 1, with one
    line per problem on stderr.
    """
    output = args.output.resolve()
    errors = _verify_manifest(output)
    if errors:
        print("verify: FAIL", file=sys.stderr)
        for error in errors:
            print("  " + error, file=sys.stderr)
        return 1
    manifest = json.loads((output / MARKER_NAME).read_text(encoding="utf-8"))
    print(
        f"verify: PASS {len(manifest.get('files') or [])} files match manifest.json "
        f"(version {manifest.get('version')}, interpreter "
        f"{(manifest.get('python') or {}).get('version')})"
    )
    return 0


def smoke(args: argparse.Namespace) -> int:
    """Start the bundled interpreter and check that it serves /health.

    Returns 0 when the server answers 200 or 401 (401 proves the HTTP server
    and auth gate are live, since the bootstrap token never leaves the
    process), 1 when it does not, and SKIP_EXIT when there is no bundle to
    start. A run writes build/portable-smoke-report.json either way.
    """
    output = args.output.resolve()
    interpreter = output / "python" / "python.exe"
    if not interpreter.is_file():
        print(
            f"SKIP: no portable bundle at {output} (python/python.exe is "
            "missing). No smoke result is claimed. Run 'python "
            "scripts/build_portable.py build' first.",
            file=sys.stderr,
        )
        return SKIP_EXIT
    manifest_errors = _verify_manifest(output)
    if manifest_errors:
        print("smoke: FAIL bundle manifest does not match", file=sys.stderr)
        for error in manifest_errors:
            print("  " + error, file=sys.stderr)
        return 1
    port = args.port or _free_port()
    with tempfile.TemporaryDirectory(prefix="nexuusbot-portable-smoke-") as data_dir:
        env = dict(os.environ)
        env["AGENTDESK_DATA"] = data_dir
        # The smoke run must leave the shipped tree byte-identical: bytecode
        # caches written under the bundle would make verify fail afterwards.
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.setdefault("PYTHONUTF8", "1")
        log_path = SMOKE_LOG
        log_path.parent.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [str(interpreter), "-m", "nexuusbot.server", "--port", str(port), "--no-browser"],
                cwd=str(output),
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        status = 0
        body = ""
        try:
            deadline = started + args.timeout
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                status, body = _http_health(port)
                if status in (200, 401):
                    break
                time.sleep(0.4)
            elapsed = time.monotonic() - started
            alive = process.poll() is None
            payload: dict[str, Any] = {
                "interpreter": "python/python.exe",
                "interpreter_sha256": _sha256(interpreter),
                "embeddable_version": EMBEDDABLE_VERSION,
                "port": port,
                "http_status": status,
                "response_excerpt": body[:500],
                "startup_seconds": round(elapsed, 2),
                "process_alive": alive,
                "authenticated": status == 200,
                "note": (
                    "HTTP 401 is the expected unauthenticated /health response: "
                    "the bootstrap token is held in memory only, so a smoke test "
                    "cannot read it. 401 proves the HTTP server and auth gate are "
                    "live; 200 additionally proves the health payload."
                ),
                "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            }
            if status == 200:
                try:
                    payload["health"] = json.loads(body)
                except json.JSONDecodeError:
                    payload["health_error"] = "health body was not JSON"
            SMOKE_REPORT.write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n"
            )
            if status not in (200, 401) or not alive:
                log_tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
                print(
                    f"smoke: FAIL bundled interpreter did not serve /health "
                    f"(status {status}, alive={alive}); see {log_path}",
                    file=sys.stderr,
                )
                print("\n".join(log_tail), file=sys.stderr)
                return 1
            print(
                f"smoke: PASS portable bundle served /health on 127.0.0.1:{port} "
                f"with HTTP {status} in {elapsed:.1f}s (psf-signed interpreter)"
            )
            print(f"smoke: report {SMOKE_REPORT.relative_to(REPO_ROOT).as_posix()}")
            return 0
        finally:
            if process.poll() is None and not args.keep:
                _stop(process.pid)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def main(argv: list[str] | None = None) -> int:
    """Parse the subcommand and return its exit code.

    No subcommand, or a leading flag, means build, so the bare command keeps
    working; argparse's own exits are turned back into codes.
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        argv = ["build", *argv]
    parser = argparse.ArgumentParser(
        prog="build_portable.py",
        description="Build/verify/smoke the Nexuus Bot exe-free portable Windows bundle.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build_parser = sub.add_parser("build", help="build dist/nexuus-bot-portable")
    build_parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    build_parser.add_argument("--force", action="store_true")
    build_parser.add_argument(
        "--dry-run", action="store_true",
        help="print the plan without downloading, vendoring or writing",
    )
    build_parser.set_defaults(func=build)

    verify_parser = sub.add_parser("verify", help="check files against manifest.json")
    verify_parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    verify_parser.set_defaults(func=verify)

    smoke_parser = sub.add_parser("smoke", help="start the bundle and check /health")
    smoke_parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    smoke_parser.add_argument("--port", type=int, default=0)
    smoke_parser.add_argument("--timeout", type=float, default=60.0)
    smoke_parser.add_argument("--keep", action="store_true")
    smoke_parser.set_defaults(func=smoke)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
