#!/usr/bin/env python3
"""Build the Nexuus Bot native macOS app bundle with Nuitka.

Each architecture is built on a matching macOS runner. The app is copied with
its legal notices and SBOM beside it, then signed ad-hoc. Developer ID signing
and notarization are not configured.

Commands:
    python scripts/build_macos.py build [--arch arm64|x86_64|auto] [--output DIR] [--force] [--dry-run]
    python scripts/build_macos.py verify [--output DIR]
    python scripts/build_macos.py smoke [--output DIR] [--port N] [--timeout S] [--keep]

Exit codes: 0 success, 1 failure, 3 deliberate skip. A skip is printed as SKIP
and never reported as a build.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "dist" / "nexuus-bot-macos"
NUITKA_BUILD_ROOT = REPO_ROOT / "build" / "nuitka-macos"
APP_NAME = "Nexuus Bot.app"
PRODUCT_NAME = "Nexuus Bot"
SIGNED_APP_NAME = "com.kanitmann01.nexuusbot"
ENTRYPOINT = "scripts/agent_desk_entry.py"
COMPATIBILITY_PACKAGE = "agent" + "desk"
MARKER_NAME = "manifest.json"
SKIP_EXIT = 3
SMOKE_REPORT = REPO_ROOT / "build" / "macos-smoke-report.json"
SMOKE_LOG = REPO_ROOT / "build" / "macos-smoke.log"
SIGNING_NOTE = (
    "Ad-hoc signature satisfies Apple Silicon execution. Gatekeeper may block "
    "a quarantined download; Developer ID signing and notarization are not "
    "configured."
)
SPCTL_NOTE = (
    "An ad-hoc app is expected to be rejected by Gatekeeper. Rejection is "
    "recorded and does not fail the build."
)


class Skip(Exception):
    """A deliberate skip: the environment cannot attempt the command right now."""


class Fail(Exception):
    """A real failure: the command was attempted and cannot continue honestly."""


def _run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
    """Run one command with its output captured as text."""
    return subprocess.run(cmd, text=True, capture_output=True, **kwargs)


def _app_version(root: Path) -> str:
    """Read the product version from pyproject.toml, then the package init."""
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    if match:
        return match.group(1)
    init = (root / "src" / "nexuusbot" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init)
    return match.group(1) if match else "0.0.0"


def _sha256(path: Path) -> str:
    """Return one file's sha256, read in chunks so size does not matter."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _display(path: Path) -> str:
    """Return a repo-relative POSIX path when possible."""
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _timestamp() -> str:
    """Return the current UTC time in the manifest's second-resolution form."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def _nuitka_version() -> str | None:
    """Return the installed Nuitka version, or None when it is unavailable."""
    try:
        result = _run([sys.executable, "-m", "nuitka", "--version"])
    except OSError:
        return None
    if result.returncode != 0:
        return None
    text = (result.stdout or "") + (result.stderr or "")
    match = re.search(r"Nuitka\s+([0-9][^\s]*)", text)
    if match:
        return match.group(1)
    return text.strip().splitlines()[0] if text.strip() else "unknown"


def _host_architecture() -> str | None:
    """Map the host machine name to a supported Nuitka architecture."""
    machine = platform.machine().lower()
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    return None


def _resolve_arch(requested: str, *, enforce_host: bool) -> str:
    """Resolve auto and reject an explicit cross-architecture build."""
    host = _host_architecture()
    if requested == "auto":
        if host is None:
            raise Skip(
                f"cannot map host architecture {platform.machine()!r} to arm64 "
                "or x86_64; no build was attempted"
            )
        return host
    if enforce_host and host != requested:
        raise Fail(
            f"requested architecture {requested} does not match host "
            f"architecture {host or platform.machine()}; cross-compilation is "
            "not assumed, use a matching macOS runner"
        )
    return requested


def _build_command(root: Path, arch: str) -> list[str]:
    """Return the exact Nuitka command for one native macOS app bundle."""
    return [
        sys.executable,
        "-m",
        "nuitka",
        "--mode=app",
        "--macos-target-arch=" + arch,
        "--macos-app-name=" + PRODUCT_NAME,
        "--macos-signed-app-name=" + SIGNED_APP_NAME,
        "--macos-app-version=" + _app_version(root),
        "--output-folder-name=" + PRODUCT_NAME,
        "--include-package=nexuusbot",
        "--include-package=" + COMPATIBILITY_PACKAGE,
        "--include-data-dir=src/nexuusbot/server/static=nexuusbot/server/static",
        "--nofollow-import-to=tests",
        "--nofollow-import-to=pytest",
        "--output-dir=build/nuitka-macos/" + arch,
        "--report=build/nuitka-macos-report-" + arch + ".xml",
        "--remove-output",
        ENTRYPOINT,
    ]


def _codesign_sign_command(app: Path) -> list[str]:
    """Return the ad-hoc signing command for the final copied app."""
    return ["codesign", "--force", "--deep", "--sign", "-", str(app)]


def _codesign_verify_command(app: Path) -> list[str]:
    """Return the strict signature verification command."""
    return [
        "codesign",
        "--verify",
        "--deep",
        "--strict",
        "--verbose=2",
        str(app),
    ]


def _spctl_command(app: Path) -> list[str]:
    """Return the Gatekeeper assessment command."""
    return ["spctl", "--assess", "--type", "execute", "--verbose=4", str(app)]


def _lipo_command(executable: Path) -> list[str]:
    """Return the architecture inspection command for the main executable."""
    return ["lipo", "-archs", str(executable)]


def _print_dry_run(output: Path, arch: str) -> None:
    """Print the exact build and signing commands without running them."""
    command = _build_command(REPO_ROOT, arch)
    app = output / APP_NAME
    print(
        f"build: dry-run for {arch}; no commands were run and no output was "
        "created"
    )
    print("build: Nuitka command (not executed, --dry-run):")
    print("  PYTHONPATH=src " + shlex.join(command))
    print("build: codesign commands (not executed, --dry-run):")
    print("  " + shlex.join(_codesign_sign_command(app)))
    print("  " + shlex.join(_codesign_verify_command(app)))
    print("build: Gatekeeper command (not executed, rejection is expected):")
    print("  " + shlex.join(_spctl_command(app)))
    print(f"build: app {app}; report build/nuitka-macos-report-{arch}.xml")


def _missing_support_inputs(root: Path) -> list[str]:
    """Return the required legal and SBOM inputs that are absent."""
    required = [
        root / "LICENSE",
        root / "LICENSE-SDK",
        root / "THIRD-PARTY-NOTICES.md",
        root / "licenses" / "third-party",
        root / "frontend" / "public" / "licenses",
        root / "build" / "sbom.cdx.json",
    ]
    return [path.relative_to(root).as_posix() for path in required if not path.exists()]


def _missing_prerequisites(root: Path) -> list[str]:
    """Return source inputs needed before Nuitka can attempt a build."""
    required = [
        root / ENTRYPOINT,
        root / "src" / "nexuusbot",
        root / "src" / COMPATIBILITY_PACKAGE,
        root / "src" / "nexuusbot" / "server" / "static" / "spa" / "index.html",
    ]
    return [path.relative_to(root).as_posix() for path in required if not path.exists()]


def _require_tools(*names: str) -> None:
    """Skip when a required host command is unavailable."""
    missing = [name for name in names if shutil.which(name) is None]
    if missing:
        raise Skip(
            "missing host tools: "
            + ", ".join(missing)
            + "; no app was built and no artifact is claimed"
        )


def _prepare_output(output: Path, force: bool) -> None:
    """Clear an owned output directory or refuse an unowned non-empty one."""
    if not output.exists():
        return
    if not output.is_dir():
        raise Fail(f"output path is a file: {output}")
    if not any(output.iterdir()):
        return
    if (output / MARKER_NAME).is_file() or force:
        shutil.rmtree(output)
        return
    raise Skip(
        f"refusing to touch non-empty {output} without a prior manifest.json; "
        "pass --force if that directory is yours"
    )


def _copy_support_files(root: Path, output: Path) -> None:
    """Copy the legal notices, third-party texts, font licenses and SBOM."""
    for name in ("LICENSE", "LICENSE-SDK", "THIRD-PARTY-NOTICES.md"):
        source = root / name
        if not source.is_file():
            raise Fail(f"missing required legal file {source}")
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
        raise Fail(
            "missing build/sbom.cdx.json; run python scripts/sbom.py first"
        )
    shutil.copy2(sbom, output / "sbom.cdx.json")


def _frontend_metadata(root: Path) -> tuple[int, str]:
    """Return the committed SPA file count and index sha256."""
    static = root / "src" / "nexuusbot" / "server" / "static" / "spa"
    index = static / "index.html"
    if not index.is_file():
        raise Fail(f"missing frontend bundle {index}")
    return sum(1 for path in static.rglob("*") if path.is_file()), _sha256(index)


def _find_built_app(build_dir: Path) -> Path:
    """Return Nuitka's expected app bundle, never a differently named asset."""
    app = build_dir / APP_NAME
    if not app.is_dir():
        raise Fail(
            f"Nuitka produced no {APP_NAME} in {build_dir}; the stable app "
            "bundle name is required"
        )
    return app


