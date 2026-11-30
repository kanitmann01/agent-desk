// Ticket 035-5: while the Get started strip is out of the way, the
// unconfigured Pipeline and Moves tiles offer Connect a workbook through
// the one shared walk (the server's picker, never a typed path), and a
// configured Pipeline head offers Change workbook on the same walk; the
// change needs no new endpoint because registering a new path re-points
// the watch. With the strip visible the tiles render as today: the strip
// owns the entry point (the digest cell's rule).
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Brief from '../dashboard/Brief';
import type { DashboardData, SetupData, SetupStep } from '../types';

const NOOP_EXPIRED = () => {};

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

const OPEN_SETUP: SetupData = { sample: false, sampleOffer: true, steps: STEPS };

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
    ],
  },
  plugins: { cards: [] },
};

const CONFIGURED: DashboardData = {
  ...BASE,
  sources: { connected: 1, total: 3, items: [{ id: 'excel-watch', status: 'connected', detail: '' }] },
  sales: {
    enabled: true,
    mode: 'live',
    status: { configured: true, state: 'healthy', path: 'C:\\books\\sales.xlsx', rowsSeen: 12 },
  },
};

/** The brief with an open Get started strip the user has put away. */
function show(data: DashboardData, dismissed = true) {
  return render(
    <Brief
      data={{ ...data, setup: OPEN_SETUP }}
      onRefetch={NOOP_REFETCH}
      onExpired={NOOP_EXPIRED}
      setupDismissed={dismissed}
      onDismissSetup={() => {}}
    />,
  );
}

const NOOP_REFETCH = async () => {};

/** Stub the two workbook calls: the picker's answer and a quiet register. */
function stubWorkbook(path: string | null) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/pick')) return Response.json({ path });
    if (url === '/sources/excel-watch') return Response.json({});
    return Response.json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

/** The requested URLs in order, minus the dashboard's own learned-strip read. */
function requestedUrls(fetchMock: ReturnType<typeof vi.fn>): string[] {
  return fetchMock.mock.calls
    .map(([url]) => String(url))
    .filter((url) => url !== '/api/profile/learned');
}

