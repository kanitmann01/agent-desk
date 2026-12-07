import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Brief from '../dashboard/Brief';
import SalesMappingSheet from '../components/SalesMappingSheet';
import TrackerCard from '../dashboard/TrackerCard';
import type { DashboardData, PluginCard, SalesStatus } from '../types';

const NOOP = () => {};
const REFETCH = async () => {};

const BASE: DashboardData = {
  version: 'test',
  flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
  sources: { connected: 1, total: 3, items: [{ id: 'excel-watch', status: 'connected', detail: '' }] },
  sales: { enabled: true, mode: 'live', status: null },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 0 },
  skills: [],
  layout: { cards: [{ key: 'sales', title: null }, { key: 'commitments', title: null }] },
  plugins: { cards: [] },
};

const STATUS: SalesStatus = {
  configured: true,
  state: 'healthy',
  path: 'C:/books/real.xlsx',
  rowsSeen: 2,
  sheets: ['Sales', 'Archive notes'],
  grid: {
    sheet: 'Sales',
    columns: ['Deal', 'Region', 'Stage', 'Amount', 'Close date', 'Signed date'],
    rows: [
      ['Acme', 'AMER', 'Discovery', 100, '2027-01-15', '2026-12-01'],
      ['Bolt', 'EMEA', 'Proposal', 50, '2027-02-01', '2026-12-02'],
    ],
  },
  mapping: null,
  reference_ts: 1_700_000_000,
  last_ok_ts: 1_700_086_400,
  delta: {
    added: [['Acme', 'AMER', 'Discovery', 120, '2027-01-15'], ['Bolt', 'EMEA', 'Proposal', 50, '2027-02-01']],
    removed: [['Acme', 'AMER', 'Discovery', 100, '2027-01-15']],
    unchanged: 0,
  },
  stages: [{ stage: 'Discovery', deals: 1 }, { stage: 'Proposal', deals: 1 }],
};

function dataWith(status: SalesStatus): DashboardData {
  return { ...BASE, sales: { enabled: true, mode: 'live', status } };
}

