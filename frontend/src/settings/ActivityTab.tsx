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

/** The address of the trail with one kind filter, search and show-all kept. */
function kindAddress(label: string | null, doc: ActivityDocument): string {
  const params = new URLSearchParams();
  if (label) params.set('kind', label);
  const q = (doc.query ?? '').trim();
  if (q) params.set('q', q);
  if (doc.showAll) params.set('show', 'all');
  const query = params.toString();
  return `/settings/activity${query ? `?${query}` : ''}`;
}

/** The plain sentence for an update's file diff, mirroring the server page. */
function diffText(diff: Record<string, unknown>): string {
  const parts: string[] = [];
  const columns: Array<[string, string, string]> = [
    ['changed', 'Changed', 'changedCount'],
    ['added', 'Added', 'addedCount'],
    ['removed', 'Removed', 'removedCount'],
  ];
  for (const [key, verb, countKey] of columns) {
    const names = Array.isArray(diff[key]) ? (diff[key] as unknown[]).map(String) : [];
    const raw = diff[countKey];
    const total = typeof raw === 'number' ? raw : names.length;
    if (total <= 0) continue;
    let text = names.length ? `${verb} ${names.join(', ')}` : verb;
    const hidden = total - names.length;
    if (hidden > 0) text += ` and ${hidden} more`;
    parts.push(text);
  }
  return parts.length ? `${parts.join('. ')}.` : 'No files changed.';
}

/** One row's recorded detail in plain words: its fields and its diff. */
function detailText(detail: Record<string, unknown> | undefined): string {
  if (!detail) return '';
  const parts: string[] = [];
  for (const [key, value] of Object.entries(detail)) {
    if (key === 'diff') continue;
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
      parts.push(`${key}: ${String(value)}`);
    }
  }
  const diff = detail.diff;
  if (diff && typeof diff === 'object' && !Array.isArray(diff)) {
    parts.push(diffText(diff as Record<string, unknown>));
  }
  return parts.join(' · ');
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

  const rows = ledger.map((entry) => {
    const detail = detailText(entry.detail);
    return [
      <span className="mono">{whenText(entry.ts)}</span>,
      <>
        {entry.why}<br />
        <span className="empty mono">{entry.subject} · {entry.action}</span>
        {detail ? <><br /><span className="empty">{detail}</span></> : null}
      </>,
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
    ];
  });

  return (
    <SectionCard id="changes" title="Changes the desk made by itself" stamp={stamp}>
      <p>Every change the desk made on its own is listed here, newest
        first, with the state it replaced so Undo can put it back.</p>
      {ledger.length
        ? <DataTable columns={['When', 'What changed', 'Undo']} rows={rows} scroll={false} />
        : <p className="empty">The desk hasn&apos;t changed anything by itself yet.</p>}
      <Notice kind="status" text={notice} />
      <Notice kind="alert" text={error} />
    </SectionCard>
  );
}

/** The trail's search box: a plain GET form that also works with no script. */
function SearchForm({ doc, navigate }: Pick<ActivityProps, 'doc' | 'navigate'>) {
  return (
    <form
      className="settings-search"
      method="get"
      action="/settings/activity"
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const q = String(data.get('q') ?? '').trim();
        navigate(kindAddress(doc.kind, { ...doc, query: q }));
      }}
    >
      {doc.kind ? <input type="hidden" name="kind" value={doc.kind} /> : null}
      <input
        type="search"
        name="q"
        defaultValue={doc.query ?? ''}
        placeholder="Search the trail"
        aria-label="Search the trail"
      />
      <button className="btn btn-secondary" type="submit">Search</button>
      {doc.query
        ? (
          <a
            className="btn btn-secondary"
            href={kindAddress(doc.kind, { ...doc, query: '' })}
            onClick={(event) => {
              event.preventDefault();
              navigate(kindAddress(doc.kind, { ...doc, query: '' }));
            }}
          >
            Clear
          </a>
        )
        : null}
    </form>
  );
}

