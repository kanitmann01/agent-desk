// The Decisions cell (spec 016 §9.1): waiting recommendations take the
// cell over, setup rows hold it before anything is saved, and a desk that
// is set up says so plainly instead of inventing a row.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Brief from '../dashboard/Brief';
import { listFaceActivities, resetFaceStore } from '../face/store';
import type { DashboardData, PluginCard, Recommendation } from '../types';

const NOOP_REFETCH = async () => {};
const NOOP_EXPIRED = () => {};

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

/** The source table of a desk whose AI key is saved: the hub can serve a call. */
const AI_SAVED: DashboardData['sources'] = {
  connected: 1,
  total: 3,
  items: [{ id: 'research-endpoint', status: 'connected', detail: 'AI connected.' }],
};

const HARBORLIGHT: Recommendation = {
  cardId: 'card-1',
  title: 'Harborlight Freight: December 15 (in 25 days)',
  why: 'You told the desk this deadline; it is 25 days away.',
  whySource: 'rule',
  score: null,
  due: '2026-12-15',
  href: '/agents',
  actionLabel: 'Open Agents',
  sample: true,
  cites: [3],
  artifact: 'Draft the renewal reply to Harold.',
  confidence: 0.8,
  evidence: [3],
};

function show(data: DashboardData) {
  render(<Brief data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
}

afterEach(() => {
  cleanup();
  resetFaceStore();
  vi.unstubAllGlobals();
});

describe('the Decisions cell', () => {
  it('renders a waiting recommendation with its sample tag and actions', () => {
    show({ ...BASE, recommendations: [HARBORLIGHT] });
    expect(screen.getByText('Harborlight Freight: December 15 (in 25 days)')).toBeInTheDocument();
    expect(screen.getByText('You told the desk this deadline; it is 25 days away.')).toBeInTheDocument();
    // The card contract: the prepared artifact is visible without a click,
    // and the confidence and evidence render beside it.
    expect(screen.getByText('Draft the renewal reply to Harold.')).toBeInTheDocument();
    expect(screen.getByText(/Confidence: 80%/)).toBeInTheDocument();
    expect(screen.getByText(/Evidence: #3/)).toBeInTheDocument();
    expect(screen.getByText('SAMPLE DATA')).toBeInTheDocument();
    const link = screen.getByRole('link', { name: 'Open Agents' });
    expect(link).toHaveAttribute('href', '/agents');
    const actions = link.closest('.decision-actions');
    expect(actions).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Not now' }).closest('.decision-actions')).toBe(actions);
    // The workbook step lives in the strip and, once the strip is away, in
    // the sales tiles: never in this cell.
    const decisions = screen.getByRole('region', { name: 'Today' });
    expect(within(decisions).queryByText('Connect a workbook')).not.toBeInTheDocument();
  });

  it('renders a card without an artifact honestly, with no empty frame', () => {
    show({
      ...BASE,
      recommendations: [{ ...HARBORLIGHT, artifact: null, confidence: null, evidence: [], cites: [] }],
    });
    expect(screen.getByText('Harborlight Freight: December 15 (in 25 days)')).toBeInTheDocument();
    expect(document.querySelector('.decision-artifact')).toBeNull();
    expect(screen.queryByText(/Confidence:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Evidence:/)).not.toBeInTheDocument();
  });

  it('holds the first question until the AI key is saved, and leaves the steps to the strip', () => {
    show(BASE);
    // The AI key is the one thing every model call needs (spec 022): the
    // first question waits for it instead of inviting an error. The setup
    // steps themselves live in the Get started strip (and, once it is
    // away, the workbook step in the sales tiles), so this cell does not
    // repeat them.
    expect(screen.queryByText('Ask your first question')).not.toBeInTheDocument();
    expect(screen.queryByText('Add your AI key')).not.toBeInTheDocument();
    const decisions = screen.getByRole('region', { name: 'Today' });
    expect(within(decisions).queryByText('Connect a workbook')).not.toBeInTheDocument();
    expect(screen.getByText('Nothing needs a decision.')).toBeInTheDocument();
  });

  it('offers the first question once the AI key is saved', () => {
    show({ ...BASE, sources: AI_SAVED });
    expect(screen.queryByText('Add your AI key')).not.toBeInTheDocument();
    expect(screen.getByText('Ask your first question')).toBeInTheDocument();
  });

  it('links the overflow line to the inbox', () => {
    const rows = [1, 2, 3, 4].map((n) => ({ ...HARBORLIGHT, cardId: `card-${n}` }));
    show({ ...BASE, recommendations: rows });
    expect(screen.getByRole('link', { name: '1 more in inbox' })).toHaveAttribute('href', '/inbox');
  });

  it('keeps the row and says so when a dismiss fails', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 500, json: async () => ({}) })));
    show({ ...BASE, recommendations: [HARBORLIGHT] });
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not dismiss that decision.');
    expect(screen.getByText('Harborlight Freight: December 15 (in 25 days)')).toBeInTheDocument();
    vi.unstubAllGlobals();
  });

  it('sends the reason the reader chose with the dismissal', async () => {
    const fetchMock = vi.fn(async (_url: string, _init?: RequestInit) => ({ ok: true, status: 200, json: async () => ({}) }));
    vi.stubGlobal('fetch', fetchMock);
    show({ ...BASE, recommendations: [HARBORLIGHT] });
    fireEvent.change(screen.getByLabelText('Why not? - Harborlight Freight: December 15 (in 25 days)'), { target: { value: 'not-relevant' } });
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const call = fetchMock.mock.calls.find(([url]) => url === '/inbox/cards/card-1/dismiss');
    expect(call).toBeDefined();
    const [, init] = call as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ reason: 'not-relevant' });
    vi.unstubAllGlobals();
  });

  it('does not present a stale delta as today’s move', () => {
    show({
      ...BASE,
      sales: {
        enabled: true,
        mode: 'live',
        status: {
          configured: true,
          state: 'stale',
          delta: { added: [['Acme - 1', 'EMEA', 'Proposal', 1000, '2026-12-01']], removed: [] },
        },
      },
      commitments: { enabled: true, mode: 'live', status: { state: 'clear' } },
      research: { enabled: true, lastAnsweredTs: 1_700_000_000 },
    });
    expect(screen.queryByText('Acme')).not.toBeInTheDocument();
    expect(screen.getByText('No change in the last 24 hours.')).toBeInTheDocument();
  });

  it('shows the staged update banner above the grid', () => {
    show({
      ...BASE,
      update: {
        banner: 'Version 0.1.1 is ready. Restart Nexuus Bot from its shortcut to switch.',
        available: '0.1.1',
        autoUpdate: true,
        channelSet: true,
        lastResult: 'staged',
      },
    });
    expect(screen.getByRole('status')).toHaveTextContent(
      'Version 0.1.1 is ready. Restart Nexuus Bot from its shortcut to switch.',
    );
  });

  it('shows the empty state once the desk is set up', () => {
    show({
      ...BASE,
      sources: AI_SAVED,
      sales: {
        enabled: true,
        mode: 'live',
        status: { configured: true, state: 'first' },
      },
      commitments: { enabled: true, mode: 'live', status: { state: 'clear' } },
      research: { enabled: true, lastAnsweredTs: 1_700_000_000 },
      agentLoop: { lastRunTs: 1_700_000_000, nextRunTs: null, enabled: true },
    });
    expect(screen.getByText('Nothing needs a decision.')).toBeInTheDocument();
    expect(screen.queryByText('Connect a workbook')).not.toBeInTheDocument();
    expect(screen.queryByText('Connect your calendar')).not.toBeInTheDocument();
  });
});