/** Open the moves disclosure under the Pipeline hero, the table's one home. */
async function openMoves(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByText(/Deal moves/));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('pipeline baseline truth', () => {
  it('counts baseline deals, reports no net change, and creates no move rows', () => {
    const rows = Array.from({ length: 12 }, (_, index) => [
      `Real deal ${index + 1}`, 'AMER', index % 2 ? 'Discovery' : 'Proposal', index + 1, '2027-01-15',
    ]);
    const status: SalesStatus = {
      ...STATUS,
      state: 'first',
      reference_ts: null,
      delta: { added: rows, removed: [], unchanged: 0 },
      stages: [{ stage: 'Discovery', deals: 6 }, { stage: 'Proposal', deals: 6 }],
    };
    render(<Brief data={dataWith(status)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);

    expect(document.querySelector('.hero-figure .value')).toHaveTextContent('0');
    expect(document.querySelector('.pipeline-sentence')).toHaveTextContent(
      'Net pipeline did not change: 12 added.',
    );
    expect(screen.getAllByText(/No change.*12 deals/i)).toHaveLength(2);
    expect(screen.queryByRole('table', { name: /moves/i })).toBeNull();
    expect(screen.getByRole('button', { name: /Discovery/ })).toBeInTheDocument();
    expect(screen.queryByText('Other')).toBeNull();
    expect(screen.queryByText(/Sample company/)).toBeNull();
  });

  it('shows a clear no-change state for an unchanged workbook', () => {
    render(<Brief data={dataWith({ ...STATUS, delta: { added: [], removed: [], unchanged: 2 } })} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    expect(screen.getByText('No change in the last 24 hours.')).toBeInTheDocument();
  });

  it('never prints the workbook row count as the pipeline headline', () => {
    // A stale sample read has no current delta: the headline is the
    // reading's state, not the sample workbook's fixed row count.
    const status: SalesStatus = {
      ...STATUS,
      state: 'stale',
      path: 'C:/desk-data/sample/sample-sales.xlsx',
      rowsSeen: 101,
      delta: null,
    };
    render(<Brief data={{ ...dataWith(status), sample: true }} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    const headline = document.querySelector('.hero-figure .value') as HTMLElement;
    expect(headline).toHaveTextContent('-');
    expect(headline).not.toHaveTextContent('101');
    expect(screen.getByText('The workbook has no current reading, so there is no pipeline figure yet.')).toBeInTheDocument();
    // The empty figure makes no window claim: "-" is not "last 24 hours".
    expect(screen.queryByText('Net change in pipeline, last 24 hours')).toBeNull();
    expect(screen.getByText('Net change in pipeline')).toBeInTheDocument();
    // The row count moved to Settings > Diagnostics with the health matrix.
    expect(document.querySelector('.cell-health')).toBeNull();
  });
});

describe('no silent pipeline states', () => {
  // #03: every non-live state names its cause and the last good read's clock;
  // a live state still names when it was read.
  const READ_AT = '2023-11-15T22:13:20.000Z';

  it.each([
    ['stale', '', 'No newer reading has arrived, so this is the last good one.'],
    ['locked', "Can't refresh: the workbook is open in Excel right now.", "Can't refresh: the workbook is open in Excel right now."],
    ['unreadable', "Can't read the workbook: that file is not a .xlsx workbook.", "Can't read the workbook: that file is not a .xlsx workbook."],
    ['needs-confirming', 'the mapped deal column ("Deal") is not on the sheet', 'the mapped deal column ("Deal") is not on the sheet'],
    ['coarse', 'Using the declared CSV fallback at C:/books/fallback.csv because the workbook matching C:/books/sales.xlsx is missing.', 'Using the declared CSV fallback at C:/books/fallback.csv because the workbook matching C:/books/sales.xlsx is missing.'],
    ['attention', '', 'The workbook read did not finish.'],
  ])('renders the cause and the last good read for %s', (state, cause, shown) => {
    render(<Brief data={dataWith({ ...STATUS, state, cause, delta: null })} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    const note = document.querySelector('.pipeline-note') as HTMLElement;
    expect(note).not.toBeNull();
    expect(note).toHaveTextContent(shown);
    expect(note).toHaveTextContent(/Last good read/);
    expect(note.querySelector(`time[datetime="${READ_AT}"]`)).not.toBeNull();
  });

  it('names the read time of a live state', () => {
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    const note = document.querySelector('.pipeline-note') as HTMLElement;
    expect(note).toHaveTextContent(/^Last read/);
    expect(note.querySelector(`time[datetime="${READ_AT}"]`)).not.toBeNull();
  });

  it('marks a sample workbook as sample and still names its read time', () => {
    const status: SalesStatus = {
      ...STATUS,
      path: 'C:/desk-data/sample/sample-sales.xlsx',
    };
    render(<Brief data={{ ...dataWith(status), sample: true }} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    const note = document.querySelector('.pipeline-note') as HTMLElement;
    expect(note).toHaveTextContent('This is the sample workbook, not your own.');
    expect(note.querySelector(`time[datetime="${READ_AT}"]`)).not.toBeNull();
  });

  it('names its figure as the net change since the last read, with that read clock', () => {
    // #04: the hero is a delta, never a total, and it says which read it is since.
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    expect(screen.getByText('Net change in pipeline, since the last read')).toBeInTheDocument();
    // STATUS adds 120 + 50 and removes 100: the figure is that net, not 170
    // (the added total) and not the workbook's own total.
    expect(document.querySelector('.hero-figure .value')).toHaveTextContent('+70');
    const note = document.querySelector('.pipeline-note') as HTMLElement;
    expect(note).toHaveTextContent(/^Last read/);
    expect(note.querySelector(`time[datetime="${READ_AT}"]`)).not.toBeNull();
  });
});

describe('pipeline reading and move filters', () => {
  it('states the net change and exact counts as a plain sentence', () => {
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    expect(screen.getByText('Net pipeline rose $70: 1 changed, 1 added.')).toBeInTheDocument();
    expect(document.querySelector('.hero-stats')).toBeNull();
    expect(screen.getByRole('button', { name: 'Refresh from workbook' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Retest' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Change workbook (file)' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Change data (mapping)' })).toBeInTheDocument();
  });

  it('renders one digest item in Today without a plural count', () => {
    const data = dataWith(STATUS);
    data.commitments = {
      enabled: true,
      mode: 'live',
      status: {
        state: 'healthy',
        keyEvent: {
          id: 'evt-1', subject: 'Q4 review', start: '2026-11-29T19:05:00',
          end: '2026-11-29T20:00:00', location: 'Room 1', attendees: 2,
        },
        generatedAt: '2026-11-29T18:00:00',
      },
    };
    render(<Brief data={data} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    // The old digest cell counted its rows ("1 item"); the merged Today
    // card carries no count, so what survives to pin is that the single
    // key event renders exactly one row and never a plural label.
    const digest = document.querySelector('.digest') as HTMLElement;
    expect(digest).not.toBeNull();
    expect(digest.querySelectorAll('li')).toHaveLength(1);
    expect(within(digest).getByText('Q4 review')).toBeInTheDocument();
    expect(screen.queryByText('1 items')).toBeNull();
  });

  it('filters Added, Removed and Changed without losing the deal drilldown', async () => {
    const user = userEvent.setup();
    const status: SalesStatus = {
      ...STATUS,
      delta: {
        added: [
          ['Acme', 'AMER', 'Discovery', 120, '2027-01-15'],
          ['New deal', 'EMEA', 'Proposal', 80, '2027-03-01'],
        ],
        removed: [
          ['Acme', 'AMER', 'Discovery', 100, '2027-01-15'],
          ['Lost deal', 'APAC', 'Qualify', 40, '2027-04-01'],
        ],
        unchanged: 0,
      },
    };
    render(<Brief data={dataWith(status)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    await openMoves(user);
    const moves = screen.getByRole('table', { name: 'Deal moves' });
    expect(within(moves).getByRole('columnheader', { name: 'Stage' })).toBeInTheDocument();
    expect(within(moves).getByRole('columnheader', { name: 'Account' })).toBeInTheDocument();
    expect(within(moves).getByText('Discovery').closest('td')).toHaveTextContent(/^Discovery$/);

    await user.click(screen.getByRole('button', { name: 'Added', pressed: false }));
    expect(within(moves).getByText('New deal')).toBeInTheDocument();
    expect(within(moves).queryByText('Lost deal')).toBeNull();
    expect(within(moves).queryByText('Acme')).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Changed', pressed: false }));
    expect(within(moves).getByText('Acme')).toBeInTheDocument();
    expect(within(moves).queryByText('New deal')).toBeNull();
    await user.click(within(moves).getByRole('button', { name: 'Acme' }));
    expect(screen.getByRole('dialog', { name: 'Acme' })).toBeInTheDocument();
  });
});

describe('the tracker metric in Pipeline', () => {
  const TRACKER_CARD: PluginCard = {
    id: 'excel-report~q4',
    title: 'Q4 bookings',
    version: '0.1.0',
    pilot: false,
    state: 'enabled',
    freshness: 'fresh',
    cause: '',
    pluginId: 'excel-report',
    instanceId: 'q4',
    payload: {
      elements: [],
      tracker: {
        name: 'Q4 bookings',
        value: '120',
        unit: 'USD',
        delta: '+10',
        direction: 'up',
        points: [],
        file: 'C:/books/real.xlsx',
      },
    },
  };

  /** The Pipeline payload with one tracker reading, at the given metric value. */
  function withTracker(value: string): DashboardData {
    return {
      ...dataWith(STATUS),
      layout: { cards: [...BASE.layout.cards, { key: TRACKER_CARD.id, title: null }] },
      plugins: {
        cards: [{
          ...TRACKER_CARD,
          payload: {
            ...TRACKER_CARD.payload!,
            tracker: { ...TRACKER_CARD.payload!.tracker!, value },
          },
        }],
      },
    };
  }

  it('renders the chosen metric once and leaves no separate tracker card', () => {
    render(<Brief data={withTracker('120')} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    expect(within(hero).getByText('Q4 bookings')).toBeInTheDocument();
    expect(within(hero).getByText('120')).toBeInTheDocument();
    expect(within(hero).getByText('USD')).toBeInTheDocument();
    // One workbook card: the tracker reading has no tile of its own.
    expect(document.querySelector('.cell-tracker')).toBeNull();
  });

  it('re-renders the changed metric the setup saved', () => {
    render(<Brief data={withTracker('1500')} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    expect(within(hero).getByText('1,500')).toBeInTheDocument();
    expect(within(hero).queryByText('120')).toBeNull();
  });

  it('opens the tracker setup from the metric Edit', async () => {
    const user = userEvent.setup();
    render(<Brief data={withTracker('120')} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);
    await user.click(screen.getByRole('button', { name: 'Edit' }));
    expect(screen.getByRole('dialog', { name: 'Set up this tracker' })).toBeInTheDocument();
  });
});

describe('moves disclosure', () => {
  it('keeps every deal column behind one disclosure under the Pipeline hero', async () => {
    const user = userEvent.setup();
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);

    // The separate Moves card is gone: one home for the table, under the hero.
    expect(document.querySelector('.cell-moves')).toBeNull();
    const disclosure = document.querySelector('.moves-more') as HTMLDetailsElement;
    expect(disclosure).not.toBeNull();
    expect(disclosure.open).toBe(false);

    await openMoves(user);
    expect(disclosure.open).toBe(true);

    const moves = within(disclosure).getByRole('table', { name: 'Deal moves' });
    for (const column of ['Deal', 'Stage', 'Account', 'Close', 'Before and after', 'Change']) {
      expect(within(moves).getByRole('columnheader', { name: column })).toBeInTheDocument();
    }
    // The hero's numbers are the table's numbers: Acme moved 100 to 120.
    expect(within(moves).getByText('Acme')).toBeInTheDocument();
    expect(within(moves).getByText('+20')).toBeInTheDocument();
  });
});

describe('pipeline drill-down', () => {
  it('filters moves by stage and opens per-deal before and after snapshots', async () => {
    const user = userEvent.setup();
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);

    await user.click(screen.getByRole('button', { name: /Discovery/ }));
    await openMoves(user);
    const moves = screen.getByRole('table', { name: 'Deal moves' });
    expect(within(moves).getByText('Acme')).toBeInTheDocument();
    expect(within(moves).queryByText('Bolt')).toBeNull();

    await user.click(within(moves).getByRole('button', { name: 'Acme' }));
    const dialog = screen.getByRole('dialog', { name: 'Acme' });
    expect(within(dialog).getByText(/Previous snapshot/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Workbook snapshot/)).toBeInTheDocument();
    expect(dialog.querySelector('time[datetime="2023-11-14T22:13:20.000Z"]')).not.toBeNull();
    expect(dialog.querySelector('time[datetime="2023-11-15T22:13:20.000Z"]')).not.toBeNull();
    expect(within(dialog).getByText('100')).toBeInTheDocument();
    expect(within(dialog).getByText('120')).toBeInTheDocument();
  });
});

describe('sales mapping truth', () => {
  it('prefills the positional default so Save is enabled', () => {
    render(<SalesMappingSheet status={STATUS} onClose={NOOP} onSaved={REFETCH} onExpired={NOOP} />);
    expect(document.querySelector('[data-role-chip="deal"]')).toHaveTextContent('Deal');
    expect(screen.getByRole('button', { name: 'Save and re-test' })).toBeEnabled();
  });

  it('reassigns Deal away from Close date without disabling Save', async () => {
    const user = userEvent.setup();
    const status: SalesStatus = {
      ...STATUS,
      mapping: {
        sheet: 'Sales',
        columns: { deal: 'Close date', region: 'Region', stage: 'Stage', amount: 'Amount', close: 'Signed date' },
      },
    };
    render(<SalesMappingSheet status={status} onClose={NOOP} onSaved={REFETCH} onExpired={NOOP} />);

    await user.click(screen.getByRole('radio', { name: 'Deal' }));
    await user.click(screen.getByRole('button', { name: 'Deal' }));
    expect(document.querySelector('[data-role-chip="deal"]')).toHaveTextContent('Deal');
    expect(screen.getByRole('button', { name: 'Save and re-test' })).toBeEnabled();
  });

  it('keeps the current sheet and grid when a sheet probe fails', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ error: 'Sheet is locked.' }, { status: 400 })));
    render(<SalesMappingSheet status={STATUS} onClose={NOOP} onSaved={REFETCH} onExpired={NOOP} />);

    await user.selectOptions(screen.getByLabelText('Sheet'), 'Archive notes');

    expect(screen.getByLabelText('Sheet')).toHaveValue('Sales');
    expect(await screen.findByRole('alert')).toHaveTextContent('Sheet is locked');
    expect(screen.getByRole('button', { name: 'Deal' })).toBeInTheDocument();
  });

  it('opens mapping after a different workbook is connected', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/pick')) return Response.json({ path: 'C:/books/different.xlsx' });
      return Response.json({});
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);

    await user.click(screen.getByRole('button', { name: 'Change workbook (file)' }));

    await waitFor(() => expect(screen.getByRole('dialog', { name: 'Change sales data' })).toBeInTheDocument());
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/sources/excel-watch')).toBe(true);
  });
});

describe('tracker insight dimension', () => {
  it('offers the existing setup flow as a clear dimension choice', () => {
    const card: PluginCard = {
      id: 'excel-report', title: 'Pipeline', version: '1', pilot: false,
      state: 'enabled', freshness: 'fresh', cause: '',
      payload: {
        elements: [],
        tracker: {
          name: 'Pipeline', value: '120', unit: '', delta: '0', direction: 'flat',
          points: [], file: 'real.xlsx', valueColumn: 'Amount',
        },
      },
    };
    render(<TrackerCard card={card} onRefetch={REFETCH} onExpired={NOOP} />);
    fireEvent.click(screen.getByRole('button', { name: 'Change dimension' }));
    expect(screen.getByRole('dialog', { name: 'Set up this tracker' })).toBeInTheDocument();
  });
});
