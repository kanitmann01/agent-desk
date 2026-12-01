// The week line (ticket 05): What changed shows the last seven days in
// one paste-ready sentence above its rows, and the copy action puts that
// same sentence on the clipboard. The line comes from the dashboard
// payload, so the card never counts on its own.
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import WhatChanged from '../dashboard/WhatChanged';

const WEEK = 'This week: 2 cards accepted, 1 deck built, and 1 undo.';
const EMPTY = 'Nothing happened this week.';

function stubFetch() {
  return vi.fn(async (url: string) => {
    if (String(url).startsWith('/api/ledger')) {
      return {
        ok: true,
        status: 200,
        json: async () => ({ entries: [] }),
      } as Response;
    }
    throw new Error(`unexpected fetch: ${url}`);
  });
}

function stubClipboard() {
  const writeText = vi.fn(async () => {});
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: { writeText },
  });
  return writeText;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, 'clipboard');
});

describe('the What changed week line', () => {
  it('renders the week sentence above the ledger rows', async () => {
    vi.stubGlobal('fetch', stubFetch());
    render(<WhatChanged onRefetch={vi.fn(async () => {})} onExpired={vi.fn()} week={WEEK} />);

    expect(await screen.findByText(WEEK)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Copy the week' })).toBeInTheDocument();
    expect(screen.getByText('Nothing has changed yet.')).toBeInTheDocument();
  });

  it('copies the same sentence to the clipboard', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', stubFetch());
    const writeText = stubClipboard();
    render(<WhatChanged onRefetch={vi.fn(async () => {})} onExpired={vi.fn()} week={WEEK} />);

    await user.click(await screen.findByRole('button', { name: 'Copy the week' }));

    await waitFor(() => expect(writeText).toHaveBeenCalledWith(WEEK));
    expect(screen.getByRole('button', { name: 'Copied' })).toBeInTheDocument();
  });

  it('shows and copies an empty week without inventing a count', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', stubFetch());
    const writeText = stubClipboard();
    render(<WhatChanged onRefetch={vi.fn(async () => {})} onExpired={vi.fn()} week={EMPTY} />);

    expect(await screen.findByText(EMPTY)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Copy the week' }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(EMPTY));
  });

  it('shows no week line when the payload carries none', async () => {
    vi.stubGlobal('fetch', stubFetch());
    render(<WhatChanged onRefetch={vi.fn(async () => {})} onExpired={vi.fn()} />);

    expect(await screen.findByText('Nothing has changed yet.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Copy the week' })).toBeNull();
  });
});
