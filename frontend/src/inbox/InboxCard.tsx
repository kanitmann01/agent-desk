// One inbox card and every action the server page offers: accept, dismiss,
// edit, snooze, more info, draft reply and the update-consent widening.
// Each action posts its existing endpoint as JSON and the page re-reads the
// document in place; a refusal keeps the typed words.
import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { postJson } from '../api';
import Button from '../components/Button';
import DismissReasonSelect, {
  DEFAULT_DISMISS_REASON,
  type DismissReasonCode,
} from '../components/DismissReason';
import {
  ageText, dismissedText, draftPreview, hasDraftEditor, hasDraftReply,
  instruction, isRecord, isSample, kindLabel, primaryAction, sourceHref,
  windowText,
} from './model';
import type { InboxCard, InboxNotice } from './types';

interface InboxCardProps {
  card: InboxCard;
  onChanged: (notice: InboxNotice) => void;
}

interface CardError {
  text: string;
  /** The refusal is the missing AI key, so the page offers its recovery. */
  needsKey?: boolean;
}

/** The server's own refusal sentence, never an invented one. */
function refusal(data: unknown): CardError {
  const body = isRecord(data) ? data : {};
  const code = typeof body.code === 'string' ? body.code : '';
  if (code === 'insight:model-off') {
    return {
      text: 'Drafting a reply needs your AI key. Add one in Settings, then try again.',
      needsKey: true,
    };
  }
  const error = typeof body.error === 'string' ? body.error : '';
  const message = typeof body.message === 'string' ? body.message : '';
  return { text: error || message || 'The action was refused; nothing changed.' };
}

/** The Sample tag, shared by the waiting card and the recovery shelf. */
function SampleTag({ card }: { card: InboxCard }) {
  return isSample(card) ? <span className="tag-sample">Sample</span> : null;
}

