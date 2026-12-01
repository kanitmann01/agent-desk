// R24 (spec 022): with an open step the Get started strip renders above
// the tiles and each open step is one click; with every step done it does
// not render. The steps are the server's setup object, read as sent: the
// strip never decides on its own that a source is connected.
import { useState } from 'react';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../dashboard/Dashboard';
import type { DashboardData, PluginCard, SetupData, SetupStep } from '../types';

const NOOP_REFETCH = async () => {};
const NOOP_EXPIRED = () => {};
const STRIP_NAME = 'Three steps and your desk is ready';
const DISMISSED_KEY = 'agentdesk.setupDismissed';
const ASK_FIRST = [
  'Send email or messages',
  'Delete your data',
  'Uninstall a plugin',
  'Install a plugin',
];

const STEPS: SetupStep[] = [
  {
    id: 'ai', title: 'Add your AI key',
    reason: 'The assistant, your calendar breakdowns and memory all use it.',
    href: '/settings#ai', action: null, done: false,
  },
  {
    id: 'workbook', title: 'Open your sales workbook',
    reason: 'Your pipeline figure and the moves come from it.',
    href: '/settings#tools', action: '/sources/excel-watch/pick', done: false,
  },
  {
    id: 'calendar', title: 'Connect your calendar',
    reason: 'Today’s commitment and your digest come from it.',
    href: '/walkthrough/calendar', action: null, done: false,
  },
];

/** The setup object with the given steps marked done. */
function setupData(done: boolean[], sample = false,
                   sampleOffer = !done[1] && !done[2]): SetupData {
  return {
    sample, sampleOffer, askFirst: ASK_FIRST,
    steps: STEPS.map((step, index) => ({ ...step, done: done[index] })),
  };
}

const BASE: DashboardData = {
  version: '0.0.0-test',
  flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
  sources: { connected: 0, total: 3, items: [] },
  sales: { enabled: true, mode: 'unconfigured', status: null },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 0 },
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

/** The desk with the given setup object; an AI source row when asked for. */
function desk(setup: SetupData, aiSaved = false): DashboardData {
  const items = aiSaved
    ? [{ id: 'research-endpoint', status: 'connected', detail: 'AI connected.' }]
    : [];
  return { ...BASE, setup, sources: { ...BASE.sources, connected: aiSaved ? 1 : 0, items } };
}

