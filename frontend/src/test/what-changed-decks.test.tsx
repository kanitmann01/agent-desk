// What changed carries the deck output rows (035-4, ticket 618): a running
// deck is a non-link placeholder that falls back to the brief, a finished
// deck is the download link, and both live in the one What changed block.
// The running row is replaced when the dashboard poll hands over the
// finished payload, which is the follow the old decks cell relied on.
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import WhatChanged from '../dashboard/WhatChanged';
import type { DeckRun } from '../types';

const RUNNING: DeckRun = {
  id: 9,
  title: 'the Q3 review brief',
  template: 'starter',
  variant: 'dark',
  status: 'running',
  file: '',
  createdAt: 1_766_000_100,
};

const FINISHED: DeckRun = {
  id: 7,
  title: 'The Q3 Review',
  template: 'starter',
  variant: 'dark',
  status: 'ok',
  file: 'abc123/deck.pptx',
  createdAt: 1_766_000_000,
};

const FINISHED_SAME_RUN: DeckRun = {
  ...RUNNING,
  title: 'The Q3 Review',
  status: 'ok',
  file: 'abc123/deck.pptx',
};

const onRefetch = vi.fn(async () => {});
const onExpired = vi.fn();

function stubLedger() {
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

async function mount(decks: DeckRun[]) {
  vi.stubGlobal('fetch', stubLedger());
  const view = render(
    <WhatChanged onRefetch={onRefetch} onExpired={onExpired} decks={decks} />,
  );
  await act(async () => {});
  return view;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('What changed deck rows', () => {
  it('renders a running deck as a non-link row and a finished deck as its download link', async () => {
    const { container } = await mount([RUNNING, FINISHED]);
    expect(screen.getByText('the Q3 review brief')).toBeInTheDocument();
    expect(screen.getByText('Building your deck...')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Open the Q3 review brief/ })).toBeNull();
    const skeleton = container.querySelector('[data-deck-state="running"]');
    expect(skeleton).not.toBeNull();
    expect(skeleton?.getAttribute('aria-busy')).toBe('true');
    expect(container.querySelector('a[href*="/agents/runs/9/"]')).toBeNull();

    const link = screen.getByRole('link', { name: /Open The Q3 Review/ });
    expect(link).toHaveAttribute('href', '/agents/runs/7/download');
    expect(screen.getByText('ok')).toBeInTheDocument();
  });

  it('follows a running deck to its finished row when the payload refreshes', async () => {
    const { container, rerender } = await mount([RUNNING]);
    expect(container.querySelectorAll('[data-deck-state="running"]')).toHaveLength(1);
    expect(screen.queryByRole('link', { name: /Open The Q3 Review/ })).toBeNull();

    rerender(
      <WhatChanged onRefetch={onRefetch} onExpired={onExpired} decks={[FINISHED_SAME_RUN]} />,
    );

    const link = screen.getByRole('link', { name: /Open The Q3 Review/ });
    expect(link).toHaveAttribute('href', '/agents/runs/9/download');
    expect(container.querySelectorAll('[data-deck-state="running"]')).toHaveLength(0);
  });
});