/** One waiting card: primary action, source link and the secondary forms. */
export default function InboxCardView({ card, onChanged }: InboxCardProps) {
  const [pending, setPending] = useState('');
  const [error, setError] = useState<CardError | null>(null);
  const [draft, setDraft] = useState(card.draft);
  // The last card.draft this editor adopted. A re-read after an action
  // (draft-reply stages its words in the card) resyncs the textarea only
  // while the user has not typed over the old value: a draft in flight is
  // never clobbered by the reload that follows it.
  const syncedDraft = useRef(card.draft);
  useEffect(() => {
    if (card.draft === syncedDraft.current) return;
    const previous = syncedDraft.current;
    syncedDraft.current = card.draft;
    setDraft((current) => (current === previous ? card.draft : current));
  }, [card.draft]);
  const [choice, setChoice] = useState('1h');
  const [dismissReason, setDismissReason] = useState<DismissReasonCode>(DEFAULT_DISMISS_REASON);
  const isRecommendation = isRecord(card.meta.recommendation);
  const [ask, setAsk] = useState('');
  const [forPlugin, setForPlugin] = useState(false);
  const field = useId();
  const primary = primaryAction(card);
  const expiredClass = card.expired ? ' amber' : '';

  async function act(
    key: string, url: string, body: Record<string, unknown>,
    success: (answer: Record<string, unknown>) => InboxNotice,
  ): Promise<void> {
    if (pending) return;
    setError(null);
    setPending(key);
    try {
      const result = await postJson(url, body);
      const answer = isRecord(result.data) ? result.data : {};
      if (!result.ok) {
        setError(refusal(result.data));
        return;
      }
      // A 200 that carries an error and no text is the composer's honest
      // "nothing was drafted", not a success.
      if (key === 'draft-reply' && !answer.text && answer.error) {
        setError(refusal(result.data));
        return;
      }
      onChanged(success(answer));
    } catch {
      setError({ text: 'The page could not reach its own server. Nothing changed; try again.' });
    } finally {
      setPending('');
    }
  }

  const accept = (event: FormEvent) => {
    event.preventDefault();
    void act('accept', `/inbox/cards/${card.id}/accept`, { for_plugin: forPlugin },
      () => ({ text: 'The card was accepted.', kind: 'status' }));
  };
  const dismiss = (event: FormEvent) => {
    event.preventDefault();
    void act('dismiss', `/inbox/cards/${card.id}/dismiss`,
      isRecommendation ? { reason: dismissReason } : {},
      () => ({
        text: 'The card moved to Dismissed at the bottom of the inbox. '
          + 'Restore it there for 30 days.',
        kind: 'status',
      }));
  };
  const saveDraft = (event: FormEvent) => {
    event.preventDefault();
    void act('edit', `/inbox/cards/${card.id}/edit`, { draft },
      () => ({ text: 'The draft is saved.', kind: 'status' }));
  };
  const snooze = (event: FormEvent) => {
    event.preventDefault();
    void act('snooze', `/inbox/cards/${card.id}/snooze`, { choice },
      () => ({ text: 'The card is snoozed.', kind: 'status' }));
  };
  const moreInfo = (event: FormEvent) => {
    event.preventDefault();
    void act('more-info', `/inbox/cards/${card.id}/more-info`, { instruction: ask },
      () => ({
        text: 'The card now asks for more info; your instruction is on the card.',
        kind: 'status',
      }));
  };
  const draftReply = (event: FormEvent) => {
    event.preventDefault();
    void act('draft-reply', `/inbox/cards/${card.id}/draft-reply`, {},
      (answer) => {
        const source = typeof answer.source === 'string' ? answer.source : 'none';
        return answer.staged === true
          ? {
            text: `Drafted by the ${source}; the reply is in the card's draft, ready to edit.`,
            kind: 'status',
          }
          : {
            text: `Drafted by the ${source}; the card's own draft was kept.`,
            kind: 'status',
          };
      });
  };

  const preview = draftPreview(card);
  const asked = instruction(card);
  return (
    <article
      className={`widget${expiredClass}`}
      id={`card-${card.id}`}
      data-freshness-status={card.expired ? 'attention' : 'fresh'}
    >
      <div className="w-head">
        <span className="origin-line nowrap">{kindLabel(card)}</span>
        <SampleTag card={card} />
        <span className="stamp">
          <span className={`dot${card.expired ? ' amber' : ''}`} aria-hidden="true" />
          <time dateTime={card.createdIso}>{ageText(card)}</time>
        </span>
      </div>
      <h3>{card.title}</h3>
      {card.body ? <p>{card.body}</p> : null}
      {preview ? <pre className="draft-preview">{preview}</pre> : null}
      {asked
        ? (
          <p className="card-instruction">
            <span className="empty">Asked for more info:</span> {asked}
          </p>
        )
        : null}
      <p className="origin-why">{card.origin} {windowText(card)}</p>
      <div className="cardrow card-primary">
        {primary
          ? <a className="btn btn-primary" href={primary.href}>{primary.label}</a>
          : (
            <form onSubmit={accept}>
              <Button
                tone="primary"
                type="submit"
                pending={pending === 'accept'}
                pendingLabel="Accepting..."
                failed={error?.text ?? false}
              >
                {card.actionLabel || 'Accept'}
              </Button>
            </form>
          )}
      </div>
      <a className="card-source" href={sourceHref(card)}>Open source</a>
      {error
        ? (
          <div className="inbox-error" role="alert">
            <p>{error.text}</p>
            {error.needsKey ? <a href="/settings#ai">Add your AI key</a> : null}
          </div>
        )
        : null}
      <details className="card-secondary">
        <summary>More actions</summary>
        <div className="cardrow cardforms">
          <form onSubmit={dismiss}>
            {isRecommendation
              ? (
                <DismissReasonSelect
                  value={dismissReason}
                  onChange={setDismissReason}
                  disabled={pending !== ''}
                />
              )
              : null}
            <Button
              type="submit"
              pending={pending === 'dismiss'}
              pendingLabel="Dismissing..."
              failed={error?.text ?? false}
            >
              Dismiss
            </Button>
          </form>
          <form className="cardform" onSubmit={snooze}>
            <label className="empty" htmlFor={`snooze-${card.id}-${field}`}>Snooze</label>
            <select
              id={`snooze-${card.id}-${field}`}
              name="choice"
              value={choice}
              onChange={(event) => setChoice(event.target.value)}
            >
              <option value="1h">One hour</option>
              <option value="tomorrow">Tomorrow morning</option>
            </select>
            <Button
              type="submit"
              pending={pending === 'snooze'}
              pendingLabel="Snoozing..."
              failed={error?.text ?? false}
            >
              Snooze
            </Button>
          </form>
          <form className="cardform" onSubmit={moreInfo}>
            <label className="empty" htmlFor={`info-${card.id}-${field}`}>Clarify</label>
            <input
              id={`info-${card.id}-${field}`}
              type="text"
              name="instruction"
              placeholder="What should the agent clarify?"
              required
              value={ask}
              onChange={(event) => setAsk(event.target.value)}
            />
            <Button
              type="submit"
              pending={pending === 'more-info'}
              pendingLabel="Asking..."
              failed={error?.text ?? false}
            >
              Ask for more info
            </Button>
          </form>
          {hasDraftReply(card)
            ? (
              <form className="cardform" onSubmit={draftReply}>
                <Button
                  type="submit"
                  pending={pending === 'draft-reply'}
                  pendingLabel="Drafting..."
                  failed={error?.text ?? false}
                >
                  Draft a reply
                </Button>
              </form>
            )
            : null}
          {hasDraftEditor(card)
            ? (
              <form className="cardform" onSubmit={saveDraft}>
                <label className="empty" htmlFor={`draft-${card.id}-${field}`}>Draft</label>
                <textarea
                  id={`draft-${card.id}-${field}`}
                  name="draft"
                  rows={2}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                />
                <Button
                  type="submit"
                  pending={pending === 'edit'}
                  pendingLabel="Saving..."
                  failed={error?.text ?? false}
                >
                  Save draft
                </Button>
              </form>
            )
            : null}
          {card.kind === 'update_consent'
            ? (
              <form className="cardform cardform-wide" onSubmit={accept}>
                <label className="empty field-inline">
                  <input
                    type="checkbox"
                    checked={forPlugin}
                    onChange={(event) => setForPlugin(event.target.checked)}
                  />
                  Also allow this exact widening for this plugin
                </label>
                <Button
                  type="submit"
                  pending={pending === 'accept'}
                  pendingLabel="Accepting..."
                  failed={error?.text ?? false}
                >
                  Allow and accept
                </Button>
              </form>
            )
            : null}
        </div>
      </details>
    </article>
  );
}

/** One dismissed card's recovery row. */
export function DismissedRow({ card, onChanged }: InboxCardProps) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  async function restore() {
    if (pending) return;
    setError('');
    setPending(true);
    try {
      const result = await postJson(`/inbox/dismissed/${card.id}/restore`, {});
      if (!result.ok) {
        const body = isRecord(result.data) ? result.data : {};
        setError(typeof body.error === 'string' ? body.error : 'That card could not be restored.');
        return;
      }
      onChanged({ text: 'The card is back in the waiting list.', kind: 'status' });
    } catch {
      setError('The page could not reach its own server. Nothing changed; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="ask">
      <b>{card.title}</b>
      <SampleTag card={card} />
      <span className="empty">{dismissedText(card)}</span>
      <form onSubmit={(event) => { event.preventDefault(); void restore(); }}>
        <Button
          type="submit"
          className="btn-start"
          pending={pending}
          pendingLabel="Restoring..."
          failed={error}
        >
          Restore
        </Button>
      </form>
      {error ? <p className="inbox-error" role="alert">{error}</p> : null}
    </div>
  );
}
