// The dashboard composition, driven entirely by the /api/dashboard
// payload: the rail, the hero band (the one display greeting, the date
// line, the one honest source line), the research command bar, the Brief
// (the ordered cards the layout resolves), and the footer. The greeting
// and date line are computed client-side; the source line is only ever
// the truth, as on the server-rendered page.
//
// The layout's order, visibility and custom titles still resolve on the
// server and ride the payload; the Brief follows them. There is one
// composition, so nothing on this screen opens a second one.
import { useEffect, useRef, useState } from 'react';
import { postJson } from '../api';
import { dateLineFor, greetingFor } from '../fmt';
import { AGENT_NAME } from '../face/name';
import type { DashboardData } from '../types';
import Shell from '../shell/Shell';
import Brief from './Brief';
import DecksCell from './DecksCell';
import WhatChanged from './WhatChanged';
import CommandBar from '../components/CommandBar';
import Button from '../components/Button';
import { useAnnouncement, usePhase } from '../components/feedback';
import { useFaceActivity } from '../face/useFaceActivity';
import { PendingBody } from './pending';

const RESEARCH_BUSY = 'Asking your AI for a sourced summary';
const UNREACHABLE_SEND = 'The dashboard could not reach its own server; nothing was sent.';
const SETUP_DISMISSED_KEY = 'agentdesk.setupDismissed';

interface DashboardProps {
  data: DashboardData;
  onRefetch: () => Promise<void>;
  onExpired: () => void;
  /** A quiet line for a poll that could not reach the desk. */
  pollNote?: string;
}

interface SkillResponse {
  status?: string;
  summary?: string;
  reply?: string;
  cause?: string;
}

interface ResearchResponse {
  status?: string;
  cause?: string;
  error?: string;
  summary?: string;
  sources?: string[];
}

interface ResearchAnswer {
  question: string;
  summary: string;
  sources: string[];
}

/** What Retry sends again: the typed question, or the saved ask that failed. */
type RetryTarget = { question: string } | { skillId: number };

/** True when the Get started strip was hidden earlier in this sitting. */
function storedSetupDismissed(): boolean {
  try {
    return sessionStorage.getItem(SETUP_DISMISSED_KEY) === '1';
  } catch {
    return false;
  }
}

/**
 * The composed dashboard: rail, hero, research bar, the Brief and footer, in the
 * layout's saved order.
 *
 * onRefetch reloads the payload; onExpired hands a 401 back to the caller.
 */
