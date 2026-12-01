// Plugin detail: the fixed content contract from T05, plus the manage
// actions T06 puts on the same page. Every action re-reads the server
// after it finishes; nothing is shown as done before the server says so.
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import Button from '../components/Button';
import { announce } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import { MarketApiError, getInstances, getMarket, marketErrorText, postMarket } from './client';
import { ConsentSheet } from './ConsentSheet';
import { InstanceSetupSheet, instanceFileName } from './InstanceSetupSheet';
import { MarketLink, useMarketplaceNav } from './context';
import { MarketGrid, PublisherMark, SkeletonGrid, categoryLabel, riskLabel } from './MarketGrid';
import { asksForWeb, canNever, describeScope, formatBytes, formatDate, pilotBudget, pilotHelp, shortDigest, visibleScopes } from './permissions';
import { SamplePreview } from './Sample';
import { SignatureChip, StatusChip } from './StatusChip';
import { BUSY_WATCHDOG_TEXT, useBusyWatchdog } from './useBusyWatchdog';
import { useDialogFocus } from './useDialogFocus';
import type { UndoAnswer } from '../undo';
import type { DetailResponse, InstanceDocument, InstancesResponse, MarketDetail, InstalledSummary } from './types';

type Load =
  | { kind: 'loading' }
  | { kind: 'error'; status: number; message: string }
  | { kind: 'ready'; data: DetailResponse };

type Consent =
  | { kind: 'install' }
  | { kind: 'update' }
  | { kind: 'consent' }
  | null;

const REASONS = [
  'Spam or misleading listing',
  'Unsafe or deceptive permissions',
  'Broken sample or no sample',
  'Wrong category or tags',
  'Other',
];

/**
 * Render the page's one status line, as an alert when it reports a failure.
 *
 * Nothing is rendered while both slots are empty, so the slot leaves no gap.
 */
function ActionMessage({ error, message }: { error: string; message: string }) {
  if (!error && !message) return null;
  return (
    <p className={error ? 'mkt-error' : 'mkt-success'} role={error ? 'alert' : 'status'}>
      {error || message}
    </p>
  );
}

/**
 * Show a shortened digest with a button that copies the full value.
 *
 * A successful copy swaps the icon for a check for two seconds. When the
 * clipboard is missing or refuses, the control says so in the attention
 * style and leaves the full digest in a focused, selected field, so one key
 * press copies it.
 */
function Digest({ digest }: { digest: string }) {
  const [copied, setCopied] = useState(false);
  const [copyFailed, setCopyFailed] = useState(false);
  const fallbackRef = useRef<HTMLInputElement>(null);
  const timerRef = useRef<number | null>(null);

  useEffect(() => () => {
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
  }, []);

  // The manual field is focused and selected the moment it appears, and again
  // if the digest changes under it.
  useEffect(() => {
    if (!copyFailed) return;
    const field = fallbackRef.current;
    if (!field) return;
    field.focus();
    field.select();
  }, [copyFailed, digest]);

  /** Copy the full digest, or show the manual way when the clipboard cannot. */
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(digest);
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
      setCopyFailed(false);
      setCopied(true);
      timerRef.current = window.setTimeout(() => {
        setCopied(false);
        timerRef.current = null;
      }, 2000);
    } catch {
      setCopied(false);
      setCopyFailed(true);
    }
  };
  return (
    <span className="mkt-digest">
      <code title={digest} tabIndex={0}>{shortDigest(digest)}</code>
      <button type="button" className="mkt-icon-btn" onClick={copy}
              aria-label={copied ? 'Digest copied' : 'Copy digest'}>
        {copied ? (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               strokeWidth="2.2" aria-hidden="true">
            <path d="m4 12 5 5L20 6" />
          </svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               strokeWidth="1.8" aria-hidden="true">
            <rect x="9" y="9" width="11" height="11" rx="2" />
            <path d="M5 15H4V4h11v1" />
          </svg>
        )}
      </button>
      <span className="mkt-sr-only" role="status">{copied ? 'Digest copied' : ''}</span>
      {copyFailed && (
        <span className="mkt-digest-fallback">
          <span className="mkt-attention" role="status">
            Could not copy automatically. The full digest is selected below; press Ctrl+C (or Cmd+C on a Mac).
          </span>
          <input ref={fallbackRef} readOnly value={digest} aria-label="Full digest"
                 onFocus={(event) => event.currentTarget.select()} />
        </span>
      )}
    </span>
  );
}

// The one honest line a refused install can offer: the policy is a local
// file, so only its operator can change it, and this page has no control
// for that.
const POLICY_HELP = "Only whoever manages this desk's plugin policy can change that; there is no setting for it here.";

/**
 * Render the action row: an install button while the plugin is absent, the
 * lifecycle controls once it is installed.
 *
 * A staged update that widens permissions replaces the update button with a
 * consent review, so no widening runs unread. Every control is disabled while
 * one action is in flight. A plugin that cannot run here offers Uninstall and
 * Purge data, matching the Installed row.
 */
