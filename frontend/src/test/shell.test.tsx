// The shell ticket's behavior suite: the rail, the hero band, the
// research command bar and the centered app states, on the warm-paper
// system. Rendering-level checks: the effects wrappers are gone, the
// honest copy and the keyboard behaviors stay.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import CommandBar from '../components/CommandBar';
import Dashboard from '../dashboard/Dashboard';
import Shell from '../shell/Shell';
import { dateLineFor, greetingFor } from '../fmt';
import { AGENT_INITIALS, AGENT_NAME } from '../face/name';
import type { DashboardData, SetupData } from '../types';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '..', '..', '..');
const navigation = JSON.parse(readFileSync(
  resolve(repoRoot, 'src', 'nexuusbot', 'server', 'static', 'navigation.json'),
  'utf8',
)) as Array<{ href: string; icon: string }>;
const spaSheet = readFileSync(resolve(here, '..', 'index.css'), 'utf8');
const shellSheet = readFileSync(resolve(here, '..', 'shell', 'shell.css'), 'utf8');
const serverPages = readFileSync(
  resolve(repoRoot, 'src', 'nexuusbot', 'server', 'pages.py'),
  'utf8',
);
const serverSheet = /STYLES = """(.*?)"""/s.exec(serverPages)?.[1] ?? '';

const DATA: DashboardData = {
  version: '0.0.0-test',
  flags: { excelEnabled: false, calendarEnabled: false, endpointEnabled: false },
  sources: { connected: 1, total: 3, items: [] },
  sales: { enabled: true, mode: 'unconfigured', status: null },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 2 },
  skills: [],
  layout: {
    cards: [
      { key: 'sales', title: null },
      { key: 'commitments', title: null },
      { key: 'research', title: null },
      { key: 'skills', title: null },
    ],
  },
  plugins: { cards: [] },
};

/** A fresh desk's setup object, as the server reports it (spec 022). */
const COLD_SETUP: SetupData = {
  sample: false,
  sampleOffer: true,
  steps: [
    { id: 'ai', title: 'Add your AI key', reason: 'The assistant uses it.', href: '/settings#ai', action: null, done: false },
    { id: 'workbook', title: 'Open your sales workbook', reason: 'Your pipeline figure comes from it.', href: '/settings#tools', action: '/sources/excel-watch/pick', done: false },
    { id: 'calendar', title: 'Connect your calendar', reason: 'Your digest comes from it.', href: '/walkthrough/calendar', action: null, done: false },
  ],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  // The rail collapse persists by design; tests start from a neutral rail.
  localStorage.removeItem('agentdesk.railCollapsed');
});

// The hero tests pin the clock so a minute rollover between render and
// assertion cannot flake the greeting or the date line.
const NOON = new Date(2026, 10, 12, 12, 0, 0);
function pinClock() {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(NOON);
}

