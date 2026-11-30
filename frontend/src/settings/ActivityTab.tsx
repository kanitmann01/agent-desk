// The Activity sub-tab (036-1): the desk's own changes with Undo, the
// full trail with its kind filter, and the questions, all in the same
// surface at /settings/activity. Undo posts the existing route and
// updates the row in place; a refusal is a failure notice and the rows
// stay as they are.
import { useState } from 'react';
import { postJson } from '../api';
import Button from '../components/Button';
import DataTable from '../components/DataTable';
import Notice from '../components/Notice';
import SectionCard from '../components/SectionCard';
import { kindFor, whenText, wordFor } from './vocabulary';
import type { ActivityDocument, LedgerRow } from './types';
import type { SettingsRoute } from './router';

interface ActivityProps {
  doc: ActivityDocument;
  route: SettingsRoute;
  /** Re-read the one activity document. */
  reload: () => void;
  /** Move inside the surface (history, no reload). */
  navigate: (to: string, replace?: boolean) => void;
}

/** The address of the trail with one kind filter (or without one). */
function kindAddress(label: string | null): string {
  return label ? `/settings/activity?kind=${encodeURIComponent(label)}` : '/settings/activity';
}

/** The desk's own changes, newest first, each undoable row with its Undo button. */
function ChangesCard({ doc, reload }: ActivityProps) {
  const [pendingId, setPendingId] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const ledger = doc.ledger ?? [];
  const undoable = ledger.filter((entry) => entry.undoable).length;
  const stamp = undoable ? `${undoable} UNDOABLE` : `${ledger.length} CHANGES`;

/** Undo one ledger entry through the existing route, then re-read the document. */
  async function undo(entry: LedgerRow) {
    setPendingId(entry.id);
    setNotice('');
    setError('');
    try {
      const result = await postJson('/api/ledger/undo', { id: entry.id });
      if (!result.ok) {
        setError((result.data as { error?: string }).error
          || 'The change was not undone. It is exactly as it was; try again.');
        return;
      }
      setNotice(`The change was undone. The trail records the undo itself, undoable like any change.`);
      reload();
    } catch {
      setError('The desk could not be reached just now. Nothing was changed; try again.');
    } finally {
      setPendingId('');
    }
  }

  const rows = ledger.map((entry) => [
    <span className="mono">{whenText(entry.ts)}</span>,
    <>{entry.why}<br /><span className="empty mono">{entry.subject} · {entry.action}</span></>,
    entry.undoable
      ? <Button
        tone="secondary"
        pending={pendingId === entry.id}
        failed={Boolean(error)}
        pendingLabel="Undoing..."
        onClick={() => void undo(entry)}
      >
        Undo
      </Button>
      : entry.undoneBy
        ? <>Undone{entry.undoneWhen ? ` ${whenText(entry.undoneWhen)}` : ''}</>
        : <span className="empty">-</span>,
  ]);

  return (
    <SectionCard id="changes" title="Changes the desk made by itself" stamp={stamp}>
      <p>Every change the desk made on its own is listed here, newest
        first, with the state it replaced so Undo can put it back.</p>
      {ledger.length
        ? <DataTable columns={['When', 'What changed', 'Undo']} rows={rows} />
        : <p className="empty">The desk hasn&apos;t changed anything by itself yet.</p>}
      <Notice kind="status" text={notice} />
      <Notice kind="alert" text={error} />
    </SectionCard>
  );
}

