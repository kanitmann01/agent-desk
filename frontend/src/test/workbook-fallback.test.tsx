// Ticket 037-1: every workbook Open control survives a native dialog that
// cannot open. The server's sentence is shown verbatim beside two ways on,
// the house file control and a typed path, in the tile that started the
// walk. A cancelled pick is not a failure and shows neither.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Brief from '../dashboard/Brief';
import type { DashboardData, SetupData, SetupStep } from '../types';

const NOOP = () => {};
const NOOP_REFETCH = async () => {};
const PICKER_SENTENCE = 'The file dialog could not open on this computer. Upload the file instead.';

const STEPS: SetupStep[] = [
  {
    id: 'ai', title: 'Add your AI key', reason: 'The assistant uses it.',
    href: '/settings#ai', action: null, done: true,
  },
  {
    id: 'workbook', title: 'Open your sales workbook',
    reason: 'Your pipeline figure and the moves come from it.',
    href: '/settings#tools', action: '/sources/excel-watch/pick', done: false,
  },
  {
    id: 'calendar', title: 'Connect your calendar', reason: 'The digest uses it.',
    href: '/walkthrough/calendar', action: null, done: false,
  },
];

const SETUP: SetupData = { sample: false, sampleOffer: true, steps: STEPS };

const BASE: DashboardData = {
  version: '0.0.0-test',
  flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
  sources: { connected: 0, total: 3, items: [] },
  sales: { enabled: true, mode: 'unconfigured', status: null },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 0 },
  skills: [],
  layout: { cards: [{ key: 'sales', title: null }, { key: 'commitments', title: null }] },
  plugins: { cards: [] },
  setup: SETUP,
};

const CONFIGURED: DashboardData = {
  ...BASE,
  sources: { connected: 1, total: 3, items: [{ id: 'excel-watch', status: 'connected', detail: '' }] },
  sales: {
    enabled: true,
    mode: 'live',
    status: { configured: true, state: 'first', path: 'C:\\books\\sales.xlsx', rowsSeen: 12 },
  },
};

