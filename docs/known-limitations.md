# Known limitations

Honest gaps in the marketplace branch as of 2026-11-24. Each item is verified in this tree or comes from the ticket reports. None of these is a promise of future work.

## Distribution and legal

- No Nuitka artifact ships. Where Nuitka is not installed, `python scripts/build_bundle.py build` prints `SKIP: Nuitka is not installed ...` and exits 3; there is no released `dist/agent-desk`, no `manifest.json` on a release, no signature and no working AppLocker publisher rule, and the rule in `docs/ops/distribution.md` is a template. The build path itself is exercised: the enterprise workflow's `nuitka-probe` and `nuitka-build-smoke` jobs install Nuitka and run the build, the manifest verify and the `/health` smoke when the toolchain allows, and that leg ran locally with keyring present on 2026-11-21 (`docs/evidence/byok-2026-11-21/nuitka-smoke.md`).
- There is no installer, no MSI and no per-machine deployment. The app is an on-demand executable launched from a folder.
- No legal review has happened. `LICENSE` is a draft with `[COUNSEL: ...]` placeholders, the plugin SDK boundary in `docs/licensing.md` is not counsel-approved, and the distribution grant in the draft is not implemented as an acceptance flow. The Apache-2.0 boundary mentions an `sdk/` directory that does not exist; the published boundary is the manifest schema and the files marked Apache-2.0.
- No SBOM ships yet because no build ships. `scripts/sbom.py` can generate one, and `scripts/license_gate.py` can check it, but there is no artifact to attach it to.

## Identity and administration

- Single user only. No SSO, no multi-user accounts, no RBAC, no fleet management and no remote configuration. Every audit event records the actor as `local-admin`.
- Admin mode is an environment variable, `AGENTDESK_MARKETPLACE_ADMIN=1`, read on each request. It needs a restart to change, has no UI toggle, and only proves that the local process was started with it. It is not a role and does not add authentication beyond the app's own session token.
- The deprecate, yank and quarantine routes require admin mode and answer 403 `admin:disabled` without `AGENTDESK_MARKETPLACE_ADMIN=1`. The check proves only that the local process was started with the variable set; it is not a role.
- Policy import uses trust on first use. `POST /api/marketplace/policy/import` verifies with no pinned keys both for the preview and for the apply, so any well-formed Ed25519 bundle that the local admin presents is accepted and its key is then pinned into `anchor.json`. The anchor constrains later loads, not later imports. There is no preconfigured corporate root key.
- The Ed25519 implementation in `src/nexuusbot/trust/` is in-repo and has not been audited as a library. The spec called this out; it is still true.
- Publisher verification is a recorded claim. The publisher page shows a `publisherVerified` mark and a `publisherProof` value taken from the catalog entry. No live DNS or GitHub ownership check runs at install time.

## Marketplace behavior

- Yank and quarantine now block new installs and updates with `policy:yanked` and `policy:quarantined`. They do not uninstall, disable or purge an already installed plugin, and they are not the kill switch. There is no route that sets `revoked` or `revokedAt`, so the revocation-epoch path has no operator UI.
- The kill switch blocks eligibility only. It does not uninstall, disable or delete the data of an already installed plugin.
- Install and update now fail closed with `409 install:digest-mismatch` when the staged tree digest differs from the catalog pin, or when the catalog entry carries no pin. A pack, if a catalog ever carries one, is checked member by member before any member is installed. What is still missing is cryptographic publisher verification: `signatureStatus` is a catalog label checked by policy, and no trust store exists under `registry/`, so the marketplace cannot re-verify a release signature the way `src/nexuusbot/registry/install.py:165` does when a `TrustStore` is supplied.
- The catalog's Source filter includes `installed`, but `/api/marketplace/catalog` merges only bundled, org and peer catalogs. Choosing Source: installed returns zero rows. Installed plugins are on `/marketplace/installed` instead.
- A packaged build ships `src/nexuusbot/server/static` but not `registry/`. As built today, a packaged app with no registry path in Settings, no `AGENTDESK_REGISTRY`, and no workspace registry folder shows an empty catalog. `src/nexuusbot/marketplace/bundled-catalog.json` is in the tree but the catalog API does not read it. Verify catalog population after the first signed build.
- The audit log keeps the last 1000 events in `audit.json` and does not rotate. The NDJSON export at `GET /api/marketplace/audit/export` includes only `at`, `action`, `pluginId`, `actor` and `outcome`; it drops the internal detail field, so changelog text, rejection reasons and report notes are not exportable. There is no SIEM forwarding.
- Reports from plugin and publisher pages are stored locally in `reports.json`. The Admin page has no report queue, and the Trust Center displays `reportPath` as `/marketplace/report` even though the SPA has no route at that path; it renders the marketplace 404.
- The Trust Center says nothing has been validated until a validator run is recorded, and a bundled registry release with no recorded run shows as not checked.
- competitor-watch is the only plugin that uses `http-get`, and it requests `example.com`. The default policy has an empty `networkAllowlist` and a T1 ceiling, so the plugin is refused on both counts until an operator raises the ceiling and adds the host. Even after both, the production runner has no HTTP transport, so the source still cannot run (see Plugins and the network).
- There are no ratings, reviews, download counts or usage telemetry, by design. There is also no way to see which other desks use a plugin.
- `/marketplace/admin` logs a 403 in the browser console when no administrator session exists. The audit reports it as `runtime`; it was there before this wave.