describe('the rail', () => {
  it('renders the brand as plain text and the nine daily entries', () => {
    render(<Shell inboxWaiting={2} />);
    // The brand carries no gradient: a plain span in the ink.
    const brand = document.querySelector<HTMLElement>('.sh-brand-name');
    expect(brand).toHaveTextContent(AGENT_NAME);
    expect(brand?.style.backgroundImage).toBe('');
    const nav = screen.getByRole('navigation', { name: 'Main' });
    expect(nav).toHaveTextContent('Dashboard');
    expect(nav).toHaveTextContent('Inbox');
    expect(nav).toHaveTextContent('Calendar');
    expect(nav).toHaveTextContent('Assistant');
    expect(nav).toHaveTextContent('Agents');
    expect(nav).toHaveTextContent('Settings');
    // The marketplace is the Plugins page (spec 022): one SPA surface
    // with a deep-linkable route, not a server page.
    expect(screen.getByRole('link', { name: 'Plugins' })).toHaveAttribute(
      'href',
      '/marketplace',
    );
    // Activity and Capabilities moved under Settings: the rail
    // carries the surfaces a person uses every day, not every URL.
    for (const retired of ['Activity', 'Capabilities']) {
      expect(screen.queryByText(retired)).toBeNull();
    }
    expect(screen.getByText('2')).toBeInTheDocument();
  });

  it('shows no inbox count when nothing waits', () => {
    render(<Shell inboxWaiting={0} />);
    expect(document.querySelector('.sh-rail .sh-count')).toBeNull();
  });

  it('keeps every entry label in its own span and names the avatar', () => {
    render(<Shell inboxWaiting={2} />);
    expect(document.querySelectorAll('.sh-rail-label')).toHaveLength(9);
    // The avatar is a 30px square: its initials can be elided, so the
    // same name the user line carries is the reachable title, and the
    // initials are the approved ones.
    expect(document.querySelector('.sh-rail .sh-user .sh-avatar'))
      .toHaveAttribute('title', AGENT_NAME);
    expect(document.querySelector('.sh-rail .sh-user .sh-avatar'))
      .toHaveTextContent(AGENT_INITIALS);
  });

  it('keeps Memory and Mail on the rail', () => {
    render(<Shell inboxWaiting={0} />);
    const nav = screen.getByRole('navigation', { name: 'Main' });
    for (const [name, href] of [
      ['Memory', '/memory'],
      ['Mail', '/mail'],
    ] as Array<[string, string]>) {
      const link = screen.getByRole('link', { name });
      expect(link).toHaveAttribute('href', href);
      expect(nav).toContainElement(link);
    }
  });

  it('carries Agents beside Assistant as a server page', () => {
    render(<Shell inboxWaiting={0} />);
    const nav = screen.getByRole('navigation', { name: 'Main' });
    const link = screen.getByRole('link', { name: 'Agents' });
    expect(link).toHaveAttribute('href', '/agents');
    expect(nav).toContainElement(link);
    // The entry sits directly after its neighbour Assistant, keeps its
    // distinct stroke icon, and like Assistant is a server page:
    // the SPA never marks it current.
    const assistant = screen.getByRole('link', { name: 'Assistant' });
    expect(link.previousElementSibling).toBe(assistant);
    expect(link.querySelector('.sh-rail-icon path')).toHaveAttribute(
      'd', navigation.find((entry) => entry.href === '/agents')?.icon,
    );
    expect(assistant.querySelector('.sh-rail-icon path')).toHaveAttribute(
      'd', navigation.find((entry) => entry.href === '/assistant')?.icon,
    );
    expect(link).not.toHaveAttribute('aria-current');
  });

  it('carries a collapse control that announces its state', () => {
    render(<Shell inboxWaiting={0} />);
    // The rail starts expanded, and the button expands the nav, so the
    // initial state is expanded.
    const toggle = screen.getByRole('button', { name: 'Collapse navigation' });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
  });

  it('collapses on click, keeps named links and the count, and persists', async () => {
    const user = userEvent.setup();
    render(
      <div className="app">
        <Shell inboxWaiting={4} />
      </div>,
    );
    const toggle = screen.getByRole('button', { name: 'Collapse navigation' });
    await user.click(toggle);
    const app = document.querySelector('.app') as HTMLElement;
    expect(app).toHaveClass('rail-collapsed');
    // The button expands the nav: a collapsed rail announces collapsed.
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).toHaveAttribute('aria-label', 'Expand navigation');
    // The visible labels hide when collapsed, so each link carries its
    // own accessible name; the Inbox link names its waiting count.
    expect(screen.getByRole('link', { name: 'Inbox, 4 waiting' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Settings' })).toBeInTheDocument();
    // The inbox count stays visible while the labels hide: it is the
    // one signal worth keeping on a collapsed rail.
    expect(document.querySelector('.sh-rail .sh-count')).not.toBeNull();
    expect(localStorage.getItem('agentdesk.railCollapsed')).toBe('1');

    await user.click(toggle);
    expect(app).not.toHaveClass('rail-collapsed');
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(localStorage.getItem('agentdesk.railCollapsed')).toBe('0');
  });

  it('opens collapsed when the stored state says so', () => {
    localStorage.setItem('agentdesk.railCollapsed', '1');
    render(
      <div className="app">
        <Shell inboxWaiting={0} />
      </div>,
    );
    expect(document.querySelector('.app')).toHaveClass('rail-collapsed');
    const toggle = screen.getByRole('button', { name: 'Expand navigation' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
  });
});

// Ticket 035-18: the shared shell keeps distinct collapsed stroke icons and
// a theme footer that fits the narrow column, on SPA and server surfaces.
describe('the collapsed rail reads at a glance', () => {
  it('gives every entry its own decorative 16px stroke icon', () => {
    render(<Shell inboxWaiting={2} />);
    const icons = Array.from(document.querySelectorAll('.sh-rail .sh-rail-icon'));
    expect(icons).toHaveLength(navigation.length);
    expect(document.querySelector('.sh-rail .sh-rail-mark')).toBeNull();
    const paths = icons.map((icon) => icon.querySelector('path')?.getAttribute('d'));
    expect(paths).toEqual(navigation.map((entry) => entry.icon));
    expect(new Set(paths).size, `duplicate icons: ${paths.join(' ')}`).toBe(paths.length);
    for (const icon of icons) {
      expect(icon).toHaveAttribute('viewBox', '0 0 24 24');
      expect(icon).toHaveAttribute('width', '16');
      expect(icon).toHaveAttribute('height', '16');
      expect(icon).toHaveAttribute('fill', 'none');
      expect(icon).toHaveAttribute('stroke', 'currentColor');
      expect(icon).toHaveAttribute('stroke-width', '1.7');
      expect(icon).toHaveAttribute('stroke-linecap', 'round');
      expect(icon).toHaveAttribute('aria-hidden', 'true');
      expect(icon.textContent).toBe('');
    }
  });

  it('flips the toggle glyph toward the next action in both sheets', () => {
    for (const [name, sheet, selector] of [
      ['the SPA shell sheet', shellSheet, '.sh-rail-toggle'],
      ['the server sheet', serverSheet, '.rail-toggle'],
    ] as Array<[string, string, string]>) {
      expect(sheet, `${name} has no short glyph transition`).toContain(
        `${selector} svg{transition:transform var(--dur) ease}`,
      );
      expect(sheet, `${name} does not flip the collapsed glyph`).toContain(
        `.rail-collapsed ${selector} svg{transform:rotate(180deg)}`,
      );
    }
    for (const [name, sheet] of [
      ['the SPA sheet', spaSheet],
      ['the server sheet', serverSheet],
    ] as Array<[string, string]>) {
      expect(sheet, `${name} does not shorten transitions for reduced motion`).toMatch(
        /@media \(prefers-reduced-motion:reduce\)\{\s*\*,\*::before,\*::after\{transition-duration:0\.01ms!important/,
      );
    }
  });

  it('pins the shared navigation order used by the server fallback', () => {
    expect(navigation.map((entry) => entry.href)).toEqual([
      '/', '/inbox', '/calendar', '/assistant', '/agents', '/memory', '/mail',
      '/marketplace', '/settings',
    ]);
    expect(serverPages).toContain('with_name("static") / "navigation.json"');
    expect(serverPages).toContain('for item in _NAVIGATION:');
  });

  it('collapses the theme footer in the SPA and server sheets', () => {
    const footerRules = [
      '.rail-collapsed .sh-rail-theme{flex-direction:column;flex-wrap:wrap;align-items:center;justify-content:center;gap:8px;padding:10px 0}',
      '.rail-collapsed .sh-rail-theme-label{display:none}',
      '.rail-collapsed .sh-rail .theme-strip{flex-direction:column;align-items:center;gap:8px}',
    ];
    for (const [name, sheet] of [
      ['the SPA sheet', spaSheet],
      ['the shell sheet', shellSheet],
      ['the server sheet', serverSheet],
    ] as Array<[string, string]>) {
      for (const rule of footerRules) expect(sheet, `${name} misses ${rule}`).toContain(rule);
    }
  });

  it('keeps the collapsed column at 68px in both sheets', () => {
    for (const [name, sheet] of [
      ['the SPA sheet', spaSheet],
      ['the server sheet', serverSheet],
    ] as Array<[string, string]>) {
      expect(sheet, `${name} moved the collapsed width`).toContain(
        '.app.rail-collapsed{grid-template-columns:68px 1fr}',
      );
    }
  });
});

describe('the hero band', () => {
  it('greets in one plain display line with the honest source line', () => {
    pinClock();
    render(<Dashboard data={DATA} onRefetch={async () => {}} onExpired={() => {}} />);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      greetingFor(NOON),
    );
    // The eyebrow kicker is banned by the design contract.
    expect(document.querySelector('.hero-eyebrow')).toBeNull();
    expect(screen.getByText(dateLineFor(NOON))).toBeInTheDocument();
    expect(screen.getByText('Live: 1 of 3 sources connected.')).toBeInTheDocument();
  });

  it('says plainly when nothing is connected', () => {
    pinClock();
    const cold = {
      ...DATA,
      sources: { connected: 0, total: 3, items: [] },
      setup: COLD_SETUP,
    };
    render(<Dashboard data={cold} onRefetch={async () => {}} onExpired={() => {}} />);
    expect(screen.getByRole('region', { name: 'Today' })).toBeInTheDocument();
    // The setup steps live in the Get started strip (spec 022): the
    // workbook through the server's picker, the calendar through its walk.
    const strip = screen.getByRole('region', { name: 'Three steps and your desk is ready' });
    expect(within(strip).getByRole('button', { name: 'Open' })).toBeInTheDocument();
    expect(within(strip).getByRole('link', { name: 'Connect' })).toHaveAttribute('href', '/walkthrough/calendar');
    expect(screen.queryByText(/Not connected yet/)).toBeNull();
  });

  it('asks to turn research on when the payload says it is off', () => {
    pinClock();
    const off = { ...DATA, research: { enabled: false, lastAnsweredTs: null } };
    render(<Dashboard data={off} onRefetch={async () => {}} onExpired={() => {}} />);
    const region = screen.getByRole('region', { name: 'Today' });
    expect(region).toHaveTextContent('Turn research back on');
    expect(region).toHaveTextContent('off in settings');
    expect(screen.queryByText('Ask your first question')).toBeNull();
  });
});

describe('the research command bar', () => {
  it('disables Research until the question has a word', async () => {
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={vi.fn().mockResolvedValue(true)} />);
    const field = screen.getByLabelText('Research question');
    const send = screen.getByRole('button', { name: 'Research' });
    // An empty question has nothing to send, so the control says so
    // before it is pressed, not after a press that goes nowhere.
    expect(send).toBeDisabled();
    await user.type(field, '   ');
    expect(send).toBeDisabled();
    await user.type(field, 'Who sells to Meridian?');
    expect(send).toBeEnabled();
    await user.clear(field);
    expect(send).toBeDisabled();
  });

  it('shows saved asks as chips above the field and fills the field when chosen', async () => {
    const user = userEvent.setup();
    render(
      <CommandBar
        busy={false}
        savedAsks={[{ id: 1, name: 'Monday numbers' }, { id: 2, name: 'Standup notes' }]}
        onAsk={vi.fn().mockResolvedValue(true)}
      />,
    );
    const field = screen.getByLabelText('Research question');
    const chip = screen.getByRole('button', { name: 'Monday numbers' });
    // The chip row is above the field, not beside or below it.
    expect(chip.closest('.cmd-chips')!.compareDocumentPosition(field) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await user.click(chip);
    expect(field).toHaveValue('Monday numbers');
    expect(field).toHaveFocus();
  });

  it('reaches a saved-ask chip by keyboard and fills the field without sending', async () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    const user = userEvent.setup();
    render(<CommandBar busy={false} savedAsks={[{ id: 1, name: 'Monday numbers' }]} onAsk={onAsk} />);
    const chip = screen.getByRole('button', { name: 'Monday numbers' });
    chip.focus();
    expect(chip).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(screen.getByLabelText('Research question')).toHaveValue('Monday numbers');
    expect(onAsk).not.toHaveBeenCalled();
  });

  it('disables saved-ask chips while an ask is in flight', async () => {
    const user = userEvent.setup();
    render(<CommandBar busy savedAsks={[{ id: 1, name: 'Monday numbers' }]} onAsk={vi.fn().mockResolvedValue(true)} />);
    const chip = screen.getByRole('button', { name: 'Monday numbers' });
    expect(chip).toBeDisabled();
    await user.click(chip);
    expect(screen.getByLabelText('Research question')).toHaveValue('');
  });

  it('draws no chip row when there are no saved asks', () => {
    render(<CommandBar busy={false} savedAsks={[]} onAsk={vi.fn().mockResolvedValue(true)} />);
    expect(document.querySelector('.cmd-chips')).toBeNull();
  });

  it('sends nothing when Enter is pressed in a blank field', async () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={onAsk} />);
    const field = screen.getByLabelText('Research question');
    await user.type(field, '   {Enter}');
    expect(onAsk).not.toHaveBeenCalled();
    expect(field).toHaveValue('   ');
  });

  it('keeps the accessible name Research in both states', async () => {
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={vi.fn().mockResolvedValue(true)} />);
    const field = screen.getByLabelText('Research question');
    const send = screen.getByRole('button', { name: 'Research' });
    expect(send).toHaveAccessibleName('Research');
    await user.type(field, 'What changed this week?');
    expect(send).toBeEnabled();
    expect(send).toHaveAccessibleName('Research');
  });

  it('asks from a typed question when Research is pressed', async () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={onAsk} />);
    const field = screen.getByLabelText('Research question');
    await user.type(field, 'What changed this week?');
    await user.click(screen.getByRole('button', { name: 'Research' }));
    expect(onAsk).toHaveBeenCalledWith('What changed this week?');
  });

  it('asks on Enter and clears only when answered', async () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={onAsk} />);
    const field = screen.getByLabelText('Research question');
    await user.type(field, 'Who sells to Meridian?{Enter}');
    expect(onAsk).toHaveBeenCalledWith('Who sells to Meridian?');
    expect(await screen.findByLabelText('Research question')).toHaveValue('');
  });

  it('keeps the question when the ask did not answer', async () => {
    const onAsk = vi.fn().mockResolvedValue(false);
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={onAsk} />);
    const field = screen.getByLabelText('Research question');
    await user.type(field, 'Partial context{Enter}');
    expect(await screen.findByLabelText('Research question')).toHaveValue('Partial context');
  });

  it('does not ask on Shift+Enter', async () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    const user = userEvent.setup();
    render(<CommandBar busy={false} onAsk={onAsk} />);
    const field = screen.getByLabelText('Research question');
    await user.type(field, 'a{Shift>}{Enter}{/Shift}');
    expect(onAsk).not.toHaveBeenCalled();
  });

  it('names the research field and uses the search mark', () => {
    render(<CommandBar busy={false} onAsk={vi.fn().mockResolvedValue(true)} />);
    const field = screen.getByLabelText('Research question');
    expect(field).toHaveAttribute('name', 'question');
    expect(field).toHaveAttribute('autocomplete', 'off');
    const mark = document.querySelector('.cmd-icon');
    expect(mark?.querySelector('circle')).not.toBeNull();
    expect(mark?.innerHTML ?? '').not.toContain('M12 3');
  });

  it('renders a real disabled send button and no effect canvases', () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    render(<CommandBar busy onAsk={onAsk} />);
    expect(screen.getByRole('button', { name: /Research/i })).toBeDisabled();
    expect(document.querySelector('.cmd canvas')).toBeNull();
  });

  it('states the pause instead of inviting a question when research is off', () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    render(<CommandBar busy={false} disabled onAsk={onAsk} />);
    expect(screen.getByLabelText('Research question')).toBeDisabled();
    expect(screen.getByRole('button', { name: /Research/i })).toBeDisabled();
    expect(document.querySelector('.cmd-hint')).toHaveTextContent(
      'Research is turned off in settings.',
    );
    expect(onAsk).not.toHaveBeenCalled();
  });

  it('keeps the pause reason and Settings action visible when the hint is hidden', () => {
    render(<CommandBar busy={false} disabled onAsk={vi.fn().mockResolvedValue(true)} />);
    const recovery = screen.getByRole('status');
    expect(recovery).toHaveTextContent('Research is turned off in settings.');
    expect(screen.getByRole('link', { name: 'Open Settings' })).toHaveAttribute('href', '/settings#endpoint');
  });

  it('explains Enter with no AI connection and keeps the typed question', async () => {
    const onAsk = vi.fn().mockResolvedValue(true);
    const user = userEvent.setup();
    render(<CommandBar busy={false} needsAi onAsk={onAsk} />);
    const field = screen.getByLabelText('Research question');
    await user.type(field, 'Biggest open deal?{Enter}');
    expect(onAsk).not.toHaveBeenCalled();
    expect(field).toHaveValue('Biggest open deal?');
    expect(screen.getByRole('status')).toHaveTextContent('No AI connection.');
    expect(screen.getByRole('link', { name: 'Choose a connection' })).toHaveAttribute('href', '/settings#ai');
  });
});