def _app_executable(app: Path) -> Path:
    """Locate the main executable directly under Contents/MacOS."""
    directory = app / "Contents" / "MacOS"
    if not directory.is_dir():
        raise Fail(f"app bundle has no Contents/MacOS directory: {app}")
    files = sorted(path for path in directory.iterdir() if path.is_file())
    executables = [path for path in files if os.access(path, os.X_OK)]
    candidates = executables or files
    preferred_name = app.name[:-4] if app.name.endswith(".app") else app.name
    preferred = [path for path in candidates if path.name == preferred_name]
    if len(preferred) == 1:
        return preferred[0]
    if len(candidates) == 1:
        return candidates[0]
    raise Fail(
        f"cannot identify one main executable in {directory}; found "
        + ", ".join(path.name for path in candidates)
    )


def _result_record(command: list[str], result: subprocess.CompletedProcess) -> dict[str, Any]:
    """Return the command, exit code and captured output as manifest data."""
    return {
        "command": command,
        "exit_code": result.returncode,
        "stdout": result.stdout or "",
        "stderr": result.stderr or "",
    }


def _verify_signature(app: Path) -> dict[str, Any]:
    """Verify the final app signature and return its command record."""
    command = _codesign_verify_command(app)
    result = _run(command)
    record = _result_record(command, result)
    if result.returncode != 0:
        output = (result.stdout or "") + (result.stderr or "")
        raise Fail(
            f"codesign verification exited {result.returncode}: {output.strip()}"
        )
    return record