describe('the Brief workbook status', () => {
  it('keeps Retest on the pipeline after the first snapshot', async () => {
    const fetchMock = vi.fn(async (_url: RequestInfo | URL) => Response.json({}));
    vi.stubGlobal('fetch', fetchMock);
    const onRefetch = vi.fn(NOOP_REFETCH);
    const user = userEvent.setup();
    render(
      <Brief
        data={{
          ...BASE,
          sales: {
            enabled: true,
            mode: 'live',
            status: { configured: true, state: 'first' },
          },
        }}
        onRefetch={onRefetch}
        onExpired={NOOP_EXPIRED}
      />,
    );
    expect(screen.getByText('First snapshot taken. The 24-hour change starts at the next read.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Refresh from workbook' }));
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/sources/excel-watch/retest')).toBe(true);
    expect(onRefetch).toHaveBeenCalled();
  });

  it('lights the face with reading while the workbook retest runs', async () => {
    let release: ((response: Response) => void) | null = null;
    const gate = new Promise<Response>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(() => gate));
    const user = userEvent.setup();
    render(
      <Brief
        data={{
          ...BASE,
          sales: {
            enabled: true,
            mode: 'live',
            status: { configured: true, state: 'first' },
          },
        }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Refresh from workbook' }));
    await waitFor(() => {
      const entry = listFaceActivities().find((item) => item.mood === 'reading');
      expect(entry).toBeTruthy();
      expect(entry?.source).toBe('request');
      expect(entry?.label).toBe('Refreshing from the workbook');
    });
    await act(async () => {
      release?.(Response.json({}));
    });
  });

  it('holds the face blocked with the retest failure words', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: false,
      status: 500,
      json: async () => ({ error: 'the retest did not run' }),
    } as Response)));
    const user = userEvent.setup();
    render(
      <Brief
        data={{
          ...BASE,
          sales: {
            enabled: true,
            mode: 'live',
            status: { configured: true, state: 'first' },
          },
        }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Refresh from workbook' }));
    await waitFor(() => {
      const entry = listFaceActivities().find(
        (item) => item.mood === 'blocked'
          && item.label === 'The workbook refresh did not run; try again in a moment.',
      );
      expect(entry).toBeTruthy();
    });
  });
});

