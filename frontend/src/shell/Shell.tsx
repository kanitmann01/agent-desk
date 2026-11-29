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
import { AGENT_INITIALS, AGENT_NAME } from '../face/name';
import ThemePicker from '../theme/ThemePicker';
import type { DashboardData } from '../types';
import { isCurrentPath, RAIL_ENTRIES } from './navigation';
import './shell.css';

interface ShellProps {
  /** The count of waiting Inbox items. Omitted: the shell reads it from the dashboard payload itself. */
  inboxWaiting?: number;
  /** The current path, which drives the current-page rule and the phone bar's section name. */
  active?: string;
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
export default function Shell({ inboxWaiting, active = '/' }: ShellProps) {
  const waiting = useInboxWaiting(inboxWaiting);
  const [collapsed, setCollapsed] = useState(storedCollapsed);
  const [menuOpen, setMenuOpen] = useState(false);
  const current = RAIL_ENTRIES.find((entry) => isCurrentPath(entry.href, active));
  const sectionName = current?.label ?? 'Dashboard';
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