def _sign_app(app: Path) -> dict[str, Any]:
    """Ad-hoc sign the final copied app and verify the result."""
    command = _codesign_sign_command(app)
    result = _run(command)
    if result.returncode != 0:
        output = (result.stdout or "") + (result.stderr or "")
        raise Fail(f"codesign signing exited {result.returncode}: {output.strip()}")
    return _verify_signature(app)


def _assess_app(app: Path) -> dict[str, Any]:
    """Record Gatekeeper's assessment without failing on expected rejection."""
    command = _spctl_command(app)
    result = _run(command)
    record = _result_record(command, result)
    record["accepted"] = result.returncode == 0
    record["note"] = SPCTL_NOTE
    return record


def _inspect_arch(executable: Path, expected: str) -> dict[str, Any]:
    """Record lipo output and require the requested architecture."""
    command = _lipo_command(executable)
    result = _run(command)
    arches = (result.stdout or "").split()
    record = _result_record(command, result)
    record["executable"] = executable.name
    record["arches"] = arches
    record["expected_architecture"] = expected
    if result.returncode != 0:
        output = (result.stdout or "") + (result.stderr or "")
        raise Fail(f"lipo exited {result.returncode}: {output.strip()}")
    if expected not in arches:
        raise Fail(
            f"main executable architectures {arches or ['unknown']} do not "
            f"include requested architecture {expected}"
        )
    return record


def _manifest_files(output: Path) -> list[dict[str, Any]]:
    """Hash every output file except the root manifest itself."""
    files = []
    marker = output / MARKER_NAME
    for path in sorted(output.rglob("*")):
        if not path.is_file() or path == marker:
            continue
        files.append(
            {
                "path": path.relative_to(output).as_posix(),
                "size": path.stat().st_size,
                "sha256": _sha256(path),
            }
        )
    return files


