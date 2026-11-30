import { Fragment, useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { postJson } from '../api';
import { useFaceWait } from '../face/useFaceWait';
import { AGENT_INITIALS, AGENT_NAME } from '../face/name';
import ErrorNote from '../components/ErrorNote';
import type { AssistantTurn, SourceFact } from './types';

export const STARTER_PROMPTS = [
  'What changed in my numbers, and what should I do about it?',
  'Summarize the most important thing on my desk right now.',
  'Help me think through a decision I am working on.',
];

interface ConversationProps {
  title: string;
  chatId: number | null;
  turns: AssistantTurn[];
  sending: boolean;
  aiConnected: boolean;
  disabled: boolean;
  error: { message: string; retryText: string } | null;
  drawerOpen: boolean;
  onToggleDrawer: () => void;
  onRetry: () => void;
  onStarter: (text: string) => void;
}

/** Render only inline code spans; all other text stays plain and escaped by React. */
function inlineCode(text: string): ReactNode[] {
  return text.split(/(`[^`\n]+`)/g).map((part, index) =>
    part.startsWith('`') && part.endsWith('`')
      ? <code key={index}>{part.slice(1, -1)}</code>
      : <span key={index}>{part}</span>);
}

/** Plain text with paragraphs, preserved newlines, inline code and fenced code. */
function MessageText({ text }: { text: string }) {
  const paragraphs = text.split(/\n\s*\n/);
  return (
    <div className="assistant-message-text">
      {paragraphs.map((paragraph, index) => {
        if (paragraph.startsWith('```') && paragraph.endsWith('```')) {
          return <pre key={index}><code>{paragraph.slice(3, -3).replace(/^\w+\n/, '')}</code></pre>;
        }
        return <p key={index}>{inlineCode(paragraph)}</p>;
      })}
    </div>
  );
}

const FACT_PREFIX = 'Remembered: ';

/** The fact a remembered source names, matched by its exact line. */
function factForSource(source: string, facts: SourceFact[] | undefined): SourceFact | undefined {
  return (facts ?? []).find((fact) => source === `${FACT_PREFIX}${fact.text}`);
}

/**
 * One remembered fact under the reply, with Correct and Forget.
 *
 * Both actions reuse the memory page's own routes: Correct rewrites the
 * text through the edit route, Forget removes it through the delete
 * route. Nothing here adds a store or a page.
 */
function FactSource({ fact }: { fact: SourceFact }) {
  const fieldId = useId();
  const [text, setText] = useState(fact.text);
  const [shown, setShown] = useState(`${FACT_PREFIX}${fact.text}`);
  const [editing, setEditing] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState('');
  const [gone, setGone] = useState(false);

  /** Save the corrected words through the memory edit route. */
  async function correct() {
    const next = text.trim();
    if (!next || pending) return;
    setPending(true);
    setError('');
    try {
      const result = await postJson(`/memory/${fact.id}/edit`, { text: next });
      if (!result.ok) throw new Error('edit failed');
      setText(next);
      setShown(`${FACT_PREFIX}${next}`);
      setEditing(false);
      setDone('Fact corrected.');
    } catch {
      setError('The fact was not corrected. Its old words are unchanged.');
    } finally {
      setPending(false);
    }
  }

  /** Forget the fact through the memory delete route. */
  async function forget() {
    if (pending) return;
    setPending(true);
    setError('');
    try {
      const result = await postJson(`/memory/${fact.id}/delete`);
      if (!result.ok) throw new Error('delete failed');
      setGone(true);
      setDone('Fact forgotten.');
    } catch {
      setError('The fact was not forgotten. It is still saved.');
    } finally {
      setPending(false);
    }
  }

  if (gone) return done ? <span role="status">{done}</span> : null;
  return (
    <span className="assistant-fact">
      {editing ? (
        <span className="assistant-fact-edit">
          <label className="assistant-fact-label" htmlFor={fieldId}>Correct fact</label>
          <input
            id={fieldId}
            value={text}
            autoComplete="off"
            onChange={(event) => setText(event.target.value)}
          />
          <button
            type="button"
            className="assistant-copy"
            disabled={pending || !text.trim()}
            onClick={() => void correct()}
            aria-label="Save fact"
          >
            {pending ? 'Saving' : 'Save'}
          </button>
          <button
            type="button"
            className="assistant-copy"
            disabled={pending}
            onClick={() => { setEditing(false); setText(fact.text); }}
            aria-label="Cancel correction"
          >
            Cancel
          </button>
        </span>
      ) : (
        <>
          <span>{shown}</span>
          <button
            type="button"
            className="assistant-copy"
            onClick={() => setEditing(true)}
            aria-label={`Correct fact: ${text}`}
          >
            Correct
          </button>
          <button
            type="button"
            className="assistant-copy"
            disabled={pending}
            onClick={() => void forget()}
            aria-label={`Forget fact: ${text}`}
          >
            {pending ? 'Forgetting' : 'Forget'}
          </button>
        </>
      )}
      {done && <span className="assistant-fact-result" role="status">{done}</span>}
      {error && <span className="assistant-fact-error" role="alert">{error}</span>}
    </span>
  );
}

/** The titled conversation, message bubbles, copy controls, empty state and wait. */
export default function Conversation({
  title, chatId, turns, sending, aiConnected, disabled, error, drawerOpen, onToggleDrawer, onRetry, onStarter,
}: ConversationProps) {
  const bottom = useRef<HTMLDivElement>(null);
  const waitId = useId();
  useFaceWait(waitId, {
    active: sending,
    delayMs: 0,
    label: `${AGENT_NAME} is working`,
    mood: 'thinking',
    failed: Boolean(error),
  });
  const [copied, setCopied] = useState<number | null>(null);
  const [copyError, setCopyError] = useState(false);
  const newest = turns.length ? turns[turns.length - 1].ts : 0;

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'auto', block: 'end' });
  }, [chatId, title, newest, turns.length, sending]);

  /** Copy one assistant answer and report either success or an unavailable clipboard. */
  async function copy(text: string, index: number) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(index);
      setCopyError(false);
      window.setTimeout(() => setCopied(null), 1600);
    } catch {
      setCopyError(true);
    }
  }

  let assistantIndex = 0;
  return (
    <section className="assistant-conversation" aria-label="Conversation">
      <header className="assistant-conversation-head">
        <button type="button" className="btn btn-secondary assistant-chats-toggle" onClick={onToggleDrawer} aria-expanded={drawerOpen} aria-controls="assistant-sidebar">
          Chats
        </button>
        <h1>{title}</h1>
      </header>
      <div className="assistant-thread" role="log" aria-label="Messages" aria-live="polite" aria-busy={sending}>
        {!aiConnected && (
          <div className="assistant-connection assistant-recovery" role="status">
            <strong>No AI connection.</strong>
            <p>Choose a connection to let {AGENT_NAME} answer from your Dashboard and Memory.</p>
            <div className="assistant-recovery-actions">
              <a className="btn btn-primary btn-sm" href="/settings#ai">Choose a connection</a>
              <a className="btn btn-secondary btn-sm" href="/settings">Open Settings</a>
            </div>
          </div>
        )}
        {turns.length === 0 && !sending ? (
          <div className="assistant-empty">
            <span className="assistant-empty-mark" aria-hidden="true">{AGENT_INITIALS}</span>
            <h2>What would you like to understand?</h2>
            <p>Ask about your numbers, your day, or anything you pasted. Your connected widgets provide the context.</p>
            <div className="assistant-starters">
              {STARTER_PROMPTS.map((prompt) => (
                <button type="button" key={prompt} onClick={() => onStarter(prompt)} disabled={disabled} aria-label={`Use prompt: ${prompt}`}>
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="assistant-messages">
            {turns.map((turn, index) => {
              const user = turn.role === 'user';
              const copyIndex = user ? -1 : assistantIndex++;
              return (
                <article key={`${turn.ts}-${index}`} className={`assistant-message ${user ? 'is-user' : 'is-assistant'}${turn.streaming ? ' is-working' : ''}`} data-optimistic={turn.optimistic || undefined}>
                  {!user && turn.steps && turn.steps.length > 0 && (
                    <div className="assistant-steps" aria-label={`What ${AGENT_NAME} read`}>
                      {turn.steps.map((step, stepIndex) => (
                        <p className="phase-line" key={`${step}-${stepIndex}`}>
                          <span className="btn-busy-dot" aria-hidden="true" />
                          <span>{step}</span>
                        </p>
                      ))}
                    </div>
                  )}
                  {user || turn.text ? (
                    <div className="assistant-bubble"><MessageText text={turn.text} /></div>
                  ) : turn.stopped ? null : (
                    <div className="assistant-bubble" role="status" aria-label={`${AGENT_NAME} is working`}>
                      <span className="assistant-typing" aria-hidden="true"><i /><i /><i /></span>
                      <span>{AGENT_NAME} is working</span>
                    </div>
                  )}
                  {!user && !turn.streaming && turn.text && turn.used && turn.used.length > 0 ? <p className="assistant-used">Used: {turn.used.join('; ')}</p> : null}
                  {!user && !turn.streaming && turn.text && (
                    <button type="button" className="assistant-copy" onClick={() => void copy(turn.text, copyIndex)} aria-label={`Copy ${AGENT_NAME} message ${copyIndex + 1}`}>
                      {copied === copyIndex ? 'Copied' : 'Copy'}
                    </button>
                  )}
                  {!user && ((turn.sources?.length ?? 0) > 0 || (turn.sourceFacts?.length ?? 0) > 0) && (
                    <div className="assistant-sources">
                      <span className="assistant-sources-label">Sources</span>
                      {(turn.sources ?? []).map((source, index) => {
                        const fact = factForSource(source, turn.sourceFacts);
                        return (
                          <Fragment key={`${source}-${index}`}>
                            {index > 0 && <span aria-hidden="true">·</span>}
                            {fact ? <FactSource fact={fact} /> : <span>{source}</span>}
                          </Fragment>
                        );
                      })}
                      {(turn.sourceFacts ?? [])
                        .filter((fact) => !(turn.sources ?? []).some(
                          (source) => source === `${FACT_PREFIX}${fact.text}`))
                        .map((fact, index) => (
                          <Fragment key={`fact-${fact.id}`}>
                            {index > 0 && <span aria-hidden="true">·</span>}
                            <FactSource fact={fact} />
                          </Fragment>
                        ))}
                    </div>
                  )}
                  {!user && turn.stopped && <p className="assistant-stopped" role="status">Stopped.</p>}
                </article>
              );
            })}
            {error && (
              <ErrorNote
                what="The answer did not arrive"
                why={error.message}
                next={(
                  <>
                    Retry, or choose a connection if the key is the problem.{' '}
                    <a href="/settings#ai">Choose a connection</a>{' '}
                    <a href="/settings">Open Settings</a>
                  </>
                )}
                details={error.message}
                onRetry={onRetry}
              />
            )}
            {copyError && <p className="assistant-copy-error" role="status">Copy is unavailable in this browser.</p>}
            <div ref={bottom} />
          </div>
        )}
      </div>
    </section>
  );
}
