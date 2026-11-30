// The shell ticket's navigation suite: one navigation definition, one
// current-page rule, and the shell that renders both. The definition is
// the data file; the tests hold the shell equal to it and hold the
// definition equal to the eight entries of today's rail. The Plugins
// route's Inbox count comes from the dashboard payload, not a constant.
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { isCurrentPath, RAIL_ENTRIES } from '../shell/navigation';
import Shell from '../shell/Shell';
import MarketplaceApp from '../marketplace/MarketplaceApp';
import { catalog } from './marketplace-fixtures';
import { THEME_KEY } from '../theme/theme';
import type { DashboardData } from '../types';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.removeItem('agentdesk.railCollapsed');
  localStorage.removeItem(THEME_KEY);
});

// Today's rail, held as literals: the nine entries in order with the
// labels and distinct stroke-icon paths the collapsed rail carries. A change
// to the definition must change this list deliberately, in the same
// commit that changes the server-rendered fallback.
const TODAY = [
  { href: '/', label: 'Dashboard', icon: 'M3 10.5 12 3l9 7.5V21h-6v-7H9v7H3Z' },
  { href: '/inbox', label: 'Inbox', icon: 'M4 4h16l2 10v6H2v-6Zm2 10h12' },
  { href: '/calendar', label: 'Calendar', icon: 'M7 2v4M17 2v4M3 9h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z' },
  { href: '/assistant', label: 'Assistant', icon: 'M21 11.5a8.5 8.5 0 0 1-12.7 7.4L3 21l2.1-5.3A8.5 8.5 0 1 1 21 11.5Z' },
  { href: '/agents', label: 'Agents', icon: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8' },
  { href: '/memory', label: 'Memory', icon: 'M4 7c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3' },
  { href: '/mail', label: 'Mail', icon: 'M4 4h16v16H4ZM2 6l10 7L22 6' },
  { href: '/marketplace', label: 'Plugins', icon: 'M12 22v-5M9 8V2M15 8V2M18 8H6v3a6 6 0 0 0 12 0V8Z' },
  { href: '/settings', label: 'Settings', icon: 'M9 3h6l.5 3 2 1.2 2.9-1 3 5.2-2.3 2v2.3l2.3 2-3 5.2-2.9-1-2 1.2-.5 3H9l-.5-3-2-1.2-2.9 1-3-5.2 2.3-2v-2.3l-2.3-2 3-5.2 2.9 1 2-1.2L9 3ZM12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z' },
];

describe('the navigation definition', () => {
  it('holds exactly the nine entries of today\'s rail, in order', () => {
    expect(RAIL_ENTRIES).toHaveLength(9);
    expect([...RAIL_ENTRIES]).toEqual(TODAY);
  });

  it('is the only list the shell draws: the rendered rail equals the definition', () => {
    render(<Shell inboxWaiting={2} />);
    const nav = screen.getByRole('navigation', { name: 'Main' });
    const links = within(nav).getAllByRole('link');
    expect(links).toHaveLength(TODAY.length);
    expect(nav.querySelector('.sh-rail-mark')).toBeNull();
    expect(nav.querySelectorAll('.sh-rail-icon')).toHaveLength(TODAY.length);
    links.forEach((link, index) => {
      expect(link).toHaveAttribute('href', TODAY[index].href);
      expect(link.querySelector('.sh-rail-label')).toHaveTextContent(TODAY[index].label);
      expect(link.querySelector('.sh-rail-icon path')).toHaveAttribute('d', TODAY[index].icon);
    });
  });
});

describe('the current-page rule', () => {
  it('marks the root as Dashboard and nothing else', () => {
    render(<Shell inboxWaiting={0} active="/" />);
    expect(screen.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('aria-current', 'page');
    for (const other of ['Inbox', 'Calendar', 'Assistant', 'Agents', 'Memory', 'Mail', 'Plugins', 'Settings']) {
      expect(screen.getByRole('link', { name: other })).not.toHaveAttribute('aria-current');
    }
  });

  it('marks an exact server-page path as that entry', () => {
    render(<Shell inboxWaiting={0} active="/memory" />);
    expect(screen.getByRole('link', { name: 'Memory' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Dashboard' })).not.toHaveAttribute('aria-current');
  });

  it('marks a nested path as its parent entry, so a deep link into Plugins marks Plugins', () => {
    render(<Shell inboxWaiting={0} active="/marketplace/plugin/excel-report/manage" />);
    expect(screen.getByRole('link', { name: 'Plugins' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Dashboard' })).not.toHaveAttribute('aria-current');
  });

  it('is one rule for every entry, not a marketplace special case', () => {
    expect(isCurrentPath('/', '/')).toBe(true);
    expect(isCurrentPath('/', '/inbox')).toBe(false);
    expect(isCurrentPath('/inbox', '/inbox')).toBe(true);
    expect(isCurrentPath('/memory', '/memory/graph')).toBe(true);
    expect(isCurrentPath('/memory', '/memorabilia')).toBe(false);
    expect(isCurrentPath('/marketplace', '/marketplace')).toBe(true);
    expect(isCurrentPath('/marketplace', '/marketplace/pack/none')).toBe(true);
    // A lookalike prefix is not the entry: the address must own the path
    // up to a boundary, not merely share its first characters.
    expect(isCurrentPath('/mail', '/mailbox')).toBe(false);
    expect(isCurrentPath('/mail', '/mailbox?folder=waiting')).toBe(false);
    expect(isCurrentPath('/memory', '/memory/graph?entity=42#facts')).toBe(true);
  });

  it('marks a path carrying a query or hash as its entry (P3 from #431)', () => {
    render(<Shell inboxWaiting={0} active="/marketplace/installed?filter=waiting#cards" />);
    expect(screen.getByRole('link', { name: 'Plugins' })).toHaveAttribute('aria-current', 'page');
    expect(document.querySelector('.sh-phone-current')).toHaveTextContent('Plugins');
    expect(isCurrentPath('/mail', '/mail?folder=waiting')).toBe(true);
  });

  it('names the phone bar section after the marked entry', () => {
    render(<Shell inboxWaiting={0} active="/marketplace/installed" />);
    expect(document.querySelector('.sh-phone-current')).toHaveTextContent('Plugins');
  });

  it.each(['', '/wizard'])('marks no entry and keeps the product label for %s', (active) => {
    render(<Shell inboxWaiting={0} active={active} />);
    expect(document.querySelector('.sh-rail [aria-current="page"]')).toBeNull();
    expect(document.querySelector('.sh-phone-current')).toHaveTextContent('Nexuus Bot');
  });
});

describe('the shell chrome', () => {
  it('holds the face slot first in the brand row and keeps no face in the phone bar', () => {
    render(<Shell inboxWaiting={0} />);
    const brand = document.querySelector('.sh-rail .sh-brand') as HTMLElement;
    expect(brand).not.toBeNull();
    const slot = brand.querySelector('[data-face-slot="rail"]') as HTMLElement;
    const wordmark = brand.querySelector('.sh-brand-name') as HTMLElement;
    expect(slot).not.toBeNull();
    expect(wordmark).toHaveTextContent('Nexuus Bot');
    expect(brand.firstElementChild).toBe(slot);
    const phoneBar = document.querySelector('.sh-rail .sh-phone-bar') as HTMLElement;
    expect(phoneBar).not.toBeNull();
    expect(phoneBar.querySelector('[data-face-slot]')).toBeNull();
    expect(phoneBar.querySelector('.face-box')).toBeNull();
  });

  it('keeps the collapse state under the existing storage key', async () => {
    const user = userEvent.setup();
    render(
      <div className="app">
        <Shell inboxWaiting={0} />
      </div>,
    );
    await user.click(screen.getByRole('button', { name: 'Collapse navigation' }));
    expect(document.querySelector('.app')).toHaveClass('rail-collapsed');
    expect(localStorage.getItem('agentdesk.railCollapsed')).toBe('1');
    await user.click(screen.getByRole('button', { name: 'Expand navigation' }));
    expect(localStorage.getItem('agentdesk.railCollapsed')).toBe('0');
  });

  it('writes the stored theme the theme boot script reads, from the rail', async () => {
    const user = userEvent.setup();
    render(<Shell inboxWaiting={0} />);
    await user.click(screen.getByRole('radio', { name: 'Coforge theme' }));
    expect(localStorage.getItem(THEME_KEY)).toBe('coforge');
    expect(document.documentElement.dataset.theme).toBe('coforge');
  });
});

describe('the Inbox count on the Plugins pages', () => {
  const PAYLOAD: DashboardData = {
    version: '0.0.0-test',
    flags: { excelEnabled: false, calendarEnabled: false, endpointEnabled: false },
    sources: { connected: 0, total: 0, items: [] },
    sales: { enabled: false, mode: 'unconfigured', status: null },
    commitments: { enabled: false, mode: 'unavailable', status: null },
    research: { enabled: false, lastAnsweredTs: null },
    inbox: { waiting: 3 },
    skills: [],
    layout: { cards: [] },
    plugins: { cards: [] },
  };

  /** The Plugins pages fetch their catalog; the shell fetches the dashboard payload. */
  function routeFetch(url: RequestInfo | URL): Response {
    if (String(url) === '/api/dashboard') return Response.json(PAYLOAD);
    return Response.json(catalog());
  }

  it('polls the dashboard payload itself when no host passes a count', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL) => routeFetch(url)));
    render(<Shell active="/marketplace" />);
    expect(await screen.findByText('3')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Inbox, 3 waiting' })).toBeInTheDocument();
  });

  it('shows the real waiting count on the Plugins page, replacing the fixed zero', async () => {
    window.history.replaceState({}, '', '/marketplace');
    vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL) => routeFetch(url)));
    render(<MarketplaceApp />);
    await screen.findByRole('heading', { level: 1, name: 'Find plugins' });
    expect(await screen.findByText('3')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Inbox, 3 waiting' })).toBeInTheDocument();
    window.history.replaceState({}, '', '/');
  });

  it('shows no count when the payload says nothing waits', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: RequestInfo | URL) =>
        String(url) === '/api/dashboard'
          ? Response.json({ ...PAYLOAD, inbox: { waiting: 0 } })
          : Response.json(catalog()),
      ),
    );
    render(<Shell active="/marketplace" />);
    await screen.findByRole('link', { name: 'Inbox' });
    expect(document.querySelector('.sh-rail .sh-count')).toBeNull();
  });

  it('keeps the count quiet when a poll fails, showing the last reading', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new Error('offline'))));
    render(<Shell active="/marketplace" />);
    // The failed tick is not a user action: the rail shows no badge and raises nothing.
    expect(screen.getByRole('link', { name: 'Inbox' })).toBeInTheDocument();
    expect(document.querySelector('.sh-rail .sh-count')).toBeNull();
  });
});