def _manifest(
    root: Path,
    output: Path,
    *,
    command: list[str],
    architecture: str,
    nuitka: str,
    duration: float,
    static_count: int,
    static_index_sha: str,
    codesign_verify: dict[str, Any],
    spctl: dict[str, Any],
    lipo: dict[str, Any],
) -> dict[str, Any]:
    """Describe one signed app and every file shipped beside it."""
    sbom_path = output / "sbom.cdx.json"
    executable = _app_executable(output / APP_NAME)
    return {
        "schema_version": 1,
        "product": PRODUCT_NAME,
        "version": _app_version(root),
        "built_at": _timestamp(),
        "build": {
            "mode": "nuitka-macos-app",
            "command": command,
            "platform": platform.platform(),
            "architecture": architecture,
            "entrypoint": APP_NAME,
            "nuitka_entrypoint": ENTRYPOINT,
            "app": APP_NAME,
            "executable": executable.relative_to(output).as_posix(),
            "nuitka": nuitka,
            "python": platform.python_version(),
            "duration_seconds": round(duration, 1),
            "nuitka_report": f"build/nuitka-macos-report-{architecture}.xml",
            "admin_required": False,
            "admin_note": (
                "No build or launch step requires administrator privileges. "
                "Runtime data is written to AGENTDESK_DATA or the user profile."
            ),
            "signing": {
                "status": "ad-hoc",
                "notarized": False,
                "note": SIGNING_NOTE,
            },
            "codesign_verify": codesign_verify,
            "spctl": spctl,
            "lipo": lipo,
            "sbom": "sbom.cdx.json",
            "sbom_sha256": _sha256(sbom_path),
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
            "third_party_texts": sorted(
                path.relative_to(output).as_posix()
                for path in (output / "licenses").rglob("*")
                if path.is_file()
            ),
        },
        "files": _manifest_files(output),
    }


def _log_tail(path: Path, count: int = 60) -> str:
    """Return the last log lines for an actionable failure message."""
    try:
        return "\n".join(
            path.read_text(encoding="utf-8", errors="replace").splitlines()[-count:]
        )
    except OSError:
        return ""


