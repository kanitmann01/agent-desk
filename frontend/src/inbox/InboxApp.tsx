// The Inbox surface in the SPA (037-8): the waiting stack with every action
// the server page offers, the empty state and its sample-data offer, and the
// dismissed shelf. Actions post their existing endpoints and the page
// re-reads its one document in place; the server page stays the no-bundle
// answer and the JSON document stays the contract.
import { useCallback, useEffect, useRef, useState } from 'react';
import { getJson, postJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE } from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import { AGENT_NAME } from '../face/name';
import Shell from '../shell/Shell';
import InboxCardView, { DismissedRow } from './InboxCard';
import { localHref } from './model';
import type { InboxDocument, InboxNotice } from './types';
import './inbox.css';

// The reserved card id that keeps "Clear all dismissed" on the existing
// dismissed restore route (the server's CLEAR_DISMISSED_ID).
const CLEAR_DISMISSED_ID = '__clear_all__';

/** True for the one address this surface owns. */
export function isInboxPath(pathname: string): boolean {
  return pathname === '/inbox';
}

/** The form post's landing notice, read once from the address. */
function addressNotice(): InboxNotice | null {
  const query = new URLSearchParams(window.location.search);
  const text = query.get('notice') ?? '';
  if (!text) return null;
  return {
    text,
    kind: query.get('notice_kind') === 'alert' ? 'alert' : 'status',
    // The query is attacker-shaped input: only the desk's own paths link.
    href: localHref(query.get('notice_href')),
    label: query.get('notice_label') ?? '',
  };
}

/** The tab title in the server pages' own "<Page>, <Product>" format. */
function useInboxTitle(): void {
  useEffect(() => {
    const previous = document.title;
    document.title = `Inbox, ${AGENT_NAME}`;
    return () => {
      document.title = previous;
    };
  }, []);
}

