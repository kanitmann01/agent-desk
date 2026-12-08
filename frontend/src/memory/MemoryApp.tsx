// The Memory surface in the SPA (037-4, issue #602): the explanation that
// leads the page, the memory loop (capture, review, knowledge, removal) and
// the maintenance disclosure, all on one screen. The server page stays the
// no-bundle answer; this file is what the shell mounts when the build exists.
//
// One read of GET /memory (Accept: application/json) carries the loop's page
// state, and the loop itself reads /api/memory/loop and writes through the
// existing routes. Maintenance tools that live on their own server-rendered
// pages (the graph, encryption, cleanup) stay plain links; the recall check
// and the embeddings backfill answer in place.
import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { getJson, postJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE } from '../api';
import Button from '../components/Button';
import { AGENT_NAME } from '../face/name';
import Shell from '../shell/Shell';
import MemoryLoop from './loop/MemoryLoop';
import type { LoopState } from './loop/types';
import './memory-graph.css';
import './loop/memory-loop.css';

/** The page state GET /memory adds around the loop payload (037-3, #601). */
export interface MemoryDocument extends LoopState {
  encryption: { sealed: boolean; counts: Record<string, number> | null };
  embeddings: { embedded: number; remaining: number };
  confirmForgetAll: boolean;
  explanation: string;
}

interface RecallRow {
  score: number;
  fact: { id: number; text: string; source: string; createdTs: number };
}

/** True for the one address this surface owns; the memory subpages stay server pages. */
export function isMemoryPath(pathname: string): boolean {
  return pathname === '/memory';
}

/** The tab title in the server pages' own "<Page>, <Product>" format. */
function useMemoryTitle(): void {
  useEffect(() => {
    const previous = document.title;
    document.title = `Memory, ${AGENT_NAME}`;
    return () => {
      document.title = previous;
    };
  }, []);
}

/** One maintenance row: a title, a line of plain words and a control. */
function MaintRow({ title, line, children }: {
  title: string;
  line: string;
  children: ReactNode;
}) {
  return (
    <div className="ml-maint-row">
      <div className="ml-maint-copy">
        <b>{title}</b>
        <p>{line}</p>
      </div>
      <div className="ml-maint-act">{children}</div>
    </div>
  );
}

/**
 * The Maintenance disclosure: the graph, the recall check, finding facts by
 * meaning, encryption and the cleanup. The three tools with their own pages
 * are plain links to the server pages; recall and backfill answer here.
 */