function PluginActions({
  detail, installed, busy, busyShown, actionFailed = false, blocked = false, configBacked = false, onInstall, onUpdate, onConsent, onAction, onPurge, onRevert, onUninstall,
}: {
  detail: MarketDetail;
  installed: InstalledSummary | null;
  busy: string;
  busyShown: boolean;
  /** The failure line a refused action leaves on the page or its sheet. */
  actionFailed?: string | false;
  blocked?: boolean;
  /** True when this page is the place to tune the plugin's settings. */
  configBacked?: boolean;
  onInstall: () => void;
  onUpdate: () => void;
  onConsent: () => void;
  onAction: (action: 'enable' | 'disable' | 'retest' | 'rollback' | 'uninstall') => void;
  onPurge: () => void;
  onRevert: () => void;
  onUninstall: () => void;
}) {
  const anyBusy = busy !== '';
  /** True while this exact action is the one in flight and past the 100 ms gate. */
  const pendingFor = (action: string) => busyShown && busy === action;
  if (installed && blocked) {
    // The Installed row's two actions, for the same reason: Uninstall stops
    // it and keeps the folder, Purge deletes the folder. Nothing that cannot
    // make it run comes back.
    return (
      <div className="mkt-actions">
        <Button tone="danger" disabled={anyBusy} onClick={onUninstall}>Uninstall</Button>
        <Button tone="danger" disabled={anyBusy} onClick={onPurge}>Purge data</Button>
      </div>
    );
  }
  if (!installed) {
    return (
      <div className="mkt-install">
        <div className="mkt-actions">
          <Button tone="primary" disabled={anyBusy || !detail.eligible} onClick={onInstall}>
            Install plugin
          </Button>
        </div>
        {!detail.eligible && (
          <div className="mkt-install-reasons">
            {detail.ineligibleReasons.length > 0 ? detail.ineligibleReasons.map((reason) => (
              <p className="mkt-ineligible" key={reason.code || reason.message}>
                <span className="mkt-ineligible-label">Not available:</span> {reason.message}
              </p>
            )) : (
              <p className="mkt-action-note">This plugin is not available under the current policy.</p>
            )}
            <p className="mkt-action-note">{POLICY_HELP}</p>
          </div>
        )}
      </div>
    );
  }
  return (
    <div className="mkt-actions">
      {installed.pendingConsent ? (
        <>
          <Button tone="primary" disabled={anyBusy} onClick={onConsent}>Review permission change</Button>
          <Button tone="secondary" disabled={anyBusy} onClick={onRevert}
                  pending={pendingFor('decline')} pendingLabel="Declining…" failed={actionFailed}>
            Decline update
          </Button>
        </>
      ) : installed.update ? (
        <Button tone="primary" disabled={anyBusy} onClick={onUpdate}>
          Update to {installed.update.version}
        </Button>
      ) : installed.enabled ? (
        <span className="mkt-status mkt-tone-good"><span className="mkt-dot" aria-hidden="true" />Up to date</span>
      ) : (
        // "Up to date" is a claim about a plugin that is running; a disabled
        // plugin is not receiving updates, so the row says what is true.
        <span className="w-note">Update checks pause while the plugin is disabled.</span>
      )}
      {configBacked && (
        <MarketLink to={`/marketplace/plugin/${encodeURIComponent(detail.id)}/manage`}
                    className="btn btn-secondary">Configure</MarketLink>
      )}
      <Button tone="secondary" disabled={anyBusy}
              onClick={() => onAction(installed.enabled ? 'disable' : 'enable')}
              pending={pendingFor(installed.enabled ? 'disable' : 'enable')}
              pendingLabel={installed.enabled ? 'Disabling…' : 'Enabling…'}
              failed={actionFailed}>
        {installed.enabled ? 'Disable' : 'Enable'}
      </Button>
      {!blocked && (
        <Button tone="secondary" disabled={anyBusy} onClick={() => onAction('retest')}
                pending={pendingFor('retest')} pendingLabel="Re-testing…"
                mood="reading" failed={actionFailed}>
          Re-test
        </Button>
      )}
      {installed.rollbackAvailable && (
        <Button tone="secondary" disabled={anyBusy} onClick={() => onAction('rollback')}>Roll back</Button>
      )}
      <Button tone="danger" disabled={anyBusy} onClick={onPurge}>Purge data</Button>
      <Button tone="danger" disabled={anyBusy} onClick={onUninstall}>Uninstall</Button>
    </div>
  );
}

/**
 * Render the modal that gates deleting a plugin's data behind a typed phrase.
 *
 * Confirming stays disabled until `delete-data:<id>` is typed exactly, and a
 * refusal is reported inside the dialog so the typed phrase is not lost.
 */
