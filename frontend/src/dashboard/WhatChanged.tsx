// The What changed card (035-16): the desk's own recent changes, read
// from the action ledger the Activity page has always served, and the
// recent decks its presentation runs wrote (035-4), kept as output rows
// in the same block. Rows are time, action and why; an Undo button rides
// every change that can still be reversed, posting to the undo endpoint
// the audit page already uses, and the card re-reads the ledger so the
// screen shows only what the server holds. A finished deck row opens its
// file through the run download route; a running one is a placeholder
// the dashboard poll replaces when the deck lands. An empty card says so
// plainly instead of showing a blank box. Nothing here is named anything
// but the product's own words (the glossary rule).
import { useCallback, useEffect, useRef, useState } from 'react';
import { getJson, postJson } from '../api';
import type { DeckRun, LedgerEntry, PluginCard } from '../types';
import Button from '../components/Button';
import EmptyState from '../components/EmptyState';
import WidgetCard from '../components/WidgetCard';
import { clock } from './cells';
import { DeckRow } from './DeckRows';
import { drawableElements, DeltaBanner, ElementView, InsightBlocks, ManualValueForm, PressOffer } from './PluginCardView';

// The read the card makes: the same clamp the ledger API applies, small
// enough to stay a glance, big enough to cover a day of desk activity.
const WHAT_CHANGED_LIMIT = 10;

const UNDO_FAILED = 'That change could not be undone; the ledger says why. Try again.';
const UNREACHABLE = 'The card could not reach the desk; the list on screen is the last one it read.';

interface WhatChangedProps {
  /** Reload the dashboard payload, so the ledger count moves with an undo. */
  onRefetch: () => Promise<void>;
  /** A 401 means the session expired; hand it to the shell. */
  onExpired: () => void;
  /** The payload's ledger change count, shown in the card's stamp. */
  count?: number;
  /** The last seven days in one paste-ready line, from the payload. */
  week?: string;
  /** The payload's recent decks, newest first; a running deck has no file yet. */
  decks?: DeckRun[];
  /** The installed plugins' readings the home screen shows here: page-watch
   *  diffs and generic plugin outputs, filtered to visible, non-tracker
   *  cards by the caller. */
  outputs?: PluginCard[];
}

interface LedgerRead {
  entries?: LedgerEntry[];
}

/**
 * The Home What changed card: the recent ledger rows with their Undo
 * buttons, or the honest empty state when the desk has changed nothing.
 *
 * The card reads GET /api/ledger itself (the payload carries only the
 * count), so a poll refresh is not needed for an undo to land: the card
 * re-reads after one.
 */