/** The picker refuses because it cannot open; every other call is quiet. */
function unavailable() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    if (String(input).endsWith('/pick')) {
      return Response.json(
        { error: 'config:picker-unavailable', message: PICKER_SENTENCE },
        { status: 503 },
      );
    }
    return Response.json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('the one workbook fallback', () => {
  it('shows the server sentence, a file control and a path field when the picker cannot open', async () => {
    const user = userEvent.setup();
    unavailable();
    render(<Brief data={BASE} onRefetch={NOOP_REFETCH} onExpired={NOOP} setupDismissed={false} onDismissSetup={NOOP} />);
    const strip = screen.getByRole('region', { name: 'Three steps and your desk is ready' });

    await user.click(within(strip).getByRole('button', { name: 'Open' }));

    expect(await within(strip).findByText(PICKER_SENTENCE)).toBeInTheDocument();
    expect(within(strip).getByLabelText('Workbook file')).toBeVisible();
    expect(within(strip).getByLabelText('Workbook path')).toBeVisible();
  });

  it('shows the server sentence when error carries it and code carries the refusal', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async () => Response.json(
      { error: PICKER_SENTENCE, code: 'config:picker-unavailable' }, { status: 503 })));
    render(<Brief data={BASE} onRefetch={NOOP_REFETCH} onExpired={NOOP} setupDismissed={false} onDismissSetup={NOOP} />);
    const strip = screen.getByRole('region', { name: 'Three steps and your desk is ready' });

    await user.click(within(strip).getByRole('button', { name: 'Open' }));

    expect(await within(strip).findByText(PICKER_SENTENCE)).toBeInTheDocument();
    expect(within(strip).getByLabelText('Workbook path')).toBeVisible();
  });

  it('shows the fallback only in the tile that started the walk', async () => {
    const user = userEvent.setup();
    unavailable();
    render(<Brief data={BASE} onRefetch={NOOP_REFETCH} onExpired={NOOP} setupDismissed onDismissSetup={NOOP} />);
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    const moves = document.querySelector('.cell-moves') as HTMLElement;

    await user.click(within(moves).getByRole('button', { name: 'Connect a workbook' }));

    expect(await within(moves).findByText(PICKER_SENTENCE)).toBeInTheDocument();
    expect(within(moves).getByLabelText('Workbook file')).toBeVisible();
    expect(within(moves).getByLabelText('Workbook path')).toBeVisible();
    expect(within(hero).queryByText(PICKER_SENTENCE)).toBeNull();
    expect(within(hero).queryByLabelText('Workbook file')).toBeNull();
  });

  it('treats a cancelled pick as no failure', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ path: null })));
    render(<Brief data={BASE} onRefetch={NOOP_REFETCH} onExpired={NOOP} setupDismissed={false} onDismissSetup={NOOP} />);
    const strip = screen.getByRole('region', { name: 'Three steps and your desk is ready' });

    await user.click(within(strip).getByRole('button', { name: 'Open' }));

    expect(within(strip).queryByText(PICKER_SENTENCE)).toBeNull();
    expect(within(strip).queryByLabelText('Workbook file')).toBeNull();
    expect(within(strip).queryByLabelText('Workbook path')).toBeNull();
  });

  it('uploads the chosen workbook as raw bytes and opens its mapping sheet', async () => {
    const user = userEvent.setup();
    const fetchMock = unavailable();
    fetchMock.mockImplementation(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/pick')) {
        return Response.json(
          { error: 'config:picker-unavailable', message: PICKER_SENTENCE },
          { status: 503 },
        );
      }
      return Response.json({ path: 'C:\\data\\workbooks\\Q4 sales.xlsx' });
    });
    render(<Brief data={CONFIGURED} onRefetch={NOOP_REFETCH} onExpired={NOOP} setupDismissed onDismissSetup={NOOP} />);
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    const file = new File(['workbook bytes'], 'Q4 sales.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });

    await user.click(within(hero).getByRole('button', { name: 'Change workbook (file)' }));
    await user.upload(await within(hero).findByLabelText('Workbook file'), file);
    await user.click(within(hero).getByRole('button', { name: 'Upload this file' }));

    await waitFor(() => expect(screen.getByRole('dialog', { name: 'Change sales data' })).toBeInTheDocument());
    const upload = fetchMock.mock.calls.find(([url]) => String(url) === '/sources/excel-watch/upload');
    expect(upload).toBeDefined();
    const headers = upload?.[1]?.headers as Record<string, string>;
    expect(headers['X-Workbook-Name']).toBe(encodeURIComponent('Q4 sales.xlsx'));
    expect(upload?.[1]?.body).toBe(file);
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/sources/excel-watch')).toBe(false);
  });

  it('connects a typed path through the same register seam', async () => {
    const user = userEvent.setup();
    const fetchMock = unavailable();
    fetchMock.mockImplementation(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (String(input).endsWith('/pick')) {
        return Response.json(
          { error: 'config:picker-unavailable', message: PICKER_SENTENCE },
          { status: 503 },
        );
      }
      return Response.json({ path: 'C:\\books\\sales.xlsx' });
    });
    const onRefetch = vi.fn(async () => {});
    render(<Brief data={BASE} onRefetch={onRefetch} onExpired={NOOP} setupDismissed={false} onDismissSetup={NOOP} />);
    const strip = screen.getByRole('region', { name: 'Three steps and your desk is ready' });

    await user.click(within(strip).getByRole('button', { name: 'Open' }));
    await user.type(await within(strip).findByLabelText('Workbook path'), 'C:\\books\\sales.xlsx');
    await user.click(within(strip).getByRole('button', { name: 'Use this path' }));

    await waitFor(() => expect(onRefetch).toHaveBeenCalled());
    const register = fetchMock.mock.calls.find(([url]) => String(url) === '/sources/excel-watch');
    expect(register).toBeDefined();
    expect(JSON.parse(String(register?.[1]?.body))).toEqual({ path: 'C:\\books\\sales.xlsx' });
  });
});