function PurgeDialog({ id, undo, busy, error, onCancel, onConfirm }: {
  id: string;
  undo: UndoAnswer;
  busy: boolean;
  error: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const [typed, setTyped] = useState('');
  const expected = `delete-data:${id}`;
  // Escape and Cancel both wait while the purge runs, so the reader cannot
  // close the sheet out from under a failure they would then never see. A
  // request that never settles unlocks them at the watchdog.
  const stuck = useBusyWatchdog(busy);
  const { sheetRef, firstRef } = useDialogFocus<HTMLInputElement>(
    true, () => { if (!busy || stuck) onCancel(); });
  return (
    <div className="mkt-scrim" role="presentation">
      <div ref={sheetRef} className="mkt-sheet mkt-sheet-small" role="dialog" aria-modal="true" aria-labelledby="mkt-purge-title" tabIndex={-1}>
        <div className="mkt-sheet-head">
          <div>
            <span className="mkt-eyebrow">Destructive action</span>
            <h2 id="mkt-purge-title">Purge plugin data</h2>
          </div>
        </div>
        <div className="mkt-sheet-body">
          <p>This deletes the plugin's data folder and its install record. {undo.sentence}</p>
          <label className="mkt-field">
            <span>Type <code tabIndex={0} title={expected}>{expected}</code> to confirm</span>
            <input ref={firstRef} value={typed} onChange={(event) => setTyped(event.target.value)}
                   autoComplete="off" spellCheck={false} />
          </label>
          {stuck && <p className="mkt-attention" role="status">{BUSY_WATCHDOG_TEXT}</p>}
          {error && <p className="mkt-error" role="alert">{error}</p>}
        </div>
        <div className="mkt-sheet-foot">
          <button type="button" className="btn btn-secondary" disabled={busy && !stuck}
                  onClick={onCancel}>Cancel</button>
          <button type="button" className="btn btn-danger"
                  disabled={typed !== expected || busy} aria-busy={busy ? 'true' : undefined}
                  onClick={onConfirm}>
            {busy ? 'Purging…' : 'Purge data'}
          </button>
        </div>
      </div>
    </div>
  );
}

/**
 * Render the report form for one plugin, closed until it is asked for.
 *
 * A filed report closes the form and hands its message to the page; a refusal
 * keeps the form open with the text still in it.
 */
function ReportForm({ id, onDone }: { id: string; onDone: (message: string) => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState(REASONS[0]);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!open) {
    return <Button tone="secondary" onClick={() => setOpen(true)}>Report this plugin</Button>;
  }
  /** File the report with the chosen reason and note, handing the outcome to the page. */
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await postMarket('/api/marketplace/report', { id, reason, note });
      setOpen(false);
      setBusy(false);
      onDone('Report filed. The marketplace operator will review it.');
    } catch (err) {
      setBusy(false);
      setError(marketErrorText(err));
    }
  };
  return (
    <form className="mkt-report" onSubmit={submit}>
      <h2>Report this plugin</h2>
      <label className="mkt-field">
        <span>Reason</span>
        <select value={reason} onChange={(event) => setReason(event.target.value)}>
          {REASONS.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>
      <label className="mkt-field">
        <span>Note (optional)</span>
        <textarea value={note} onChange={(event) => setNote(event.target.value)} rows={3} />
      </label>
      {error && <p className="mkt-error" role="alert">{error}</p>}
      <div className="mkt-actions">
        <Button tone="primary" type="submit" disabled={busy}>{busy ? 'Filing…' : 'File report'}</Button>
        <Button tone="secondary" onClick={() => setOpen(false)}>Cancel</Button>
      </div>
    </form>
  );
}

/**
 * Render the table-shaped placeholder the manage view shows while the
 * plugin's instances are read, so the panel never pops in from nothing.
 */
