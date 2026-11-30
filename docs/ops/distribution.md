# Enterprise distribution

Status: 2026-11-29. This document describes the one-folder Windows bundle,
the native macOS app bundles, what IT must provide, and the AppLocker rule
template. The Windows bundle is **unsigned in this environment**; no publisher
string exists yet. Treat the AppLocker section as a template to complete after
signing, not as a deployed policy.

The product is Nexuus Bot. The names the bundle and its rules ship with
(`AgentDesk.exe`, `dist/agent-desk`, the `\\fileserver\AgentDesk` install
and update shares, `agent-desk.zip`, the AppLocker `BinaryName`) are
compatibility identifiers: they keep their exact spelling so endpoint and
update rules keep matching. `docs/ops/compatibility.md` lists every
retained identifier with its context, owner and review trigger.

## Build

### Prerequisites

- Windows 10 or 11, x64.
- Python 3.11+ is required for the SBOM generator (the repo floor is still
  3.10). The pyproject is no longer zero-dependency: `cryptography` and
  `keyring` are declared runtime dependencies, and `scripts/sbom.py` refuses
  to resolve a non-empty dependency list without `tomllib`.
- Nuitka: `python -m pip install nuitka`.
- Node 22+ only if you need to rebuild the dashboard. The committed Vite
  bundle in `src/nexuusbot/server/static/spa/` is what ships; end users never
  need Node.
- A C compiler is not required on Windows: Nuitka can fetch its own MinGW64
  toolchain, but only when the build is invoked with
  `--allow-downloads`. That download is an explicit opt-in, not a default.

### Commands

```
python scripts/sbom.py
python scripts/license_gate.py build/sbom.cdx.json --report build/license-report.txt
python scripts/third_party_notices.py
python scripts/build_bundle.py build
python scripts/build_bundle.py verify
python scripts/build_bundle.py smoke
```

If the dashboard sources changed, rebuild the committed bundle first:

```
cd frontend
npm ci
npm run build
cd ..
```

The build refuses to run without `build/sbom.cdx.json`, `LICENSE`,
`LICENSE-SDK`, and `THIRD-PARTY-NOTICES.md`. It also refuses to overwrite a
non-empty `dist/agent-desk` that has no prior `manifest.json` unless
`--force` is passed.

### Local development and the gate

