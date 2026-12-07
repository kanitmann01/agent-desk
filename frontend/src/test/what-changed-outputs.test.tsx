// What changed carries the plugin outputs (ticket 622): a watched page's
// diff and a generic plugin's reading are rows in the one block, drawn by the
// same manifest element renderer as before. With no page watched there is no
// placeholder at all - the block simply has no watch row.
import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../dashboard/Dashboard';
import type { DashboardData, PluginCard } from '../types';

const NOOP = () => {};
const NOOP_REFETCH = async () => {};

const BASE: DashboardData = {
  version: '0.0.0-test',
  flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
  sources: { connected: 1, total: 3, items: [] },
  sales: { enabled: true, mode: 'unconfigured', status: null },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 0 },
  skills: [],
  layout: { cards: [] },
  plugins: { cards: [] },
};

/** A watched page: the manifest's delta, changed-line list and fetch time. */
const WATCHED_PAGE: PluginCard = {
  id: 'competitor-watch',
  title: 'Competitor Watch',
  version: '0.1.0',
  pilot: false,
  state: 'enabled',
  freshness: 'fresh',
  cause: '',
  checkedAt: '2026-12-07T10:30:00',
  pluginId: 'competitor-watch',
  instanceId: 'main',
  payload: {
    elements: [
      { kind: 'delta', label: 'Pricing page', value: '2 changes', direction: 'up' },
      {
        kind: 'list',
        title: 'What changed',
        rows: [
          { primary: '€41.00 per pallet', secondary: 'was removed' },
          { primary: '€44.50 per pallet', secondary: 'is new' },
        ],
      },
    ],
  },
};

/** A generic declarative plugin with a bound metric. */
const GENERIC: PluginCard = {
  id: 'notes-digester',
  title: 'Notes digester',
  version: '1.0.0',
  pilot: false,
  state: 'enabled',
  freshness: 'fresh',
  cause: '',
  checkedAt: '2026-12-07T09:00:00',
  payload: {
    elements: [{ kind: 'metric', value: '42', label: 'Notes read' }],
  },
};

function stubDesk() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (String(url).startsWith('/api/ledger')) {
      return { ok: true, status: 200, json: async () => ({ entries: [] }) } as Response;
    }
    if (String(url).startsWith('/api/profile/learned')) {
      return { ok: true, status: 200, json: async () => ({ entries: [] }) } as Response;
    }
    return { ok: true, status: 200, json: async () => ({}) } as Response;
  }));
}

/** The home screen with the given plugin cards visible in its layout. */
function show(cards: PluginCard[]) {
  stubDesk();
  const data: DashboardData = {
    ...BASE,
    layout: { cards: cards.map((card) => ({ key: card.id, title: null })) },
    plugins: { cards },
  };
  render(<Dashboard data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
  return screen.getByRole('region', { name: 'What changed' });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('What changed carries plugin outputs', () => {
  it('shows a watched page diff as a row', async () => {
    const block = show([WATCHED_PAGE]);

    expect(await within(block).findByText('Competitor Watch')).toBeInTheDocument();
    expect(within(block).getByText('What changed', { selector: '.w-list-title' })).toBeInTheDocument();
    expect(within(block).getByText('€44.50 per pallet')).toBeInTheDocument();
    expect(block.querySelector('[data-element-kind="delta"]')).toHaveTextContent('2 changes');
    // The manifest renderer drew both bound element kinds.
    expect(block.querySelector('[data-element-kind="delta"]')).not.toBeNull();
    expect(block.querySelector('[data-element-kind="list"]')).not.toBeNull();
  });

  it('renders nothing for page watch when no page is watched', async () => {
    const block = show([GENERIC]);

    expect(await within(block).findByText('Notes digester')).toBeInTheDocument();
    expect(within(block).queryByText('Competitor Watch')).toBeNull();
    // No placeholder anywhere on the home screen, not only in the block.
    expect(screen.queryByText(/No page is being watched/)).toBeNull();
    expect(screen.queryByText('PAGE WATCH')).toBeNull();
    expect(document.querySelector('.cell-plugin')).toBeNull();
  });

  it('draws the sitting delta and the reading lines in an output row', async () => {
    const card: PluginCard = {
      ...GENERIC,
      payload: {
        elements: [{ kind: 'metric', value: '42', label: 'Notes read' }],
        insight: {
          status: 'ok',
          source: 'local',
          blocks: [
            { kind: 'delta', text: 'Since you last looked: the reading moved from 40 to 42.' },
            { kind: 'note', text: 'Only the rows under the chart were looked at.' },
          ],
        },
      },
    };
    const block = show([card]);

    expect(await within(block).findByText('Notes digester')).toBeInTheDocument();
    expect(within(block).getByText('Since you last looked: the reading moved from 40 to 42.')).toBeInTheDocument();
    expect(within(block).getByText('Only the rows under the chart were looked at.')).toBeInTheDocument();
  });

  it('keeps one generic plugin output through the manifest renderer', async () => {
    const block = show([GENERIC]);

    expect(await within(block).findByText('Notes digester')).toBeInTheDocument();
    expect(within(block).getByText('42')).toBeInTheDocument();
    expect(within(block).getByText('Notes read')).toBeInTheDocument();
    expect(block.querySelector('[data-element-kind="metric"]')).not.toBeNull();
    // It is an output row, never a tile of its own.
    expect(document.querySelector('.brief > .cell-plugin')).toBeNull();
  });
});
