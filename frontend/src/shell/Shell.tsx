// The shell: one component draws the navigation everywhere (spec 030).
// The brand row holds the face slot first and the wordmark after it; the
// entries come from the one navigation definition beside this file; the
// collapse control keeps the stored key the rail always used; the theme
// control writes the stored theme the theme boot script reads; the
// phone bar carries the menu and no face. Drawn as the system's
// full-height Input Well column under the shell's own class prefix
// (sh-), styled by this folder's stylesheet, so the component needs
// neither the app stylesheet nor a rename of any token.
import { useEffect, useState } from 'react';
import { getJson } from '../api';
import FaceSlot from '../face/FaceSlot';
import { useFaceActions } from '../face/FaceProvider';
import { AGENT_INITIALS, AGENT_NAME } from '../face/name';
import type { FacePoint } from '../face/store';
import ThemePicker from '../theme/ThemePicker';
import type { DashboardData } from '../types';
import { isCurrentPath, RAIL_ENTRIES } from './navigation';
import './shell.css';

interface ShellProps {
  /** The count of waiting Inbox items. Omitted: the shell reads it from the dashboard payload itself. */
  inboxWaiting?: number;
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
        <span className="sh-rail-mark" aria-hidden="true">{entry.mark}</span>
        <span className="sh-rail-label">{entry.label}</span>
        {entry.href === '/inbox' ? badge : null}
      </a>
    );
  })}</>;
}

const RAIL_KEY = 'agentdesk.railCollapsed';

// The shell reads the dashboard payload at the app's own cadence: every
// 8 seconds while the tab is visible, paused while it is hidden. A host
// that already polls the same payload passes its value down instead, so
// the Dashboard keeps one poll.
const POLL_MS = 8000;

const PAGE_WAIT_ID = 'server-page-wait';
const PAGE_OUTCOME_ID = 'server-page-outcome';
const PAGE_LISTENING_ID = 'server-page-listening';

interface WaitStartDetail {
  label: string;
  point: FacePoint;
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
    };
    /** A watchdog end holds the note as a visible failure. */
    const onEnd = (event: Event) => {
      const { label } = (event as CustomEvent<{ label: string }>).detail;
      actions.removeActivity(PAGE_WAIT_ID);
      actions.setActivity({
        id: PAGE_OUTCOME_ID,
        mood: 'blocked',
        label,
        source: 'request',
        scope: 'global',
      });
      failureShown = true;
      if (lookOwner === 'wait') {
        actions.setLookTarget(null);
        lookOwner = null;
      }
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
    const observer = new MutationObserver(syncFailure);
    observer.observe(document.getElementById('main') ?? document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ['data-outcome', 'hidden'],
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

/**
 * The count of waiting Inbox items: the host's value when it passes one
 * down, otherwise a quiet read of the dashboard payload. A failed or
 * unreadable tick keeps the last reading; the rail raises nothing.
 */
function useInboxWaiting(hostCount: number | undefined): number {
  const [count, setCount] = useState(0);
  const hosted = hostCount !== undefined;
  useEffect(() => {
    if (hosted) return undefined;
    let latest = 0;
    let alive = true;
    /** One quiet read; a tick that cannot reach the server keeps the last reading. */
    async function read() {
      if (document.visibilityState !== 'visible') return;
      const readNumber = ++latest;
      try {
        const res = await getJson('/api/dashboard');
        if (!alive || readNumber !== latest) return;
        const data = res.data as Partial<DashboardData> | null;
        if (res.ok && data && typeof data.inbox?.waiting === 'number') {
          setCount(data.inbox.waiting);
        }
      } catch {
        // A tick that cannot reach the server is not a user action: the
        // last reading stays, the next tick tries again.
      }
    }
    void read();
    const timer = window.setInterval(() => void read(), POLL_MS);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [hosted]);
  return hosted ? (hostCount as number) : count;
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
export default function Shell({ inboxWaiting, active = '/', serverPage = false }: ShellProps) {
  useServerPageSignals(serverPage);
  const waiting = useInboxWaiting(inboxWaiting);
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
