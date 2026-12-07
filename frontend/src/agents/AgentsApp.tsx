// The Agents surface in the SPA (037-13): one read document, one run form
// per roster entry, and the in-flight state followed by re-reading the
// document while a run is live. The server page stays the no-bundle answer.
import { useCallback, useEffect, useRef, useState } from 'react';
import { getJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE } from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import Shell from '../shell/Shell';
import PresentationForm from './PresentationForm';
import RosterForm from './RosterForm';
import RunHistory from './RunHistory';
import { isLiveStatus, type AgentRunResult, type AgentsDocument, type RosterAgent } from './types';

// The server page's own cadence for a live run: two seconds, paused while
// the tab is hidden. A finished run needs no tick, so the interval dies
// with the document's `live` flag.
const FOLLOW_MS = 2000;

/** True for the one address this surface owns. */
export function isAgentsPath(pathname: string): boolean {
  return pathname === '/agents';
}

/** A run's agent name from the roster, with the deck's own name beside it. */
function agentName(roster: RosterAgent[], id: string): string {
  return roster.find((agent) => agent.id === id)?.name
    ?? (id === 'presentation' ? 'Presentation' : id);
}

/** The agents page: roster, run forms, and the run being followed. */
export default function AgentsApp() {
  const [doc, setDoc] = useState<AgentsDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [reloadCounter, setReloadCounter] = useState(0);
  const [pageNotice, setPageNotice] = useState<
    { text: string; kind: 'status' | 'alert'; following?: boolean } | null
  >(null);
  const readNumber = useRef(0);

  const reload = useCallback(() => setReloadCounter((value) => value + 1), []);

  // One read of the whole surface: the roster, the runs, the picker's packs
  // and both readiness flags arrive together, and no form fetches on its own.
  useEffect(() => {
    const read = ++readNumber.current;
    setLoadError('');
    setExpired(false);
    void (async () => {
      try {
        const result = await getJson('/agents');
        if (read !== readNumber.current) return;
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          setLoadError('The agents could not be read. Try again.');
          return;
        }
        const document = result.data as AgentsDocument;
        setDoc(document);
        // The address's own notice (a no-JS form post's landing) shows
        // until this page has something newer to say. A follow notice is
        // newer: once the document says nothing is live, it stops saying
        // the run is still being followed.
        setPageNotice((current) => {
          if (current?.following) {
            return document.live
              ? current
              : { text: 'The run finished.', kind: 'status' };
          }
          return current ?? (document.notice
            ? {
              text: document.notice,
              kind: document.noticeKind === 'alert' ? 'alert' : 'status',
            }
            : null);
        });
      } catch {
        if (read === readNumber.current) {
          setLoadError('The desk could not be reached for its agents. Try again.');
        }
      }
    })();
  }, [reloadCounter]);

  // Follow a live run: keep re-reading while the document says one is in
  // flight, so a building deck's row moves on without a click.
  const live = doc?.live === true;
  useEffect(() => {
    if (!live) return undefined;
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') reload();
    }, FOLLOW_MS);
    return () => window.clearInterval(timer);
  }, [live, reload]);

  /** A run landed: say what happened, then re-read to follow it. */
  const ran = useCallback((run: AgentRunResult, agent: RosterAgent) => {
    if (isLiveStatus(run.status)) {
      setPageNotice({
        text: `Started ${agent.name}. Following it until it finishes.`,
        kind: 'status',
        following: true,
      });
    } else if (run.status === 'ok') {
      setPageNotice({ text: `Ran ${agent.name}.`, kind: 'status' });
    } else {
      setPageNotice({
        text: `Ran ${agent.name}, but it did not finish: ${run.cause || 'the run failed.'}`,
        kind: 'alert',
      });
    }
    reload();
  }, [reload]);

  // A failed re-read keeps the last document on screen: unmounting it
  // would throw away every typed brief. Only the first read has no
  // surface to keep, so only it falls back to the failure card.
  if (loadError && !doc) {
    return (
      <div className="app">
        <Shell active="/agents" />
        <main>
          <div className="center-card" role="alert">
            <h1>{expired ? SESSION_EXPIRED_TITLE : 'Agents did not load'}</h1>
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
        <Shell active="/agents" />
        <main>
          <div className="center-card" role="status" aria-live="polite">
            <h1>Agents</h1>
            <p>Reading the roster...</p>
          </div>
        </main>
      </div>
    );
  }

  const inFlight = doc.runs.filter((run) => isLiveStatus(run.status));
  return (
    <div className="app">
      <a className="skip-link" href="#agents-main">Skip to main content</a>
      <Shell active="/agents" />
      <main id="agents-main">
        <h1>Agents</h1>
        {loadError
          ? (
            <>
              <Notice kind="alert" text={loadError} />
              {!expired && <Button onClick={reload}>Try again</Button>}
            </>
          )
          : null}
        <Notice kind={pageNotice?.kind ?? 'status'} text={pageNotice?.text ?? ''} />
        <p>Task the desk with a brief. Each run recalls what the memory bank
          knows about the topic, sends one prompt through your AI,
          and prints its receipt: the exact facts it used, or that it used
          nothing.</p>
        <h2>The roster</h2>
        <PresentationForm
          packs={doc.packs}
          endpointReady={doc.endpointReady}
          endpointSentence={doc.endpointSentence}
          researchReady={doc.researchReady}
          researchSentence={doc.researchSentence}
          deck={doc.deck}
          onRan={ran}
        />
        {doc.roster.map((agent) => (
          <RosterForm
            key={agent.id}
            agent={agent}
            initialBrief={doc.typedAgent === agent.id ? doc.typedBrief : ''}
            onRan={ran}
          />
        ))}
        {inFlight.length
          ? (
            <p className="empty" role="status" aria-live="polite">
              Following {inFlight.map((run) => agentName(doc.roster, run.agentId)).join(', ')}
              {' '}until {inFlight.length === 1 ? 'it finishes' : 'they finish'}...
            </p>
          )
          : null}
        <RunHistory
          runs={doc.runs}
          roster={doc.roster}
          historyAvailable={doc.historyAvailable}
          onChanged={reload}
          onNotice={(text, kind) => setPageNotice({ text, kind })}
        />
      </main>
    </div>
  );
}
