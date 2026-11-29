import { useCallback, useEffect, useState, type ChangeEvent } from 'react';
import Button from '../components/Button';
import { AGENT_NAME } from '../face/name';
import { useBusy } from '../components/useBusy';
import { getMarket, MarketApiError, marketErrorText, postMarket } from './client';
import { SkeletonPanel } from './MarketGrid';
import type {
  AdminSnapshot,
  PendingPublication,
  PolicyDiffEntry,
  PolicyImportResult,
} from './types';
import './admin-trust.css';

/** Join a policy list for a facts row, showing `empty` when nothing is listed. */
function listText(values: string[], empty = 'Any'): string {
  return values.length ? values.join(', ') : empty;
}

/**
 * Render one policy value as plain text for the diff table.
 *
 * Null, an empty list and an empty string all read as "none", so an absent
 * rule stays visible instead of leaving a blank cell; booleans read as
 * "yes"/"no" and anything else falls back to JSON.
 */
function valueText(value: unknown): string {
  if (value === null || value === undefined) return 'none';
  if (Array.isArray(value)) return value.length ? value.join(', ') : 'none';
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  if (typeof value === 'string') return value;
  return JSON.stringify(value);
}

/** Name a pending publication by its plugin id, falling back to the record id. */
function pendingLabel(item: PendingPublication): string {
  return item.pluginId || item.id;
}

/**
 * Read a chosen file as UTF-8 text.
 *
 * Rejects with the reader's own error when the browser cannot read it, so the
 * caller can tell a read failure apart from a parse failure.
 */
function readFileText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === 'string' ? reader.result : '');
    reader.onerror = () => reject(reader.error ?? new Error('the file could not be read'));
    reader.readAsText(file);
  });
}

/**
 * Render the table-shaped placeholder the import shows while the bundle is
 * read and verified, so the diff lands in a box that already has its shape.
 */
function DiffSkeleton() {
  return (
    <div className="mkt-import-skel" aria-hidden="true">
      {[0, 1, 2].map((row) => (
        <div className="mkt-import-skel-row" key={row}>
          <span className="mkt-skel mkt-skel-short" />
          <span className="mkt-skel" />
          <span className="mkt-skel" />
        </div>
      ))}
    </div>
  );
}

/**
 * Render the field-by-field difference a signed bundle would make.
 *
 * An empty diff is not the same as no effect: confirming still pins the
 * signer fingerprint and advances the revocation epoch, so that case says so
 * instead of rendering an empty table.
 */