export default function WhatChanged({ onRefetch, onExpired, count, week, decks = [], outputs = [] }: WhatChangedProps) {
  const [entries, setEntries] = useState<LedgerEntry[] | null>(null);
  const [note, setNote] = useState('');
  const [undoingId, setUndoingId] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const copyTimer = useRef<number | null>(null);

  useEffect(() => () => {
    if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
  }, []);

  /** Copy the week line, falling back to a temporary field when the
   *  clipboard API is unavailable. */
  async function copyWeek() {
    if (!week) return;
    let ok = false;
    try {
      await navigator.clipboard.writeText(week);
      ok = true;
    } catch {
      try {
        const field = document.createElement('textarea');
        field.value = week;
        field.setAttribute('readonly', '');
        field.style.position = 'fixed';
        field.style.left = '-9999px';
        document.body.append(field);
        field.select();
        ok = document.execCommand('copy');
        field.remove();
      } catch {
        ok = false;
      }
    }
    setCopied(ok);
    if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
    copyTimer.current = window.setTimeout(() => {
      setCopied(false);
      copyTimer.current = null;
    }, 2000);
  }

  const readLedger = useCallback(async (): Promise<LedgerEntry[] | null> => {
    try {
      const res = await getJson(`/api/ledger?limit=${WHAT_CHANGED_LIMIT}`);
      if (res.status === 401) {
        onExpired();
        return null;
      }
      const data = (res.data ?? {}) as LedgerRead;
      return Array.isArray(data.entries) ? data.entries : [];
    } catch {
      setNote(UNREACHABLE);
      return null;
    }
  }, [onExpired]);

  useEffect(() => {
    let alive = true;
    void (async () => {
      const read = await readLedger();
      if (alive && read !== null) setEntries(read);
    })();
    return () => {
      alive = false;
    };
  }, [readLedger]);

  /** Undo one change, then re-read the ledger so the list tells the truth. */
  async function undo(id: string) {
    setUndoingId(id);
    setNote('');
    let res;
    try {
      res = await postJson('/api/ledger/undo', { id });
    } catch {
      res = null;
    }
    setUndoingId(null);
    if (res !== null && res.status === 401) {
      onExpired();
      return;
    }
    if (res === null || !res.ok) {
      setNote(UNDO_FAILED);
      return;
    }
    const read = await readLedger();
    if (read !== null) setEntries(read);
    void onRefetch();
  }

  const rows = entries ?? [];
  const recent = rows.length + decks.length + outputs.length;
  const stampCount = (count ?? rows.length) + decks.length + outputs.length;

  return (
    <section className="brief brief-what-changed" aria-label="What changed">
      <WidgetCard
        title="What changed"
        span="span-12"
        stamp={recent > 0
          ? { fresh: true, text: `${stampCount} recent` }
          : { fresh: false, text: 'none yet' }}
        menuItems={[
          { label: 'Open Activity', href: '/settings/activity' },
          { label: 'Open Agents', href: '/agents' },
        ]}
        foot="Changes the desk makes on its own, the decks it builds and the plugin readings it took land here. Undo reverses one change; the undo itself is recorded."
      >
        {week ? (
          <div className="wc-week">
            <p className="wc-week-text">{week}</p>
            <Button
              tone="secondary"
              className="btn-sm wc-week-copy"
              onClick={() => void copyWeek()}
            >
              {copied ? 'Copied' : 'Copy the week'}
            </Button>
          </div>
        ) : null}
        {recent > 0 ? (
          <ul className="wc-list">
            {decks.map((deck) => <DeckRow key={`deck-${deck.id}`} deck={deck} />)}
            {outputs.map((card) => (
              <PluginOutputRow
                key={`output-${card.id}`}
                card={card}
                onRefetch={onRefetch}
                onExpired={onExpired}
              />
            ))}
            {rows.map((entry) => {
              const undone = Boolean(entry.undoneBy);
              return (
                <li className="wc-row" key={entry.id}>
                  <span className="wc-when mono">{clock(new Date(entry.ts * 1000))}</span>
                  <span className="wc-body">
                    <span className="wc-action">{entry.action}</span>
                    <span className="wc-why">{entry.why || entry.subject}</span>
                  </span>
                  {entry.undoable && !undone ? (
                    <Button
                      tone="secondary"
                      className="btn-sm wc-undo"
                      disabled={undoingId !== null}
                      pending={undoingId === entry.id}
                      pendingLabel="Undoing..."
                      quiet
                      aria-label={`Undo ${entry.action}`}
                      onClick={() => void undo(entry.id)}
                    >
                      Undo
                    </Button>
                  ) : (
                    <span className="wc-done">{undone ? 'Undone' : ''}</span>
                  )}
                </li>
              );
            })}
          </ul>
        ) : (
          <EmptyState icon={ICON_LEDGER}>
            <span>{entries === null ? 'Reading the ledger...' : 'Nothing has changed yet.'}</span>
            <span className="w-note">
              {entries === null
                ? 'The desk lists its recent changes here.'
                : 'When the desk changes something on its own, the change shows here.'}
            </span>
          </EmptyState>
        )}
        {note ? <p className="wc-note" role="status">{note}</p> : null}
      </WidgetCard>
    </section>
  );
}

/**
 * One plugin output as a row in What changed: its title, when it last read,
 * and its bound elements drawn by the manifest renderer. A card that is not
 * fresh keeps its honest cause instead of an old figure; a setup card says it
 * is not set up yet instead of claiming a reading is missing. The actions the
 * old tile carried - Re-test, the reading's press and a manual value form -
 * live in the row's own disclosure, so the row stays a glance until asked.
 */