## Plugins and the network

- No plugin can reach the network on this desk. The plugin runner is built without an HTTP transport (`src/nexuusbot/plugins/execute.py`, `has_network`), and no setting turns it on. Page watch cannot run anywhere, yet the executive plugin wizard still offers "A web page" as a source (`src/nexuusbot/wizard/vocabulary.py:66`). Wiring a transport, and removing or keeping that wizard choice, is the founder's decision.
- A plugin that cannot run here gets no home-screen tile: the server drops its card (`dashboard_plugin_cards` in `src/nexuusbot/server/dashboard_state.py`), and the marketplace says why: "Cannot run on this desk" on the Installed page and on the plugin's page, where Uninstall and Purge data are the only actions (the same uninstall every other row offers, under one name). The installed plugin is therefore invisible on the home screen.
- Competitor Watch is refused for its network host. The bundled plugins carry truthful capabilities (sources, permissions, network), so the policy check that always existed now fires for them: with the risk tier raised to T2 the plugin is still refused until `example.com` is on `networkAllowlist` in the local policy file (`docs/ops/marketplace-operator.md` explains it). The detail page names every reason and says that only whoever manages the policy can change it.
- Those capabilities are read from the registry checkout in the tree (`registry/plugins/<id>/manifest.json`). Without a checkout the bundled pins carry no capability facts, so the cannot-run notice disappears.

## Studio and publishing

- Studio has no folder import. It builds one manifest from form fields, a blank template, or the descriptive fields of an installed plugin. Permissions always start empty.
- Studio has no share or subscribe. There is no way to share a draft, follow a publisher, or subscribe to an update channel from the UI.
- Publishing always goes to pending review. There is no direct publish path for an admin, and approval records a local administrator's read, not a security review.
- Studio does not edit an existing published plugin. There is no draft list and no resubmission flow for the same plugin id beyond publishing again and replacing the org catalog release on approval.
- The approval risk tier defaults to `T1` when neither the request nor the manifest sets one.


## Coupled intelligence

- The stated preferences in Settings are the only ones you write by hand; what the desk learns, it learns only from what you asked it. Each learned focus topic and profile line is listed in Settings, removable (a removed one never comes back), and undoable through the activity ledger. There is no autopilot and no reset action on the save route (`PreferenceStore.reset()` exists but is unexposed).
- A workbook reading looks only at the rows the tracker already selected: at most 10 columns and 60 rows, and only the first five suggested row indices are exposed. It names a chart shape; it does not draw one.
- Digest readings and reply drafts work from message headers and the first line only. No message body is read, so a thread that buried its question is not recognised.
- A drafted reply is a skeleton or a single model output. It is never sent, never saved to the draft folder, and it carries no recipient, so the user must open it in the reply writer.
- Research suggestions are keyword-anchored: a focus topic named once in the stored answer counts as covered. The reading cannot judge depth, so it says "not named" rather than "not answered".
- The insight readings never write memory. Recall is read-only and a sealed or empty bank degrades to one sentence naming what was not consulted.
- The next meeting's reading knows its title, time and prep items, not its attendees, so no prompt names a person.

## Accessibility and UI

- The consent sheet traps Tab and Shift+Tab, closes on Escape and restores focus to its trigger. Initial focus lands on the close button, not the confirm button, so the first keypress cannot accidentally accept a widening.
- The source filter is supplied as described above, so one visible option can never produce results.
- Server-rendered pages navigate on submit: a result is a new page, not an in-place swap. The outcome is a status line on the new page, said once (it is removed from the address bar after it is drawn). The page script binds its controls once at load, so a fetch-based swap would leave the new markup unbound.
- No request has a timeout. On server pages a form or a click control that is still waiting after 180 seconds unlocks itself and says "This is taking too long...". If the first request is still running on the server, a second press runs the action again. In the single page app a request that never settles keeps its control busy until the page is reloaded. The sheets that lock while their request runs (the purge sheet and the uninstall and rollback confirms) unlock themselves after the same 180 seconds, so a late answer or a late failure is still reported; the small inline forms (renaming a card, editing a commitment) still wait for the reload.
- A fast double press is stopped on server pages (a synchronous guard) and in the app's own forms.
- Text under 11px: the type scale has small labels the audit reports as `tiny-type`; they are left for a next wave. The evidence document has the count.
- Under tripled strings, table cells inside their scroll wrappers wrap to one word per line (`/settings/activity`, `/what-this-touches`): the table scrolls, the page never does.

## Keys, connections and the legacy upgrade (spec 018)