function Maintenance({ doc, onChanged }: { doc: MemoryDocument; onChanged: () => void }) {
  const [query, setQuery] = useState('');
  const [recall, setRecall] = useState<RecallRow[] | null>(null);
  const [recallNote, setRecallNote] = useState('');
  const [recallBusy, setRecallBusy] = useState(false);
  const [backfillNote, setBackfillNote] = useState('');
  const [backfillBusy, setBackfillBusy] = useState(false);

  const checkRecall = useCallback(async (event: FormEvent) => {
    event.preventDefault();
    if (!query.trim() || recallBusy) return;
    setRecallBusy(true);
    setRecallNote('');
    try {
      const result = await postJson('/memory/recall', { query: query.trim() });
      if (!result.ok) {
        setRecall(null);
        setRecallNote((result.data as { error?: string }).error
          ?? 'That could not be checked.');
        return;
      }
      const rows = (result.data as { results?: RecallRow[] }).results ?? [];
      setRecall(rows);
      setRecallNote(rows.length
        ? 'Here is what the assistant would recall, best match first.'
        : 'Nothing recalled: no fact shares a word with that question.');
    } catch {
      setRecall(null);
      setRecallNote('The page could not reach its own server; nothing was checked.');
    } finally {
      setRecallBusy(false);
    }
  }, [query, recallBusy]);

  const prepareEmbeddings = useCallback(async () => {
    if (backfillBusy) return;
    setBackfillBusy(true);
    setBackfillNote('');
    try {
      const result = await postJson('/memory/embeddings/backfill', {});
      const data = result.data as {
        status?: string; embedded?: number; remaining?: number; cause?: string | null; error?: string;
      };
      if (!result.ok) {
        setBackfillNote(data.error ?? 'The rest of the facts could not be prepared.');
        return;
      }
      setBackfillNote(data.cause
        ? `Stopped early: ${data.cause} ${data.embedded ?? 0} embedded, ${data.remaining ?? 0} remaining.`
        : `Prepared ${data.embedded ?? 0}; ${data.remaining ?? 0} remaining.`);
      onChanged();
    } catch {
      setBackfillNote('The page could not reach its own server; nothing changed.');
    } finally {
      setBackfillBusy(false);
    }
  }, [backfillBusy, onChanged]);

  const total = doc.embeddings.embedded + doc.embeddings.remaining;
  return (
    <details className="ml-maint" id="memory-maintenance">
      <summary>
        <span className="ml-maint-title">Maintenance</span>
        <span className="ml-maint-sub">Graph, recall check, search by meaning, encryption, cleanup</span>
        <span className="ml-maint-chip">{doc.encryption.sealed ? 'Encrypted' : 'Not encrypted'}</span>
      </summary>
      <div className="ml-maint-body">
        <MaintRow
          title="See the graph"
          line="Every fact, where it came from and what it links to, as one picture."
        >
          <a className="btn btn-secondary" href="/memory/graph">Open</a>
        </MaintRow>
        <MaintRow
          title="Check what the assistant would recall"
          line="Type a question to see which saved facts the assistant would read when answering it."
        >
          <form className="ml-maint-form" onSubmit={(event) => void checkRecall(event)}>
            <label className="sr-only" htmlFor="recall-query">Recall preview</label>
            <input
              id="recall-query"
              type="text"
              name="query"
              value={query}
              placeholder="e.g. Who owns the Acme renewal?"
              onChange={(event) => setQuery(event.target.value)}
            />
            <button className="btn btn-secondary" type="submit" disabled={recallBusy}>
              {recallBusy ? 'Checking...' : 'Check'}
            </button>
          </form>
        </MaintRow>
        {(recallNote || recall) && (
          <div className="ml-maint-result" id="recall-result" role="status">
            <p>{recallNote}</p>
            {recall && recall.length > 0 && (
              <ol>
                {recall.map((row) => (
                  <li key={row.fact.id}>
                    {row.fact.text}{' '}
                    <span className="mono">score {row.score.toFixed(3)}</span>
                  </li>
                ))}
              </ol>
            )}
          </div>
        )}
        <MaintRow
          title="Find facts by meaning"
          line={`Lets recall match facts that say the same thing in different words. ${doc.embeddings.embedded} of ${total} ${total === 1 ? 'fact' : 'facts'} ready.`}
        >
          {doc.embeddings.remaining ? (
            <button
              className="btn btn-secondary"
              type="button"
              disabled={backfillBusy}
              onClick={() => void prepareEmbeddings()}
            >
              {backfillBusy ? 'Preparing...' : 'Prepare the rest'}
            </button>
          ) : (
            <span className="ml-maint-done">Up to date</span>
          )}
        </MaintRow>
        {backfillNote && (
          <div className="ml-maint-result" role="status">
            <p>{backfillNote}</p>
          </div>
        )}
        {doc.encryption.sealed ? (
          <MaintRow
            title="Encrypted on this computer"
            line="Memory is already encrypted at rest: the database is unreadable without the key file memory.key on this computer."
          >
            <span className="ml-maint-done">On</span>
          </MaintRow>
        ) : (
          <MaintRow
            title="Encrypt memory on this computer"
            line="Locks every saved fact with a key file kept here, so the database file is unreadable without it. You review the counts first."
          >
            <a className="btn btn-secondary" href="/memory/encrypt">Review</a>
          </MaintRow>
        )}
        <MaintRow
          title="Clear out junk facts"
          line="Lists near-empty and duplicate facts so you can delete them; nothing goes until you tick and confirm."
        >
          <a className="btn btn-secondary" href="/memory/sweep">Review</a>
        </MaintRow>
      </div>
    </details>
  );
}

/** The memory page: explanation, loop and maintenance, from one shell. */
export default function MemoryApp() {
  const [doc, setDoc] = useState<MemoryDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [reloadCounter, setReloadCounter] = useState(0);
  const readNumber = useRef(0);

  useMemoryTitle();

  const reload = useCallback(() => setReloadCounter((value) => value + 1), []);

  // One read of the page state. The loop reads its own endpoint and polls,
  // so this document is only re-read when a maintenance action changes it.
  useEffect(() => {
    const read = ++readNumber.current;
    setLoadError('');
    setExpired(false);
    void (async () => {
      try {
        const result = await getJson('/memory');
        if (read !== readNumber.current) return;
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          setLoadError((result.data as { error?: string }).error
            ?? 'Memory could not be read. Try again.');
          return;
        }
        setDoc(result.data as MemoryDocument);
      } catch {
        if (read === readNumber.current) {
          setLoadError('The page could not reach its own server. Try again.');
        }
      }
    })();
  }, [reloadCounter]);

  return (
    <div className="app">
      <a className="skip-link" href="#memory-main">Skip to main content</a>
      <Shell active="/memory" />
      <main id="memory-main">
        <h1>Memory</h1>
        {loadError ? (
          <div className="center-card" role="alert">
            <h2>{expired ? SESSION_EXPIRED_TITLE : 'Memory did not load'}</h2>
            <p>{loadError}</p>
            {!expired && <Button onClick={reload}>Try again</Button>}
          </div>
        ) : doc ? (
          <>
            <section id="how-memory-works" className="card memory-intro" aria-labelledby="how-memory-works-h">
              <h2 id="how-memory-works-h">How memory works</h2>
              <p>{doc.explanation}</p>
            </section>
            <div id="memory-loop-root">
              <MemoryLoop />
            </div>
            <Maintenance doc={doc} onChanged={reload} />
          </>
        ) : (
          <div className="center-card" role="status" aria-live="polite">
            <p>Reading your memory...</p>
          </div>
        )}
      </main>
    </div>
  );
}