/** The whole trail: kind chips with counts, the summary line and the filtered rows. */
function TrailCard({ doc, navigate }: ActivityProps) {
  const kind = doc.kind;
  const shown = kind ? doc.entries.filter((entry) => kindFor(entry.action) === kind) : doc.entries;
  const summaryParts = doc.kindChips
    .filter((chip) => !kind || chip.label === kind)
    .map((chip) => `${chip.count} ${chip.label.toLowerCase()}`);
  let summaryLine = kind ? `${shown.length} ${kind.toLowerCase()} entries` : `${shown.length} entries`;
  if (summaryParts.length) summaryLine += `: ${summaryParts.join(', ')}`;
  const failed = shown.filter((entry) => String(entry.status ?? 'ok') !== 'ok').length;
  if (failed) summaryLine += ` · ${failed} with a failure status`;

  const rows = shown.map((entry) => {
    const word = wordFor(entry.action);
    return [
      <span className="mono nowrap">{whenText(entry.ts)}</span>,
      kindFor(entry.action),
      <><b>{word}</b>{word !== entry.action ? <> <span className="empty mono">{entry.action}</span></> : null}</>,
      <>{String(entry.detail ?? '').slice(0, 200)}{entry.target && entry.target !== entry.action
        ? <> <span className="empty mono">{entry.target}</span></>
        : null}</>,
      String(entry.status ?? 'ok') === 'ok'
        ? <span className="empty">ok</span>
        : <b>{String(entry.status ?? 'ok')}</b>,
    ];
  });

  return (
    <SectionCard id="trail" title="The trail" stamp={`${shown.length} ENTRIES`}>
      <div className="settings-links">
        <a
          className={kind ? 'btn btn-secondary' : 'btn'}
          href="/settings/activity"
          aria-current={kind ? undefined : 'page'}
          onClick={(event) => {
            event.preventDefault();
            navigate('/settings/activity');
          }}
        >
          All {doc.entries.length}
        </a>
        {doc.kindChips.map((chip) => (
          <a
            key={chip.label}
            className={chip.label === kind ? 'btn' : 'btn btn-secondary'}
            href={kindAddress(chip.label)}
            aria-current={chip.label === kind ? 'page' : undefined}
            onClick={(event) => {
              event.preventDefault();
              navigate(kindAddress(chip.label));
            }}
          >
            {chip.label} {chip.count}
          </a>
        ))}
      </div>
      <p className="empty">{summaryLine}</p>
      {shown.length
        ? <DataTable columns={['When', 'Kind', 'Action', 'What', 'Status']} rows={rows} />
        : (kind
          ? <p className="empty">Nothing of the {kind} kind yet.</p>
          : <p className="empty">Nothing recorded yet. Approve a card, read a
            workbook, install a plugin, change a setting or ask a question
            and it lands here, newest first.</p>)}
    </SectionCard>
  );
}

/** The questions typed into research and the assistant, newest first. */
function QuestionsCard({ doc }: ActivityProps) {
  const asks = [...doc.asks].reverse();
  return (
    <SectionCard id="questions" title="Questions you asked" stamp={`${doc.asks.length} ASKED`}>
      <p>The asks that flowed through research and the assistant. No
        keystrokes, no screen, and this list is yours.</p>
      <DataTable
        columns={['When', 'Kind', 'What you asked']}
        rows={asks.map((ask) => [
          <span className="mono">{whenText(ask.ts)}</span>,
          ask.kind,
          String(ask.text ?? '').slice(0, 200),
        ])}
        empty="Nothing asked yet. Research and assistant questions land here, for you to see."
      />
    </SectionCard>
  );
}

/** The Activity sub-tab: the bar with this page current, then its three cards. */
export default function ActivityTab(props: ActivityProps) {
  const { doc } = props;
  const filtered = Boolean(doc.kind);
  return (
    <>
      <h1>Activity</h1>
      <Notice kind="alert" text={doc.notice} />
      <nav className="settings-bar" data-settings-bar aria-label="Settings sections">
        <a href="/settings#ai">Your AI</a>
        <a href="/settings#tools">Your tools</a>
        <a href="/settings#memory">Memory</a>
        <a href="/settings#preferences">Preferences</a>
        <a href="/settings/activity" aria-current="page">Activity</a>
        <a href="/settings#advanced">Advanced</a>
      </nav>
      <p>Everything the desk recorded, newest first: inbox decisions, model
        calls, file reads, mail, plugin and registry changes, settings saves and
        peer traffic, plus the questions you typed. This is the screen behind the
        <a href="/audit/export.csv"> CSV export</a> Security reads; both show the
        same rows.</p>
      <div className="settings-stack">
        {!filtered ? <ChangesCard {...props} /> : null}
        <TrailCard {...props} />
        {!filtered ? <QuestionsCard {...props} /> : null}
      </div>
    </>
  );
}
