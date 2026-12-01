// The week line (ticket 05): the What changed card shows the last seven
// days in one plain sentence and copies exactly that sentence. The text
// comes from the dashboard payload; the card never re-counts it.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import WhatChanged from '../dashboard/WhatChanged';
import type { WeekSummary } from '../types';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const WEEK: WeekSummary = {
  days: 7,
  since: 1_796_000_000,
  until: 1_796_604_800,
  counts: { accepted: 2, dismissed: 1, decks: 1, reads: 2, asks: 2, undos: 1 },
  empty: false,
  text: 'This week I accepted 2 cards and dismissed 1, built 1 deck. (Nov 23 to Nov 30)',
};

function stubFetch() {
  return vi.fn(async () => ({
    ok: true,
    status: 200,
    json: async () => ({ entries: [] }),
  } as Response));
}

describe('the What changed week line', () => {
  it('renders the summary and copies that same text', async () => {
    const writeText = vi.fn(async () => {});
    Object.defineProperty(window.navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });
    vi.stubGlobal('fetch', stubFetch());
    render(
      <WhatChanged
        onRefetch={vi.fn(async () => {})}
        onExpired={vi.fn()}
        week={WEEK}
      />,
    );
    await act(async () => {});

    expect(screen.getByText(WEEK.text)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Copy this week' }));

    await waitFor(() => expect(writeText).toHaveBeenCalledWith(WEEK.text));
    expect(await screen.findByRole('button', { name: 'Copied' })).toBeInTheDocument();
  });
});