def build(args: argparse.Namespace) -> int:
    """Build, sign and describe one native macOS app bundle."""
    output = args.output.resolve()
    owns_output = False
    try:
        if args.dry_run:
            arch = _resolve_arch(args.arch, enforce_host=False)
            _print_dry_run(output, arch)
            return 0
        if sys.platform != "darwin":
            raise Skip(
                f"build_macos builds a macOS app and this host is {sys.platform}; "
                "run it on macOS"
            )
        arch = _resolve_arch(args.arch, enforce_host=True)
        nuitka = _nuitka_version()
        if nuitka is None:
            raise Skip(
                f"Nuitka is not installed for this interpreter ({sys.executable}); "
                "no app was built and no artifact is claimed"
            )
        missing = _missing_support_inputs(REPO_ROOT)
        if missing:
            raise Skip(
                "missing support inputs: "
                + ", ".join(missing)
                + "; run python scripts/sbom.py && "
                "python scripts/third_party_notices.py"
            )
        missing = _missing_prerequisites(REPO_ROOT)
        if missing:
            raise Skip(
                "missing network-independent prerequisites: "
                + ", ".join(missing)
                + "; no app was built"
            )
        _require_tools("codesign", "spctl", "lipo")
        static_count, static_index_sha = _frontend_metadata(REPO_ROOT)
        _prepare_output(output, args.force)
        owns_output = True

        command = _build_command(REPO_ROOT, arch)
        build_dir = NUITKA_BUILD_ROOT / arch
        report = REPO_ROOT / "build" / f"nuitka-macos-report-{arch}.xml"
        log_path = REPO_ROOT / "build" / f"nuitka-macos-build-{arch}.log"
        if build_dir.exists():
            shutil.rmtree(build_dir)
        if report.exists():
            report.unlink()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT / "src") + os.pathsep + env.get(
            "PYTHONPATH", ""
        )
        print(f"build: Nuitka {nuitka} for {arch}; log {_display(log_path)}")
        started = time.monotonic()
        with log_path.open("w", encoding="utf-8") as log:
            result = subprocess.run(
                command,
                cwd=REPO_ROOT,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
            )
        duration = time.monotonic() - started
        if result.returncode != 0:
            raise Fail(
                f"Nuitka exited {result.returncode}\n{_log_tail(log_path)}"
            )

        source_app = _find_built_app(build_dir)
        output.parent.mkdir(parents=True, exist_ok=True)
        app = output / APP_NAME
        shutil.copytree(source_app, app, symlinks=True)
        _copy_support_files(REPO_ROOT, output)
        print(f"build: ad-hoc signing {_display(app)}")
        codesign_verify = _sign_app(app)
        spctl = _assess_app(app)
        if spctl["accepted"]:
            print("build: Gatekeeper accepted the ad-hoc app")
        else:
            print(
                f"build: Gatekeeper rejected the ad-hoc app as expected "
                f"(exit {spctl['exit_code']}); recorded in manifest.json"
            )
        lipo = _inspect_arch(_app_executable(app), arch)
        manifest = _manifest(
            REPO_ROOT,
            output,
            command=command,
            architecture=arch,
            nuitka=nuitka,
            duration=duration,
            static_count=static_count,
            static_index_sha=static_index_sha,
            codesign_verify=codesign_verify,
            spctl=spctl,
            lipo=lipo,
        )
        (output / MARKER_NAME).write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        print(
            f"build: wrote {_display(output)} "
            f"({len(manifest['files'])} files, {duration:.0f}s, "
            f"ad-hoc signed, {arch})"
        )
        print(f"build: executable sha256 {_sha256(_app_executable(app))}")
        return 0
    except Skip as skip:
        print(f"SKIP: {skip}", file=sys.stderr)
        return SKIP_EXIT
    except (Fail, OSError) as exc:
        if owns_output and output.exists():
            try:
                shutil.rmtree(output)
            except OSError as cleanup_error:
                print(
                    f"build: FAIL could not remove partial output: {cleanup_error}",
                    file=sys.stderr,
                )
        print(f"build: FAIL {exc}", file=sys.stderr)
        return 1


