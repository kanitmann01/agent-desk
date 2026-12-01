// Installed plugins: what is running, what is pinned, what needs a
// decision. Every control posts once and then re-reads the installed list;
// no row changes state before the server answers.
import { useCallback, useEffect, useRef, useState } from 'react';
import Button from '../components/Button';
import ErrorNote from '../components/ErrorNote';
import { announce } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import EmptyState, { ICON_SHEET } from '../components/EmptyState';
import { DeckRows } from '../dashboard/DecksCell';
import { getInstances, getMarket, marketErrorText, postMarket } from './client';
import { ConsentSheet } from './ConsentSheet';
import { MarketLink } from './context';
import { InstanceSetupSheet, instanceFileName } from './InstanceSetupSheet';
import { asksForWeb, canNeverFromScopes, formatBytes, formatDate, pilotBudget, pilotHelp, shortDigest, visibleScopes } from './permissions';
import { StatusChip } from './StatusChip';
import { BUSY_WATCHDOG_TEXT, useBusyWatchdog } from './useBusyWatchdog';
import { useDialogFocus } from './useDialogFocus';
import type { UndoAnswer } from '../undo';
import type { DecksResponse, DetailResponse, InstanceDocument, InstalledResponse, InstalledSummary, InstancesResponse } from './types';

type Load =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; data: InstalledResponse };

type Confirm =
  | { kind: 'rollback'; record: InstalledSummary }
  | { kind: 'uninstall'; record: InstalledSummary }
  | null;

type RunBlock = { cannotRun: boolean; policyBlocked: boolean; reasons: string[] };

/**
 * Render the typed confirmation that deletes a plugin's data and install
 * record.
 *
 * The confirm button stays disabled until the input matches
 * `delete-data:<id>` exactly, because there is no undo.
 */
function PurgeDialog({ record, undo, busy, error, onCancel, onConfirm }: {
  record: InstalledSummary;
  undo: UndoAnswer;
  busy: boolean;
  error: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const [typed, setTyped] = useState('');
  const expected = `delete-data:${record.id}`;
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
            <h2 id="mkt-purge-title">Purge data for {record.name}</h2>
          </div>
        </div>
        <div className="mkt-sheet-body">
          <p>This deletes {formatBytes(record.dataDirSize)} of plugin data and its install record. {undo.sentence}</p>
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
          <button type="button" className="btn btn-danger" disabled={typed !== expected || busy}
                  aria-busy={busy ? 'true' : undefined}
                  onClick={onConfirm}>
            {busy ? 'Purging…' : 'Purge data'}
          </button>
        </div>
      </div>
    </div>
  );
}

/**
 * Render the installed list with each plugin's update, sharing and lifecycle
 * controls.
 *
 * Every control posts once and then re-reads the list, so a row never changes
 * before the server answers. An update that leaves a permission change
 * pending opens the review on the refreshed record, which is what makes the
 * sheet show the staged scopes rather than a guess.
 */