/** The inbox page: waiting stack, empty offer and dismissed shelf. */
export default function InboxApp() {
  const [doc, setDoc] = useState<InboxDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [reloadCounter, setReloadCounter] = useState(0);
  const [notice, setNotice] = useState<InboxNotice | null>(() => addressNotice());
  const [samplePending, setSamplePending] = useState(false);
  const [sampleFailed, setSampleFailed] = useState('');
  const [clearPending, setClearPending] = useState(false);
  const [clearFailed, setClearFailed] = useState('');
  const readNumber = useRef(0);

  useInboxTitle();

  const reload = useCallback(() => setReloadCounter((value) => value + 1), []);

  // One read of the whole surface. A failed re-read keeps the last
  // document on screen: unmounting it would throw away a typed draft.
  useEffect(() => {
    const read = ++readNumber.current;
    setLoadError('');
    setExpired(false);
    void (async () => {
      try {
        const result = await getJson('/inbox');
        if (read !== readNumber.current) return;
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          setLoadError('The inbox could not be read. Try again.');
          return;
        }
        setDoc(result.data as InboxDocument);
      } catch {
        if (read === readNumber.current) {
          setLoadError('The page could not reach its own server. Try again.');
        }
      }
    })();
  }, [reloadCounter]);

  /** An action landed: say what happened and re-read the document. */
  const changed = useCallback((next: InboxNotice) => {
    setNotice(next);
    reload();
  }, [reload]);

  /** Turn the sample-data switch on from the empty state's offer. */
  async function offerSample() {
    if (samplePending) return;
    setSamplePending(true);
    setSampleFailed('');
    setNotice(null);
    try {
      const result = await postJson('/settings/toggle', { key: 'sample_data' });
      if (!result.ok) {
        setSampleFailed('Sample data could not be turned on.');
        setNotice({ text: 'Sample data could not be turned on.', kind: 'alert' });
        return;
      }
      changed({ text: 'Sample data is on, labelled Sample everywhere it appears.', kind: 'status' });
    } catch {
      setSampleFailed('The page could not reach its own server. Sample data was not turned on.');
      setNotice({
        text: 'The page could not reach its own server. Sample data was not turned on.',
        kind: 'alert',
      });
    } finally {
      setSamplePending(false);
    }
  }

  /** Permanently remove the dismissed pile through the existing restore route. */
  async function clearDismissed() {
    if (clearPending) return;
    setClearPending(true);
    setClearFailed('');
    setNotice(null);
    try {
      const result = await postJson(`/inbox/dismissed/${CLEAR_DISMISSED_ID}/restore`, {});
      if (!result.ok) {
        setClearFailed('The dismissed cards could not be cleared.');
        setNotice({ text: 'The dismissed cards could not be cleared.', kind: 'alert' });
        return;
      }
      changed({ text: 'Dismissed cards cleared.', kind: 'status' });
    } catch {
      setClearFailed('The page could not reach its own server. Nothing was cleared.');
      setNotice({
        text: 'The page could not reach its own server. Nothing was cleared.',
        kind: 'alert',
      });
    } finally {
      setClearPending(false);
    }
  }

  if (loadError && !doc) {
    return (
      <div className="app">
        <Shell active="/inbox" />
        <main>
          <div className="center-card" role="alert">
            <h1>{expired ? SESSION_EXPIRED_TITLE : 'Inbox did not load'}</h1>
            <p>{loadError}</p>
            {!expired && <Button onClick={reload}>Try again</Button>}
          </div>
        </main>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="app">
        <Shell active="/inbox" />
        <main>
          <div className="center-card" role="status" aria-live="polite">
            <h1>Inbox</h1>
            <p>Reading your inbox...</p>
          </div>
        </main>
      </div>
    );
  }

  const count = doc.counts.waiting;
  return (
    <div className="app">
      <a className="skip-link" href="#inbox-main">Skip to main content</a>
      <Shell active="/inbox" inboxWaiting={count} />
      <main id="inbox-main">
        <h1>Inbox</h1>
        {loadError
          ? (
            <>
              <Notice kind="alert" text={loadError} />
              {!expired && <Button onClick={reload}>Try again</Button>}
            </>
          )
          : null}
        {notice
          ? (
            <>
              <Notice kind={notice.kind} text={notice.text} />
              {notice.href && notice.label
                ? <p><a href={notice.href}>{notice.label}</a></p>
                : null}
            </>
          )
          : null}
        <p>Everything the agent initiates waits here under your interruption
          budget: quiet hours 18:00-08:00, at most three notifications a day.</p>
        <p className="inbox-count" role="status">
          {count} waiting {count === 1 ? 'card' : 'cards'}
        </p>
        {doc.waiting.length === 0
          ? (
            <div className="widget" id="inbox-empty">
              <div className="w-head"><h2>Nothing needs your attention</h2></div>
              <p>When the agent notices a pattern, an update, or a brief worth
                seeing, it lands here as a card. It never interrupts you otherwise.</p>
              {!doc.sampleData
                ? (
                  <>
                    <form
                      className="cardform"
                      onSubmit={(event) => { event.preventDefault(); void offerSample(); }}
                    >
                      <Button
                        type="submit"
                        pending={samplePending}
                        pendingLabel="Turning on..."
                        failed={sampleFailed}
                      >
                        Show me what this looks like with sample data
                      </Button>
                    </form>
                    <p className="empty">Sample data is labelled Sample everywhere it
                      appears and is removed the moment the switch goes off. The
                      switch also lives in <a href="/settings">Settings</a>.</p>
                  </>
                )
                : null}
              <p><a href="/what-this-touches">See what the app has been doing</a></p>
            </div>
          )
          : (
            <div className="card-stack">
              {doc.waiting.map((card) => (
                <InboxCardView key={card.id} card={card} onChanged={changed} />
              ))}
            </div>
          )}
        {doc.dismissed.length > 0
          ? (
            <section className="dismissed-pile" aria-labelledby="dismissed-title">
              <div className="dismissed-head">
                <h2 id="dismissed-title">Dismissed</h2>
                <form onSubmit={(event) => { event.preventDefault(); void clearDismissed(); }}>
                  <Button
                    tone="danger"
                    type="submit"
                    pending={clearPending}
                    pendingLabel="Clearing..."
                    failed={clearFailed}
                  >
                    Clear all dismissed
                  </Button>
                </form>
              </div>
              <p className="empty">Clearing permanently removes these cards.
                Waiting cards are not affected.</p>
              {doc.dismissed.map((card) => (
                <DismissedRow key={card.id} card={card} onChanged={changed} />
              ))}
            </section>
          )
          : (
            <p className="empty">Dismissed cards stay recoverable here for 30 days.
              Nothing expires silently.</p>
          )}
      </main>
    </div>
  );
}