Developer tools are an optional extra: `python -m pip install -e ".[dev]"`
installs pytest and pytest-xdist, and neither is a runtime dependency or
enters the SBOM. `python tools/ci_local.py` runs the full suite as one of its
gates; when xdist is importable it runs pytest in parallel with the worker
count capped at eight (higher counts exhausted the Windows ephemeral port
range under the suite's loopback traffic), and without xdist it keeps the
original serial invocation, so the verdict and the reported counts are the
same either way.

### What the Nuitka profile does

- `--standalone` produces a **one-folder** bundle. `--onefile` is deliberately
  not used: one-file self-extracts on every launch, is harder for AppLocker
  and endpoint protection to reason about, and leaves temporary copies of the
  executable.
- `--enable-plugin=no-qt` keeps unused Qt support out.
- `--include-package=nexuusbot` compiles the application package.
- `--include-package=agentdesk` compiles the compatibility alias beside
  it, so the old import path keeps resolving inside the frozen build.
- `--include-data-dir=src/nexuusbot/server/static=nexuusbot/server/static`
  embeds the committed dashboard build output.
- `--nofollow-import-to=tests` and `pytest` keep test code out.
- `--windows-console-mode=disable` produces a GUI-subsystem executable. It
  binds only to `127.0.0.1` and opens the browser; it does not install a
  service or a firewall rule.
- No `--windows-uac-admin` flag is used. Nuitka's default `asInvoker`
  manifest is kept, so the app runs as the signed-in standard user.

The exact command is recorded in `dist/agent-desk/manifest.json` under
`build.command`, along with the Nuitka version, Python version, duration,
platform, entrypoint, and signing status.

### Output layout

```
dist/agent-desk/
  AgentDesk.exe            stable file name, required by the publisher rule
  manifest.json            file list + SHA-256 + build metadata
  sbom.cdx.json            CycloneDX 1.6 SBOM for this build
  THIRD-PARTY-NOTICES.md   generated attribution
  LICENSE                  proprietary core terms
  LICENSE-SDK              Apache-2.0 plugin SDK terms
  licenses/
    third-party/           upstream texts (React, CPython, Apache, ...)
    fonts/                 OFL texts for the two font families
  ...                      Nuitka runtime files and the embedded dashboard
```

`manifest.json` lists every shipped file with size and SHA-256. The manifest
itself is excluded from its own list. `build_bundle.py verify` recomputes the
hashes and fails on any missing, changed, or unlisted file.

The executable name is intentionally `AgentDesk.exe` and must not change
casually: the AppLocker publisher rule pins `BinaryName`.

### Smoke test

`python scripts/build_bundle.py smoke` starts
`dist/agent-desk/AgentDesk.exe --port <free port> --no-browser` with
`AGENTDESK_DATA` pointed at a temporary directory, then polls
`http://127.0.0.1:<port>/health`.

The health endpoint is authenticated. The bootstrap token is held in memory
only, so a smoke test cannot present it. The smoke test therefore treats
**HTTP 401 as success**: it proves the HTTP server and the auth gate are
live. HTTP 200 also passes and additionally validates the health payload.
Any other status, or a process that exits, fails. The result is written to
`build/smoke-report.json` with the executable SHA-256, port, status, and
startup time.

If Nuitka is not installed, `build` prints `SKIP: Nuitka is not installed`
and exits 3. If no built executable exists, `smoke` prints `SKIP` and exits
3. Neither path fabricates an artifact or a result.

## What IT needs

- Windows 10/11 x64 with the standard user able to run executables from a
  per-user directory.
- An AppLocker or WDAC policy that allows the signed executable. AppLocker's
  default rules generally allow Program Files and Windows and block
  `%LOCALAPPDATA%`, which is where this bundle is installed. An explicit
  publisher allow rule is required.
- A code-signing certificate (Authenticode) whose chain is trusted by the
  fleet, plus a signing step in the release pipeline. Until then, the app is
  unsigned and a publisher rule cannot be built.
- Endpoint protection allowlisting or reputation for the signed publisher.
  The binary is a new, low-prevalence executable; unsigned builds will
  trigger SmartScreen and possibly AV heuristics.
- Network egress for the model and data sources the user configures. The app
  listens only on loopback; no inbound firewall rule is needed.
- A backup policy for the runtime data root, `%USERPROFILE%\.agent-desk`
  by default or the directory named by `AGENTDESK_DATA`. That directory
  holds user data and settings; the install folder `%LOCALAPPDATA%\AgentDesk`
  holds the program, not user data.

No admin rights, service account, machine-wide registry key, or driver is
required at runtime.

## macOS native app

`scripts/build_macos.py` builds each architecture separately with Nuitka as a
native per-architecture `.app` bundle. The Apple Silicon build is packaged as
`nexuus-bot-macos-arm64.zip`; the Intel build is packaged as
`nexuus-bot-macos-x64.zip`. Each zip contains the complete `Nexuus Bot.app`,
licenses, SBOM, and `manifest.json`. Packaged apps carry their own runtime, so
users do not install Python or Node. The Python 3.10 floor applies to source
setup, not to the packaged app.

Both apps are AD-HOC signed. They are not Developer ID signed and not
notarized. Browser-downloaded quarantine can cause a Gatekeeper block on the
first run; ad-hoc signing alone is not a zero-warning path.

Unzip the archive, move the complete `Nexuus Bot.app` out of Downloads to
Applications or another normal user-writable folder, then double-click it.
If Gatekeeper blocks the app, open System Settings > Privacy & Security > Open
Anyway (this may require admin authentication). On a managed Mac where the
override is disabled, IT must deploy or approve the app. IT should not describe
this artifact as notarized. Zero-warning external distribution requires Apple
Developer ID signing and notarization ($99/year), which is not configured.

Runtime and data:

- The app needs no admin rights. The server binds to `127.0.0.1` only.
- Data lives under `~/.agent-desk` by default or the directory named by
  `AGENTDESK_DATA`.
- The app installs no service, launch daemon, startup entry, or firewall rule.
- Uninstall by deleting `Nexuus Bot.app` and the data folder if the user's data
  is no longer needed.

Optional features are degraded on macOS. PowerPoint previews are unavailable
unless LibreOffice and pdftoppm are installed. The Outlook alert reader
needs Full Disk Access, which strict non-admin Macs may not be able to grant.
Calendar reminders are Windows-only. If keychain access is denied, API keys
are not persisted, but the app still runs.

## AppLocker publisher rule

### Until a certificate exists

The build is unsigned, so there is no publisher string. The manifest records:

```json
"signing": {
  "status": "unsigned",
  "publisher": null,
  "note": "No Authenticode certificate is available in this environment. ..."
}
```

Do not deploy a publisher rule for an unsigned file. AppLocker publisher
conditions match the signing certificate; an unsigned binary has none.

### After signing

Get the exact values from the signed release binary:

```powershell
$sig = Get-AuthenticodeSignature .\AgentDesk.exe
$sig.Status
$sig.SignerCertificate.Subject
(Get-Item .\AgentDesk.exe).VersionInfo |
  Format-List CompanyName, ProductName, FileVersion, OriginalFilename
```

Use `SignerCertificate.Subject` verbatim as `PublisherName`. It is a full
distinguished name, for example
`CN=Agent Desk, O=Agent Desk, L=Seattle, S=Washington, C=US`. The product
name and binary name must match the version resource exactly.

Template, with placeholders that must be replaced from a signed binary:

```xml
<AppLockerPolicy Version="1">
  <RuleCollection Type="Exe" EnforcementMode="Enforced">
    <FilePublisherRule
        Id="00000000-0000-0000-0000-000000000000"
        Name="Nexuus Bot - signed publisher"
        Description="Allow Nexuus Bot from its per-user install folder"
        UserOrGroupSid="S-1-1-0"
        Action="Allow">
      <Conditions>
        <FilePublisherCondition
            PublisherName="CN=&lt;REPLACE-WITH-CERT-SUBJECT-CN&gt;, O=&lt;REPLACE-WITH-ORG&gt;, L=&lt;REPLACE-WITH-LOCALITY&gt;, S=&lt;REPLACE-WITH-STATE&gt;, C=&lt;REPLACE-WITH-COUNTRY&gt;"
            ProductName="Nexuus Bot"
            BinaryName="AgentDesk.exe">
          <BinaryVersionRange LowSection="0.1.0.0" HighSection="*" />
        </FilePublisherCondition>
      </Conditions>
    </FilePublisherRule>
  </RuleCollection>
</AppLockerPolicy>
```

Replace `Id` with a new GUID. Replace `UserOrGroupSid` with the intended
group (for example a pilot AD group) instead of Everyone, where possible.
Tighten `BinaryVersionRange` to the tested version range once the release
cadence is known.

Validate before rollout:

```powershell
# Parse the policy and test the rule against the actual file.
Get-AppLockerPolicy -Xml -Path .\AgentDesk.xml
Test-AppLockerPolicy -XmlPolicy .\AgentDesk.xml -Path .\AgentDesk.exe -User Everyone
```

The publisher rule only works if the certificate chain is trusted on the
client and the file is signed. Hash rules are possible but brittle: every
rebuild changes the hash, so they are not recommended as the primary rule.

## Runtime and data

- Launch is on demand: Start menu shortcut per user, no startup entry, no
  background service.
- The server binds to `127.0.0.1` only and opens a browser at
  `/auth/<one-time token>`. The token is exchanged for a session cookie.
- Default data root: `%USERPROFILE%\.agent-desk`. Override with the
  `AGENTDESK_DATA` environment variable. The program installs to
  `%LOCALAPPDATA%\AgentDesk`; that folder holds the application, not user
  data.
- Uninstall: delete the shortcut and the install folder
  `%LOCALAPPDATA%\AgentDesk`, then the data root `%USERPROFILE%\.agent-desk`
  if the user's data is no longer needed. No machine-wide changes are made.

## Update channel and rollback

The update channel is a controlled file share, for example:

```
\\fileserver\AgentDesk\stable\<version>\agent-desk.zip
\\fileserver\AgentDesk\stable\<version>\manifest.json
\\fileserver\AgentDesk\stable\<version>\sbom.cdx.json
```

Publish each version with its manifest and SBOM. When code signing exists,
publish the signature and verify it before distribution. Do not overwrite a
version directory in place.

Update procedure:

1. Close Nexuus Bot.
2. Copy the new version to a versioned folder under
   `%LOCALAPPDATA%\AgentDesk\app\<version>`.
3. Verify `manifest.json` against the extracted files and check the SBOM and
   signature status recorded in the manifest.
4. Repoint the per-user shortcut to the new `AgentDesk.exe`.
5. Keep the previous version folder until the pilot confirms the upgrade.

Rollback:

1. Close the app.
2. Repoint the shortcut to the previous version folder.
3. Keep the data directory unless the release notes say a migration ran; if
   one did, restore the pre-upgrade backup before launching the old version.

No data migration is assumed by this document. Check each release's notes
before rolling back across a version that changed stored data.

### Automatic updates (off by default)

The desk has a built-in updater, shipped off. In Settings > Updates, set the
share folder and leave Install updates off to only report what the share
holds. Turning Install updates on lets the desk stage a newer version, run
that version's own `--self-check` against a copy of the data, and write
`<data>/update/current.json` only when the check passes. A failed check
deletes the staged copy. A staged version waits for a restart: the desk never
restarts itself, and nothing runs while it is closed.

The first start of a pending version repeats the check in-process. On failure
the desk points `current.json` back at the previous version and restores any
SQLite store whose `PRAGMA integrity_check` no longer passes from the snapshot
taken before staging. The Settings page and dashboard name the rollback.

The launcher stub that reads `current.json` and starts the version it names is
pending Security review. Until it ships, the per-user shortcut still points at
the current `AgentDesk.exe`; a staged version, its pointer and its previous
version folder all remain on disk.

## Public release channel

The `release` workflow (`.github/workflows/release.yml`) publishes the
public channel. It runs on a push of a tag matching `v*` and on
`workflow_dispatch`. Its concurrency group is per ref with
`cancel-in-progress: false`: a publishing run is never cancelled mid-flight.

Jobs:

- `build-exe` (Windows, tag pushes only) installs Nuitka and the project,
  runs the SBOM chain, then builds, verifies and smoke tests the one-folder
  bundle with the same `build_bundle.py` commands as the enterprise job. It
  zips `dist/agent-desk/` to `nexuus-bot-win64-exe.zip`.
- `build-portable` (Windows, tag pushes only) installs the SBOM toolchain
  dependencies, runs the SBOM chain, then builds, verifies and smoke tests
  the exe-free portable bundle with `scripts/build_portable.py`. It zips
  `dist/nexuus-bot-portable/` to `nexuus-bot-win64-portable.zip`.
- The macOS build jobs (one per architecture, tag pushes only) run the SBOM
  chain, build the native `.app` with `scripts/build_macos.py`, and package
  `Nexuus Bot.app`, licenses, SBOM, and `manifest.json` as
  `nexuus-bot-macos-arm64.zip` and `nexuus-bot-macos-x64.zip`.
- `release` (needs all four build jobs, tag pushes only) downloads the four
  platform artifacts, writes `SHA256SUMS.txt` over all four zips, and creates
  the GitHub Release with generated notes and six fixed-name assets.
- `deploy-pages` (Ubuntu) publishes `site/` to GitHub Pages on every run,
  tag pushes and manual dispatches alike.

Both Windows build jobs pin `SOURCE_DATE_EPOCH` to the tag commit time, so the
SBOM document timestamp is reproducible. Both run the SBOM chain before
building; the portable build refuses to assemble without
`build/sbom.cdx.json`.

Asset names are fixed across releases: no version appears in a file name.
The version lives in the tag and the release title, so these links always
resolve to the newest release:

```
https://github.com/kanitmann01/agent-desk/releases/latest/download/nexuus-bot-win64-portable.zip
https://github.com/kanitmann01/agent-desk/releases/latest/download/nexuus-bot-win64-exe.zip
https://github.com/kanitmann01/agent-desk/releases/latest/download/nexuus-bot-macos-arm64.zip
https://github.com/kanitmann01/agent-desk/releases/latest/download/nexuus-bot-macos-x64.zip
https://github.com/kanitmann01/agent-desk/releases/latest/download/SHA256SUMS.txt
https://github.com/kanitmann01/agent-desk/releases/latest/download/sbom.cdx.json
```

`SHA256SUMS.txt` lists one `HASH  NAME` line per zip, sorted by name, in the
format `sha256sum -c` accepts. With four platform zips, it contains four
checksum lines. The release-level SBOM is `sbom.cdx.json`; each platform zip
also contains the SBOM and manifest for its build.

The release notes name all four lanes, list the SHA-256 of each zip, link the
download site (https://kanitmann01.github.io/agent-desk/) and the agent
setup prompt (`docs/agent-setup.md`), and give first-run and policy guidance
per lane:

- Portable lane: extract into your user folder and double-click
  `NexuusBot.cmd`. No SmartScreen warning is expected: the only executable
  is the Python Software Foundation signed `python.exe`, and the application
  code ships as readable source.
- Exe lane: the first run may show the SmartScreen prompt (More info, then
  Run anyway) until the binary has download reputation or the release is
  signed. This lane is the artifact managed fleets allowlist, and the
  AppLocker publisher rule template above stays its path to a policy.
- AppLocker reality: on strict default-rule fleets, use the exe lane and the
  template above. The portable lane runs Python source under a signed
  interpreter, so EXE rules do not see it. An EXE allowlist therefore does
  not cover the portable lane; treat it as outside AppLocker's perimeter
  rather than governed by it.
- macOS Apple Silicon (arm64): name `nexuus-bot-macos-arm64.zip` and state that
  it contains a native Nuitka-built `Nexuus Bot.app` for Apple Silicon. The
  app is AD-HOC signed, not Developer ID signed, and not notarized.
- macOS Intel (x86_64): name `nexuus-bot-macos-x64.zip` and state that it
  contains the matching Intel build with the same signing and notarization
  status. Keep the architecture names explicit; the two zips are not
  interchangeable.
- macOS first run: tell users to unzip, move the complete `Nexuus Bot.app` out
  of Downloads to Applications or another normal user-writable folder, and
  double-click it. If Gatekeeper blocks the app, direct them to System
  Settings > Privacy & Security > Open Anyway, note that admin authentication
  may be required, and state that IT must deploy or approve the app on a
  managed Mac where the override is disabled.
- macOS Gatekeeper and feature notes: explain that browser-downloaded
  quarantine can cause the block and that ad-hoc signing alone is not a
  zero-warning path. Zero-warning external distribution requires Apple
  Developer ID signing and notarization ($99/year), which is not configured.
  Note the embedded runtime, the unavailable PowerPoint preview path unless
  LibreOffice and pdftoppm are installed, the Full Disk Access requirement for
  Outlook alerts, Windows-only calendar reminders, and the no-persisted-keys
  fallback when keychain access is denied.

### Next release (owner)

1. Merge the macOS packaging, CI integration, site, and documentation work to
   `main`. `enterprise.yml` gates the merge as usual.
2. Confirm GitHub Pages uses GitHub Actions as its source: in Settings, Pages,
   choose GitHub Actions, or run
   `gh api repos/kanitmann01/agent-desk/pages -X POST -f build_type=workflow`
   if Pages has not been enabled yet.
3. Prepare v0.1.1, then push the tag:
   `git tag v0.1.1 && git push origin v0.1.1`. The release run publishes four
   platform zips, the checksums, the SBOM, and the Pages site.

The tag version must match `pyproject.toml` and `src/nexuusbot/__init__.py`.
Integration updates all three to `0.1.1` for this release. A mismatch ships a
bundle whose manifest and SBOM disagree with its release title, so bump all
three together. The current public v0.1.0 release remains Windows-only.

## Known gaps in this environment

1. **No trusted release signing.** The Windows build is unsigned, so the
   publisher rule is a template with placeholders, not a working policy. Its
   `manifest.json` says `unsigned` and `publisher: null`. The macOS apps are
   AD-HOC signed, not Developer ID signed, and not notarized, so the Gatekeeper
   and MDM caveats above apply.
2. **Nuitka unavailable.** `python -m nuitka --version` fails with
   `No module named nuitka`. No bundle was built and no smoke test was run in
   this checkout. The scripts report SKIP with exit 3; the CI Nuitka job is
   tolerant only while the toolchain is absent.
3. **No installer.** Distribution is a zip or folder copy plus a per-user
   shortcut. There is no MSIX, MSI, or auto-update service.
4. **No AppLocker/WDAC rollout.** Policy design, pilot group, certificate
   procurement, and signing are out of scope for this ticket.
5. **Touches page contradiction.** `src/nexuusbot/server/touches.py:64` still
   says the app is MIT. The core owner must update it; this packaging work
   was not allowed to edit `src/nexuusbot`. See `docs/licensing.md`.
6. **Visual C++ runtime.** Nuitka standalone bundles Python and compiled
   modules, but validate on a clean Windows image that any required Visual C++
   runtime is present. This environment did not produce an artifact to test.