export default function Dashboard({ data, onRefetch, onExpired, pollNote = '' }: DashboardProps) {
  // The skills strip and the research bar share one answer area and one
  // failure line, exactly as the server-rendered page does.
  const [answer, setAnswer] = useState<ResearchAnswer | null>(null);
  const [answerError, setAnswerError] = useState('');
  const [skillBusyId, setSkillBusyId] = useState<number | null>(null);
  const [researchBusy, setResearchBusy] = useState(false);
  const [retryTarget, setRetryTarget] = useState<RetryTarget | null>(null);
  const [detailsCopied, setDetailsCopied] = useState(false);
  // The answer lands where the question was asked: focus follows it in.
  const answerRef = useRef<HTMLElement>(null);
  const copyTimer = useRef<number | null>(null);
  const answerBusy = researchBusy || skillBusyId !== null;
  const answerPhase = researchBusy ? RESEARCH_BUSY : 'Running the saved ask';
  // The answer's own box is reserved while the placeholder is up, so the
  // real answer replaces it in place. Nothing shows under 100 ms. The wait
  // is a model call, so the face thinks; its failure line holds the face
  // blocked until it is cleared (spec 030: the ask rides the primitives).
  const answerPending = usePhase(answerBusy, answerPhase, 100, 30000, {
    mood: 'thinking',
    failed: answerError,
  });
  // A sheet that closed mid-request still reports its outcome here.
  const liveOutcome = useAnnouncement();

  useFaceActivity({
    mood: 'waiting',
    label: `${data.inbox.waiting} waiting in Inbox`,
    active: data.inbox.waiting > 0,
  });
  useFaceActivity({
    mood: 'blocked',
    label: 'The desk could not be reached',
    active: Boolean(pollNote),
  });

  // The Get started strip: "Not now" hides it for this sitting only (the
  // key lives in session storage), so the desk asks again tomorrow until
  // the three steps are done.
  const [setupDismissed, setSetupDismissed] = useState(storedSetupDismissed);
  // True once Finish setup is clicked, until the strip is back and focused.
  const focusSetup = useRef(false);

  const now = new Date();
  const greeting = greetingFor(now);
  const dateLine = dateLineFor(now);
  const connected = data.sources.connected;
  const sourceLine = connected > 0
    ? `Live: ${connected} of ${data.sources.total} sources connected.`
    : '';
  // The setup steps are the server's (spec 022): the strip renders while
  // one is open, and the AI is connected when the source table says so.
  const setupSteps = data.setup?.steps ?? [];
  const setupOpen = setupSteps.filter((step) => !step.done).length;
  const aiConnected = data.sources.items.some(
    (item) => item.id === 'research-endpoint' && item.status === 'connected',
  );
  // The layout's custom title for the answer area, when one was saved.
  const researchTitle = data.layout.cards.find((card) => card.key === 'research')?.title;

  /** Hide the Get started strip for this sitting. */
  function dismissSetup() {
    setSetupDismissed(true);
    try {
      sessionStorage.setItem(SETUP_DISMISSED_KEY, '1');
    } catch {
      // Storage unavailable (private mode): hidden until the page reloads.
    }
  }

  /** Bring the Get started strip back and move focus onto it. */
  function showSetup() {
    focusSetup.current = true;
    setSetupDismissed(false);
    try {
      sessionStorage.removeItem(SETUP_DISMISSED_KEY);
    } catch {
      // Storage unavailable: the state above still shows the strip.
    }
  }

  useEffect(() => {
    if (!focusSetup.current || setupDismissed) return;
    const strip = document.getElementById('get-started');
    if (strip === null) return; // not on screen yet: stay armed
    focusSetup.current = false;
    strip.focus();
  }, [setupDismissed, data]);

  // An answer or an error takes focus where it appeared, so a finished call
  // never looks like nothing happened (spec 037, 1.4).
  useEffect(() => {
    setDetailsCopied(false);
    if (!answer && !answerError) return;
    answerRef.current?.focus();
  }, [answer, answerError]);

  useEffect(() => () => {
    if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
  }, []);

  /** Send the failed ask again: the question, or the saved ask. */
  function retry() {
    if (retryTarget === null) return;
    if ('skillId' in retryTarget) void runSkill(retryTarget.skillId);
    else void ask(retryTarget.question);
  }

  /** Copy the error's raw text and confirm it for two seconds. */
  async function copyDetails() {
    try {
      await navigator.clipboard.writeText(answerError);
      setDetailsCopied(true);
      if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
      copyTimer.current = window.setTimeout(() => {
        setDetailsCopied(false);
        copyTimer.current = null;
      }, 2000);
    } catch {
      setDetailsCopied(false);
    }
  }

  /** Show a research answer, or clear the area for a refused one. */
  function showAnswer(next: ResearchAnswer | null) {
    setAnswer(next);
  }

  /**
   * Ask the research endpoint and show the answer, or its degraded cause; true when an
   * answer arrived.
   *
   * A 401 goes to onExpired, and an answer refetches so the stamp moves to its answered
   * time.
   */
  async function ask(question: string): Promise<boolean> {
    setRetryTarget({ question });
    setResearchBusy(true);
    setAnswerError('');
    let res;
    try {
      res = await postJson('/research', { question });
    } catch {
      setResearchBusy(false);
      setAnswerError(`${UNREACHABLE_SEND} Try again.`);
      return false;
    }
    setResearchBusy(false);
    if (res.status === 401) { onExpired(); return false; }
    const d = (res.data ?? {}) as ResearchResponse;
    if (!res.ok) {
      // A refused request is not an empty answer: say the server's
      // sentence in the answer area and keep the question.
      showAnswer(null);
      setAnswerError(d.error || 'Your AI did not answer. Try again in a moment.');
      return false;
    }
    if (d.status === 'degraded') {
      showAnswer(null);
      setAnswerError(d.cause || 'Your AI did not answer. Try again in a moment.');
      return false;
    }
    setAnswerError('');
    showAnswer({
      question,
      summary: d.summary || '',
      sources: d.sources || [],
    });
    void onRefetch(); // the stamp moves to Answered HH:MM; the primitives give the face done
    return true;
  }

  /** Run a saved ask and show its result in the shared answer area. */
  async function runSkill(id: number) {
    setRetryTarget({ skillId: id });
    setSkillBusyId(id);
    setAnswerError('');
    let res;
    try {
      res = await postJson(`/skills/${id}/run`);
    } catch {
      setSkillBusyId(null);
      setAnswerError('The dashboard could not reach its own server; nothing was sent. Try again.');
      return;
    }
    setSkillBusyId(null);
    if (res.status === 401) { onExpired(); return; }
    const d = (res.data ?? {}) as SkillResponse;
    if (d.status === 'ok') {
      setAnswerError('');
      showAnswer({
        question: 'Skill result',
        summary: d.summary || d.reply || '',
        sources: [],
      });
      return;
    }
    showAnswer(null);
    setAnswerError(d.cause || 'The saved ask did not finish. Try again in a moment.');
  }

  return (
    <div className="app">
      <a className="skip-link" href="#dashboard-main">Skip to main content</a>
      <Shell
        inboxWaiting={data.inbox.waiting}
        background={{
          agentLoop: data.agentLoop,
          deskCheck: data.deskCheck,
          inboxWaiting: data.inbox.waiting,
        }}
      />
      <main id="dashboard-main" tabIndex={-1}>
        <header className="hero">
          <div>
            <h1 className="hero-title">{greeting}</h1>
            <div className="hero-meta">
              <span>{dateLine}</span>
              {connected > 0 ? (
                <span className="hero-live">
                  <span className="dot" aria-hidden="true" />
                  {sourceLine}
                </span>
              ) : null}
            </div>
          </div>
          <div className="hero-actions">
            {setupDismissed && setupOpen > 0 ? (
              <button
                type="button"
                className="text-btn finish-setup"
                aria-label={`Finish setup, ${setupOpen} ${setupOpen === 1 ? 'step' : 'steps'} left`}
                onClick={showSetup}
              >
                Finish setup
              </button>
            ) : null}
          </div>
        </header>
        {liveOutcome ? (
          <p className="page-status" role="status">{liveOutcome}</p>
        ) : null}
        {pollNote ? (
          <p className="poll-note" role="status">{pollNote}</p>
        ) : null}
        <CommandBar busy={researchBusy} disabled={!data.research.enabled} needsAi={!aiConnected} onAsk={ask} />
        {answer || answerPending.shown || answerError ? (
          <section
            ref={answerRef}
            className="brief-answer"
            aria-label="Research answer"
            tabIndex={-1}
          >
            <h2>{researchTitle ?? 'Research'}</h2>
            {answerPending.shown ? (
              <PendingBody
                phase={answerPhase}
                slow={answerPending.slow}
                lines={4}
                className="brief-answer-copy"
                quiet
              />
            ) : answerError ? (
              <>
                <p className="alert" role="alert">{answerError}</p>
                <div className="brief-answer-actions">
                  <Button tone="secondary" onClick={retry}>Retry</Button>
                  <Button tone="secondary" onClick={() => void copyDetails()}>
                    {detailsCopied ? 'Copied' : 'Copy details'}
                  </Button>
                </div>
              </>
            ) : (
              <p className="brief-answer-copy" role="status">{answer?.summary}</p>
            )}
          </section>
        ) : null}
        <Brief
          data={data}
          onRefetch={onRefetch}
          onExpired={onExpired}
          setupDismissed={setupDismissed}
          onDismissSetup={dismissSetup}
          skillBusyId={skillBusyId}
          onRunSkill={(id) => void runSkill(id)}
        />
        <DecksCell decks={data.decks ?? []} />
        <WhatChanged
          onRefetch={onRefetch}
          onExpired={onExpired}
          count={data.ledger?.count}
        />
        <footer className="page-foot">
          <p>
            {AGENT_NAME} <span className="mono">{data.version}</span>. Workbooks are copied before they
            are read. Calendar setup stays in the browser. Research calls are logged; file contents
            stay here. <a href="/what-this-touches">What this app touches</a>
          </p>
        </footer>
      </main>
    </div>
  );
}
