// Memory (036-1): what the desk holds and how to forget it, plus what
// it learned about you. Forgetting asks once, in place; removing a
// learned line posts the existing route and drops the row in place.
import { useState } from 'react';
import { postJson } from '../../api';
import Button from '../../components/Button';
import Notice from '../../components/Notice';
import SectionCard from '../../components/SectionCard';
import type { LearnedDocument } from '../types';
import { AGENT_NAME } from '../../face/name';
import type { SectionProps } from './YourAI';

/** The learned topics and lines as one row list with provenance. */
function learnedRows(learned: LearnedDocument | null) {
  const rows: Array<
    | { kind: 'topic'; topic: string; provenance: string }
    | { kind: 'entry'; id: string; text: string; provenance: string }
  > = [];
  for (const topic of learned?.focusTopics ?? []) {
    const asks = topic.learnedFrom?.asks;
    rows.push({
      kind: 'topic',
      topic: topic.topic,
      provenance: typeof asks === 'number' ? `Learned from ${asks} asks` : 'Learned',
    });
  }
  for (const entry of learned?.entries ?? []) {
    const when = typeof entry.ts === 'number'
      ? new Date(entry.ts * 1000).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
      : 'activity';
    rows.push({ kind: 'entry', id: entry.id, text: entry.text, provenance: `Learned from activity on ${when}` });
  }
  return rows;
}

/** The memory card: what the desk holds and the in-place forget-everything ask. */
function MemoryCard() {
  const [pending, setPending] = useState(false);
  const [confirming, setConfirming] = useState(false);
  // The server's undo answer for this deletion, shown before and after.
  const [undoSentence, setUndoSentence] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

/** Ask the memory store to forget everything; the first answer may ask for confirmation. */
  async function forget(confirmed: boolean) {
    setPending(true);
    setError('');
    try {
      const result = await postJson('/memory/forget-all', confirmed ? { confirm: 'yes' } : {});
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'Nothing was forgotten. Try again.');
        return;
      }
      const data = result.data as {
        confirm?: boolean; status?: string; forgot?: number;
        undo?: { sentence?: string };
      };
      if (data.confirm) {
        setUndoSentence(data.undo?.sentence ?? '');
        setConfirming(true);
        return;
      }
      setConfirming(false);
      const answer = data.undo?.sentence ?? '';
      setNotice(data.status === 'ok' && data.forgot
        ? `Forgot ${data.forgot} ${data.forgot === 1 ? 'fact' : 'facts'}.${answer ? ` ${answer}` : ''}`
        : 'Nothing was left to forget.');
    } catch {
      setError('The desk could not be reached just now. Nothing was forgotten; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <SectionCard id="memory-settings" title="Memory" stamp="ON THIS COMPUTER">
      <p>{AGENT_NAME} remembers facts about you and your work, such as who owns a
        renewal or when a deadline falls, and uses them when you ask a question.
        It learns as you work: from what you tell the Assistant and from what you
        ask in Research, while the learning controls in Advanced are on. Everything
        it holds is on the Memory page with where it came from, and you can edit or
        forget any of it.</p>
      <p className="empty">With Learn automatically on, a fact is saved as soon as the
        desk notices it. Off, it waits for you in the inbox.</p>
      <div className="settings-links">
        <a className="btn btn-secondary" href="/memory">Open the Memory page</a>
      </div>
      {confirming
        ? (
          <div className="alert" role="alert">
            <p>Forget everything on this computer? {undoSentence} The desk asks
              once because there is no Undo for it.</p>
            <div className="cardrow">
              <Button tone="danger" pending={pending} failed={Boolean(error)} pendingLabel="Forgetting everything..." onClick={() => void forget(true)}>
                Forget everything
              </Button>
              <Button tone="secondary" onClick={() => setConfirming(false)}>Keep it</Button>
            </div>
          </div>
        )
        : (
          <div className="cardrow">
            <Button tone="secondary" pending={pending} failed={Boolean(error)} pendingLabel="Asking the memory store..." onClick={() => void forget(false)}>
              Forget everything
            </Button>
          </div>
        )}
      <Notice kind="alert" text={error} />
      <Notice kind="status" text={notice} />
      <p className="empty">Forgetting cannot be undone, so the desk asks you to confirm
        first.</p>
    </SectionCard>
  );
}

/** What the desk learned about you, one removable row per topic and line. */
function LearnedCard({ doc, patch }: SectionProps) {
  const [pendingId, setPendingId] = useState('');
  const [error, setError] = useState('');
  const rows = learnedRows(doc.learned);

/** Remove one learned topic or line through the existing route and drop the row. */
  async function remove(row: (typeof rows)[number]) {
    setPendingId(row.kind === 'topic' ? row.topic : row.id);
    setError('');
    const body = row.kind === 'topic' ? { topic: row.topic } : { id: row.id };
    try {
      const result = await postJson('/api/profile/learned/remove', body);
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The line is still here. Try again.');
        return;
      }
      const learned = doc.learned ?? {};
      patch({
        learned: {
          ...learned,
          focusTopics: (learned.focusTopics ?? []).filter((topic) => topic.topic !== (row.kind === 'topic' ? row.topic : '')),
          entries: (learned.entries ?? []).filter((entry) => entry.id !== (row.kind === 'entry' ? row.id : '')),
        },
      });
    } catch {
      setError('The desk could not be reached just now. The line is still here; try again.');
    } finally {
      setPendingId('');
    }
  }

  return (
    <SectionCard id="learned" title="What the desk learned about you" stamp={`${rows.length} LEARNED`}>
      <p>The desk learns only from what you ask it: a topic shows up here when
        several of your questions named the same thing, and a line only when a
        review of your recent asks cites them. Each line lists where it came
        from, and removing one keeps it from coming back.</p>
      {rows.length
        ? rows.map((row) => (
          <div className="setting-row" key={row.kind === 'topic' ? row.topic : row.id}>
            <span>{row.kind === 'topic' ? row.topic : row.text}{' '}
              <span className="empty">{row.provenance}</span>
            </span>
            <Button
              tone="secondary"
              pending={pendingId === (row.kind === 'topic' ? row.topic : row.id)}
              failed={Boolean(error)}
              pendingLabel="Removing..."
              onClick={() => void remove(row)}
            >
              Remove
            </Button>
          </div>
        ))
        : <p className="empty">Nothing learned yet. The desk learns from
          what you ask it; nothing here is guessed.</p>}
      <Notice kind="alert" text={error} />
    </SectionCard>
  );
}

/** The Memory section: the memory card and the learned card. */
export default function MemorySection(props: SectionProps) {
  return (
    <div className="settings-section" data-settings-section="memory" id="memory">
      <p className="settings-section-title">Memory</p>
      <MemoryCard />
      <LearnedCard {...props} />
    </div>
  );
}
