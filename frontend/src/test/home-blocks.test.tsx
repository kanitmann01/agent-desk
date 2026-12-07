// The home is five blocks, not a grid (038-12 / #627): Ask bar, Today,
// Pipeline, What changed, and the transient Get started strip. Many
// plugin cards may feed the three host blocks, but none of them may
// become a block of its own.
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../dashboard/Dashboard';
import type { DashboardData, PluginCard, Recommendation } from '../types';

const NOOP = () => {};
const NOOP_REFETCH = async () => {};

const STEPS: NonNullable<DashboardData['setup']>['steps'] = [
  {
    id: 'ai', title: 'Add your AI key', reason: 'It answers your questions.',
    href: '/settings#ai', action: null, done: false,
  },
  {
    id: 'workbook', title: 'Open your sales workbook', reason: 'The pipeline comes from it.',
    href: '/settings#tools', action: '/sources/excel-watch/pick', done: false,
  },
  {
    id: 'calendar', title: 'Connect Outlook', reason: 'Today comes from it.',
    href: '/sources/calendar-bridge/microsoft/connect', action: null, done: false,
  },
];

const RECOMMENDATION: Recommendation = {
  cardId: 'card-1',
  title: 'Harborlight Freight: December 15',
  why: 'You told the desk this deadline.',
  whySource: 'rule',
  score: null,
  due: '2026-12-15',
  href: '/inbox',
  actionLabel: 'Open Inbox',
  sample: false,
  cites: [3],
  artifact: 'Draft the renewal reply.',
  confidence: 0.8,
  evidence: [3],
};

function pluginCard(id: string, extra: Partial<PluginCard> = {}): PluginCard {
  return {
    id,
    title: id,
    version: '1.0.0',
    pilot: false,
    state: 'enabled',
    freshness: 'fresh',
    cause: '',
    checkedAt: '2026-12-07T10:30:00',
    payload: { elements: [{ kind: 'metric', value: '1', label: id }] },
    ...extra,
  };
}

// Sixteen cards across every plugin family: two trackers, two mail
// digests, four page watches and eight generic outputs.
const CARDS: PluginCard[] = [
  pluginCard('excel-report~q4', {
    payload: {
      elements: [],
      tracker: {
        name: 'Open deals', value: '10', unit: 'deals', delta: '1',
        direction: 'up', file: 'pipeline.xlsx', points: [1, 2, 3],
      },
    },
  }),
  pluginCard('excel-report~emea'),
  pluginCard('outlook-digest', {
    payload: {
      elements: [{
        kind: 'list',
        title: 'Mail',
        rows: [{ primary: 'Harold wants the renewal signed', secondary: 'today' }],
      }],
    },
  }),
  pluginCard('waiting-on-you'),
  ...Array.from({ length: 4 }, (_, n) => pluginCard(`page-watch~${n}`)),
  ...Array.from({ length: 8 }, (_, n) => pluginCard(`generic-plugin-${n}`)),
];

function baseData(overrides: Partial<DashboardData> = {}): DashboardData {
  return {
    version: '0.0.0-test',
    flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
    sources: {
      connected: 1,
      total: 3,
      items: [{ id: 'research-endpoint', status: 'connected', detail: 'AI connected.' }],
    },
    sales: { enabled: true, mode: 'unconfigured', status: null },
    commitments: { enabled: true, mode: 'unavailable', status: null },
    research: { enabled: true, lastAnsweredTs: null },
    inbox: { waiting: 0 },
    skills: [],
    setup: { steps: STEPS, sample: false, sampleOffer: false },
    recommendations: [RECOMMENDATION],
    layout: {
      cards: [
        { key: 'sales', title: null },
        { key: 'commitments', title: null },
        { key: 'research', title: null },
        { key: 'skills', title: null },
        ...CARDS.map((card) => ({ key: card.id, title: null })),
      ],
    },
    plugins: { cards: CARDS },
    ...overrides,
  };
}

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

function show(data: DashboardData) {
  stubDesk();
  render(<Dashboard data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
}

/** One count per home block, by its own marker. */
function blockCounts() {
  return {
    ask: document.querySelectorAll('main > .cmd').length,
    today: document.querySelectorAll('.cell-today').length,
    pipeline: document.querySelectorAll('.cell-hero').length,
    changed: document.querySelectorAll('.brief-what-changed').length,
    setup: document.querySelectorAll('#get-started').length,
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('the home is five blocks', () => {
  it('draws one Ask bar, Today, Pipeline, What changed and Get started', () => {
    show(baseData());
    expect(blockCounts()).toEqual({
      ask: 1, today: 1, pipeline: 1, changed: 1, setup: 1,
    });
    // Three cells: Pipeline, Today and the transient strip. What changed
    // is its own block beside them.
    // Three block cells outside What changed: Pipeline, Today and the
    // transient strip. What changed's own card is a cell too, so it is
    // excluded here rather than counted as a fourth home block.
    const cells = Array.from(document.querySelectorAll('.cell'))
      .filter((el) => !el.closest('.brief-what-changed'));
    expect(cells).toHaveLength(3);
  });

  it('keeps five blocks with sixteen plugin cards in the layout', () => {
    show(baseData());
    expect(blockCounts()).toEqual({
      ask: 1, today: 1, pipeline: 1, changed: 1, setup: 1,
    });
    // No plugin card draws a cell or a standalone widget tile.
    const cells = Array.from(document.querySelectorAll('.cell'))
      .filter((el) => !el.closest('.brief-what-changed'));
    expect(cells).toHaveLength(3);
    const tiles = Array.from(document.querySelectorAll('article.widget'))
      .filter((el) => !el.closest('.brief-what-changed'));
    expect(tiles).toHaveLength(0);
    expect(document.querySelectorAll('.cell-plugin')).toHaveLength(0);
  });

  it('puts every plugin output inside a host block', () => {
    show(baseData());
    const rows = Array.from(document.querySelectorAll('[data-plugin-id]'));
    expect(rows.length).toBeGreaterThan(0);
    for (const row of rows) {
      expect(row.closest('.cell-today, .cell-hero, .brief-what-changed')).not.toBeNull();
    }
    // The tracker feeds Pipeline, the mail rows feed Today.
    expect(document.querySelector('.cell-hero .workbook-metric')).not.toBeNull();
    const mailRows = screen.getAllByText('Harold wants the renewal signed');
    expect(mailRows.length).toBeGreaterThan(0);
    expect(mailRows.some((row) => row.closest('.cell-today') !== null)).toBe(true);
  });

  it('drops Get started once every setup step is done', () => {
    show(baseData({
      setup: {
        steps: STEPS.map((step) => ({ ...step, done: true })),
        sample: false,
        sampleOffer: false,
      },
    }));
    expect(blockCounts()).toEqual({
      ask: 1, today: 1, pipeline: 1, changed: 1, setup: 0,
    });
  });
});