describe('the desk action line (spec 023)', () => {
  it('no longer renders on Home: the health cell moved to Settings', () => {
    render(<Brief data={{ ...BASE, agentLoop: { lastRunTs: null, nextRunTs: null, enabled: true } }} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.queryByText('The desk checked your sources.')).toBeNull();
    expect(screen.queryByRole('status')).toBeNull();
  });
});

/** A delta whose every row changed: the first carries the piped figure. */
function changedRows(count: number) {
  const names = Array.from({ length: count }, (_, index) => `Deal ${index}`);
  return {
    added: names.map((name, index) => [name, '', '', index === 0 ? 1234567 : 500, '']),
    removed: names.map((name, index) => [name, '', '', index === 0 ? 0 : 500, '']),
    unchanged: 0,
  };
}

const LOWER_TRACKER: PluginCard = {
  id: 'excel-report~q4',
  title: 'Q4 bookings',
  version: '0.1.0',
  pilot: false,
  state: 'enabled',
  freshness: 'fresh',
  cause: '',
  checkedAt: '2026-11-24T15:05:00',
  pluginId: 'excel-report',
  instanceId: 'q4',
  payload: {
    tracker: {
      name: 'Q4 bookings',
      value: '9270950',
      unit: 'USD',
      delta: '+18850',
      direction: 'up',
      points: [1, 2, 3],
      file: 'q4.xlsx',
    },
    elements: [],
  },
};

function pluginCard(id: string, title: string, freshness = 'fresh'): PluginCard {
  return {
    id,
    title,
    version: '1.0.0',
    pilot: false,
    state: 'enabled',
    freshness,
    cause: '',
    ...(freshness === 'fresh' ? { checkedAt: '2026-11-24T15:05:00' } : {}),
    payload: { elements: [] },
  };
}

const RICH: DashboardData = {
  ...BASE,
  sources: { connected: 1, total: 3, items: [] },
  sales: {
    enabled: true,
    mode: 'live',
    status: {
      configured: true,
      state: 'healthy',
      path: 'C:\books\sales.xlsx',
      last_ok_ts: 1_700_000_000,
      delta: changedRows(1234),
    },
  },
  commitments: { enabled: true, mode: 'live', status: { state: 'clear' } },
  research: { enabled: true, lastAnsweredTs: null },
  layout: {
    cards: [
      { key: 'sales', title: null },
      { key: 'commitments', title: null },
      { key: 'research', title: null },
      { key: 'excel-report~q4', title: null },
      { key: 'competitor-watch', title: null },
      { key: 'p3', title: null },
      { key: 'p4', title: null },
    ],
  },
  plugins: {
    cards: [
      LOWER_TRACKER,
      pluginCard('competitor-watch', 'Competitor Watch', 'attention'),
      pluginCard('p3', 'Notes digester'),
      pluginCard('p4', 'Invoice digester'),
    ],
  },
};

