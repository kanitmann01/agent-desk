// The shell: one component draws the navigation everywhere (spec 030).
// The brand row holds the face slot first and the wordmark after it; the
// entries come from the one navigation definition beside this file; the
// collapse control keeps the stored key the rail always used; the theme
// control writes the stored theme the theme boot script reads; the
// phone bar carries the menu and no face. Drawn as the system's
// full-height Input Well column under the shell's own class prefix
// (sh-), styled by this folder's stylesheet, so the component needs
// neither the app stylesheet nor a rename of any token.
import { useEffect, useRef, useState } from 'react';
import { getJson } from '../api';
import FaceSlot from '../face/FaceSlot';
import { useFaceActions } from '../face/FaceProvider';
import { AGENT_INITIALS, AGENT_NAME } from '../face/name';
import type { FacePoint } from '../face/store';
import ThemePicker from '../theme/ThemePicker';
import type { AgentLoopSummary, DashboardData, DeskCheckSummary } from '../types';
import { isCurrentPath, RAIL_ENTRIES } from './navigation';
import './shell.css';

/** The payload a host that already polls the dashboard passes down. */
export interface BackgroundTruth {
  agentLoop?: AgentLoopSummary | null;
  deskCheck?: DeskCheckSummary | null;
  inboxWaiting?: number;
}

interface ShellProps {
  /** The count of waiting Inbox items. Omitted: the shell reads it from the dashboard payload itself. */
  inboxWaiting?: number;
  /** The page's own background reading; when present the shell adds no poll. */
  background?: BackgroundTruth;
  /** The current path, which drives the current-page rule and the phone bar's section name. */
  active?: string;
  /** Server pages announce their waits and outcomes through document events. */
  serverPage?: boolean;
}

interface RailEntriesProps {
  active: string;
  inboxWaiting: number;
  /** Collapse changes CSS only; the static entries stay identical. */
  collapsed?: boolean;
}

/** The entry markup shared with the server's no-script fallback. */
export function RailEntries({ active, inboxWaiting }: RailEntriesProps) {
  const badge = inboxWaiting > 0 ? <span className="sh-count">{inboxWaiting}</span> : null;
  const inboxName = inboxWaiting > 0 ? `Inbox, ${inboxWaiting} waiting` : 'Inbox';
  return <>{RAIL_ENTRIES.map((entry) => {
    const name = entry.href === '/inbox' ? inboxName : entry.label;
    return (
      <a
        key={entry.href}
        href={entry.href}
        aria-current={isCurrentPath(entry.href, active) ? 'page' : undefined}
        aria-label={name}
        title={entry.label}
      >
        <svg className="sh-rail-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
          <path d={entry.icon} />
        </svg>
        <span className="sh-rail-label">{entry.label}</span>
        {entry.href === '/inbox' ? badge : null}
      </a>
    );
  })}</>;
}

const RAIL_KEY = 'agentdesk.railCollapsed';

// The shell reads the desk's background truth at the app's cadence: every
// 8 seconds while the tab is visible with no pass, every 2 while a pass
// runs, and never while it is hidden. A host that already polls the same
// payload passes its values down instead, so no page runs two polls.
const POLL_MS = 8000;
const PASS_POLL_MS = 2000;

const PASS_ACTIVITY = 'shell-background-pass';
const WAITING_ACTIVITY = 'shell-background-waiting';
const BLOCKED_ACTIVITY = 'shell-background-blocked';

const PAGE_WAIT_ID = 'server-page-wait';
const PAGE_OUTCOME_ID = 'server-page-outcome';
const PAGE_LISTENING_ID = 'server-page-listening';

interface WaitStartDetail {
  label: string;
  point: FacePoint;
}

interface WaitEndDetail {
  label: string;
  /** A quiet end removes the wait without claiming a failure. */
  outcome?: 'quiet' | 'failure';
}

/** The viewport centre a face looks toward. */
function centre(element: Element): FacePoint {
  const rect = element.getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
}