def _http_health(port: int) -> tuple[int, str]:
    """GET /health on loopback and return its status and body excerpt."""
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/health", timeout=2
        ) as response:
            return response.status, response.read(2000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(2000).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, str(exc)


def _free_port() -> int:
    """Return an ephemeral loopback port, bound and released."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _stop_process(process: subprocess.Popen) -> None:
    """Terminate the smoke process group, then force-kill it if necessary."""
    if process.poll() is not None:
        process.wait()
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, getattr(signal, "SIGKILL", 9))
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _verify_manifest(output: Path) -> list[str]:
    """Return every missing, changed, malformed or unlisted manifest file."""
    manifest_path = output / MARKER_NAME
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read {manifest_path}: {exc}"]
    if not isinstance(manifest, dict):
        return ["manifest.json must contain a JSON object"]
    items = manifest.get("files")
    if not isinstance(items, list):
        return ["manifest.json files must be a list"]
    errors: list[str] = []
    listed: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            errors.append("malformed manifest file entry")
            continue
        relative = item.get("path")
        if not isinstance(relative, str) or not relative or "\\" in relative:
            errors.append(f"invalid manifest path: {relative!r}")
            continue
        pure = PurePosixPath(relative)
        if (
            pure.is_absolute()
            or ".." in pure.parts
            or pure.as_posix() != relative
            or relative == MARKER_NAME
        ):
            errors.append(f"invalid manifest path: {relative!r}")
            continue
        if relative in listed:
            errors.append(f"duplicate manifest path: {relative}")
            continue
        listed.add(relative)
        size = item.get("size")
        expected_hash = item.get("sha256")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            errors.append(f"invalid size: {relative}")
        if (
            not isinstance(expected_hash, str)
            or re.fullmatch(r"[0-9a-f]{64}", expected_hash) is None
        ):
            errors.append(f"invalid sha256: {relative}")
        path = output.joinpath(*pure.parts)
        if not path.is_file():
            errors.append(f"missing: {relative}")
            continue
        try:
            if path.stat().st_size != size:
                errors.append(f"size mismatch: {relative}")
            if _sha256(path) != expected_hash:
                errors.append(f"sha256 mismatch: {relative}")
        except OSError as exc:
            errors.append(f"cannot read {relative}: {exc}")
    for path in output.rglob("*"):
        if not path.is_file() or path == manifest_path:
            continue
        relative = path.relative_to(output).as_posix()
        if relative not in listed:
            errors.append(f"unlisted file: {relative}")
    return errors


def verify(args: argparse.Namespace) -> int:
    """Verify every manifest hash, the ad-hoc signature and the architecture."""
    output = args.output.resolve()
    try:
        if sys.platform != "darwin":
            raise Skip(
                f"macOS app verification requires codesign and lipo; this host "
                f"is {sys.platform}"
            )
        errors = _verify_manifest(output)
        if errors:
            raise Fail("bundle manifest does not match:\n  " + "\n  ".join(errors))
        manifest = json.loads((output / MARKER_NAME).read_text(encoding="utf-8"))
        architecture = (manifest.get("build") or {}).get("architecture")
        if architecture not in ("arm64", "x86_64"):
            raise Fail(f"manifest has unsupported architecture: {architecture!r}")
        _require_tools("codesign", "lipo")
        app = output / APP_NAME
        _verify_signature(app)
        lipo = _inspect_arch(_app_executable(app), architecture)
    except Skip as skip:
        print(f"SKIP: {skip}", file=sys.stderr)
        return SKIP_EXIT
    except (Fail, OSError, json.JSONDecodeError) as exc:
        print(f"verify: FAIL {exc}", file=sys.stderr)
        return 1
    print(
        f"verify: PASS {len(manifest.get('files') or [])} files match "
        f"manifest.json (version {manifest.get('version')}, "
        f"arches {', '.join(lipo['arches'])}, ad-hoc signature verified)"
    )
    return 0


def _write_smoke_report(payload: dict[str, Any]) -> None:
    """Write one actual smoke result to the repository's build directory."""
    SMOKE_REPORT.parent.mkdir(parents=True, exist_ok=True)
    SMOKE_REPORT.write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def smoke(args: argparse.Namespace) -> int:
    """Launch the app executable and accept HTTP 200 or 401 from /health."""
    output = args.output.resolve()
    app = output / APP_NAME
    if not app.is_dir():
        print(
            f"SKIP: no macOS app at {app}; no smoke result is claimed. Run "
            "'python scripts/build_macos.py build' first.",
            file=sys.stderr,
        )
        return SKIP_EXIT
    try:
        errors = _verify_manifest(output)
        if errors:
            raise Fail("bundle manifest does not match:\n  " + "\n  ".join(errors))
        if sys.platform != "darwin":
            raise Skip(
                f"macOS app smoke requires a macOS host; this host is {sys.platform}"
            )
        _require_tools("codesign", "lipo")
        manifest = json.loads((output / MARKER_NAME).read_text(encoding="utf-8"))
        architecture = (manifest.get("build") or {}).get("architecture")
        if architecture not in ("arm64", "x86_64"):
            raise Fail(f"manifest has unsupported architecture: {architecture!r}")
        executable = _app_executable(app)
        port = args.port or _free_port()
        started = time.monotonic()
        payload: dict[str, Any] = {
            "app": APP_NAME,
            "app_sha256": _sha256(executable),
            "app_sha256_kind": "main-executable",
            "executable": executable.relative_to(output).as_posix(),
            "architecture": architecture,
            "port": port,
            "status": "fail",
            "startup_seconds": 0.0,
            "signing_status": "unknown",
            "signing_verified": False,
            "timestamp": _timestamp(),
        }
        try:
            codesign_verify = _verify_signature(app)
        except Fail as exc:
            payload["error"] = str(exc)
            payload["signing_status"] = "invalid"
            payload["startup_seconds"] = round(time.monotonic() - started, 2)
            _write_smoke_report(payload)
            print(f"smoke: FAIL {exc}", file=sys.stderr)
            return 1
        payload["signing_status"] = "ad-hoc"
        payload["signing_verified"] = True
        payload["codesign_verify"] = codesign_verify
        try:
            lipo = _inspect_arch(executable, architecture)
        except Fail as exc:
            payload["error"] = str(exc)
            payload["startup_seconds"] = round(time.monotonic() - started, 2)
            _write_smoke_report(payload)
            print(f"smoke: FAIL {exc}", file=sys.stderr)
            return 1
        payload["arches"] = lipo["arches"]
        payload["lipo"] = lipo
        SMOKE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="nexuusbot-macos-smoke-") as data_dir:
            env = dict(os.environ)
            env["AGENTDESK_DATA"] = data_dir
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONUTF8"] = "1"
            try:
                with SMOKE_LOG.open("w", encoding="utf-8") as log:
                    process = subprocess.Popen(
                        [
                            str(executable),
                            "--port",
                            str(port),
                            "--no-browser",
                        ],
                        cwd=str(output),
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
            except OSError as exc:
                payload["error"] = str(exc)
                payload["startup_seconds"] = round(
                    time.monotonic() - started, 2
                )
                _write_smoke_report(payload)
                print(f"smoke: FAIL could not launch app: {exc}", file=sys.stderr)
                return 1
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
                payload["http_status"] = status
                payload["response_excerpt"] = body[:500]
                payload["startup_seconds"] = round(elapsed, 2)
                payload["process_alive"] = alive
                payload["authenticated"] = status == 200
                payload["note"] = (
                    "HTTP 401 is the expected unauthenticated /health response: "
                    "the bootstrap token is held in memory only, so a smoke test "
                    "cannot read it. 401 proves the HTTP server and auth gate are "
                    "live; 200 additionally proves the health payload."
                )
                if status == 200:
                    try:
                        payload["health"] = json.loads(body)
                    except json.JSONDecodeError:
                        payload["health_error"] = "health body was not JSON"
                if status in (200, 401) and alive:
                    payload["status"] = "pass"
                else:
                    payload["error"] = (
                        f"/health returned {status} and process_alive={alive}"
                    )
                _write_smoke_report(payload)
                if payload["status"] != "pass":
                    print(
                        f"smoke: FAIL app did not serve /health (status {status}, "
                        f"alive={alive}); see {SMOKE_LOG}",
                        file=sys.stderr,
                    )
                    print(_log_tail(SMOKE_LOG, 30), file=sys.stderr)
                    return 1
                print(
                    f"smoke: PASS {PRODUCT_NAME} served /health on "
                    f"127.0.0.1:{port} with HTTP {status} in {elapsed:.1f}s "
                    f"(ad-hoc signature verified, {architecture})"
                )
                print(f"smoke: report {_display(SMOKE_REPORT)}")
                if args.keep:
                    print(f"smoke: process group {process.pid} left running")
                return 0
            finally:
                if args.keep:
                    if process.poll() is not None:
                        process.wait()
                else:
                    _stop_process(process)
    except Skip as skip:
        print(f"SKIP: {skip}", file=sys.stderr)
        return SKIP_EXIT
    except (Fail, OSError, json.JSONDecodeError) as exc:
        print(f"smoke: FAIL {exc}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    """Parse the subcommand and return its exit code."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        argv = ["build", *argv]
    parser = argparse.ArgumentParser(
        prog="build_macos.py",
        description="Build/verify/smoke the Nexuus Bot native macOS app bundle.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build_parser = sub.add_parser("build", help="build dist/nexuus-bot-macos")
    build_parser.add_argument(
        "--arch", choices=("arm64", "x86_64", "auto"), default="auto"
    )
    build_parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    build_parser.add_argument("--force", action="store_true")
    build_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the exact commands without building or writing output",
    )
    build_parser.set_defaults(func=build)

    verify_parser = sub.add_parser("verify", help="check files, signature and arch")
    verify_parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    verify_parser.set_defaults(func=verify)

    smoke_parser = sub.add_parser("smoke", help="start the app and check /health")
    smoke_parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    smoke_parser.add_argument("--port", type=int, default=0)
    smoke_parser.add_argument("--timeout", type=float, default=60.0)
    smoke_parser.add_argument("--keep", action="store_true")
    smoke_parser.set_defaults(func=smoke)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