describe('the brief groups its numbers and its health rows', () => {
  it('prints a grouped headline and a sentence with grouped exact counts', () => {
    show(RICH);
    expect(document.querySelector('.kpi .value')).toHaveTextContent('+1,234,567');
    expect(document.querySelector('.pipeline-sentence')).toHaveTextContent(
      'Net pipeline rose $1,234,567: 1,234 changed.',
    );
  });

  it('keeps only the one-line source count on Home', () => {
    show({
      ...RICH,
      deskCheck: {
        attention: 1,
        top: { id: 'folder', title: 'No mail folder', cause: 'Pick the folder.', severity: 'attention', confident: true, fix: 'auto', fixLabel: 'Fix it', href: '', detail: {} },
      },
    });
    expect(document.querySelector('.cell-health')).toBeNull();
    expect(document.querySelector('.matrix')).toBeNull();
    expect(screen.queryByText(/^Desk check:/)).toBeNull();
    expect(screen.getByText('1 of 3 sources live')).toBeInTheDocument();
  });

  it('keeps the tracker tag while the other plugin outputs leave the brief', () => {
    show(RICH);
    expect(document.querySelector('.workbook-metric')).toHaveTextContent('Q4 bookings');
    expect(document.querySelector('.cell-tracker')).toBeNull();
    expect(document.querySelector('.cell-watch')).toBeNull();
    expect(document.querySelector('.cell-plugin')).toBeNull();
  });

  it('leaves no plugin cells after the tracker joins Pipeline', () => {
    show(RICH);
    expect(document.querySelector('.brief > .cell-health')).toBeNull();
    expect(document.querySelector('.brief > .cell-tracker')).toBeNull();
    expect(document.querySelector('.brief > .cell-watch')).toBeNull();
    expect(document.querySelector('.brief > .cell-plugin')).toBeNull();
  });

  it('renders a digest with an unreadable calendar start without a time', () => {
    const broken: DashboardData = {
      ...RICH,
      commitments: {
        enabled: true,
        mode: 'live',
        status: {
          state: 'healthy',
          keyEvent: {
            id: 'evt-broken',
            subject: 'Broken meeting',
            start: 'not-a-date',
            end: 'not-a-date',
            location: 'Room Beaufort',
            attendees: 2,
          },
          generatedAt: '2026-11-24T15:05:00',
        },
      },
    };
    expect(() => show(broken)).not.toThrow();
    expect(screen.getByText('Broken meeting')).toBeInTheDocument();
    expect(document.querySelector('.digest-time')?.textContent).toBe('');
  });
});

