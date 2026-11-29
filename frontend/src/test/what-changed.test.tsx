// The What changed card (035-16): the Home card reads the action
// ledger, renders time, action and why per row, offers Undo on exactly
// the changes that can still be reversed, posts the undo to the
// endpoint the Activity page already uses, and re-reads the ledger so
// the list tells the truth afterwards. An empty ledger gets the honest
// empty state, never a blank box. Red first: no SPA surface read
// /api/ledger before this ticket.
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import WhatChanged from '../dashboard/WhatChanged';
import type { LedgerEntry } from '../types';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const ENTRIES: LedgerEntry[] = [
  {
    id: 'a1',
    ts: 1_766_000_000,
    actor: 'agent-desk',
    action: 'card.added',
    subject: 'File the VAT receipt',
    why: 'The desk noticed the receipt deadline.',
    undoable: true,
    undoneBy: null,
    undoes: null,
  },
  {
    id: 'b2',
    ts: 1_765_999_000,
    actor: 'agent-desk',
    action: 'excel.poll',
    subject: 'sales.xlsx',
    why: 'The watched workbook was read.',
    undoable: false,
    undoneBy: null,
    undoes: null,
  },
  {
    id: 'c3',
    ts: 1_765_998_000,
    actor: 'agent-desk',
    action: 'card.dismissed',
    subject: 'Renew the parking permit',
    why: 'Dismissed from the inbox.',
    undoable: true,
    undoneBy: 'd4',
    undoes: 'c3',
  },
];

function ledgerResponse(entries: unknown) {
  return {
    ok: true,
    status: 200,
    json: async () => ({ entries }),
  } as Response;
}

function stubFetch(entries: unknown, undoReply?: { status: number; body: unknown }) {
  return vi.fn(async (url: string, init?: RequestInit) => {
    if (String(url).startsWith('/api/ledger') && (init?.method ?? 'GET') === 'GET') {
      return ledgerResponse(entries);
    }
    if (String(url) === '/api/ledger/undo' && init?.method === 'POST') {
      return {
        ok: (undoReply?.status ?? 200) < 400,
        status: undoReply?.status ?? 200,
        json: async () => undoReply?.body ?? { undone: 'a1', entry: 'u9' },
      } as Response;
    }
    throw new Error(`unexpected fetch: ${url}`);
  });
}

async function mount(fetchMock: ReturnType<typeof vi.fn>, props?: Partial<{ count: number }>) {
  vi.stubGlobal('fetch', fetchMock);
  render(
    <WhatChanged
      onRefetch={vi.fn(async () => {})}
      onExpired={vi.fn()}
      count={props?.count}
    />,
  );
  await act(async () => {});
}

describe('the What changed card', () => {
  it('renders ledger rows with time, action and why', async () => {
    await mount(stubFetch(ENTRIES), { count: 3 });
    expect(screen.getByText('card.added')).toBeInTheDocument();
    expect(screen.getByText('The desk noticed the receipt deadline.')).toBeInTheDocument();
    expect(screen.getByText('excel.poll')).toBeInTheDocument();
    expect(screen.getByText('The watched workbook was read.')).toBeInTheDocument();
    expect(screen.getByText('3 recent')).toBeInTheDocument();
  });

  it('offers Undo only on changes that can still be undone', async () => {
    await mount(stubFetch(ENTRIES));
    const undo = screen.getByRole('button', { name: 'Undo card.added' });
    expect(undo).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Undo excel.poll' })).toBeNull();
    // Already undone: the row says so instead of offering a dead control.
    expect(screen.getByText('Undone')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Undo card.dismissed' })).toBeNull();
  });

  it('posts the undo to the ledger undo endpoint and re-reads the ledger', async () => {
    const user = userEvent.setup();
    const fetchMock = stubFetch(ENTRIES);
    const onRefetch = vi.fn(async () => {});
    vi.stubGlobal('fetch', fetchMock);
    render(<WhatChanged onRefetch={onRefetch} onExpired={vi.fn()} />);
    await act(async () => {});
    await user.click(screen.getByRole('button', { name: 'Undo card.added' }));
    await waitFor(() => expect(onRefetch).toHaveBeenCalled());
    const undoCall = fetchMock.mock.calls.find(
      ([url, init]) => String(url) === '/api/ledger/undo' && init?.method === 'POST',
    );
    expect(undoCall).toBeDefined();
    expect(JSON.parse(String(undoCall?.[1]?.body))).toEqual({ id: 'a1' });
    // The ledger was read again after the undo landed.
    const ledgerReads = fetchMock.mock.calls.filter(
      ([url]) => String(url) === '/api/ledger?limit=10',
    );
    expect(ledgerReads.length).toBe(2);
  });

  it('shows the honest empty state when nothing has changed', async () => {
    await mount(stubFetch([]));
    expect(screen.getByText('Nothing has changed yet.')).toBeInTheDocument();
    expect(screen.getByText('none yet')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Undo/ })).toBeNull();
  });

  it('keeps the last list and says so when the desk cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => {
      throw new TypeError('network down');
    }));
    render(<WhatChanged onRefetch={vi.fn(async () => {})} onExpired={vi.fn()} />);
    await act(async () => {});
    expect(screen.getByText(/could not reach the desk/i)).toBeInTheDocument();
    expect(screen.queryByText('card.added')).toBeNull();
  });

  it('says the undo failed instead of pretending it worked', async () => {
    const user = userEvent.setup();
    await mount(stubFetch(ENTRIES, { status: 409, body: { error: 'That change was already undone.' } }));
    await user.click(screen.getByRole('button', { name: 'Undo card.added' }));
    await waitFor(() => expect(screen.getByText(/could not be undone/i)).toBeInTheDocument());
    // No re-read happened: the ledger on screen is still the old truth.
    const fetchMock = vi.mocked(fetch);
    const ledgerReads = fetchMock.mock.calls.filter(
      ([url]) => String(url) === '/api/ledger?limit=10',
    );
    expect(ledgerReads.length).toBe(1);
  });
});