export function InstalledPage() {
  const [load, setLoad] = useState<Load>({ kind: 'loading' });
  const [attempt, setAttempt] = useState(0);
  // The record and action in flight, so the pressed control names the work
  // and its own row carries aria-busy. One action at a time: every row
  // control is inert while this is set, so a second press cannot replace
  // the first row's pending state.
  const [busy, setBusy] = useState<{ id: string; action: string } | null>(null);
  // The pressed control itself carries the face, so the dim gate stays quiet
  // and each wait holds one activity (spec 030).
  const busyShown = useBusy(busy !== null, 100, { quiet: true });
  const [retrying, setRetrying] = useState(false);
  const retryBusy = useBusy(retrying, 100, { quiet: true });
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [consentRecord, setConsentRecord] = useState<InstalledSummary | null>(null);
  const [sheetError, setSheetError] = useState('');
  const [confirm, setConfirm] = useState<Confirm>(null);
  const [confirmError, setConfirmError] = useState('');
  const [purgeRecord, setPurgeRecord] = useState<InstalledSummary | null>(null);
  const [purgeError, setPurgeError] = useState('');
  // The existing per-plugin instance endpoint supplies the tracker rows.
  // A failed read claims nothing and never takes the installed list down.
  const [instancesByPlugin, setInstancesByPlugin] = useState<Record<string, InstancesResponse>>({});
  const [instanceErrors, setInstanceErrors] = useState<Record<string, string>>({});
  const [instanceAttempt, setInstanceAttempt] = useState(0);
  const [setupInstance, setSetupInstance] = useState<{
    listing: InstancesResponse;
    instance: InstanceDocument;
  } | null>(null);
  // The decks the installed packs wrote (035-4), from the small decks
  // read beside the installed list. null means the read has not answered
  // yet; a failed read keeps its cause here and the section says so
  // instead of vanishing (spec 037's one error note).
  const [decks, setDecks] = useState<DecksResponse['decks'] | null>(null);
  const [decksError, setDecksError] = useState('');
  const [runBlocks, setRunBlocks] = useState<Record<string, RunBlock>>({});
  // What each plugin's detail said about its web use, keyed by plugin id and
  // pinned version, because capabilities belong to one release. A rollback or
  // update must not keep the previous version's answer for the rest of the
  // sitting.
  const webUse = useRef(new Map<string, RunBlock>());
  // Whether a sheet is still on screen when its request settles, so a late
  // failure can be announced on the page instead of swallowed by a sheet the
  // reader already left.
  const confirmOpenRef = useRef(false);
  confirmOpenRef.current = confirm !== null;
  const purgeOpenRef = useRef(false);
  purgeOpenRef.current = purgeRecord !== null;
  const confirmStuck = useBusyWatchdog(busy !== null);
  const confirmFocus = useDialogFocus<HTMLButtonElement>(
    confirm !== null,
    () => { if (busy === null || confirmStuck) setConfirm(null); },
  );
  /** Say a confirm failure in its sheet, or on the page if the reader left it. */
  const reportConfirmFailure = (text: string) => {
    if (confirmOpenRef.current) setConfirmError(text);
    else announce(text);
  };
  const installedKey = load.kind === 'ready'
    ? load.data.plugins.map((record) => `${record.id}\u0000${record.pinned.version}`).join('\u0000')
    : '';
  const deskNetwork = load.kind === 'ready' ? load.data.deskNetwork : undefined;

  const loadList = useCallback(async () => {
    try {
      const data = await getMarket<InstalledResponse>('/api/marketplace/installed');
      setLoad({ kind: 'ready', data });
      return data;
    } catch (err) {
      setLoad({ kind: 'error', message: marketErrorText(err) });
      return null;
    } finally {
      setRetrying(false);
    }
  }, []);

  useEffect(() => { void loadList(); }, [loadList, attempt]);

  useEffect(() => {
    if (load.kind !== 'ready') {
      setInstancesByPlugin({});
      setInstanceErrors({});
      return undefined;
    }
    let cancelled = false;
    setInstanceErrors({});
    void Promise.all(load.data.plugins.map(async (record) => {
      try {
        const data = await getInstances(record.id);
        if (cancelled) return;
        const listing: InstancesResponse = {
          ...data,
          pluginId: data.pluginId || record.id,
          configBacked: data.configBacked === true,
          aliasOf: data.aliasOf || null,
          setupPluginId: data.setupPluginId || record.id,
          setupPluginName: data.setupPluginName || record.name,
          instances: Array.isArray(data.instances) ? data.instances : [],
        };
        setInstancesByPlugin((current) => ({ ...current, [record.id]: listing }));
      } catch (err) {
        if (cancelled) return;
        setInstanceErrors((current) => ({ ...current, [record.id]: marketErrorText(err) }));
        setInstancesByPlugin((current) => {
          const next = { ...current };
          delete next[record.id];
          return next;
        });
      }
    }));
    return () => { cancelled = true; };
  }, [load, instanceAttempt]);

  // The decks read rides the same attempt counter as the list, so Try
  // again refreshes both. A failed read keeps its sentence and the decks
  // section shows the one error note instead of vanishing.
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const data = await getMarket<DecksResponse>('/api/marketplace/decks');
        if (!cancelled) {
          setDecks(Array.isArray(data.decks) ? data.decks : []);
          setDecksError('');
        }
      } catch (err) {
        if (!cancelled) {
          setDecks(null);
          setDecksError(marketErrorText(err));
        }
      }
    })();
    return () => { cancelled = true; };
  }, [attempt]);

  // Decide permanent run blocks from the transport, capabilities and current
  // catalog policy. The id and pinned version set is the input: a list reload
  // after a mutation that keeps the same releases reuses the cached answer,
  // while a rollback or update reaches the new release's facts. A failed read
  // claims nothing. Local installs have no catalog policy to enforce here.
  useEffect(() => {
    if (load.kind !== 'ready') {
      setRunBlocks({});
      return undefined;
    }
    const entries = load.data.plugins.map((record) => ({
      id: record.id,
      key: `${record.id}\u0000${record.pinned.version}`,
    }));
    const cache = webUse.current;
    let cancelled = false;
    /** Publish the answers for the releases now installed, ignoring a stale run. */
    const apply = () => {
      if (cancelled) return;
      const next: Record<string, RunBlock> = {};
      for (const entry of entries) {
        const block = cache.get(entry.key);
        if (block) next[entry.id] = block;
      }
      setRunBlocks(next);
    };
    const missing = entries.filter((entry) => !cache.has(entry.key));
    if (missing.length === 0) {
      apply();
      return undefined;
    }
    void Promise.all(missing.map(async (entry) => {
      try {
        const data = await getMarket<DetailResponse>(
          `/api/marketplace/plugin/${encodeURIComponent(entry.id)}`);
        cache.set(entry.key, {
          cannotRun: load.data.deskNetwork === false && asksForWeb(data.plugin.capabilities),
          policyBlocked: data.plugin.source !== 'installed' && !data.plugin.eligible,
          reasons: data.plugin.ineligibleReasons.map((reason) => reason.message),
        });
      } catch {
        cache.set(entry.key, { cannotRun: false, policyBlocked: false, reasons: [] });
      }
    })).then(apply);
    return () => { cancelled = true; };
    // `installedKey` and `deskNetwork` are the whole input; `load` itself is
    // a fresh object on every reload and must not re-run this effect.
  }, [installedKey, deskNetwork, load.kind]);

  /**
   * Run one mutation for a record, show the note it returns, then re-read the
   * list.
   *
   * The record and action stay busy for the duration, so the pressed control
   * can carry the continuous verb, and a failure replaces the note with the
   * server's message; nothing is re-read in that case. Returns whether the
   * action succeeded, and hands a failure to `onError` when a caller keeps it
   * inside its own sheet.
   */
  const run = async (
    record: InstalledSummary,
    action: string,
    fn: () => Promise<string>,
    onError?: (message: string) => void,
  ): Promise<boolean> => {
    setBusy({ id: record.id, action });
    setError('');
    setMessage('');
    let ok = false;
    try {
      const note = await fn();
      setMessage(note);
      await loadList();
      ok = true;
    } catch (err) {
      const message = marketErrorText(err);
      if (onError) onError(message);
      else setError(message);
    } finally {
      setBusy(null);
    }
    return ok;
  };

  /** Enable or disable one plugin, reporting the state the server settled on. */
  const toggle = (record: InstalledSummary) => {
    const action = record.enabled ? 'disable' : 'enable';
    return run(record, action, async () => {
      const res = await postMarket<{ state?: string }>(`/api/marketplace/${action}`, { id: record.id });
      return `${record.name} is now ${res.state ?? (record.enabled ? 'disabled' : 'enabled')}.`;
    });
  };

  /**
   * Share one plugin with paired desks, or stop sharing it.
   *
   * Sharing with no desk paired still succeeds and says so: the plugin is
   * shared before any peer exists, and the note points at where pairing
   * happens.
   */
  const toggleShare = (record: InstalledSummary) => {
    const sharing = !record.shared;
    return run(record, sharing ? 'share' : 'unshare', async () => {
      const res = await postMarket<{ paired?: number }>(
        `/api/marketplace/${sharing ? 'share' : 'unshare'}`, { id: record.id });
      if (!sharing) return `${record.name} is no longer shared.`;
      return res.paired
        ? `${record.name} is now shared with paired desks.`
        : `${record.name} is shared, but no desks are paired yet. Pair a desk under Peers.`;
    });
  };

  /**
   * Apply the staged update, then open the permission review when the new
   * version left one pending.
   *
   * The refreshed list is what decides that, so the sheet describes the
   * scopes the server staged.
   */
  const reviewUpdate = async (record: InstalledSummary) => {
    setBusy({ id: record.id, action: 'update' });
    setError('');
    setMessage('');
    try {
      const res = await postMarket<{ from: string; to: string; pendingConsent: boolean }>(
        '/api/marketplace/update', { id: record.id });
      setMessage(res.pendingConsent
        ? `Updated to ${res.to}; consent for the new scopes is still pending.`
        : `Updated ${record.name} to ${res.to}.`);
      const refreshed = await loadList();
      const updated = refreshed?.plugins.find((item) => item.id === record.id);
      if (updated?.pendingConsent) {
        setSheetError('');
        setConsentRecord(updated);
      }
    } catch (err) {
      setError(marketErrorText(err));
    } finally {
      setBusy(null);
    }
  };

  /**
   * Accept the staged update's new scopes, name the version now running and
   * close the sheet.
   *
   * A failure keeps the sheet open with the server's message.
   */
  const acceptConsent = async () => {
    if (!consentRecord) return;
    setBusy({ id: consentRecord.id, action: 'consent' });
    setSheetError('');
    try {
      const res = await postMarket<{ version: string }>('/api/marketplace/consent',
        { id: consentRecord.id, decision: 'accept' });
      setMessage(`${consentRecord.name} updated to ${res.version}.`);
      setConsentRecord(null);
      await loadList();
    } catch (err) {
      setSheetError(marketErrorText(err));
    } finally {
      setBusy(null);
    }
  };

  /**
   * Refuse the staged update's new scopes, leaving the installed version in
   * place.
   *
   * The note names the version the plugin stays on.
   */
  const declineConsent = async (record: InstalledSummary) => {
    setBusy({ id: record.id, action: 'decline' });
    setSheetError('');
    try {
      const res = await postMarket<{ version: string }>('/api/marketplace/consent',
        { id: record.id, decision: 'reject' });
      setMessage(`Update declined. ${record.name} stays on ${res.version}.`);
      setConsentRecord(null);
      await loadList();
    } catch (err) {
      setSheetError(marketErrorText(err));
    } finally {
      setBusy(null);
    }
  };

  /**
   * Run the action the open confirmation named, keeping the dialog up with
   * its button working until the server answers.
   *
   * The dialog closes only on success: a refusal stays in the sheet with the
   * server's message, so the reader does not lose the confirmation they
   * opened. Uninstall keeps the plugin's data folder; only a purge deletes it.
   */
  const doConfirm = async () => {
    if (!confirm) return;
    const { kind, record } = confirm;
    setConfirmError('');
    let ok: boolean;
    if (kind === 'rollback') {
      ok = await run(record, 'rollback', async () => {
        const res = await postMarket<{ from: string; to: string }>('/api/marketplace/rollback', { id: record.id });
        return `Rolled back ${record.name} from ${res.from} to ${res.to}.`;
      }, reportConfirmFailure);
    } else {
      ok = await run(record, 'uninstall', async () => {
        const res = await postMarket<{ undo?: UndoAnswer }>('/api/marketplace/uninstall', { id: record.id });
        return `${record.name} uninstalled. Its data folder was kept. ${(res.undo ?? record.undo.uninstall).sentence}`;
      }, reportConfirmFailure);
    }
    if (ok) setConfirm(null);
  };

  /**
   * Delete the plugin's data and install record, then close the dialog.
   *
   * The literal `delete-data:<id>` is sent as the confirmation token; a
   * refusal keeps the dialog open with the server's message. If the watchdog
   * released the reader and they left, a late refusal is announced on the
   * page instead, and a late success still refetches the list and says so.
   */
  const doPurge = async () => {
    if (!purgeRecord) return;
    setBusy({ id: purgeRecord.id, action: 'purge' });
    setPurgeError('');
    try {
      const res = await postMarket<{ undo?: UndoAnswer }>('/api/marketplace/purge-data',
        { id: purgeRecord.id, confirm: `delete-data:${purgeRecord.id}` });
      setMessage(`${purgeRecord.name} data purged. ${(res.undo ?? purgeRecord.undo.purge).sentence}`);
      setPurgeRecord(null);
      await loadList();
    } catch (err) {
      const text = marketErrorText(err);
      if (purgeOpenRef.current) setPurgeError(text);
      else announce(text);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mkt-page">
      <header className="mkt-page-head">
        <span className="mkt-eyebrow">Plugins</span>
        <h1>Installed plugins</h1>
        <p className="mkt-lede">
          Each plugin runs with only the scopes you approved. Pinned versions and digests are shown before an update.
        </p>
      </header>

      {error && <p className="mkt-error" role="alert">{error}</p>}
      {message && <p className="mkt-success" role="status">{message}</p>}

      {load.kind === 'loading' && (
        <div className="mkt-installed-skeleton" aria-busy="true">
          <p className="mkt-result-count" role="status">Reading installed plugins…</p>
          <ul className="mkt-installed" role="list" aria-hidden="true">
            {[0, 1].map((n) => (
              <li key={n}>
                <div className="mkt-installed-card mkt-installed-skel">
                  <span className="mkt-skel mkt-skel-title" />
                  <span className="mkt-skel" />
                  <span className="mkt-skel mkt-skel-short" />
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
      {load.kind === 'error' && (
        <div className="mkt-error-panel" role="alert">
          <h2>The installed list did not load</h2>
          <p>{load.message}</p>
          <Button tone="secondary" disabled={retrying}
                  pending={retryBusy} pendingLabel="Trying again…"
                  failed={load.kind === 'error' ? load.message : false}
                  onClick={() => { setRetrying(true); setAttempt((n) => n + 1); }}>
            Try again
          </Button>
        </div>
      )}
      {load.kind === 'ready' && load.data.plugins.length === 0 && (
        <EmptyState
          icon={ICON_SHEET}
          action={<MarketLink className="btn btn-secondary" to="/marketplace">Browse the marketplace</MarketLink>}
        >
          <span>Nothing is installed yet.</span>
          <span className="w-note mkt-empty-line">Plugins install from the marketplace, one at a time.</span>
        </EmptyState>
      )}
      {load.kind === 'ready' && load.data.plugins.length > 0 && (
        <ul className="mkt-installed" role="list">
          {load.data.plugins.map((record) => {
            const block = runBlocks[record.id];
            const cannotRun = block?.cannotRun === true;
            const policyBlocked = block?.policyBlocked === true;
            const blocked = cannotRun || policyBlocked;
            const anyBusy = busy !== null;
            const rowBusy = busy?.id === record.id;
            const instanceListing = instancesByPlugin[record.id];
            /** True while this record's exact action is past the 100 ms gate. */
            const pendingFor = (action: string) => (
              busyShown && busy !== null && busy.id === record.id && busy.action === action
            );
            return (
            <li key={record.id}>
              <article className="mkt-installed-card" aria-labelledby={`inst-${record.id}`}
                       aria-busy={rowBusy ? 'true' : undefined}>
                <div className="mkt-installed-head">
                  <div>
                    <h2 id={`inst-${record.id}`}>
                      <MarketLink to={`/marketplace/plugin/${encodeURIComponent(record.id)}`}>{record.name}</MarketLink>
                    </h2>
                    <p className="mkt-installed-meta">
                      <span className="mkt-mono">v{record.pinned.version}</span>
                      <span className="mkt-sep" aria-hidden="true">·</span>
                      <span className="mkt-mono" title={record.pinned.sha256}>sha256:{shortDigest(record.pinned.sha256)}</span>
                      <span className="mkt-sep" aria-hidden="true">·</span>
                      <StatusChip status={record.status.status} />
                      {record.madeBy === 'desk' && <><span className="mkt-sep" aria-hidden="true">·</span><span className="mkt-chip" title="The desk made this plugin by itself (spec 034)">Made by your desk</span></>}
                      {record.shared && <><span className="mkt-sep" aria-hidden="true">·</span><span className="mkt-chip">Shared</span></>}
                    </p>
                  </div>
                  <div className="mkt-installed-flags">
                    {blocked && <span className="mkt-chip" title={policyBlocked ? 'Permanently blocked on this desk' : 'Cannot run on this desk'}>{policyBlocked ? 'Permanently blocked' : 'Cannot run on this desk'}</span>}
                    <span className="mkt-chip" title={pilotHelp(record.pilot)}>Pilot: {pilotBudget(record.pilot)}</span>
                    <span className="w-note">Data {formatBytes(record.dataDirSize)}</span>
                    <span className="w-note">Validated {formatDate(record.status.checked_at)}</span>
                  </div>
                </div>

                {record.status.cause && !blocked && <p className="mkt-attention">{record.status.cause}</p>}
                {record.status.status === 'attention' && !record.status.cause && !blocked && (
                  <p className="w-note">The plugin's last check did not pass. Re-test shows what it finds.</p>
                )}

                {instanceErrors[record.id] && (
                  <p className="mkt-error" role="alert">{instanceErrors[record.id]}</p>
                )}
                {instanceListing && instanceListing.instances.length > 0 && (
                  <section className="mkt-panel" aria-label={`Instances of ${record.name}`}>
                    <h3>Instances</h3>
                    <div className="mkt-table-wrap">
                      <table className="rows">
                        <caption className="mkt-sr-only">Instances of {record.name}</caption>
                        <thead>
                          <tr>
                            <th scope="col">Instance</th>
                            <th scope="col">File</th>
                            <th scope="col">Status</th>
                            <th scope="col">Setup</th>
                          </tr>
                        </thead>
                        <tbody>
                          {instanceListing.instances.map((item) => (
                            <tr key={item.instanceId}>
                              <th scope="row">{item.name}</th>
                              <td className="mkt-mono">{instanceFileName(item)}</td>
                              <td>{item.confirmedAt ? 'Confirmed' : 'Needs setup'}</td>
                              <td>
                                <Button tone="secondary" disabled={anyBusy} onClick={() => {
                                  setError('');
                                  setSetupInstance({ listing: instanceListing, instance: item });
                                }}>
                                  Edit {item.name}
                                </Button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>
                )}

                {blocked && (
                  <>
                    <div className="mkt-attention">
                      <strong>Permanently blocked on this desk.</strong>{' '}
                      <span>Re-testing cannot change this.</span>
                      {cannotRun && <span>This desk cannot read web pages yet, so this plugin cannot run here.</span>}
                      {block?.reasons.map((reason) => <span key={reason}>{reason}</span>)}
                    </div>
                    <div className="mkt-actions">
                      <Button tone="danger" disabled={anyBusy}
                              onClick={() => { setConfirmError(''); setConfirm({ kind: 'uninstall', record }); }}>
                        Uninstall
                      </Button>
                      <Button tone="danger" disabled={anyBusy}
                              onClick={() => { setPurgeError(''); setPurgeRecord(record); }}>
                        Purge data
                      </Button>
                    </div>
                  </>
                )}

                {!blocked && (record.pendingConsent ? (
                  <div className="mkt-update-row">
                    <p>
                      <strong>Permission change needs review.</strong>{' '}
                      {record.update && record.update.widening.length > 0
                        ? `The staged version adds ${record.update.widening.length} scope${record.update.widening.length === 1 ? '' : 's'}.`
                        : record.update && record.update.dropping.length > 0
                          ? `The staged version drops ${record.update.dropping.length} scope${record.update.dropping.length === 1 ? '' : 's'}.`
                          : 'Open the review to see the staged scopes.'}
                    </p>
                    <div className="mkt-actions">
                      <Button tone="primary" disabled={anyBusy}
                              onClick={() => { setSheetError(''); setConsentRecord(record); }}>
                        Review update
                      </Button>
                      <Button tone="secondary" disabled={anyBusy}
                              pending={pendingFor('decline')} pendingLabel="Declining…"
                              failed={sheetError || error}
                              onClick={() => void declineConsent(record)}>
                        Decline
                      </Button>
                    </div>
                  </div>
                ) : record.update ? (
                  <div className="mkt-update-row">
                    <p>
                      <strong>Update available: v{record.update.version}.</strong>{' '}
                      {record.update.widening.length > 0
                        ? `It adds ${record.update.widening.length} permission scope${record.update.widening.length === 1 ? '' : 's'}.`
                        : 'It asks for no new permissions.'}
                    </p>
                    <Button tone="primary" disabled={anyBusy}
                            pending={pendingFor('update')} pendingLabel="Reviewing the update…"
                            failed={error}
                            onClick={() => void reviewUpdate(record)}>
                      Review and update
                    </Button>
                  </div>
                ) : record.enabled ? (
                  <p className="w-note">Up to date. No update is waiting.</p>
                ) : (
                  // A disabled plugin is not receiving updates, so the row
                  // never calls it up to date.
                  <p className="w-note">Updates pause while this plugin is disabled.</p>
                ))}

                {!blocked && (
                  <div className="mkt-actions mkt-installed-actions">
                    {record.configBacked && (
                      <MarketLink className="btn btn-secondary"
                                  to={`/marketplace/plugin/${encodeURIComponent(record.id)}/manage`}>
                        Configure
                      </MarketLink>
                    )}
                    <Button tone="secondary" disabled={anyBusy} onClick={() => void toggle(record)}
                            pending={pendingFor(record.enabled ? 'disable' : 'enable')}
                            pendingLabel={record.enabled ? 'Disabling…' : 'Enabling…'}
                            failed={error}>
                      {record.enabled ? 'Disable' : 'Enable'}
                    </Button>
                    <Button tone="secondary" disabled={anyBusy}
                            pending={pendingFor(record.shared ? 'unshare' : 'share')}
                            pendingLabel={record.shared ? 'Stopping sharing…' : 'Sharing…'}
                            failed={error}
                            onClick={() => void toggleShare(record)}>
                      {record.shared ? 'Stop sharing' : 'Share with peers'}
                    </Button>
                    {record.rollbackAvailable && (
                      <Button tone="secondary" disabled={anyBusy}
                              onClick={() => { setConfirmError(''); setConfirm({ kind: 'rollback', record }); }}>
                        Roll back
                      </Button>
                    )}
                    <Button tone="danger" disabled={anyBusy}
                            onClick={() => { setPurgeError(''); setPurgeRecord(record); }}>
                      Purge data
                    </Button>
                    <Button tone="danger" disabled={anyBusy}
                            onClick={() => { setConfirmError(''); setConfirm({ kind: 'uninstall', record }); }}>
                      Uninstall
                    </Button>
                  </div>
                )}
              </article>
            </li>
            );
          })}
        </ul>
      )}

      {load.kind !== 'loading' && (decks !== null || decksError) && (
        <section className="mkt-decks" aria-labelledby="mkt-decks-title">
          <h2 id="mkt-decks-title">Decks</h2>
          {decksError ? (
            <ErrorNote
              what="Your decks could not be read"
              why={decksError}
              next="Try again. The decks you already built stay on disk."
              details={decksError}
              onRetry={() => { setDecksError(''); setAttempt((n) => n + 1); }}
            />
          ) : decks && decks.length > 0 ? <DeckRows decks={decks} /> : (
            <EmptyState icon={ICON_SHEET}>
              <span>No decks yet.</span>
              <span className="w-note mkt-empty-line">Decks you build on the Agents page show here, newest first.</span>
            </EmptyState>
          )}
        </section>
      )}

      {setupInstance && (
        <InstanceSetupSheet
          title={`Edit ${setupInstance.instance.name}`}
          pluginName={setupInstance.listing.setupPluginName}
          setupPluginId={setupInstance.listing.setupPluginId}
          target={{ mode: 'edit', instance: setupInstance.instance }}
          onCancel={() => setSetupInstance(null)}
          onChanged={() => setInstanceAttempt((n) => n + 1)}
          onDone={(note) => {
            setSetupInstance(null);
            setMessage(note);
            setInstanceAttempt((n) => n + 1);
            void loadList();
          }}
        />
      )}

      <ConsentSheet
        open={consentRecord !== null}
        title={consentRecord ? `Review update for ${consentRecord.name}` : 'Review update'}
        intro="The staged version asks for the scopes below. Nothing runs with them until you accept."
        scopes={consentRecord?.update?.scopes ?? []}
        addedScopes={consentRecord?.update?.widening ?? []}
        removedScopes={consentRecord?.update?.dropping ?? []}
        canNever={canNeverFromScopes(consentRecord?.update?.scopes ?? [])}
        confirmLabel="Accept update"
        pendingLabel="Accepting…"
        busy={busy?.id === consentRecord?.id}
        error={sheetError}
        onCancel={() => { if (busy === null) setConsentRecord(null); }}
        onConfirm={() => void acceptConsent()}
      >
        {consentRecord && visibleScopes(consentRecord.update?.scopes ?? []).length === 0 && (
          <p className="mkt-empty-inline">The staged version declares no new data access.</p>
        )}
      </ConsentSheet>

      {purgeRecord && (
        <PurgeDialog record={purgeRecord} undo={purgeRecord.undo.purge}
                     busy={busy?.id === purgeRecord.id} error={purgeError}
                     onCancel={() => setPurgeRecord(null)} onConfirm={() => void doPurge()} />
      )}

      {confirm && (
        <div className="mkt-scrim" role="presentation">
          <div ref={confirmFocus.sheetRef} className="mkt-sheet mkt-sheet-small" role="dialog" aria-modal="true"
               aria-labelledby="mkt-confirm-title" aria-busy={busy !== null ? 'true' : undefined} tabIndex={-1}>
            <div className="mkt-sheet-head">
              <h2 id="mkt-confirm-title">
                {confirm.kind === 'rollback' ? `Roll back ${confirm.record.name}` : `Uninstall ${confirm.record.name}`}
              </h2>
            </div>
            <div className="mkt-sheet-body">
              <p>{confirm.kind === 'rollback'
                ? 'The previous installed version becomes active. The current version stays in history.'
                : `The plugin stops running. Its data folder is kept until you purge it. ${confirm.record.undo.uninstall.sentence}`}</p>
              {confirmStuck && <p className="mkt-attention" role="status">{BUSY_WATCHDOG_TEXT}</p>}
              {confirmError && <p className="mkt-error" role="alert">{confirmError}</p>}
            </div>
            <div className="mkt-sheet-foot">
              <button ref={confirmFocus.firstRef} type="button" className="btn btn-secondary"
                      disabled={busy !== null && !confirmStuck} onClick={() => setConfirm(null)}>
                Cancel
              </button>
              <Button tone={confirm.kind === 'rollback' ? 'secondary' : 'danger'} disabled={busy !== null}
                      pending={busyShown}
                      pendingLabel={confirm.kind === 'rollback' ? 'Rolling back…' : 'Uninstalling…'}
                      failed={confirmError}
                      onClick={() => void doConfirm()}>
                {confirm.kind === 'rollback' ? 'Roll back' : 'Uninstall'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