function PluginOutputRow({ card, onRefetch, onExpired }: {
  card: PluginCard;
  onRefetch: () => Promise<void>;
  onExpired: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const fresh = card.freshness === 'fresh';
  const elements = fresh ? drawableElements(card.payload?.elements) : [];
  // The sitting's delta rides the payload whatever the card's state, and the
  // reading's other lines only render where the row can stand behind them,
  // the same split the generic tile made before its output moved here.
  const deltaBlock = card.payload?.insight?.blocks?.find((block) => block.kind === 'delta');
  const insight = fresh ? card.payload?.insight : undefined;
  const blocks = (insight?.blocks ?? []).filter((block) => block.kind !== 'delta');
  const when = card.checkedAt && Number.isFinite(new Date(card.checkedAt).getTime())
    ? clock(new Date(card.checkedAt))
    : '-';
  const setup = card.payload?.setup;
  // Each state gets its own honest sentence: a setup card is not missing a
  // reading, a non-fresh one names its cause when the server gave one, and a
  // fresh card with nothing to draw simply has no reading yet.
  const state = fresh ? '' : setup
    ? 'Installed, not set up yet. Finish setting it up to start reading.'
    : card.cause || 'The source has no reading right now. Re-test it when it is back.';
  const hasActions = Boolean(!fresh || card.manualMetric || insight?.press);

  /** Ask the server to run the source again, then refresh the dashboard. */
  async function retest() {
    setBusy(true);
    setNote('');
    let res;
    try {
      res = await postJson('/api/marketplace/retest', { id: card.id });
    } catch {
      setBusy(false);
      setNote('The dashboard could not reach its own server; the re-test did not run. Try again.');
      return;
    }
    if (res.status === 401) {
      setBusy(false);
      onExpired();
      return;
    }
    if (!res.ok) {
      setBusy(false);
      setNote('The re-test did not run; try again in a moment.');
      return;
    }
    await onRefetch();
    setBusy(false);
  }

  return (
    <li className="wc-row wc-output" data-plugin-id={card.id}>
      <span className="wc-when mono">{when}</span>
      <div className="wc-body">
        <span className="wc-action">{card.title}</span>
        <DeltaBanner block={deltaBlock} />
        {state ? <span className="wc-why">{state}</span> : null}
        {setup ? (
          <a className="wc-why" href={`/marketplace/plugin/${encodeURIComponent(setup.pluginId)}`}>
            Finish setting it up
          </a>
        ) : null}
        {elements.map((element, index) => <ElementView key={index} element={element} />)}
        <InsightBlocks blocks={blocks} />
        {fresh && elements.length === 0 ? <span className="wc-why">No reading yet.</span> : null}
        {hasActions ? (
          <details className="wc-row-actions">
            <summary>Actions</summary>
            {!fresh ? (
              <Button
                tone="secondary"
                className="btn-sm"
                disabled={busy}
                pending={busy}
                pendingLabel="Re-testing..."
                quiet
                onClick={() => void retest()}
              >
                Re-test now
              </Button>
            ) : null}
            {note ? <p className="alert" role="alert">{note}</p> : null}
            {card.manualMetric ? (
              <ManualValueForm pluginId={card.manualMetric} onRefetch={onRefetch} onExpired={onExpired} />
            ) : null}
            {insight?.press ? (
              <PressOffer press={insight.press} onRefetch={onRefetch} onExpired={onExpired} />
            ) : null}
          </details>
        ) : null}
      </div>
    </li>
  );
}

const ICON_LEDGER = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M6 3.5h12a1.5 1.5 0 0 1 1.5 1.5v14A1.5 1.5 0 0 1 18 20.5H6A1.5 1.5 0 0 1 4.5 19V5A1.5 1.5 0 0 1 6 3.5Z" />
    <path d="M8 8h8M8 12h8M8 16h5" />
  </svg>
);
