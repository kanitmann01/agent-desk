# Agent setup prompt

This file is the canonical setup prompt for Nexuus Bot. Copy the fenced block
below and paste it into Claude Code, Codex CLI, Cursor, or any coding agent
with terminal access.

The prompt installs and runs Nexuus Bot from source inside your user profile,
with no admin steps, and carries its own verification steps, guardrails, and
troubleshooting notes.

The download site (`site/index.html`) embeds the same text in its agent setup
section. Edit this file first, then update that block so the two stay in sync.

## Packaged macOS download

The next release, v0.1.1, includes native per-architecture apps built with
Nuitka. Download `nexuus-bot-macos-arm64.zip` for Apple Silicon or
`nexuus-bot-macos-x64.zip` for Intel from the
[releases page](https://github.com/kanitmann01/agent-desk/releases). Each zip
contains the complete `Nexuus Bot.app`, licenses, SBOM, and `manifest.json`.
The apps are AD-HOC signed, not Developer ID signed, and not notarized. They
carry their own runtime, so users do not install Python or Node.

Unzip the archive, move the complete `Nexuus Bot.app` out of Downloads to
Applications or another normal user-writable folder, then double-click it.
If Gatekeeper blocks the app, open System Settings > Privacy & Security > Open
Anyway (this may require admin authentication). On a managed Mac where the
override is disabled, IT must deploy or approve the app. Browser-downloaded
quarantine can cause the block; ad-hoc signing alone is not a zero-warning
path. Zero-warning external distribution requires Apple Developer ID signing
and notarization ($99/year), which is not configured.

## Source setup prompt

Copy this block when you want an agent to install and run Nexuus Bot from
source instead of using a packaged download.

```text
Set up and run Nexuus Bot on this machine, from source, entirely inside my user profile, with no admin steps.

Nexuus Bot is a local-first web workspace. It serves a web app that listens on 127.0.0.1 only, opens it in my browser, and keeps its data under my user profile.

## Steps

Windows (PowerShell or Command Prompt):

    git clone https://github.com/kanitmann01/agent-desk.git
    cd agent-desk
    python -m venv .venv
    .venv\Scripts\activate
    python -m pip install -e .
    python -m nexuusbot.server

macOS and Linux:

    git clone https://github.com/kanitmann01/agent-desk.git
    cd agent-desk
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -e .
    python -m nexuusbot.server

Notes:
- Python 3.10 or later is required.
- The server prefers port 8765. When that port is busy it falls back to a free ephemeral port.
- On start the server prints a one-time /auth link and opens my browser at it. That link creates my local session. Pass --no-browser if I should open the link myself.

## Verify

- The auth page loads, and after the one-time link is used the dashboard renders.
- On the port the server printed, http://127.0.0.1:PORT/health returns 401 without the session cookie and 200 with it.
- Report the port the server actually bound to.

## Guardrails

- Never request elevation and never make machine-wide changes: no administrator prompts, no services, no registry edits, no scheduled tasks, no firewall rules.
- Keep everything inside my user profile: the clone, the .venv, and the data folder (%USERPROFILE%\.agent-desk on Windows, ~/.agent-desk on macOS and Linux).
- If a step would need administrator rights, stop and tell me instead of proceeding.

## Troubleshooting

- Python floor: run python --version (or python3 --version). It must be 3.10 or later. If Python is missing or too old, stop and tell me; do not install it machine-wide on your own.
- Port busy: no action needed. The server falls back to an ephemeral port and prints the correct one-time link. Use the link it prints.
- Keyring unavailable: on a machine without a usable OS keychain, model API keys cannot be stored. That is expected, not a fault to fix. Keys can still be provided per session through the environment or the Settings page.
- Node is not needed. The app serves a committed web bundle; this setup has no npm install and no frontend build.

## Privacy

Raw workbook and mail files stay on this machine. Mail reads headers only and is off by default. Typed questions and selected context go to the model endpoint I configure in Settings.
```
