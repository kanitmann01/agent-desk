// learns-you (ticket 04): under "Learned from N interactions." the dashboard
// shows the three newest learned lines with Forget and a See all link; an
// empty profile adds nothing. The learned route is fetched with fetch mocked.
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Brief from '../dashboard/Brief';
import type { DashboardData } from '../types';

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
  learned: { interactions: 5 },
} as DashboardData;

const ENTRIES = [
  { id: 'a', text: 'Oldest line about Harborlight.', ts: 100 },
  { id: 'b', text: 'Second line about the Berlin office.', ts: 200 },
  { id: 'c', text: 'Third line about renewals.', ts: 300 },
  { id: 'd', text: 'Newest line about Q3 pipeline.', ts: 400 },
];

function jsonResponse(data: unknown): Response {
  return { ok: true, status: 200, json: async () => data } as Response;
}

function mockLearned(entries: unknown[]) {
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === 'POST') return jsonResponse({ ok: true });
    return jsonResponse({ focusTopics: [], entries });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function show() {
  render(<Brief data={BASE} onRefetch={async () => {}} onExpired={() => {}} />);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('dashboard learned strip', () => {
  it('shows nothing extra when nothing was learned', async () => {
    mockLearned([]);
    show();
    expect(await screen.findByText('Learned from 5 interactions.')).toBeInTheDocument();
    await waitFor(() => expect(screen.queryAllByRole('button', { name: 'Forget' })).toHaveLength(0));
    expect(screen.queryByRole('link', { name: 'See all' })).not.toBeInTheDocument();
  });

  it('shows the three newest lines with Forget and a See all link', async () => {
    mockLearned(ENTRIES);
    show();
    expect(await screen.findByText('Newest line about Q3 pipeline.')).toBeInTheDocument();
    expect(screen.getByText('Third line about renewals.')).toBeInTheDocument();
    expect(screen.getByText('Second line about the Berlin office.')).toBeInTheDocument();
    expect(screen.queryByText('Oldest line about Harborlight.')).not.toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Forget' })).toHaveLength(3);
    expect(screen.getByRole('link', { name: 'See all' })).toHaveAttribute('href', '/settings#memory-settings');
  });

  it('forgets one line through the remove route and drops it', async () => {
    const fetchMock = mockLearned(ENTRIES);
    show();
    const newest = await screen.findByText('Newest line about Q3 pipeline.');
    const row = newest.closest('li') as HTMLElement;
    fireEvent.click(row.querySelector('button') as HTMLButtonElement);
    await waitFor(() => expect(screen.queryByText('Newest line about Q3 pipeline.')).not.toBeInTheDocument());
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(post?.[0]).toBe('/api/profile/learned/remove');
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ id: 'd' });
  });
});