/** Text entry in the main region is the server page's listening signal. */
function isTextField(target: EventTarget | null): target is HTMLInputElement | HTMLTextAreaElement {
  return target instanceof HTMLTextAreaElement || (
    target instanceof HTMLInputElement
    && ['text', 'search', 'email', 'url', 'tel', 'password'].includes(target.type)
  );
}

/** Map the page script's public wait events, outcomes and focus to the face. */
function useServerPageSignals(enabled: boolean): void {
  const actions = useFaceActions();
  useEffect(() => {
    if (!enabled) return undefined;
    let lookOwner: 'wait' | 'listening' | null = null;
    let focusedField: HTMLInputElement | HTMLTextAreaElement | null = null;
    let failureShown = false;
    let busyShown = false;

    /** A visible declared wait becomes the face's current request. */
    const onStart = (event: Event) => {
      const { label, point } = (event as CustomEvent<WaitStartDetail>).detail;
      actions.setActivity({
        id: PAGE_WAIT_ID,
        mood: 'working',
        label,
        source: 'request',
        scope: 'global',
      });
      actions.setLookTarget(point);
      lookOwner = 'wait';
      busyShown = true;
    };
    /** A watchdog end holds the note as a visible failure. */
    const onEnd = (event: Event) => {
      const { label, outcome } = (event as CustomEvent<WaitEndDetail>).detail;
      actions.removeActivity(PAGE_WAIT_ID);
      if (lookOwner === 'wait') {
        actions.setLookTarget(null);
        lookOwner = null;
      }
      busyShown = false;
      if (outcome === 'quiet') return;
      actions.setActivity({
        id: PAGE_OUTCOME_ID,
        mood: 'blocked',
        label,
        source: 'request',
        scope: 'global',
      });
      failureShown = true;
    };
    /** True for the page script's own busy controls, never an island's. */
    const pageWait = (node: HTMLElement): boolean => (
      node.matches('[data-stacked="1"], .btn-stack')
      || node.querySelector('.btn-label-busy') !== null
      || node.querySelector('.wait-line') !== null
    );
    /** The first visible page-script busy control in main, preferring the phase line. */
    const busyControl = (): HTMLElement | null => {
      const main = document.getElementById('main');
      if (!main) return null;
      const busy = [...main.querySelectorAll<HTMLElement>('[aria-busy="true"]')]
        .filter((node) => {
          const style = getComputedStyle(node);
          return node.isConnected && !node.hidden && pageWait(node)
            && style.display !== 'none' && style.visibility !== 'hidden';
        });
      if (!busy.length) return null;
      return busy.find((node) => node.querySelector('.wait-line'))
        ?? busy.find((node) => node.querySelector('.btn-label-busy'))
        ?? busy[0];
    };
    /**
     * Every server-page busy state lights the face, declared or not.
     *
     * The page script's 100 ms path sets aria-busy on the control (and, for
     * a declared wait, on the result region); this follows the same public
     * markup, so a waiting fetch control cannot stay faceless. The phase
     * line wins the label when there is one.
     */
    const syncBusy = () => {
      const busy = busyControl();
      if (!busy) {
        if (busyShown) {
          actions.removeActivity(PAGE_WAIT_ID);
          if (lookOwner === 'wait') {
            actions.setLookTarget(null);
            lookOwner = null;
          }
          busyShown = false;
        }
        return;
      }
      const line = busy.querySelector<HTMLElement>('.wait-line');
      const busyLabel = busy.querySelector<HTMLElement>('.btn-label-busy');
      const label = (line?.textContent?.trim()
        || busyLabel?.textContent?.trim()
        || busy.textContent?.trim()
        || 'Working...');
      const target = line?.closest<HTMLElement>('[data-wait-ph]') ?? busy;
      actions.setActivity({
        id: PAGE_WAIT_ID,
        mood: 'working',
        label,
        source: 'request',
        scope: 'global',
      });
      actions.setLookTarget(centre(target));
      lookOwner = 'wait';
      busyShown = true;
    };
    /** Keep the failure activity tied to the line the reader can see. */
    const syncFailure = () => {
      const line = [...document.querySelectorAll<HTMLElement>(
        '[data-outcome="failure"]',
      )].find((candidate) => candidate.isConnected && !candidate.hidden);
      if (line) {
        actions.setActivity({
          id: PAGE_OUTCOME_ID,
          mood: 'blocked',
          label: line.textContent?.trim(),
          source: 'request',
          scope: 'global',
        });
        failureShown = true;
      } else if (failureShown) {
        actions.removeActivity(PAGE_OUTCOME_ID);
        failureShown = false;
      }
    };
    /** Text entry in main listens and looks toward the active field. */
    const onFocusIn = (event: FocusEvent) => {
      const target = event.target;
      const main = document.getElementById('main');
      if (!isTextField(target) || !main?.contains(target)) return;
      focusedField = target;
      actions.setActivity({
        id: PAGE_LISTENING_ID,
        mood: 'listening',
        scope: 'global',
      });
      actions.setLookTarget(centre(target));
      lookOwner = 'listening';
    };
    /** Leaving that field ends only the listening activity it started. */
    const onFocusOut = (event: FocusEvent) => {
      if (event.target !== focusedField) return;
      focusedField = null;
      actions.removeActivity(PAGE_LISTENING_ID);
      if (lookOwner === 'listening') {
        actions.setLookTarget(null);
        lookOwner = null;
      }
    };

    const success = document.querySelector<HTMLElement>(
      '.page-status[data-outcome="success"]',
    );
    if (success) actions.notifyDone(success.textContent?.trim());
    syncFailure();
    syncBusy();
    const observer = new MutationObserver(() => {
      syncFailure();
      syncBusy();
    });
    observer.observe(document.getElementById('main') ?? document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ['data-outcome', 'hidden', 'aria-busy', 'class'],
    });
    document.addEventListener('nexuusbot:wait-start', onStart);
    document.addEventListener('nexuusbot:wait-end', onEnd);
    document.addEventListener('focusin', onFocusIn, true);
    document.addEventListener('focusout', onFocusOut, true);
    return () => {
      observer.disconnect();
      document.removeEventListener('nexuusbot:wait-start', onStart);
      document.removeEventListener('nexuusbot:wait-end', onEnd);
      document.removeEventListener('focusin', onFocusIn, true);
      document.removeEventListener('focusout', onFocusOut, true);
      actions.removeActivity(PAGE_WAIT_ID);
      actions.removeActivity(PAGE_OUTCOME_ID);
      actions.removeActivity(PAGE_LISTENING_ID);
      if (lookOwner) actions.setLookTarget(null);
    };
  }, [actions, enabled]);
}