/** Stub the two workbook calls: the picker's answer and a quiet connect. */
function stubWorkbook(path: string | null) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/pick')) return Response.json({ path });
    if (url === '/sources/excel-watch') {
      expect(JSON.parse(String(init?.body))).toEqual({ path });
      return Response.json({});
    }
    return Response.json({ key: 'sample_data', value: true });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe('the Get started strip (R24)', () => {
  it('renders above the tiles with the three steps in order, none done', () => {
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    expect(strip).toHaveTextContent('0 of 3 done');
    // The steps come in the server's order, the first open one current.
    const rows = within(strip.querySelector('.gs-steps') as HTMLElement).getAllByRole('listitem');
    expect(rows.map((row) => row.querySelector('.gs-title')?.textContent)).toEqual(STEPS.map((step) => step.title));
    expect(rows[0]).toHaveAttribute('aria-current', 'step');
    expect(rows[1]).not.toHaveAttribute('aria-current');
    // Above the tiles: the pipeline cell follows the strip in the document.
    const hero = document.querySelector('.cell-hero');
    expect(hero).not.toBeNull();
    expect(strip.compareDocumentPosition(hero as Element) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // The Decisions cell does not repeat what the strip already asks.
    const decisions = screen.getByRole('region', { name: 'Needs a decision' });
    expect(within(decisions).queryByText('Add your AI key')).toBeNull();
    expect(within(decisions).queryByText('Ask your first question')).toBeNull();
  });

  it('lists what the desk never does without asking, from the server list', () => {
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    expect(strip).toHaveTextContent('The desk never does these without asking:');
    const list = within(strip).getByRole('list', { name: 'Never without asking' });
    expect(within(list).getAllByRole('listitem').map((item) => item.textContent)).toEqual(ASK_FIRST);
    // The old hand-copied sentence is gone: the list is the only copy.
    expect(strip).not.toHaveTextContent('uninstalling a plugin, or installing a new plugin');
  });

  it('renders the list the server sends, not a sentence of its own', () => {
    const sent = ['First thing it asks about', 'Second thing it asks about'];
    render(<Dashboard data={desk({ ...setupData([false, false, false]), askFirst: sent })} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    const list = within(strip).getByRole('list', { name: 'Never without asking' });
    expect(within(list).getAllByRole('listitem').map((item) => item.textContent)).toEqual(sent);
    expect(within(list).queryByText('Send email or messages')).toBeNull();
  });

  it('makes each open step one click', () => {
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    expect(within(strip).getByRole('link', { name: 'Add' })).toHaveAttribute('href', '/settings#ai');
    expect(within(strip).getByRole('button', { name: 'Open' })).toBeInTheDocument();
    expect(within(strip).getByRole('link', { name: 'Connect' })).toHaveAttribute('href', '/walkthrough/calendar');
    expect(screen.getAllByRole('button', { name: 'Open' })).toHaveLength(1);
    expect(screen.queryByRole('button', { name: 'Connect a workbook' })).toBeNull();
    expect(screen.queryByLabelText('Workbook path')).toBeNull();
    // The strip holds no primary: the question bar keeps the one solid action.
    expect(strip.querySelector('.btn-primary')).toBeNull();
  });

  it('offers Connect Outlook on the calendar step when the server sends its status', () => {
    const setup = { ...setupData([false, false, false]), outlook: {
      configured: true, connected: false, account: '', error: '', adminConsentUrl: '', syncedTs: null,
    } };
    render(<Dashboard data={desk(setup)} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    expect(within(strip).getByRole('link', { name: 'Connect Outlook' }))
      .toHaveAttribute('href', '/sources/calendar-bridge/microsoft/connect');
    expect(within(strip).queryByRole('link', { name: 'Connect' })).toBeNull();
  });

  it('marks a done step and moves the current mark to the next open one', () => {
    render(<Dashboard data={desk(setupData([true, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    expect(strip).toHaveTextContent('1 of 3 done');
    const rows = within(strip.querySelector('.gs-steps') as HTMLElement).getAllByRole('listitem');
    expect(rows[0]).toHaveClass('is-done');
    expect(rows[0]).toHaveTextContent('Done');
    expect(within(rows[0]).queryByRole('link', { name: 'Add' })).toBeNull();
    expect(rows[1]).toHaveAttribute('aria-current', 'step');
  });

  it('opens the workbook picker from its step and connects what comes back', async () => {
    const path = 'C:\\books\\sales.xlsx';
    const fetchMock = stubWorkbook(path);
    const onRefetch = vi.fn(NOOP_REFETCH);
    const user = userEvent.setup();
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={onRefetch} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    await user.click(within(strip).getByRole('button', { name: 'Open' }));
    // The What changed card's own ledger read and the learned strip's own
    // read ride the stub; the workbook calls are what this test pins.
    const workbookCalls = fetchMock.mock.calls
      .map(([url]) => String(url))
      .filter((url) => url !== '/api/ledger?limit=10' && url !== '/api/profile/learned');
    expect(workbookCalls).toEqual([
      '/sources/excel-watch/pick', '/sources/excel-watch',
    ]);
    expect(onRefetch).toHaveBeenCalled();
  });

  it('offers the upload and typed path when the file dialog cannot open', async () => {
    const sentence = 'The file dialog could not open on this computer. Upload the file instead.';
    vi.stubGlobal('fetch', vi.fn(async () => Response.json(
      { error: 'config:picker-unavailable', message: sentence }, { status: 503 })));
    const user = userEvent.setup();
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    const strip = screen.getByRole('region', { name: STRIP_NAME });
    expect(within(strip).getByRole('button', { name: 'Open' })).toBeInTheDocument();
    await user.click(within(strip).getByRole('button', { name: 'Open' }));
    expect(await within(strip).findByText(sentence)).toBeInTheDocument();
    expect(within(strip).getByLabelText('Workbook file')).toBeVisible();
    expect(within(strip).getByLabelText('Workbook path')).toBeVisible();
    expect(within(strip).getByRole('button', { name: 'Open' })).toBeInTheDocument();
  });

  it('offers sample data while nothing is connected, and a way to hide it while it is in use', async () => {
    const user = userEvent.setup();
    const first = stubWorkbook(null);
    const onRefetch = vi.fn(NOOP_REFETCH);
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={onRefetch} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByRole('button', { name: 'Hide sample data' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Try it with sample data' }));
    // The What changed card's own ledger read rides the stub; the
    // toggle call is what this test pins.
    const toggleCall = first.mock.calls.find(([url]) => String(url) === '/settings/toggle');
    expect(toggleCall).toBeDefined();
    expect(JSON.parse(String(toggleCall?.[1]?.body))).toEqual({ key: 'sample_data' });
    expect(onRefetch).toHaveBeenCalledTimes(1);

    // The switch answered and the desk now reports the sample set in use.
    cleanup();
    const second = stubWorkbook(null);
    render(<Dashboard data={desk(setupData([false, false, false], true))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.getByText('You are looking at sample data.'));
    expect(screen.queryByRole('button', { name: 'Try it with sample data' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Hide sample data' }));
    // The What changed card's own ledger read rides the stub; the
    // toggle call is what this test pins.
    const hideToggle = second.mock.calls.find(([url]) => String(url) === '/settings/toggle');
    expect(hideToggle).toBeDefined();
    expect(JSON.parse(String(hideToggle?.[1]?.body))).toEqual({ key: 'sample_data' });

    // The offer waits for a real source, not for the AI step: with the
    // key saved and no workbook or calendar it still shows.
    cleanup();
    render(<Dashboard data={desk(setupData([true, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.getByRole('button', { name: 'Try it with sample data' })).toBeInTheDocument();

    // A real workbook or calendar is what withdraws it.
    cleanup();
    render(<Dashboard data={desk(setupData([false, true, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByRole('button', { name: 'Try it with sample data' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Hide sample data' })).toBeNull();
  });

  it('keeps the sample switch\'s dot and both labels in one row container', async () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})));
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    fireEvent.click(screen.getByRole('button', { name: 'Try it with sample data' }));
    const busy = await screen.findByRole('button', { name: 'Turning on the sample data...' });
    const dot = busy.querySelector(':scope > .btn-busy-dot');
    const labels = busy.querySelector(':scope > .btn-labels');
    expect(dot).not.toBeNull();
    expect(labels).not.toBeNull();
    expect(labels?.querySelectorAll(':scope > .btn-label')).toHaveLength(2);
    // The dot and the label grid are siblings, so the inline-grid row
    // keeps them on the same line with the sentence's baseline.
    expect(labels?.parentElement).toBe(busy);
  });

  it('says so when the sample switch does not answer', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ error: 'settings are not available' }, { status: 503 })));
    const user = userEvent.setup();
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    await user.click(screen.getByRole('button', { name: 'Try it with sample data' }));
    expect(await screen.findByText('Sample data did not turn on. Try again.')).toBeInTheDocument();
  });

  it('hides on Not now for this sitting, and the header brings it back with focus', async () => {
    const user = userEvent.setup();
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    await user.click(screen.getByRole('button', { name: 'Not now' }));
    expect(screen.queryByRole('region', { name: STRIP_NAME })).toBeNull();
    expect(sessionStorage.getItem(DISMISSED_KEY)).toBe('1');
    // The header says how much is left instead of showing the strip.
    await user.click(screen.getByRole('button', { name: 'Finish setup, 3 steps left' }));
    const strip = await screen.findByRole('region', { name: STRIP_NAME });
    await waitFor(() => expect(strip).toHaveFocus());
    expect(sessionStorage.getItem(DISMISSED_KEY)).toBeNull();
    expect(screen.queryByRole('button', { name: /Finish setup/ })).toBeNull();
  });

  it('remembers the dismissal for this sitting', () => {
    sessionStorage.setItem(DISMISSED_KEY, '1');
    render(<Dashboard data={desk(setupData([false, true, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByRole('region', { name: STRIP_NAME })).toBeNull();
    expect(screen.getByRole('button', { name: 'Finish setup, 2 steps left' })).toBeInTheDocument();
  });

  it('does not render once every step is done', () => {
    render(<Dashboard data={desk(setupData([true, true, true]), true)} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByRole('region', { name: STRIP_NAME })).toBeNull();
    expect(screen.queryByRole('button', { name: /Finish setup/ })).toBeNull();
    expect(screen.queryByRole('button', { name: /sample data/ })).toBeNull();
  });

  it('leaves the plugin wizard on the Plugins page, not in the header', () => {
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByRole('button', { name: 'Add plugin' })).toBeNull();
    expect(document.querySelector('form[action="/wizard/start"]')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Customize' })).toBeNull();
  });
});

describe('the question bar without an AI (spec 022)', () => {
  it('offers Connect your AI and sends nothing', () => {
    const fetchMock = stubWorkbook(null);
    render(<Dashboard data={desk(setupData([false, false, false]))} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.getByRole('link', { name: 'Connect your AI' })).toHaveAttribute('href', '/settings#ai');
    expect(screen.getByText('Add your AI key to ask.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Research' })).toBeNull();
    const field = screen.getByRole('textbox', { name: 'Research question' });
    fireEvent.change(field, { target: { value: 'What moved today?' } });
    fireEvent.keyDown(field, { key: 'Enter' });
    // Nothing was sent anywhere: the What changed card's own ledger read
    // rides the stub, but no ask went out.
    expect(fetchMock.mock.calls.filter(([url]) => String(url) === '/research'))
      .toHaveLength(0);
    // The question is kept, not thrown away.
    expect(field).toHaveValue('What moved today?');
  });

  it('goes back to asking once a key is saved', () => {
    render(<Dashboard data={desk(setupData([true, false, false]), true)} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByRole('link', { name: 'Connect your AI' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Research' })).toBeInTheDocument();
  });
});

// Finding 8: a tracker workbook connect ticks the strip at once. The
// tracker's own sheet is the same connect walk, so its confirm must drive
// the same refetch the strip renders from, never the 8 second poll.
function trackerCard(): PluginCard {
  return {
    id: 'excel-report',
    title: 'Workbook tracker',
    version: '0.1.0',
    pilot: false,
    state: 'enabled',
    freshness: 'setup',
    cause: '',
    payload: {
      elements: [],
      setup: { pluginId: 'excel-report', instanceId: 'main', name: 'Workbook tracker', step: 'source' },
    },
  };
}

function trackerDesk(workbookDone: boolean): DashboardData {
  const base = desk(setupData([false, workbookDone, false]));
  return {
    ...base,
    layout: { cards: [...base.layout.cards, { key: 'excel-report', title: null }] },
    plugins: { cards: workbookDone ? [] : [trackerCard()] },
  };
}

/** The desk after a tracker connect: its own refetch returns the connect. */
function TrackerTicksStrip() {
  const [data, setData] = useState<DashboardData>(trackerDesk(false));
  return (
    <Dashboard
      data={data}
      onRefetch={async () => { setData(trackerDesk(true)); }}
      onExpired={NOOP_EXPIRED}
    />
  );
}

it('ticks the Get started strip at once when the tracker connects a workbook', async () => {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/widgets/settings')) return Response.json({ suggest_headers_only: false });
    if (url.endsWith('/pick')) {
      return Response.json({
        preview: { sheet: 'Data', headers: ['Region', 'Booked'], rows: [['East', '10'], ['West', '5']] },
      });
    }
    if (url.endsWith('/suggest')) return Response.json({ available: true, proposals: [] });
    if (url.endsWith('/confirm')) return Response.json({ step: 'done' });
    return Response.json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  const user = userEvent.setup();
  render(<TrackerTicksStrip />);
  const strip = screen.getByRole('region', { name: STRIP_NAME });
  expect(strip).toHaveTextContent('0 of 3 done');

  await user.click(screen.getByRole('button', { name: 'Set up' }));
  const dialog = screen.getByRole('dialog', { name: 'Set up this tracker' });
  await user.click(within(dialog).getByRole('button', { name: 'Open a workbook' }));
  await user.click(await screen.findByRole('button', { name: 'Booked' }));
  await user.click(screen.getByRole('radio', { name: 'Row label' }));
  await user.click(screen.getByRole('button', { name: 'Region' }));
  await user.click(within(dialog).getByRole('button', { name: 'Continue' }));
  await user.click(within(dialog).getByRole('button', { name: 'Confirm' }));

  // No timer ran: the only thing that could have changed the strip is the
  // connect's own refetch.
  await waitFor(() => expect(strip).toHaveTextContent('1 of 3 done'));
  const rows = within(strip.querySelector('.gs-steps') as HTMLElement).getAllByRole('listitem');
  expect(rows[1]).toHaveClass('is-done');
  expect(rows[1]).not.toHaveAttribute('aria-current');
});
