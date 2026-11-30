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
    expect(Array.from(document.querySelectorAll('.hero-stats dd')).map((node) => node.textContent))
      .toEqual(['0', '12', '0']);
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
});

describe('pipeline drill-down', () => {
  it('filters moves by stage and opens per-deal before and after snapshots', async () => {
    const user = userEvent.setup();
    render(<Brief data={dataWith(STATUS)} onRefetch={REFETCH} onExpired={NOOP} setupDismissed />);

    await user.click(screen.getByRole('button', { name: /Discovery/ }));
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

    await user.click(screen.getByRole('button', { name: 'Change workbook' }));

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