function DiffTable({ rows }: { rows: PolicyDiffEntry[] }) {
  if (rows.length === 0) {
    return (
      <p className="mkt-empty-inline">
        No policy field changes. Confirming still pins the signer fingerprint and advances the
        revocation epoch.
      </p>
    );
  }
  return (
    <div className="mkt-table-wrap">
      <table className="mkt-diff">
        <caption className="mkt-sr-only">Policy fields changed by this signed bundle</caption>
        <thead>
          <tr>
            <th scope="col">Field</th>
            <th scope="col">Active policy</th>
            <th scope="col">Imported bundle</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.field}>
              <th scope="row">{row.field}</th>
              <td><code tabIndex={0} title={valueText(row.before)}>{valueText(row.before)}</code></td>
              <td><code tabIndex={0} title={valueText(row.after)}>{valueText(row.after)}</code></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Render the governance surface: posture, anchor, signed-policy import, kill
 * switch, revocations, pending publications, inventory and the audit export.
 *
 * An `admin:disabled` refusal replaces the whole page with the instructions
 * for turning admin mode on; every other failure keeps the page and offers a
 * retry. Import is deliberately two POSTs (one to compute the diff, one to
 * apply it) so no file pick can change policy on its own.
 */
export default function AdminPage() {
  const [snapshot, setSnapshot] = useState<AdminSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [disabled, setDisabled] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [actionError, setActionError] = useState('');
  const [busy, setBusy] = useState<{ id: string; action: string } | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [killId, setKillId] = useState('');
  const [bundle, setBundle] = useState<Record<string, unknown> | null>(null);
  const [preview, setPreview] = useState<PolicyImportResult | null>(null);
  const [importError, setImportError] = useState('');
  const [importing, setImporting] = useState(false);
  const [applying, setApplying] = useState(false);
  // The 100 ms gate for every control that starts work on this page. The
  // pressed controls carry the face themselves, so the gates stay quiet and
  // each wait holds one activity (spec 030).
  const busyShown = useBusy(busy !== null, 100, { quiet: true });
  const retryBusy = useBusy(loading, 100, { quiet: true });
  const importShown = useBusy(importing, 100, { quiet: true });
  const applyShown = useBusy(applying, 100, { quiet: true });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getMarket<AdminSnapshot>('/api/marketplace/admin');
      setSnapshot(data);
      setDisabled(false);
      setError('');
    } catch (err) {
      if (err instanceof MarketApiError && err.code === 'admin:disabled') {
        setDisabled(true);
        setSnapshot(null);
      } else {
        setError(marketErrorText(err));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  /** True while the named action on the named record is the one in flight. */
  const busyIs = (id: string, action: string) => (
    busy !== null && busy.id === id && busy.action === action
  );

  /**
   * Parse a chosen bundle and have the server verify it without applying
   * anything, so the diff can be read first.
   *
   * A file that does not parse, or that is not a JSON object, is refused here
   * with its own message; a server refusal lands in the same slot.
   */
  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    setImportError('');
    setPreview(null);
    setBundle(null);
    setNotice('');
    if (!file) return;
    setImporting(true);
    try {
      let parsed: unknown;
      try {
        parsed = JSON.parse(await readFileText(file));
      } catch {
        setImportError('That file is not valid JSON. Export the signed bundle again.');
        return;
      }
      if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
        setImportError('The bundle must be a JSON object.');
        return;
      }
      setBundle(parsed as Record<string, unknown>);
      try {
        const result = await postMarket<PolicyImportResult>('/api/marketplace/policy/import', {
          bundle: parsed,
          confirm: false,
        });
        setPreview(result);
      } catch (err) {
        setImportError(marketErrorText(err));
      }
    } finally {
      setImporting(false);
    }
  };

  /**
   * Apply the bundle already previewed, then reload the governance snapshot.
   *
   * The same bundle is posted again with `confirm` true, so the server re-runs
   * verification instead of trusting the preview. The preview and the chosen
   * file are dropped only once that succeeds.
   */
  const confirmImport = async () => {
    if (!bundle) return;
    setApplying(true);
    setImportError('');
    try {
      await postMarket<PolicyImportResult>('/api/marketplace/policy/import', {
        bundle,
        confirm: true,
      });
      setPreview(null);
      setBundle(null);
      setNotice('Signed policy applied. policy.json is now the file of record.');
      await load();
    } catch (err) {
      setImportError(marketErrorText(err));
    } finally {
      setApplying(false);
    }
  };

  /**
   * Approve or reject one pending publication, then reload the snapshot.
   *
   * A rejection sends the reason typed for that item and is refused locally
   * when the reason is blank; the field is cleared once the server accepts it.
   */
  const decide = async (item: PendingPublication, action: 'approve' | 'reject') => {
    const label = pendingLabel(item);
    const reason = (reasons[item.id] ?? '').trim();
    if (action === 'reject' && !reason) return;
    setBusy({ id: item.id, action });
    setActionError('');
    setNotice('');
    try {
      await postMarket(
        `/api/marketplace/admin/publications/${encodeURIComponent(item.id)}/${action}`,
        action === 'reject' ? { reason } : {},
      );
      setNotice(
        action === 'approve'
          ? `Approved ${label}. It is now in the organization catalog.`
          : `Rejected ${label}. The publication was removed.`,
      );
      if (action === 'reject') {
        setReasons((current) => {
          const next = { ...current };
          delete next[item.id];
          return next;
        });
      }
      await load();
    } catch (err) {
      setActionError(marketErrorText(err));
    } finally {
      setBusy(null);
    }
  };

  /**
   * Block a plugin at the kill switch, or restore one that is blocked, then
   * reload the snapshot.
   *
   * Blocking clears the id that was typed into the form, since it is now in
   * the list of blocked plugins.
   */
  const setKill = async (pluginId: string, enabled: boolean) => {
    setBusy({ id: pluginId, action: enabled ? 'kill' : 'restore' });
    setActionError('');
    setNotice('');
    try {
      await postMarket('/api/marketplace/admin/kill-switch', { pluginId, enabled });
      setNotice(
        enabled
          ? `${pluginId} is blocked. It is not eligible to run.`
          : `${pluginId} is no longer blocked by the kill switch.`,
      );
      if (enabled) setKillId('');
      await load();
    } catch (err) {
      setActionError(marketErrorText(err));
    } finally {
      setBusy(null);
    }
  };

  if (disabled) {
    return (
      <div className="mkt-page">
        <header className="mkt-page-head">
          <span className="mkt-eyebrow">Enterprise policy</span>
          <h1>Marketplace admin</h1>
          <p className="mkt-lede">
            Governance for this desk: the signed policy, pending publications and the audit log.
          </p>
        </header>
        <section className="mkt-panel" aria-labelledby="mkt-admin-off">
          <h2 id="mkt-admin-off">Admin mode is off</h2>
          <p>
            The admin surface is disabled on this desk. Set <code tabIndex={0} title="AGENTDESK_MARKETPLACE_ADMIN=1">AGENTDESK_MARKETPLACE_ADMIN=1</code>{' '}
            in the environment that starts {AGENT_NAME}, then reload this page.
          </p>
          <p className="w-note">
            Nothing is served while admin mode is off: no snapshot, no mutation and no audit export.
            A signed-in session is still required when it is on.
          </p>
        </section>
      </div>
    );
  }

  return (
    <div className="mkt-page">
      <header className="mkt-page-head">
        <span className="mkt-eyebrow">Enterprise policy</span>
        <h1>Marketplace admin</h1>
        <p className="mkt-lede">
          The signed policy file is the record. This page reads posture and pending work, and
          imports a new bundle only after showing you the diff and a second confirmation.
        </p>
      </header>

      {loading && !snapshot && !error && (
        <div className="mkt-skeleton-region" aria-busy="true">
          <p className="mkt-result-count" role="status">Reading the governance snapshot…</p>
          <div className="mkt-admin-grid">
            <SkeletonPanel lines={4} />
            <SkeletonPanel lines={3} />
            <SkeletonPanel lines={3} />
          </div>
        </div>
      )}

      {error && (
        <section className="mkt-error-panel" role="alert">
          <h2>The admin snapshot could not be loaded</h2>
          <p>{error}</p>
          <Button disabled={loading} pending={retryBusy} pendingLabel="Trying again…" failed={error}
                  onClick={() => void load()}>
            Try again
          </Button>
        </section>
      )}

      {notice && <p className="mkt-success" role="status">{notice}</p>}
      {actionError && <p className="mkt-error" role="alert">{actionError}</p>}

      {snapshot && (
        <div className="mkt-admin-grid">
          <section className="mkt-panel" aria-labelledby="mkt-posture">
            <h2 id="mkt-posture">Posture</h2>
            <dl className="mkt-facts">
              <div><span>Mode</span><strong tabIndex={0} title={snapshot.posture.mode}>{snapshot.posture.mode}</strong></div>
              <div><span>Risk ceiling</span><strong tabIndex={0} title={snapshot.posture.riskCeiling}>{snapshot.posture.riskCeiling}</strong></div>
              <div>
                <span>Signatures required</span>
                <strong tabIndex={0} title={snapshot.posture.requireSignatures ? 'Yes' : 'No'}>{snapshot.posture.requireSignatures ? 'Yes' : 'No'}</strong>
              </div>
              <div>
                <span>Allowed publishers</span>
                <strong tabIndex={0} title={listText(snapshot.posture.allowedPublishers)}>{listText(snapshot.posture.allowedPublishers)}</strong>
              </div>
              <div>
                <span>Allowed categories</span>
                <strong tabIndex={0} title={listText(snapshot.posture.allowedCategories)}>{listText(snapshot.posture.allowedCategories)}</strong>
              </div>
              <div>
                <span>Network allowlist</span>
                <strong tabIndex={0} title={listText(snapshot.posture.networkAllowlist)}>{listText(snapshot.posture.networkAllowlist)}</strong>
              </div>
              <div>
                <span>Enabled sources</span>
                <strong tabIndex={0} title={`${snapshot.posture.enabledSources.length} sources`}>{snapshot.posture.enabledSources.length} sources</strong>
              </div>
              <div><span>Catalog source</span><strong tabIndex={0} title={snapshot.catalogSource}>{snapshot.catalogSource}</strong></div>
              <div><span>Audit events</span><strong tabIndex={0} title={String(snapshot.auditEvents)}>{snapshot.auditEvents}</strong></div>
            </dl>
          </section>

          <section className="mkt-panel" aria-labelledby="mkt-anchor">
            <h2 id="mkt-anchor">Anchor and policy verification</h2>
            <dl className="mkt-proof">
              <dt>Anchor epoch</dt>
              <dd>{snapshot.anchor.epoch}</dd>
              <dt>Pinned fingerprints</dt>
              <dd>
                {snapshot.anchor.fingerprints.length === 0 ? (
                  'No signing key is pinned yet'
                ) : (
                  snapshot.anchor.fingerprints.map((fingerprint) => (
                    <code className="mkt-fingerprint" key={fingerprint} tabIndex={0} title={fingerprint}>{fingerprint}</code>
                  ))
                )}
              </dd>
              <dt>Policy signature</dt>
              <dd>{snapshot.policy.signatureStatus}</dd>
              <dt>Signer fingerprint</dt>
              <dd>
                {snapshot.policy.signerFingerprint ? (
                  <code className="mkt-fingerprint" tabIndex={0} title={snapshot.policy.signerFingerprint}>{snapshot.policy.signerFingerprint}</code>
                ) : (
                  'Unsigned local policy'
                )}
              </dd>
              <dt>Policy epoch</dt>
              <dd>{snapshot.policy.epoch}</dd>
              <dt>Expires</dt>
              <dd>{snapshot.policy.expiresAt ?? 'No expiry recorded'}</dd>
            </dl>
            {snapshot.policy.warning && (
              <p className="mkt-policy-warning" role="status">{snapshot.policy.warning}</p>
            )}
          </section>

          <section className="mkt-panel mkt-admin-wide" aria-labelledby="mkt-import"
                   aria-busy={importShown ? 'true' : undefined}>
            <h2 id="mkt-import">Import a signed policy</h2>
            <p>
              Choose the signed JSON bundle. The diff is computed against the policy active right
              now; nothing is written until you press the second button.
            </p>
            <div className="mkt-field">
              <label htmlFor="mkt-policy-file">Signed policy bundle file</label>
              <input
                id="mkt-policy-file"
                type="file"
                accept="application/json,.json"
                disabled={importing}
                aria-busy={importShown ? 'true' : undefined}
                onChange={(event) => void onFile(event)}
              />
              <small>Verification runs on import. A rejected bundle leaves the curated policy in place.</small>
            </div>
            {importShown && (
              <>
                <p className="mkt-result-count" role="status">Reading and verifying the signed bundle…</p>
                <DiffSkeleton />
              </>
            )}
            {importError && <p className="mkt-error" role="alert">{importError}</p>}
            {preview && (
              <div className="mkt-import-preview">
                <h3>Changes in this bundle</h3>
                <DiffTable rows={preview.diff} />
                <p className="w-note">
                  Verification: {preview.verification.signatureStatus}, epoch{' '}
                  {preview.verification.epoch}, signer{' '}
                  {preview.verification.signerFingerprint ?? 'not recorded'}.
                </p>
                {preview.verification.warning && (
                  <p className="mkt-policy-warning" role="status">{preview.verification.warning}</p>
                )}
                <div className="mkt-actions">
                  <Button tone="primary" onClick={() => void confirmImport()} disabled={applying}
                          pending={applyShown} pendingLabel="Applying…" failed={importError}>
                    Apply signed policy
                  </Button>
                </div>
              </div>
            )}
          </section>

          <section className="mkt-panel" aria-labelledby="mkt-kill-switch">
            <h2 id="mkt-kill-switch">Kill switch</h2>
            <p>Blocking a plugin makes it ineligible everywhere, even when a signed policy allows it.</p>
            <ul className="mkt-trust-list">
              {snapshot.posture.killSwitch.length === 0 ? (
                <li>No plugin is blocked.</li>
              ) : (
                snapshot.posture.killSwitch.map((pluginId) => (
                  <li key={pluginId} className="mkt-admin-row">
                    <code className="mkt-fingerprint" tabIndex={0} title={pluginId}>{pluginId}</code>
                    <Button
                      onClick={() => void setKill(pluginId, false)}
                      disabled={busy !== null}
                      pending={busyShown && busyIs(pluginId, 'restore')}
                      pendingLabel="Restoring…" failed={actionError}
                    >
                      Restore {pluginId}
                    </Button>
                  </li>
                ))
              )}
            </ul>
            <form
              className="mkt-actions"
              onSubmit={(event) => {
                event.preventDefault();
                const id = killId.trim();
                if (id) void setKill(id, true);
              }}
            >
              <div className="mkt-field">
                <label htmlFor="mkt-kill-id">Plugin id to block</label>
                <input
                  id="mkt-kill-id"
                  value={killId}
                  onChange={(event) => setKillId(event.target.value)}
                  placeholder="sample-plugin"
                />
              </div>
              <Button tone="primary" type="submit" disabled={!killId.trim() || busy !== null}
                      pending={busyShown && busyIs(killId.trim(), 'kill')}
                      pendingLabel="Blocking…" failed={actionError}>
                Block plugin
              </Button>
            </form>
          </section>

          <section className="mkt-panel" aria-labelledby="mkt-revoked">
            <h2 id="mkt-revoked">Revoked publishers and releases</h2>
            {snapshot.revoked.length === 0 ? (
              <p className="mkt-empty-inline">
                Nothing is revoked under the current revocation epoch.
              </p>
            ) : (
              <div className="mkt-table-wrap">
                <table>
                  <caption className="mkt-sr-only">Revoked marketplace entries</caption>
                  <thead>
                    <tr><th scope="col">Plugin</th><th scope="col">Version</th><th scope="col">Action</th><th scope="col">Reason</th></tr>
                  </thead>
                  <tbody>
                    {snapshot.revoked.map((entry) => (
                      <tr key={`${entry.id}@${entry.version}:${entry.action}`}>
                        <th scope="row">{entry.id}</th>
                        <td>{entry.version || 'all versions'}</td>
                        <td>{entry.action}</td>
                        <td>{entry.reason || 'No reason recorded'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="mkt-panel mkt-admin-wide" aria-labelledby="mkt-pending">
            <h2 id="mkt-pending">Pending publications</h2>
            {snapshot.pending.length === 0 ? (
              <p className="mkt-empty-inline">No publications are waiting for review.</p>
            ) : (
              <ul className="mkt-installed">
                {snapshot.pending.map((item) => {
                  const label = pendingLabel(item);
                  const reason = reasons[item.id] ?? '';
                  return (
                    <li className="mkt-installed-card" key={item.id}>
                      <div className="mkt-installed-head">
                        <div>
                          <h3>{label} <span className="mkt-mono">{item.version}</span></h3>
                          <p className="mkt-installed-meta">
                            {item.publisher} / submitted {item.submittedAt} / id {item.id}
                          </p>
                        </div>
                      </div>
                      <p>{item.changelog || 'No changelog was provided.'}</p>
                      <div className="mkt-field">
                        <label htmlFor={`mkt-reason-${item.id}`}>Rejection reason for {label}</label>
                        <input
                          id={`mkt-reason-${item.id}`}
                          value={reason}
                          onChange={(event) =>
                            setReasons((current) => ({ ...current, [item.id]: event.target.value }))
                          }
                          placeholder="Why is this release rejected?"
                        />
                      </div>
                      <div className="mkt-actions">
                        <Button
                          tone="primary"
                          onClick={() => void decide(item, 'approve')}
                          disabled={busy !== null}
                          pending={busyShown && busyIs(item.id, 'approve')}
                          pendingLabel="Approving…" failed={actionError}
                        >
                          Approve {label}
                        </Button>
                        <Button
                          onClick={() => void decide(item, 'reject')}
                          disabled={busy !== null || !reason.trim()}
                          pending={busyShown && busyIs(item.id, 'reject')}
                          pendingLabel="Rejecting…" failed={actionError}
                        >
                          Reject {label}
                        </Button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="mkt-panel mkt-admin-wide" aria-labelledby="mkt-inventory">
            <h2 id="mkt-inventory">Inventory</h2>
            {snapshot.inventory.length === 0 ? (
              <p className="mkt-empty-inline">No plugins are installed.</p>
            ) : (
              <div className="mkt-table-wrap">
                <table>
                  <caption className="mkt-sr-only">Installed plugins and their eligibility</caption>
                  <thead>
                    <tr>
                      <th scope="col">Plugin</th>
                      <th scope="col">Version</th>
                      <th scope="col">Publisher</th>
                      <th scope="col">Digest</th>
                      <th scope="col">Enabled</th>
                      <th scope="col">Eligible</th>
                    </tr>
                  </thead>
                  <tbody>
                    {snapshot.inventory.map((item) => (
                      <tr key={`${item.id}@${item.version}`}>
                        <th scope="row">{item.id}</th>
                        <td>{item.version}</td>
                        <td>{item.publisher}</td>
                        <td><code title={item.digest} tabIndex={0}>{item.digest ? item.digest.slice(0, 12) : 'none'}</code></td>
                        <td>{item.enabled ? 'Yes' : 'No'}</td>
                        <td>
                          {item.eligible
                            ? 'Yes'
                            : `No (${(item.reasons ?? []).map((reason) => reason.code).join(', ') || 'policy'})`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="mkt-panel mkt-admin-wide" aria-labelledby="mkt-audit">
            <h2 id="mkt-audit">Audit log</h2>
            <p>
              Events stay on this machine. The export is JSONL, one event per line, with no message
              bodies, changelogs or rejection reasons.
            </p>
            <div className="mkt-actions">
              <a
                className="btn btn-secondary"
                href="/api/marketplace/audit/export"
                download="marketplace-audit.jsonl"
              >
                Export audit log (JSONL)
              </a>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