describe('the theme control from the rail on both routes', () => {
  const DATA: DashboardData = {
    version: '0.0.0-test',
    flags: { excelEnabled: false, calendarEnabled: false, endpointEnabled: false },
    sources: { connected: 0, total: 0, items: [] },
    sales: { enabled: false, mode: 'unconfigured', status: null },
    commitments: { enabled: false, mode: 'unavailable', status: null },
    research: { enabled: false, lastAnsweredTs: null },
    inbox: { waiting: 0 },
    skills: [],
    layout: { cards: [] },
    plugins: { cards: [] },
  };

  it('works on the Dashboard route', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async () => Response.json(DATA)));
    const { default: App } = await import('../App');
    render(<App />);
    await screen.findByRole('navigation', { name: 'Main' });
    await user.click(screen.getByRole('radio', { name: 'Momentuum blue theme' }));
    expect(localStorage.getItem(THEME_KEY)).toBe('momentuum');
    expect(document.documentElement.dataset.theme).toBe('momentuum');
  });

  it('works on the Plugins route', async () => {
    const user = userEvent.setup();
    window.history.replaceState({}, '', '/marketplace');
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: RequestInfo | URL) =>
        String(url) === '/api/dashboard'
          ? Response.json(DATA)
          : Response.json(catalog()),
      ),
    );
    render(<MarketplaceApp />);
    await screen.findByRole('navigation', { name: 'Main' });
    await user.click(screen.getByRole('radio', { name: 'Coforge theme' }));
    expect(localStorage.getItem(THEME_KEY)).toBe('coforge');
    window.history.replaceState({}, '', '/');
  });
});