/** The persisted rail collapse state, false when storage is unavailable. */
function storedCollapsed(): boolean {
  try {
    return localStorage.getItem(RAIL_KEY) === '1';
  } catch {
    return false;
  }
}

/** The loop status payload: the dashboard summary plus the pass truth. */
interface LoopStatus extends AgentLoopSummary {
  running?: boolean;
  currentStep?: string | null;
  lastOk?: boolean | null;
}

interface BackgroundReading {
  loop: LoopStatus | null;
  check: DeskCheckSummary | null;
  inbox: number;
  /** The loop status could not answer, which is a broken desk. */
  broken: boolean;
}

const EMPTY_READING: BackgroundReading = { loop: null, check: null, inbox: 0, broken: false };

/**
 * The desk's background truth: a host's values when one passes them down,
 * otherwise a quiet poll of the loop status and the dashboard payload.
 *
 * The poll runs only while the document is visible; its cadence is 2 s
 * while a pass runs and 8 s otherwise. An absent loop (503) is asked once
 * and then left alone; a status that cannot answer marks the desk broken.
 */
function useBackgroundTruth(
  host: BackgroundTruth | undefined,
  initialInbox: number,
  poll: boolean,
): BackgroundReading {
  const [reading, setReading] = useState<BackgroundReading>({
    ...EMPTY_READING,
    inbox: initialInbox,
  });
  const hosted = host !== undefined;
  useEffect(() => {
    if (hosted || !poll) return undefined;
    let alive = true;
    let timer: number | undefined;
    let passRunning = false;
    let loopAbsent = false;

    /** One visible tick: the loop status, then the dashboard payload. */
    async function tick() {
      if (document.visibilityState !== 'visible') {
        schedule();
        return;
      }
      if (!loopAbsent) {
        try {
          const res = await getJson('/api/agent-loop');
          if (!alive) return;
          if (res.status === 503) {
            // No loop on this desk: no mood, no repeated failing request.
            loopAbsent = true;
            passRunning = false;
            setReading((current) => ({ ...current, loop: null, broken: false }));
          } else if (res.ok && res.data && typeof res.data === 'object') {
            const status = res.data as LoopStatus;
            passRunning = status.running === true;
            setReading((current) => ({ ...current, loop: status, broken: false }));
          } else if (res.status !== 401) {
            passRunning = false;
            setReading((current) => ({ ...current, broken: true }));
          }
        } catch {
          passRunning = false;
          setReading((current) => ({ ...current, broken: true }));
        }
      }
      try {
        const res = await getJson('/api/dashboard');
        if (!alive) return;
        const data = res.data as Partial<DashboardData> | null;
        if (res.ok && data && typeof data === 'object') {
          setReading((current) => ({
            ...current,
            check: data.deskCheck ?? null,
            inbox: typeof data.inbox?.waiting === 'number'
              ? data.inbox.waiting
              : current.inbox,
          }));
        }
      } catch {
        // A tick that cannot reach the server keeps the last reading.
      }
      schedule();
    }

    /** The next tick, at the cadence the pass state calls for. */
    function schedule() {
      if (!alive) return;
      timer = window.setTimeout(() => void tick(), passRunning ? PASS_POLL_MS : POLL_MS);
    }

    if (document.visibilityState === 'visible') void tick();
    else schedule();
    return () => {
      alive = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [hosted, poll]);
  if (hosted) {
    return {
      loop: (host.agentLoop as LoopStatus | null | undefined) ?? null,
      check: host.deskCheck ?? null,
      inbox: host.inboxWaiting ?? initialInbox,
      broken: false,
    };
  }
  return reading;
}

/**
 * Map the background reading onto the face: a running pass is working at
 * the pass rank, waiting Inbox items are waiting, a fatal check or a
 * broken loop is blocked, and one done follows an advanced, good run.
 * An off loop adds nothing.
 */
function useBackgroundMood(reading: BackgroundReading): void {
  const actions = useFaceActions();
  // undefined before any reading; null after one whose loop has not
  // completed a pass yet, so the first run time a page sees is news.
  const lastRun = useRef<number | null | undefined>(undefined);
  const { loop, check, inbox, broken } = reading;

  useEffect(() => {
    if (loop?.running) {
      actions.setActivity({
        id: PASS_ACTIVITY,
        mood: 'working',
        label: loop.currentStep ? `Working on ${loop.currentStep}` : undefined,
        source: 'pass',
        scope: 'global',
      });
    } else {
      actions.removeActivity(PASS_ACTIVITY);
    }

    if (inbox > 0) {
      actions.setActivity({
        id: WAITING_ACTIVITY,
        mood: 'waiting',
        label: `${inbox} waiting in Inbox`,
        source: 'pass',
        scope: 'global',
      });
    } else {
      actions.removeActivity(WAITING_ACTIVITY);
    }

    const fatal = check?.top?.severity === 'fatal';
    // A failed last step stands until a later one ends well; while a pass
    // runs, the running mood speaks and this holds back.
    const lastStepFailed = Boolean(
      loop && !loop.running && loop.enabled && loop.lastOk === false,
    );
    if (broken || fatal || lastStepFailed) {
      actions.setActivity({
        id: BLOCKED_ACTIVITY,
        mood: 'blocked',
        label: fatal ? check?.top?.title : undefined,
        source: 'pass',
        scope: 'global',
      });
    } else {
      actions.removeActivity(BLOCKED_ACTIVITY);
    }

    if (loop?.enabled) {
      const next = typeof loop.lastRunTs === 'number' ? loop.lastRunTs : null;
      const previous = lastRun.current;
      if (previous !== undefined) {
        // null is an observed run time awaiting the first completion; the
        // first number after it is the done this visible page witnessed.
        const from = previous ?? Number.NEGATIVE_INFINITY;
        if (next !== null && next > from && loop.lastOk === true) {
          actions.notifyDone();
        }
      }
      lastRun.current = next;
    }
  }, [actions, loop, check, inbox, broken]);

  useEffect(() => () => {
    actions.removeActivity(PASS_ACTIVITY);
    actions.removeActivity(WAITING_ACTIVITY);
    actions.removeActivity(BLOCKED_ACTIVITY);
  }, [actions]);
}

/**
  * The navigation shell: the brand row with the face, the entries, the
  * inbox badge, the theme picker, the collapse control, the user block
  * and the phone bar with its menu.
  *
  * active is the current path, which the one current-page rule turns into
  * the marked entry and the phone bar's section name; inboxWaiting is the
  * count behind the badge, read from the dashboard payload when no host
  * passes it down.
  */
export default function Shell({
  inboxWaiting,
  background,
  active = '/',
  serverPage = false,
}: ShellProps) {
  useServerPageSignals(serverPage);
  // A server page carries a first-paint inbox count but still polls for the
  // background truth; the Dashboard passes its whole reading down instead.
  const poll = serverPage || inboxWaiting === undefined;
  const reading = useBackgroundTruth(background, inboxWaiting ?? 0, poll);
  useBackgroundMood(reading);
  const waiting = reading.inbox;
  const [collapsed, setCollapsed] = useState(storedCollapsed);
  const [menuOpen, setMenuOpen] = useState(false);
  const current = RAIL_ENTRIES.find((entry) => isCurrentPath(entry.href, active));
  const sectionName = current?.label ?? AGENT_NAME;
  // The class lands on the .app shell, exactly where the stylesheet's
  // collapsed rules read it; the server pages do the same in app.js.
  useEffect(() => {
    const app = document.querySelector('.app');
    if (app) app.classList.toggle('rail-collapsed', collapsed);
    document.documentElement.classList.toggle('rail-collapsed', collapsed);
  }, [collapsed]);

  /**
   * Flip the rail between collapsed and expanded, persisting the choice for the next
   * page.
   */
  function toggle() {
    setCollapsed((value) => {
      const next = !value;
      try {
        localStorage.setItem(RAIL_KEY, next ? '1' : '0');
      } catch {
        // Storage unavailable (private mode): the toggle still works
        // for this session.
      }
      return next;
    });
  }

  return (
    <nav id="main-rail" className={menuOpen ? 'sh-rail sh-rail-open' : 'sh-rail'} aria-label="Main">
      <div className="sh-phone-bar">
        <span className="sh-brand-name">{AGENT_NAME}</span>
        <span className="sh-phone-current">{sectionName}</span>
        <button
          type="button"
          className="sh-phone-menu"
          aria-expanded={menuOpen}
          aria-controls="main-rail"
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? 'Close' : 'Menu'}
        </button>
      </div>
      <div className="sh-brand">
        <FaceSlot slot="rail" />
        <span className="sh-brand-name">{AGENT_NAME}</span>
      </div>
      <RailEntries active={active} inboxWaiting={waiting} collapsed={collapsed} />
      <button
        type="button"
        className="sh-rail-toggle"
        aria-expanded={!collapsed}
        aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
        title={collapsed ? 'Expand navigation' : 'Collapse navigation'}
        onClick={toggle}
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
          <path d="M14.5 6.5 8 12l6.5 5.5" />
        </svg>
        <span className="sh-rail-toggle-label">Collapse</span>
      </button>
      <div className="sh-rail-theme">
        <span className="sh-rail-theme-label">Theme</span>
        <ThemePicker compact />
      </div>
      <div className="sh-user">
        <span className="sh-avatar" aria-hidden="true" title={AGENT_NAME}>{AGENT_INITIALS}</span>
        <div>
          <b className="sh-user-name">{AGENT_NAME}</b>
          <small>local only</small>
        </div>
      </div>
    </nav>
  );
}