- The legacy endpoint rows (`llm_base`, `llm_key`, `llm_model`, `research_provider_url`, `research_provider_key`) stay in the settings database forever: no surface removes them, and the migration keeps representing them as "Migrated endpoint" and "Migrated research provider" connections on every boot while their base/URL rows are non-empty. A desk that has fully moved on to its own connections still sees the migrated connections reappear in the list after a delete-plus-restart (that delete is the recovery path; see below). Only hand-editing the settings sqlite removes the fallback.
- Deleting a migrated connection never deletes its key: the keychain entry survives so the next boot can put the connection back without a retype. A user who wants the key truly gone from the keychain has no button for it while the legacy rows exist.
- On a machine with no usable keychain, the migrated connections are created disabled and unbound (masked hint only) and the legacy secret columns are NOT cleared, so the environment leg keeps serving exactly as before the upgrade. The connections stay disabled even if a keychain appears later; the user must edit the connection and paste the key (or delete it and hand-build their own).
- A recovery boot restores a migrated connection's binding only when that job is unbound and takes the default star only when no connection holds it. A user who deleted a migrated connection and bound the job elsewhere keeps their choice, but the migrated connection still reappears (unstarred, unbound) in the list.
- The migrated connections carry the custom preset and the legacy base URLs verbatim; nothing re-validates them at migration time, so a row that was already wrong (a portal URL, a dead key) migrates as a connection with an unknown badge, exactly as wrong as it was before.

## Mail and Outlook alerts

- The automatic Outlook feed is alerts only, not a mailbox. It reads the sender and subject lines of the alerts the OS notification store kept. It has no Message-ID, folder, read state, recipients, attachments or calendar data from the alert, so it cannot mirror an inbox or complete a thread history.
- Windows keeps only a short alert history, about 20 toasts per app. macOS retention is also short. A quiet app, a long sleep or a pruned store leaves gaps, and the Settings card shows the coverage window rather than claiming completeness.
- The feeder reads only while the app is open. No OS task, service, login item or autostart entry is created, and nothing is collected while the app is closed. The next pass starts from the alerts the store still keeps.
- On macOS, reading Notification Center needs Full Disk Access, a per-app user consent. Corporate MDM may refuse it. Without it the collector is unavailable and the manual folder remains the path.
- Message bodies, attachments, inline images and preview lines are never read or written. The Windows reader stops after the second toast text node and the macOS reader reads only the title and subtitle keys, so the preview and body never reach a record or a file.
- History stays manual on both platforms: save or download `.eml` files into the mail folder. That folder is the history source, and it is the only history source on macOS with new Outlook.
- Turning on "Fetch Outlook alerts" also turns on the mail digest, because the alert files are written into the mail folder the digest reads. Turning mail off stops both.
- The macOS reader is verified against a synthetic Notification Center store and a written manual procedure, not on a real Mac in this build's evidence. Treat the macOS automatic path as unverified until that procedure is run and recorded.
- When the platform reader is unavailable, the Settings card shows the reader's own cause (for example Full Disk Access) and names the reader; the manual folder sentence appears as the fallback. On a platform with no reader, the generic manual sentence is the whole state.

## Calendar reminders (the reminder feeder)

- The automatic calendar feed is reminders only, not a calendar. An event exists there only when Outlook raised a reminder for it, within the notification store's own short retention (about 20 toasts per app on Windows), so the feed never shows a whole calendar and a quiet week shows gaps.
- A reminder's start time comes from the reminder toast text ("10:00 AM, 11/25/2026", the en-US shape). That shape is parsed strictly: a reminder whose time cannot be read is skipped and counted in the Settings card, never invented. Non-English reminder formats are not parsed yet.
- Reminders carry no end time, location or attendees; end equals start and the other fields stay empty. The cloud flow file, when the user sets one up, still wins over the reminder feed and remains the full-fidelity source (the bridge reads the flow file first, then the reminder feed's own document in the data folder).
- The reminder reader ships Windows only. The macOS notification reader maps alert titles, and no macOS reminder shape has been verified on a real Mac, so macOS has no automatic reminder path in this build.
- The reminder pass runs only while the app is open, beside the calendar bridge's own poll (every half hour) or on Fetch now. No OS task, service, login item or autostart entry is created, and the OneDrive calendar file is never read or written by the feeder.

## Operations

- No autostart, no Windows service, no scheduled task and no tray helper. The app starts when the user launches it.
- Updates install only from the share path you set, only when Install updates is on (off by default), and roll back automatically. The launcher stub that switches to a staged version is still pending Security; until it ships, a staged version waits and the shortcut keeps the current one.
- No telemetry, no crash reporting and no remote diagnostics. Support depends on the local data folder and the audit export.
- `tools/layout_audit.py` is not part of `tools/ci_local.py`, on purpose: the browser is not pinned, server pages use the operating system's fonts (so Windows and macOS differ), and there is no committed baseline to compare against.
- `tools/demo_walkthrough.py` is stale: on main it stops at step 4 of 20. `tools/demo_readiness.py` is the current end-to-end net and prints `METRIC ready=27`.

The operator procedures that work around several of these gaps are in `docs/ops/marketplace-operator.md`.