/** The one call made to a URL, found by name rather than by position. */
function callTo(fetchMock: ReturnType<typeof vi.fn>, url: string): [string, RequestInit?] {
  const found = fetchMock.mock.calls.find(([input]) => String(input) === url);
  if (!found) throw new Error(`no fetch call to ${url}`);
  return found as [string, RequestInit?];
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('the sales tiles connect and change their workbook', () => {
  it('offers Connect a workbook on the unconfigured Pipeline and Moves tiles once the strip is away', () => {
    show(BASE);
    // The strip was dismissed, so the tiles keep their own way in (the
    // digest cell's rule); the Moves tile shares the walk rather than a
    // second one.
    expect(screen.queryByRole('region', { name: 'Three steps and your desk is ready' })).toBeNull();
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    const moves = document.querySelector('.cell-moves') as HTMLElement;
    expect(within(hero).getByRole('button', { name: 'Connect a workbook' })).toBeInTheDocument();
    expect(within(moves).getByRole('button', { name: 'Connect a workbook' })).toBeInTheDocument();
  });

  it('treats a cancelled picker as no failure and keeps the tile quiet', async () => {
    const user = userEvent.setup();
    const fetchMock = stubWorkbook(null);
    render(
      <Brief data={{ ...BASE, setup: OPEN_SETUP }} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} setupDismissed onDismissSetup={() => {}} />,
    );
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    expect(within(hero).getByRole('button', { name: 'Connect a workbook' })).toBeInTheDocument();
    await user.click(within(hero).getByRole('button', { name: 'Connect a workbook' }));
    expect(requestedUrls(fetchMock)).toEqual(['/sources/excel-watch/pick']);
    expect(within(hero).queryByText(/file dialog did not open/i)).toBeNull();
    expect(within(hero).queryByLabelText('Workbook file')).toBeNull();
    expect(within(hero).queryByLabelText('Workbook path')).toBeNull();
    expect(within(hero).getByRole('button', { name: 'Connect a workbook' })).toBeInTheDocument();
  });

  it('connects the workbook the Pipeline picker returns', async () => {
    const user = userEvent.setup();
    const path = 'C:\\books\\sales.xlsx';
    const fetchMock = stubWorkbook(path);
    const onRefetch = vi.fn(async () => {});
    render(
      <Brief data={{ ...BASE, setup: OPEN_SETUP }} onRefetch={onRefetch} onExpired={NOOP_EXPIRED} setupDismissed onDismissSetup={() => {}} />,
    );
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    await user.click(within(hero).getByRole('button', { name: 'Connect a workbook' }));
    expect(requestedUrls(fetchMock)).toEqual([
      '/sources/excel-watch/pick', '/sources/excel-watch',
    ]);
    expect(JSON.parse(String(callTo(fetchMock, '/sources/excel-watch')[1]?.body))).toEqual({ path });
    expect(within(hero).queryByLabelText('Workbook path')).toBeNull();
    await vi.waitFor(() => expect(onRefetch).toHaveBeenCalled());
  });

  it('shows the fallback in the tile that started the walk: one walk, one home', async () => {
    const user = userEvent.setup();
    const sentence = 'The file dialog could not open on this computer. Upload the file instead.';
    vi.stubGlobal('fetch', vi.fn(async () => Response.json(
      { error: 'config:picker-unavailable', message: sentence }, { status: 503 })));
    render(<Brief data={{ ...BASE, setup: OPEN_SETUP }} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} setupDismissed onDismissSetup={() => {}} />);
    const moves = document.querySelector('.cell-moves') as HTMLElement;
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    await user.click(within(moves).getByRole('button', { name: 'Connect a workbook' }));
    expect(await within(moves).findByText(sentence)).toBeInTheDocument();
    expect(within(moves).getByLabelText('Workbook file')).toBeVisible();
    expect(within(moves).getByLabelText('Workbook path')).toBeVisible();
    expect(within(hero).queryByText(sentence)).toBeNull();
    expect(within(hero).queryByLabelText('Workbook path')).toBeNull();
  });

  it('renders the tiles as today while the strip is visible: no second entry point', () => {
    show(BASE, false);
    expect(screen.getByRole('region', { name: 'Three steps and your desk is ready' })).toBeInTheDocument();
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    const moves = document.querySelector('.cell-moves') as HTMLElement;
    expect(within(hero).queryByRole('button', { name: 'Connect a workbook' })).toBeNull();
    expect(within(moves).queryByRole('button', { name: 'Connect a workbook' })).toBeNull();
    expect(within(hero).queryByRole('button', { name: 'Change workbook (file)' })).toBeNull();
  });

  it('offers Change workbook on the configured Pipeline head, and a change re-tests', async () => {
    const user = userEvent.setup();
    const path = 'C:\\books\\next-year.xlsx';
    const fetchMock = stubWorkbook(path);
    const onRefetch = vi.fn(async () => {});
    render(
      <Brief data={{ ...CONFIGURED, setup: OPEN_SETUP }} onRefetch={onRefetch} onExpired={NOOP_EXPIRED} setupDismissed onDismissSetup={() => {}} />,
    );
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    // The head already names the watched file; the change control sits beside it.
    expect(within(hero).getByText('sales.xlsx')).toBeInTheDocument();
    await user.click(within(hero).getByRole('button', { name: 'Change workbook (file)' }));
    expect(requestedUrls(fetchMock)).toEqual([
      '/sources/excel-watch/pick', '/sources/excel-watch',
    ]);
    expect(JSON.parse(String(callTo(fetchMock, '/sources/excel-watch')[1]?.body))).toEqual({ path });
    // Registering re-points the watch and polls it once; the reload brings
    // the re-tested read to the tiles.
    await vi.waitFor(() => expect(onRefetch).toHaveBeenCalled());
  });
});
