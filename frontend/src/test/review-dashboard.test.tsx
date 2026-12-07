// The dashboard review's own regressions: the exact stage value behind its
// compact label, a failure that is not an empty answer, the thirty-second line
// on a slow-disk save, and the Page watch offer on a desk that cannot read
// the web.
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../dashboard/Dashboard';
import Brief from '../dashboard/Brief';
import PluginCardView from '../dashboard/PluginCardView';
import { StageChart } from '../dashboard/cells';
import type { DashboardData, PluginCard } from '../types';

const NOOP = () => {};
const NOOP_REFETCH = async () => {};

const DATA: DashboardData = {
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

const MANUAL_CARD: PluginCard = {
  id: 'headcount',
  title: 'Headcount',
  version: '0.1.0',
  pilot: false,
  state: 'enabled',
  freshness: 'fresh',
  cause: '',
  manualMetric: 'headcount',
  payload: { elements: [{ kind: 'metric', value: '10', label: 'Headcount' }] },
};

/** A promise whose answer one test hands over by hand. */
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

/** The shape api.ts reads: ok, status and a JSON body. */
function jsonResponse(body: unknown, status = 200) {
  return { ok: status < 400, status, json: async () => body } as Response;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('a stage label carries its exact value', () => {
  it('titles the compact label with the stage and the full signed value', () => {
    render(<StageChart stages={[{ stage: 'Prospect', net: 1234567, deals: 3 }]} />);
    const value = document.querySelector('.stage-val') as HTMLElement;
    expect(value).not.toBeNull();
    expect(value).toHaveTextContent('1.2M');
    expect(value).toHaveAttribute('title', 'Prospect: +1,234,567');
  });
});

describe('a refused research answer', () => {
  it('shows the server error instead of an empty answer', async () => {
    const onRefetch = vi.fn(async () => {});
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(
      { error: 'The AI answered without a summary.' },
      500,
    )));
    render(<Dashboard data={DATA} onRefetch={onRefetch} onExpired={NOOP} />);
    fireEvent.change(screen.getByLabelText('Research question'), { target: { value: 'What changed?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Research' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('The AI answered without a summary.');
    // The failure is said in place; no blank answer claims to be one.
    expect(document.querySelector('.brief-answer-copy')).toBeNull();
    expect(onRefetch).not.toHaveBeenCalled();
  });
});

describe('the thirty-second line on a slow-disk save', () => {
  it('says a manual value save is taking longer after thirty seconds', async () => {
    vi.useFakeTimers();
    const gate = deferred<Response>();
    vi.stubGlobal('fetch', vi.fn(() => gate.promise));
    render(<PluginCardView card={MANUAL_CARD} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    fireEvent.change(screen.getByLabelText('Set the value'), { target: { value: '42' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(30000);
    });
    const status = screen.getByText(/Saving the value/).closest('[role="status"]') as HTMLElement;
    expect(status).toHaveTextContent('taking longer than usual');
    expect(status).toHaveTextContent('You may leave this page');
    await act(async () => {
      gate.resolve(jsonResponse({}));
    });
  });
});

describe('the research answer card follows the layout', () => {
  it('shows the layout\'s custom title on the answer region', async () => {
    const data: DashboardData = {
      ...DATA,
      layout: {
        cards: DATA.layout.cards.map((card) => (
          card.key === 'research' ? { ...card, title: 'Digging' } : card
        )),
      },
    };
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ status: 'ok', summary: 'An answer.', sources: [] })));
    render(<Dashboard data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    fireEvent.change(screen.getByLabelText('Research question'), { target: { value: 'What changed?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Research' }));
    const region = await screen.findByRole('region', { name: 'Research answer' });
    expect(within(region).getByRole('heading', { name: 'Digging' })).toBeInTheDocument();
  });

  it('lands the wait and the answer with the research card hidden', async () => {
    vi.useFakeTimers();
    const gate = deferred<Response>();
    const data: DashboardData = {
      ...DATA,
      layout: { cards: DATA.layout.cards.filter((card) => card.key !== 'research') },
    };
    vi.stubGlobal('fetch', vi.fn(() => gate.promise));
    render(<Dashboard data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    fireEvent.change(screen.getByLabelText('Research question'), { target: { value: 'What changed?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Research' }));
    // Hiding the card hides the idle card only; the bar still answers.
    expect(screen.queryByRole('region', { name: 'Research answer' })).toBeNull();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    const region = screen.getByRole('region', { name: 'Research answer' });
    expect(within(region).getByRole('status')).toHaveTextContent(
      'Asking your AI for a sourced summary',
    );
    await act(async () => {
      gate.resolve(jsonResponse({ status: 'ok', summary: 'An answer.', sources: [] }));
    });
    expect(screen.getByRole('region', { name: 'Research answer' })).toBe(region);
    expect(region.querySelector('.brief-answer-copy')).toHaveTextContent('An answer.');
  });

  it('shows a failure alert with the research card hidden', async () => {
    const gate = deferred<Response>();
    const data: DashboardData = {
      ...DATA,
      layout: { cards: DATA.layout.cards.filter((card) => card.key !== 'research') },
    };
    vi.stubGlobal('fetch', vi.fn(() => gate.promise));
    render(<Dashboard data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    fireEvent.change(screen.getByLabelText('Research question'), { target: { value: 'What changed?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Research' }));
    await act(async () => {
      gate.resolve(jsonResponse({ error: 'The AI answered without a summary.' }, 500));
    });
    expect(screen.getByRole('region', { name: 'Research answer' })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('The AI answered without a summary.');
  });
});

describe('a plugin card the server dropped', () => {
  const LIVE: PluginCard = {
    id: 'notes-live',
    title: 'Notes digester',
    version: '1.0.0',
    pilot: false,
    state: 'enabled',
    freshness: 'fresh',
    cause: '',
    payload: { elements: [{ kind: 'text', label: 'Reading', text: 'A note.' }] },
  };
  const LAYOUT = [
    { key: 'sales', title: null },
    { key: 'commitments', title: null },
    { key: 'research', title: null },
    { key: LIVE.id, title: null },
    { key: 'gone-plugin', title: null },
  ];
  const data: DashboardData = {
    ...DATA,
    layout: { cards: LAYOUT },
    plugins: { cards: [LIVE] },
  };

  it('leaves no plugin tile behind and lists the dropped key nowhere', () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({})));
    render(<Dashboard data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);

    // The plugin is an output row in What changed now, never a tile of its
    // own; a dropped key stays dropped.
    expect(document.querySelector('.brief > .cell-plugin')).toBeNull();
    const whatChanged = screen.getByRole('region', { name: 'What changed' });
    expect(within(whatChanged).getByText('Notes digester')).toBeInTheDocument();
    expect(screen.queryByText(/gone-plugin/)).toBeNull();
    // One composition: no second dashboard to open.
    expect(screen.queryByRole('button', { name: 'Customize' })).toBeNull();
    expect(document.querySelector('.bento')).toBeNull();
    expect(document.querySelector('.cust-cell')).toBeNull();
  });
});

describe('a tracker whose workbook moved', () => {
  // The tracker's amber card: the workbook moved, locked or is unreadable.
  // It carries no payload and no setup step, and only its own Set up
  // control can fix it. Pipeline still owns it, so Brief still draws it.
  const TRACKER_ATTENTION: PluginCard = {
    id: 'excel-report~moved',
    title: 'Pipeline tracker',
    version: '0.1.0',
    pilot: false,
    state: 'enabled',
    freshness: 'attention',
    cause: 'The workbook moved or is unreadable.',
    pluginId: 'excel-report',
    instanceId: 'moved',
    payload: null,
  };

  it('keeps the tracker, with its Set up control', () => {
    const data: DashboardData = {
      ...DATA,
      layout: { cards: [{ key: TRACKER_ATTENTION.id, title: null }] },
      plugins: { cards: [TRACKER_ATTENTION] },
    };
    render(<Brief data={data} onRefetch={NOOP_REFETCH} onExpired={NOOP} />);
    expect(screen.getAllByText('Pipeline tracker').length).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: 'Set up' })).toBeInTheDocument();
  });
});