describe('the centered app states', () => {
  it('holds the bento skeleton and a quiet loading line while the payload arrives', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => {})),
    );
    render(<App />);
    const status = await screen.findByRole('status');
    expect(status).toHaveTextContent('Reading the dashboard…');
    expect(status).toHaveAttribute('aria-busy', 'true');
    // The shell and the brief's geometry, not a centered text card.
    const main = document.getElementById('dashboard-main');
    expect(main).toHaveAttribute('aria-busy', 'true');
    expect(document.querySelector('.brief')).not.toBeNull();
    expect(document.querySelector('.cell-hero')).not.toBeNull();
    expect(document.querySelector('.center-card')).toBeNull();
  });

  it('shows the session-expired view on a 401', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 401 })),
    );
    render(<App />);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Session required');
    expect(screen.getByRole('heading', { name: 'Session required' })).toHaveFocus();
    // A reload only leads back to the same refusal; the notice names the
    // next step instead of offering a button that cannot succeed.
    expect(alert).toHaveTextContent('Open Nexuus Bot from its shortcut to get a fresh link.');
    expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull();
  });

  it('shows the load-failed view when the server is unreachable', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 503, statusText: 'unavailable' })),
    );
    render(<App />);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('The dashboard did not load');
    expect(screen.getByRole('heading', { name: 'The dashboard did not load' })).toHaveFocus();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled();
  });

  it('renders the dashboard once the payload is in', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        Response.json(DATA),
      ),
    );
    render(<App />);
    // The rail and the greeting exist only in the dashboard tree, never
    // in a centered state.
    expect(await screen.findByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(document.getElementById('dashboard-main')).toHaveAttribute('tabindex', '-1');
    expect(document.querySelector('.hero-title')).toHaveTextContent(
      greetingFor(new Date()),
    );
  });

  it('reports the dashboard view exactly once after the first load', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => Response.json(DATA));
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);
    expect(await screen.findByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    await waitFor(() => {
      const reports = fetchMock.mock.calls.filter(
        ([url]) => String(url) === '/api/dashboard/view',
      );
      expect(reports).toHaveLength(1);
      expect(reports[0][1]?.method).toBe('POST');
    });
    // The report never blocks the surface: the dashboard is still on screen.
    expect(document.querySelector('.hero-title')).toBeInTheDocument();
  });
});