/** The whole trail: search, kind chips with counts, the summary and the rows. */
function TrailCard({ doc, navigate }: ActivityProps) {
  const kind = doc.kind;
  const shown = kind ? doc.entries.filter((entry) => kindFor(entry.action) === kind) : doc.entries;
  const summaryParts = doc.kindChips
    .filter((chip) => !kind || chip.label === kind)
    .map((chip) => `${chip.count} ${chip.label.toLowerCase()}`);
  let summaryLine = kind ? `${shown.length} ${kind.toLowerCase()} entries` : `${shown.length} entries`;
  const query = (doc.query ?? '').trim();
  if (query) summaryLine += ` matching ${query}`;
  if (summaryParts.length) summaryLine += `: ${summaryParts.join(', ')}`;
  const failed = shown.filter((entry) => String(entry.status ?? 'ok') !== 'ok').length;
  if (failed) summaryLine += ` · ${failed} with a failure status`;

  const rows = shown.map((entry) => {
    const word = wordFor(entry.action);
    return [
      <span className="mono nowrap">{whenText(entry.ts)}</span>,
      kindFor(entry.action),
      <><b>{word}</b>{word !== entry.action ? <> <span className="empty mono">{entry.action}</span></> : null}</>,
      <>
        {String(entry.detail ?? '').slice(0, 200)}{entry.target && entry.target !== entry.action
          ? <> <span className="empty mono">{entry.target}</span></>
          : null}
        {entry.sent
          ? (
            <details className="sent-reveal">
              <summary>What was sent</summary>
              <div className="sent-copy">{entry.sent}</div>
            </details>
          )
          : null}
      </>,
      String(entry.status ?? 'ok') === 'ok'
        ? <span className="empty">ok</span>
        : <b>{String(entry.status ?? 'ok')}</b>,
    ];
  });

  return (
    <SectionCard id="trail" title="The trail" stamp={`${shown.length} ENTRIES`}>
      <SearchForm doc={doc} navigate={navigate} />
      <div className="settings-links">
        <a
          className={kind ? 'btn btn-secondary' : 'btn'}
          href={kindAddress(null, doc)}
          aria-current={kind ? undefined : 'page'}
          onClick={(event) => {
            event.preventDefault();
            navigate(kindAddress(null, doc));
          }}
        >
          All {doc.trailCount ?? doc.entries.length}
        </a>
        {doc.kindChips.map((chip) => (
          <a
            key={chip.label}
            className={chip.label === kind ? 'btn' : 'btn btn-secondary'}
            href={kindAddress(chip.label, doc)}
            aria-current={chip.label === kind ? 'page' : undefined}
            onClick={(event) => {
              event.preventDefault();
              navigate(kindAddress(chip.label, doc));
            }}
          >
            {chip.label} {chip.count}
          </a>
        ))}
      </div>
      <p className="empty">{summaryLine}</p>
      {doc.usage
        ? (
          <p className="empty">
            Last 7 days: {doc.usage.calls} model calls, {doc.usage.inputTokens} input
            {' '}tokens, {doc.usage.outputTokens} output tokens.
          </p>
        )
        : null}
      {doc.quietCount
        ? (
          <p className="empty">
            {doc.quietCount} quiet row{doc.quietCount === 1 ? '' : 's'} hidden: {doc.quietNote}.{' '}
            <a
              href="/settings/activity?show=all"
              onClick={(event) => {
                event.preventDefault();
                navigate('/settings/activity?show=all');
              }}
            >
              Show them
            </a>
          </p>
        )
        : null}
      {shown.length
        ? <DataTable columns={['When', 'Kind', 'Action', 'What', 'Status']} rows={rows} scroll={false} />
        : (query
          ? <p className="empty">Nothing matches {query}. Try fewer words.</p>
          : kind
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
        scroll={false}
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