function InstanceRowsSkeleton() {
  return (
    <div className="mkt-table-wrap" aria-hidden="true">
      <div className="mkt-rows-skel">
        {[0, 1].map((row) => (
          <div className="mkt-rows-skel-row" key={row}>
            <span className="mkt-skel mkt-skel-short" />
            <span className="mkt-skel" />
            <span className="mkt-skel mkt-skel-short" />
            <span className="mkt-skel mkt-skel-short" />
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Render one plugin's detail page, plus its actions and instances when the
 * manage view is asked for.
 *
 * A 404 becomes "plugin not found" with no retry, because retrying cannot
 * help; every other failure offers one. Each mutating action re-reads the
 * record afterwards, so the page shows what the server accepted rather than
 * what was sent.
 */
export function PluginDetailPage({ id, manage = false }: { id: string; manage?: boolean }) {
  const { navigate } = useMarketplaceNav();
  const [load, setLoad] = useState<Load>({ kind: 'loading' });
  const [attempt, setAttempt] = useState(0);
  const [consent, setConsent] = useState<Consent>(null);
  // The action key that is in flight ('' when idle), so the control that
  // started the work names it and the rest wait disabled.
  const [busy, setBusy] = useState('');
  // The pressed controls carry the face themselves; the gate stays quiet (spec 030).
  const busyShown = useBusy(busy !== '', 100, { quiet: true });
  const [sheetError, setSheetError] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [purgeOpen, setPurgeOpen] = useState(false);
  const [purgeError, setPurgeError] = useState('');
  const [confirmAction, setConfirmAction] = useState<null | { action: 'rollback' | 'uninstall'; title: string; body: string }>(null);
  const [confirmError, setConfirmError] = useState('');
  // Whether a sheet is still on screen when its request settles, so a late
  // failure can be announced on the page instead of swallowed by a sheet the
  // reader already left.
  const confirmOpenRef = useRef(false);
  confirmOpenRef.current = confirmAction !== null;
  const purgeOpenRef = useRef(false);
  purgeOpenRef.current = purgeOpen;
  const confirmStuck = useBusyWatchdog(busy !== '');
  const confirmFocus = useDialogFocus<HTMLButtonElement>(
    confirmAction !== null,
    () => { if (busy === '' || confirmStuck) setConfirmAction(null); },
  );
  /** Say a confirm failure in its sheet, or on the page if the reader left it. */
  const reportConfirmFailure = (text: string) => {
    if (confirmOpenRef.current) setConfirmError(text);
    else announce(text);
  };
  // The manage view's instance setup (T5): the list, its load error, and
  // which sheet is open. instanceAttempt re-reads after a sheet finishes.
  const [instances, setInstances] = useState<InstancesResponse | null>(null);
  const [instancesError, setInstancesError] = useState('');
  const [instanceAttempt, setInstanceAttempt] = useState(0);
  const [setupSheet, setSetupSheet] = useState<
    | { kind: 'create' }
    | { kind: 'edit'; instance: InstanceDocument }
    | null
  >(null);

  const refresh = useCallback(async () => {
    try {
      const data = await getMarket<DetailResponse>(`/api/marketplace/plugin/${encodeURIComponent(id)}`);
      setLoad({ kind: 'ready', data });
      return data;
    } catch (err) {
      const status = err instanceof MarketApiError ? err.status : 0;
      setLoad({ kind: 'error', status, message: marketErrorText(err) });
      return null;
    }
  }, [id]);

  useEffect(() => {
    let cancelled = false;
    setLoad({ kind: 'loading' });
    getMarket<DetailResponse>(`/api/marketplace/plugin/${encodeURIComponent(id)}`)
      .then((data) => { if (!cancelled) setLoad({ kind: 'ready', data }); })
      .catch((err) => {
        if (!cancelled) {
          const status = err instanceof MarketApiError ? err.status : 0;
          setLoad({ kind: 'error', status, message: marketErrorText(err) });
        }
      });
    return () => { cancelled = true; };
  }, [id, attempt]);

  useEffect(() => {
    if (load.kind !== 'ready') {
      // A new id or a first load: the panel shows its own placeholder until
      // the list lands instead of appearing from nothing.
      setInstances(null);
      setInstancesError('');
      return undefined;
    }
    const current = load.data.installed;
    if (!manage || !current) {
      setInstances(null);
      return undefined;
    }
    let cancelled = false;
    getInstances(id)
      .then((data) => {
        if (!cancelled) {
          setInstances(data);
          setInstancesError('');
        }
      })
      .catch((err) => {
        if (!cancelled) setInstancesError(marketErrorText(err));
      });
    return () => { cancelled = true; };
  }, [id, manage, load, instanceAttempt]);

  /**
   * Run one mutating action: show its note on success or the server's message
   * on failure, then re-read the record.
   *
   * The previous note and error are cleared first, so a stale result cannot
   * sit beside a new one, and the action key stays busy until the re-read
   * finishes so the pressed control can name what it is doing. Returns
   * whether it succeeded, and hands a failure to `onError` when the caller
   * keeps it inside a sheet.
   */
  const run = async (
    fn: () => Promise<string>,
    action: string,
    onError?: (message: string) => void,
  ): Promise<boolean> => {
    setBusy(action);
    setError('');
    setMessage('');
    let ok = false;
    try {
      const note = await fn();
      setMessage(note);
      await refresh();
      ok = true;
    } catch (err) {
      const message = marketErrorText(err);
      if (onError) onError(message);
      else setError(message);
    } finally {
      setBusy('');
    }
    return ok;
  };

  if (load.kind === 'loading') {
    return (
      <div className="mkt-page" aria-busy="true">
        <p className="mkt-result-count">Loading plugin…</p>
        <SkeletonGrid count={3} />
      </div>
    );
  }
  if (load.kind === 'error') {
    const missing = load.status === 404;
    return (
      <div className="mkt-page">
        <header className="mkt-page-head">
          <span className="mkt-eyebrow">Plugin</span>
          <h1>{missing ? 'Plugin not found' : 'The plugin did not load'}</h1>
        </header>
        <div className="mkt-error-panel" role="alert">
          <p>{missing ? `No plugin in the catalog has the id “${id}”.` : load.message}</p>
          <div className="mkt-actions">
            {!missing && <Button tone="secondary" onClick={() => setAttempt((n) => n + 1)}>Try again</Button>}
            <MarketLink to="/marketplace" className="btn btn-secondary">Back to plugins</MarketLink>
          </div>
        </div>
      </div>
    );
  }

  const { data } = load;
  const plugin = data.plugin;
  const installed = data.installed;
  const scopes = plugin.capabilities.permissions;
  const never = canNever(plugin.capabilities);
  const title = manage ? `Manage ${plugin.name}` : plugin.name;
  const cannotRun = data.deskNetwork === false && asksForWeb(plugin.capabilities);
  const policyBlocked = installed !== null && plugin.source !== 'installed' && !plugin.eligible;
  const blocked = cannotRun || policyBlocked;
  // The instances panel keeps its shape from the first render in the manage
  // view; only a plugin that is not config-backed drops it once that is known.
  const instancesLoading = manage && installed !== null && instances === null && !instancesError;

  /** Open the consent sheet for a first install, dropping the previous sheet's error. */
  const openInstall = () => { setSheetError(''); setConsent({ kind: 'install' }); };
  /** Open the consent sheet for a staged update, dropping the previous sheet's error. */
  const openUpdate = () => { setSheetError(''); setConsent({ kind: 'update' }); };
  /** Open the sheet that reviews a staged update's permission change, dropping the previous error. */
  const openConsent = () => { setSheetError(''); setConsent({ kind: 'consent' }); };

  const sheetScopes = consent?.kind === 'update'
    ? (installed?.update?.scopes ?? [])
    : consent?.kind === 'consent'
      ? (installed?.update?.scopes ?? [])
      : scopes;
  const sheetAdded = consent?.kind === 'update'
    ? (installed?.update?.widening ?? [])
    : consent?.kind === 'consent'
      ? (installed?.update?.widening ?? [])
      : [];
  const sheetRemoved = consent?.kind === 'update'
    ? (installed?.update?.dropping ?? [])
    : consent?.kind === 'consent'
      ? (installed?.update?.dropping ?? [])
      : [];

  /**
   * Apply whichever decision the open sheet was showing, then re-read the
   * record.
   *
   * One branch per decision: install posts the pinned version, update posts
   * the id alone, and accept posts the consent decision. A refusal stays in
   * the sheet, so the scopes being agreed to are still on screen.
   */
  const confirmConsent = async () => {
    if (!consent) return;
    const kind = consent.kind;
    const action = kind === 'install' ? 'install'
      : kind === 'update' ? 'update' : 'consent';
    setBusy(action);
    setSheetError('');
    try {
      if (action === 'install') {
        const res = await postMarket<{ id: string; version: string; status: string; undo?: UndoAnswer }>(
          '/api/marketplace/install',
          { id: plugin.id, version: plugin.version },
        );
        setMessage(`Installed ${plugin.name} ${res.version}. ${(res.undo ?? data.undo.install).sentence}`);
      } else if (action === 'update') {
        const res = await postMarket<{ to: string; pendingConsent: boolean }>(
          '/api/marketplace/update', { id: plugin.id },
        );
        setMessage(res.pendingConsent
          ? `Updated to ${res.to}, but the new permission scopes still need your consent.`
          : `Updated to ${res.to}.`);
      } else {
        const res = await postMarket<{ version: string; status: string }>(
          '/api/marketplace/consent', { id: plugin.id, decision: 'accept' },
        );
        setMessage(`Update accepted. Now on ${res.version}.`);
      }
      setConsent(null);
      await refresh();
    } catch (err) {
      setSheetError(marketErrorText(err));
    } finally {
      setBusy('');
    }
  };

  /** Reject the staged update and report the version the plugin stays on. */
  const declineUpdate = () => run(async () => {
    const res = await postMarket<{ version: string }>('/api/marketplace/consent',
      { id: plugin.id, decision: 'reject' });
    return `Update declined. Still on ${res.version}.`;
  }, 'decline');

  /**
   * Dispatch one lifecycle action.
   *
   * Enable, disable and re-test run immediately and report the resulting
   * state; rollback and uninstall only open their confirmation dialog, so
   * nothing irreversible happens from a single click. The optional key lets
   * the validator panel's own button show its wait without lighting a second
   * control for the same call.
   */
  const lifecycle = (
    action: 'enable' | 'disable' | 'retest' | 'rollback' | 'uninstall',
    key: string = action,
  ) => {
    if (action === 'rollback') { doRollback(); return; }
    if (action === 'uninstall') {
      setConfirmError('');
      setConfirmAction({ action: 'uninstall', title: 'Uninstall plugin',
        body: `The plugin stops running. Its data folder is kept until you purge it. ${data.undo.uninstall.sentence}` });
      return;
    }
    run(async () => {
      const res = await postMarket<{
        id: string; state?: string; status?: string;
        validation?: { ok: boolean | null; failures?: unknown[] };
      }>(`/api/marketplace/${action}`, { id: plugin.id });
      if (action === 'retest') {
        // Say what the validator found, with this run's own result; the
        // refreshed report below shows the same verdict.
        const verdict = res.validation;
        if (verdict?.ok === true) return 'Re-test finished. The validator passed.';
        if (verdict?.ok === false) {
          const count = verdict.failures?.length ?? 0;
          return `Re-test finished. The validator found ${count} problem${count === 1 ? '' : 's'}. The report below lists them.`;
        }
        return 'Re-test finished. The validator did not give a result.';
      }
      return `${plugin.name} is now ${res.state ?? (action === 'enable' ? 'enabled' : 'disabled')}.`;
    }, key);
  };

  /** Open the confirmation dialog for a rollback without performing it. */
  const doRollback = () => {
    setConfirmError('');
    setConfirmAction({ action: 'rollback', title: 'Roll back plugin',
      body: 'The previous installed version becomes active. The current version stays available in history.' });
  };

  /** Roll back to the previously installed version, reporting both ends of the move. */
  const confirmRollback = () => run(async () => {
    const res = await postMarket<{ from: string; to: string }>('/api/marketplace/rollback', { id: plugin.id });
    return `Rolled back from ${res.from} to ${res.to}.`;
  }, 'rollback', reportConfirmFailure);

  /** Uninstall the plugin and leave for the installed list; the data folder stays until purged. */
  const confirmUninstall = () => run(async () => {
    await postMarket('/api/marketplace/uninstall', { id: plugin.id });
    navigate('/marketplace/installed');
    return 'Uninstalled.';
  }, 'uninstall', reportConfirmFailure);

  /**
   * Run the open confirmation's action, keeping the dialog up with its
   * button working until the server answers.
   *
   * The dialog closes only on success: a refusal stays in the sheet with the
   * server's message, so the reader keeps the confirmation they opened.
   */
  const confirmDialogAction = async () => {
    if (!confirmAction) return;
    setConfirmError('');
    const ok = confirmAction.action === 'rollback'
      ? await confirmRollback()
      : await confirmUninstall();
    if (ok) setConfirmAction(null);
  };

  /**
   * Delete the plugin's data folder and install record, then leave for the
   * installed list.
   *
   * A refusal keeps the dialog open with the server's message, since closing
   * it would throw away the typed confirmation. If the watchdog released the
   * reader and they left, a late refusal is announced, and a late success is
   * announced on the installed list it reaches.
   */
  const confirmPurge = async () => {
    setBusy('purge');
    setPurgeError('');
    try {
      await postMarket('/api/marketplace/purge-data',
        { id: plugin.id, confirm: `delete-data:${plugin.id}` });
      announce(`${plugin.name} data purged. ${data.undo.purge.sentence}`);
      setPurgeOpen(false);
      navigate('/marketplace/installed');
    } catch (err) {
      const text = marketErrorText(err);
      if (purgeOpenRef.current) setPurgeError(text);
      else announce(text);
    } finally {
      setBusy('');
    }
  };

  const actions = (
    <PluginActions
      detail={plugin}
      installed={installed}
      busy={busy}
      busyShown={busyShown}
      actionFailed={error || sheetError || false}
      blocked={blocked}
      // On the manage view the settings are already on the page, so the link
      // would only point at where the reader stands.
      configBacked={!manage && installed?.configBacked === true}
      onInstall={openInstall}
      onUpdate={openUpdate}
      onConsent={openConsent}
      onAction={lifecycle}
      onPurge={() => { setPurgeError(''); setPurgeOpen(true); }}
      onRevert={declineUpdate}
      onUninstall={() => lifecycle('uninstall')}
    />
  );

  return (
    <div className="mkt-page mkt-detail">
      <nav className="mkt-crumbs" aria-label="Breadcrumb">
        <ol>
          <li><MarketLink to="/marketplace">Marketplace</MarketLink></li>
          <li><MarketLink to={`/marketplace/category/${encodeURIComponent(plugin.category)}`}>{categoryLabel(plugin.category)}</MarketLink></li>
          <li aria-current="page">{plugin.name}</li>
        </ol>
      </nav>

      <header className="mkt-detail-head">
        <div className="mkt-detail-title">
          <span className="mkt-detail-icon"><svg width="26" height="26" viewBox="0 0 24 24"
            fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
            <rect x="4" y="4" width="16" height="16" rx="3" /><path d="M8 12h8M12 8v8" />
          </svg></span>
          <div>
            <span className="mkt-eyebrow">{manage ? 'Manage plugin' : categoryLabel(plugin.category)}</span>
            <h1>{title}</h1>
            <p className="mkt-detail-byline">
              {plugin.publisher} <PublisherMark verified={plugin.publisherVerified} />
              <span className="mkt-sep" aria-hidden="true">·</span>
              v{plugin.version}
              <span className="mkt-sep" aria-hidden="true">·</span>
              {plugin.license || 'No license listed'}
            </p>
          </div>
        </div>
        {blocked ? (
          <div className="mkt-detail-side">
            <p className="mkt-attention">
              <strong>Permanently blocked on this desk.</strong>{' '}
              <span>Re-testing cannot change this.</span>
            </p>
            {cannotRun && <p className="mkt-attention">This desk cannot read web pages yet, so this plugin cannot run here.</p>}
            {policyBlocked && plugin.ineligibleReasons.map((reason) => (
              <p className="mkt-attention" key={reason.code || reason.message}>{reason.message}</p>
            ))}
            {actions}
          </div>
        ) : actions}
      </header>

      <ActionMessage error={error} message={message} />
      {installed?.pendingConsent && (
        <p className="mkt-attention">
          An update is staged but needs your consent before it can run.
        </p>
      )}

      <p className="mkt-detail-summary">{plugin.summary}</p>

      <section className="mkt-facts" aria-label="Plugin facts">
        <div><span>Publisher</span><strong tabIndex={0} title={plugin.publisher}>{plugin.publisher}</strong></div>
        <div><span>Version</span><strong className="mkt-mono" tabIndex={0} title={`v${plugin.version}`}>v{plugin.version}</strong></div>
        <div><span>Minimum host</span><strong tabIndex={0} title={plugin.minHost || 'not stated'}>{plugin.minHost || 'not stated'}</strong></div>
        <div><span>License</span><strong tabIndex={0} title={plugin.license || 'not stated'}>{plugin.license || 'not stated'}</strong></div>
        <div><span>Digest</span><strong tabIndex={0}><Digest digest={plugin.digest} /></strong></div>
        <div><span>Signature</span><strong tabIndex={0} title={plugin.signature.status || 'missing'}><SignatureChip status={plugin.signature.status} /></strong></div>
        <div><span>Risk tier</span><strong tabIndex={0} title={riskLabel(plugin.riskTier)}>{riskLabel(plugin.riskTier)}</strong></div>
        <div><span>Published</span><strong tabIndex={0} title={formatDate(plugin.publishedAt)}>{formatDate(plugin.publishedAt)}</strong></div>
      </section>

      {manage && installed && (instances === null || instances.configBacked || Boolean(instancesError)) && (
        <section className="mkt-panel" aria-labelledby="mkt-instances"
                 aria-busy={instancesLoading ? 'true' : undefined}>
          <h2 id="mkt-instances">Instances</h2>
          {instancesLoading && (
            <p className="mkt-result-count" role="status">Reading this plugin's instances…</p>
          )}
          {instances?.aliasOf && (
            <p className="w-note">
              {plugin.name} runs as the {instances.instances[0]?.name ?? 'named'} instance
              of {instances.setupPluginName}; its setup lives with that plugin, so there is
              nothing separate to configure here.
            </p>
          )}
          {instancesError && <p className="mkt-error" role="alert">{instancesError}</p>}
          {instancesLoading && <InstanceRowsSkeleton />}
          {instances && !instances.configBacked && instancesError && (
            <p className="w-note">The instance list could not be read. Try again from this page.</p>
          )}
          {instances && instances.configBacked && (
            <>
              {!instances.aliasOf && instances.instances.length === 0 && (
                // The finish line of the wizard walk (T6): a just-installed
                // config-backed plugin has zero instances, so Set up leads
                // the panel as the visible primary, above the empty table.
                <div className="mkt-actions">
                  <Button tone="primary" onClick={() => {
                    setError('');
                    setSheetError('');
                    setSetupSheet({ kind: 'create' });
                  }}>
                    Set up a new instance
                  </Button>
                </div>
              )}
              <div className="mkt-table-wrap">
                <table className="rows">
                  <caption className="mkt-sr-only">Instances of {plugin.name}</caption>
                  <thead>
                    <tr>
                      <th scope="col">Instance</th>
                      <th scope="col">File</th>
                      <th scope="col">Status</th>
                      <th scope="col">Setup</th>
                    </tr>
                  </thead>
                  <tbody>
                    {instances.instances.map((item) => (
                      <tr key={item.instanceId}>
                        <th scope="row">{item.name}</th>
                        <td className="mkt-mono">{instanceFileName(item)}</td>
                        <td>{item.confirmedAt ? 'Confirmed' : 'Needs setup'}</td>
                        <td>
                          <Button tone="secondary" onClick={() => {
                            setError('');
                            setSheetError('');
                            setSetupSheet({ kind: 'edit', instance: item });
                          }}>
                            Edit {item.name}
                          </Button>
                        </td>
                      </tr>
                    ))}
                    {instances.instances.length === 0 && (
                      <tr>
                        <td colSpan={4}>No instances yet. Set one up to point {plugin.name} at its data.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
              {!instances.aliasOf && instances.instances.length > 0 && (
                <div className="mkt-actions">
                  <Button tone="primary" onClick={() => {
                    setError('');
                    setSheetError('');
                    setSetupSheet({ kind: 'create' });
                  }}>
                    Set up a new instance
                  </Button>
                </div>
              )}
            </>
          )}
        </section>
      )}

      <div className="mkt-detail-cols">
        <section className="mkt-panel" aria-labelledby="mkt-about">
          <h2 id="mkt-about">About this plugin</h2>
          <p>{plugin.description || plugin.summary}</p>
          {plugin.highlights.length > 0 && (
            <ul className="mkt-highlights">
              {plugin.highlights.map((line) => <li key={line}>{line}</li>)}
            </ul>
          )}
          {plugin.homepage && (
            <p className="w-note">
              Homepage: <a href={plugin.homepage} target="_blank" rel="noreferrer noopener">{plugin.homepage}</a>
            </p>
          )}
          <dl className="mkt-proof">
            <dt>Signing key</dt>
            <dd className="mkt-mono">{plugin.signature.fingerprint || 'none'}</dd>
            <dt>Signature status</dt>
            <dd>{plugin.signature.status || 'missing'}{plugin.signature.signedAt ? ` · signed ${formatDate(plugin.signature.signedAt)}` : ''}</dd>
            <dt>Provenance</dt>
            <dd>{plugin.provenance?.builder || 'Unknown builder'}{plugin.provenance?.sourceCommit ? ` · ${plugin.provenance.sourceCommit.slice(0, 10)}` : ''}</dd>
            <dt>Source</dt>
            <dd>{plugin.source}</dd>
          </dl>
        </section>

        <section className="mkt-panel" aria-labelledby="mkt-perms">
          <h2 id="mkt-perms">What it can use</h2>
          {visibleScopes(scopes).length === 0 ? (
            <p className="mkt-empty-inline">It asks for no data access.</p>
          ) : (
            <ul className="mkt-scope-list">
              {visibleScopes(scopes).map((scope) => {
                const meaning = describeScope(scope);
                return (
                  <li key={scope}>
                    <span className="mkt-scope-sentence">{meaning.sentence}</span>
                    <span className="w-note">You control this under {meaning.setting}.</span>
                  </li>
                );
              })}
            </ul>
          )}
          <h3>What it can never do</h3>
          <ul className="mkt-never-list">
            {never.map((line) => <li key={line}>{line}</li>)}
          </ul>
          <p className="w-note mkt-cap-note">
            Data sources: {plugin.capabilities.sources.length > 0
              ? plugin.capabilities.sources.join(', ')
              : 'none declared'}.
          </p>
        </section>
      </div>

      <SamplePreview sample={data.sample} title={plugin.name} />

      <section className="mkt-panel" aria-labelledby="mkt-validation">
        <h2 id="mkt-validation">Validator report</h2>
        <div className="mkt-validation-row">
          <span className={`mkt-status mkt-tone-${plugin.validation.ok === true ? 'good' : plugin.validation.ok === false ? 'bad' : 'neutral'}`}>
            <span className="mkt-dot" aria-hidden="true" />
            {plugin.validation.ok === true ? 'Passed' : plugin.validation.ok === false ? 'Failed' : 'Not checked'}
          </span>
          <span className="w-note">Checked {formatDate(plugin.validation.checkedAt)}</span>
          {installed && !blocked && <Button tone="secondary" disabled={busy !== ''}
                               onClick={() => lifecycle('retest', 'validate')}
                               pending={busyShown && busy === 'validate'}
                               pendingLabel="Re-testing…" mood="reading" failed={error}>
            Re-run validator
          </Button>}
        </div>
        {plugin.validation.failures.length > 0 && (
          <ul className="mkt-failures">
            {plugin.validation.failures.map((failure) => (
              <li key={failure.code}><code>{failure.code}</code> {failure.message}</li>
            ))}
          </ul>
        )}
      </section>

      <section className="mkt-panel" aria-labelledby="mkt-versions">
        <h2 id="mkt-versions">Version history</h2>
        <div className="mkt-table-wrap">
          <table className="rows">
            <caption className="mkt-sr-only">Versions of {plugin.name}</caption>
            <thead>
              <tr><th scope="col">Version</th><th scope="col">Digest</th><th scope="col">Change</th><th scope="col">Status</th></tr>
            </thead>
            <tbody>
              {data.versions.map((version) => (
                <tr key={version.version}>
                  <th scope="row" className="mkt-mono">v{version.version}</th>
                  <td className="mkt-mono">{shortDigest(version.digest)}</td>
                  <td>{version.version === plugin.version ? (plugin.changelog.text || 'Current release') : 'See release notes'}</td>
                  <td>{version.yanked ? <span className="mkt-status mkt-tone-warn"><span className="mkt-dot" aria-hidden="true" />Yanked</span> : 'Available'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="w-note">
          Permission changes between versions appear in the consent sheet before an update runs.
        </p>
      </section>

      {data.alternatives.length > 0 && (
        <section className="mkt-panel" aria-labelledby="mkt-alternatives">
          <h2 id="mkt-alternatives">Alternatives in {categoryLabel(plugin.category)}</h2>
          <MarketGrid cards={data.alternatives} deskNetwork={data.deskNetwork} />
        </section>
      )}

      {installed && (
        <section className="mkt-panel" aria-labelledby="mkt-install-state">
          <h2 id="mkt-install-state">Installed state</h2>
          <div className="mkt-facts">
            <div><span>Status</span><strong tabIndex={0} title={installed.status.status}><StatusChip status={installed.status.status} /></strong></div>
            <div><span>Pinned version</span><strong className="mkt-mono" tabIndex={0} title={`v${installed.pinned.version}`}>v{installed.pinned.version}</strong></div>
            <div><span>Pinned digest</span><strong className="mkt-mono" tabIndex={0} title={installed.pinned.sha256}>{shortDigest(installed.pinned.sha256)}</strong></div>
            <div><span>Pilot</span><strong tabIndex={0} title={pilotHelp(installed.pilot)}>{pilotBudget(installed.pilot)}</strong></div>
            <div><span>Data folder</span><strong tabIndex={0} title={formatBytes(installed.dataDirSize)}>{formatBytes(installed.dataDirSize)}</strong></div>
            <div><span>Shared with peers</span><strong tabIndex={0} title={installed.shared ? 'Yes' : 'No'}>{installed.shared ? 'Yes' : 'No'}</strong></div>
          </div>
          {installed.status.cause && !blocked && <p className="mkt-attention">{installed.status.cause}</p>}
          {installed.status.status === 'attention' && !installed.status.cause && !blocked && (
            <p className="w-note">The plugin's last check did not pass. Re-test shows what it finds.</p>
          )}
        </section>
      )}

      <section className="mkt-panel" aria-labelledby="mkt-report">
        <h2 id="mkt-report">Something wrong?</h2>
        <ReportForm id={plugin.id} onDone={setMessage} />
      </section>

      <ConsentSheet
        open={consent !== null}
        title={consent?.kind === 'install' ? `Install ${plugin.name}`
          : consent?.kind === 'update' ? `Update ${plugin.name}` : 'Review permission change'}
        intro={consent?.kind === 'install'
          ? `Installing ${plugin.name} v${plugin.version} lets it use the scopes below while it runs.`
          : `The staged update changes what ${plugin.name} can reach. Review the new scopes before it runs.`}
        scopes={sheetScopes}
        addedScopes={sheetAdded}
        removedScopes={sheetRemoved}
        canNever={never}
        cannotRun={cannotRun}
        undo={consent?.kind === 'install' ? data.undo.install : null}
        confirmLabel={consent?.kind === 'install' ? 'Install plugin'
          : consent?.kind === 'update' ? 'Update plugin' : 'Accept update'}
        pendingLabel={consent?.kind === 'install' ? 'Installing…'
          : consent?.kind === 'update' ? 'Updating…' : 'Accepting…'}
        busy={busy !== ''}
        error={sheetError}
        onCancel={() => { if (busy === '') setConsent(null); }}
        onConfirm={confirmConsent}
      />

      {setupSheet && instances && (
        <InstanceSetupSheet
          title={setupSheet.kind === 'create' ? 'Set up an instance' : `Edit ${setupSheet.instance.name}`}
          pluginName={plugin.name}
          setupPluginId={instances.setupPluginId}
          target={setupSheet.kind === 'create'
            ? { mode: 'create' }
            : { mode: 'edit', instance: setupSheet.instance }}
          onCancel={() => setSetupSheet(null)}
          onChanged={() => setInstanceAttempt((n) => n + 1)}
          onDone={(note) => {
            setSetupSheet(null);
            setMessage(note);
            setInstanceAttempt((n) => n + 1);
          }}
        />
      )}

      {purgeOpen && (
        <PurgeDialog id={plugin.id} undo={data.undo.purge} busy={busy === 'purge'} error={purgeError}
                     onCancel={() => setPurgeOpen(false)} onConfirm={confirmPurge} />
      )}

      {confirmAction && (
        <div className="mkt-scrim" role="presentation">
          <div ref={confirmFocus.sheetRef} className="mkt-sheet mkt-sheet-small" role="dialog" aria-modal="true"
               aria-labelledby="mkt-confirm-title" aria-busy={busy !== '' ? 'true' : undefined} tabIndex={-1}>
            <div className="mkt-sheet-head">
              <h2 id="mkt-confirm-title">{confirmAction.title}</h2>
            </div>
            <div className="mkt-sheet-body">
              <p>{confirmAction.body}</p>
              {confirmStuck && <p className="mkt-attention" role="status">{BUSY_WATCHDOG_TEXT}</p>}
              {confirmError && <p className="mkt-error" role="alert">{confirmError}</p>}
            </div>
            <div className="mkt-sheet-foot">
              <button ref={confirmFocus.firstRef} type="button" className="btn btn-secondary"
                      disabled={busy !== '' && !confirmStuck} onClick={() => setConfirmAction(null)}>
                Cancel
              </button>
              <Button tone={confirmAction.action === 'rollback' ? 'secondary' : 'danger'} disabled={busy !== ''}
                      pending={busyShown && (busy === 'rollback' || busy === 'uninstall')}
                      pendingLabel={confirmAction.action === 'rollback' ? 'Rolling back…' : 'Uninstalling…'}
                      failed={confirmError}
                      onClick={() => void confirmDialogAction()}>
                {confirmAction.action === 'rollback' ? 'Roll back' : 'Uninstall'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