describe('the sample world tells one time and its real state', () => {
  const SAMPLE_WORKBOOK = 'C:/desk-data/sample/sample-sales.xlsx';
  const SAMPLE_CALENDAR = 'C:/desk-data/sample/sample-calendar.json';
  // No offset: the browser reads it as its own wall clock, so the
  // assertion does not depend on the test machine's timezone.
  const MEETING_START = '2026-11-30T11:00:00';

  function sampleData(event: boolean): DashboardData {
    return {
      ...BASE,
      sample: true,
      sources: {
        connected: 0,
        total: 3,
        items: [
          { id: 'excel-watch', status: 'sample', detail: 'Showing the sample workbook.' },
          { id: 'calendar-bridge', status: 'sample', detail: 'Showing the sample calendar.' },
          { id: 'research-endpoint', status: 'not_connected', detail: '' },
        ],
      },
      sales: {
        enabled: true,
        mode: 'live',
        status: {
          configured: true,
          state: 'first',
          path: SAMPLE_WORKBOOK,
          rowsSeen: 100,
          delta: { added: [], removed: [], unchanged: 0 },
        },
      },
      commitments: {
        enabled: true,
        mode: 'live',
        status: {
          state: event ? 'healthy' : 'clear',
          path: SAMPLE_CALENDAR,
          generatedAt: '2026-11-30T09:00:00',
          keyEvent: event ? {
            id: 'sample-evt-1',
            subject: 'Q4 pipeline review',
            start: MEETING_START,
            end: '2026-11-30T12:00:00',
            location: 'Room Beaufort',
            attendees: 6,
          } : null,
        },
      },
    };
  }

  it('shows the seeded meeting at the calendar time and never invents a second one', () => {
    show(sampleData(true));
    const digest = document.querySelector('.cell-today') as HTMLElement;
    expect(within(digest).getByText('Q4 pipeline review')).toBeInTheDocument();
    expect(within(digest).getByText('11:00')).toBeInTheDocument();
    // The seeded event fills the digest; the Sample tag stays.
    expect(within(digest).getByText('SAMPLE DATA')).toBeInTheDocument();
    cleanup();
    show(sampleData(false));
    const clearDigest = document.querySelector('.cell-today') as HTMLElement;
    // With no upcoming event the sample digest lists the sample mails,
    // not a second, invented time for the same meeting.
    expect(within(clearDigest).queryByText('Q4 pipeline review')).toBeNull();
    expect(within(clearDigest).queryByText('11:00')).toBeNull();
    expect(within(clearDigest).getByText('SAMPLE DATA')).toBeInTheDocument();
  });

  it('counts sample sources as sample instead of zero live', () => {
    show(sampleData(true));
    expect(document.querySelector('.cell-health')).toBeNull();
    expect(screen.queryByText('0 of 3 sources live')).toBeNull();
    expect(screen.getByText('2 of 3 sources showing sample')).toBeInTheDocument();
  });
});

describe('the Today card', () => {
  it('orders recommendations, the next calendar item, mail rows and the learned footnote in one card', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({
      entries: [{ id: 'l1', text: 'Prefers short updates.', ts: 1 }],
    })));
    show({
      ...BASE,
      recommendations: [HARBORLIGHT],
      commitments: {
        enabled: true,
        mode: 'live',
        status: {
          state: 'healthy',
          keyEvent: {
            id: 'e1',
            subject: 'Board review',
            start: '2026-12-01T09:00:00',
            end: '2026-12-01T10:00:00',
            location: 'Room A',
            attendees: 3,
          },
        },
      },
      learned: { interactions: 4 },
      layout: { cards: [...BASE.layout.cards, { key: 'outlook-digest', title: null }] },
      plugins: {
        cards: [{
          id: 'outlook-digest',
          title: 'Outlook Brief',
          version: '0.3.0',
          pilot: false,
          state: 'enabled',
          freshness: 'fresh',
          cause: '',
          checkedAt: '2026-12-01T08:00:00',
          payload: {
            elements: [{ kind: 'list', rows: [{ primary: 'Q4 numbers', secondary: 'Priya', meta: '2 h ago' }] }],
          },
        }],
      },
    });
    const card = screen.getByRole('region', { name: 'Today' });
    expect(await within(card).findByText('Prefers short updates.')).toBeInTheDocument();
    // One card, one heading.
    expect(within(card).getAllByRole('heading')).toHaveLength(1);
    expect(within(card).getByRole('heading', { name: 'TODAY' })).toBeInTheDocument();
    const text = card.textContent ?? '';
    const order = ['Harborlight Freight', 'Board review', 'Q4 numbers', 'Learned from 4 interactions', 'Prefers short updates.'];
    const positions = order.map((part) => text.indexOf(part));
    expect(positions.every((position) => position >= 0)).toBe(true);
    expect([...positions].sort((a, b) => a - b)).toEqual(positions);
  });

  it('collapses each empty source instead of printing an empty heading', () => {
    show({
      ...BASE,
      commitments: { enabled: true, mode: 'live', status: { state: 'clear' } },
      learned: { interactions: 0 },
    });
    const card = screen.getByRole('region', { name: 'Today' });
    expect(within(card).getAllByRole('heading')).toHaveLength(1);
    expect(within(card).queryByText('Nothing on the calendar yet.')).toBeNull();
    expect(within(card).queryByText(/Learned from/)).toBeNull();
    expect(card.querySelector('.digest')).toBeNull();
  });
});
