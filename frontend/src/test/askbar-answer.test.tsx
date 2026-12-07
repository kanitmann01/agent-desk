// The Ask bar's answer (ticket 01): the answer sits directly under the Ask
// bar in DOM order and takes focus when it arrives, so keyboard and
// screen-reader users land on it. A refused ask does not steal focus.
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../dashboard/Dashboard';
import type { DashboardData } from '../types';

const NOOP = () => {};
const NOOP_REFETCH = async () => {};

const DATA: DashboardData = {
  version: '0.0.0-test',
  flags: { excelEnabled: false, calendarEnabled: false, endpointEnabled: false },
  sources: {
    connected: 1,
    total: 3,
    items: [{ id: 'research-endpoint', status: 'connected', detail: 'AI connected.' }],
  },
  sales: { enabled: true, mode: 'unconfigured', status: null },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 0 },
  agentLoop: { lastRunTs: null, nextRunTs: null, enabled: true, running: false },
  decks: [],
  digest: { ts: null, day: null },
  ledger: { count: 0, latestTs: null },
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

/** Stub the ask endpoint with one answer body; other reads get an empty object. */
function stubAsk(body: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    if (String(input) === '/research') return Response.json(body);
    return Response.json({});
  }));
}

/** Type a question into the Ask bar and press its Research control. */
function ask(question: string) {
  fireEvent.change(screen.getByRole('textbox', { name: 'Research question' }), {
    target: { value: question },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Research' }));
}

/**
 * The answer's focus lands in an effect after it renders, and RTL's
 * `findBy*` resolves on the DOM mutation before React flushes that effect,
 * so asserting focus straight after the text appears races the effect on a
 * busy machine. Wait for the published focused state instead (bounded,
 * re-querying so a replaced element cannot hide the result).
 */
async function expectAnswerFocused(): Promise<HTMLElement> {
  await waitFor(() => {
    expect(screen.getByRole('region', { name: 'Research answer' })).toHaveFocus();
  });
  return screen.getByRole('region', { name: 'Research answer' });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('the Ask bar answer (ticket 01)', () => {
  it('sits directly under the Ask bar and takes focus when it arrives', async () => {
    stubAsk({ status: 'ok', summary: 'Two decks cover it.', sources: [] });
    render(<Dashboard data={DATA} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    ask('What moved today?');
    await screen.findByText('Two decks cover it.');
    const bar = screen.getByRole('region', { name: 'Ask your desk' });
    const answer = await expectAnswerFocused();
    expect(bar.nextElementSibling).toBe(answer);
  });

  // Spec 037 (1.4) on main focuses a refused ask too, so it never looks like nothing happened.
  it('moves focus to a refused ask as well', async () => {
    stubAsk({ status: 'degraded', cause: 'The AI is paused.' });
    render(<Dashboard data={DATA} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    ask('What moved today?');
    expect(await screen.findByText('The AI is paused.')).toBeInTheDocument();
    await expectAnswerFocused();
  });
});

describe('the Ask bar answer sources (ticket 02)', () => {
  it('lists each source as a From line under the answer', async () => {
    stubAsk({ status: 'ok', summary: 'Two decks cover it.', sources: ['Deck A', 'Ledger B'] });
    render(<Dashboard data={DATA} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    ask('What moved today?');
    await screen.findByText('Two decks cover it.');
    const answer = screen.getByRole('region', { name: 'Research answer' });
    expect(within(answer).getByText('From: Deck A')).toBeInTheDocument();
    expect(within(answer).getByText('From: Ledger B')).toBeInTheDocument();
  });

  it('shows no From line when the answer has no sources', async () => {
    stubAsk({ status: 'ok', summary: 'Nothing new.', sources: [] });
    render(<Dashboard data={DATA} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    ask('What moved today?');
    await screen.findByText('Nothing new.');
    expect(screen.queryByText(/^From:/)).toBeNull();
  });
});
