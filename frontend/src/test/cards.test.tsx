// The card-contents ticket's behavior suite: the honest states of the
// skills and plugin cards and the shared cell markup, with the content
// effects gone (no canvas, no per-character spectacle, no count-up).
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import PluginCardView from '../dashboard/PluginCardView';
import SkillsCard from '../dashboard/SkillsCard';
import { CellHead, DigestList, HealthMatrix, StageChart, TrackerFigure } from '../dashboard/cells';
import type { TrackerView } from '../types';

const NOOP_REFETCH = async () => {};
const NOOP_EXPIRED = () => {};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('the skills card', () => {
  it('lists skills as real run buttons', async () => {
    const onRun = vi.fn();
    const user = userEvent.setup();
    render(
      <SkillsCard
        skills={[
          { id: 1, name: 'Monday numbers', description: 'Summarize the sheet' },
          { id: 2, name: 'Standup notes', description: '' },
        ]}
        busy={false}
        onRun={onRun}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Run Monday numbers' }));
    expect(onRun).toHaveBeenCalledWith(1);
    expect(screen.getByText('2 saved')).toBeInTheDocument();
  });

  it('ignores runs while a skill is already running', async () => {
    const onRun = vi.fn();
    const user = userEvent.setup();
    render(
      <SkillsCard skills={[{ id: 1, name: 'A', description: '' }]} busy onRun={onRun} />,
    );
    await user.click(screen.getByRole('button', { name: 'Run A' }));
    expect(onRun).not.toHaveBeenCalled();
  });
});

describe('the plugin card', () => {
  it('carries the pilot badge when new', () => {
    render(
      <PluginCardView
        card={{ id: 'p1', title: 'Invoice tracker', version: '1.2.0', pilot: true, state: 'active', freshness: 'fresh', cause: '' }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    expect(screen.getByText('PILOT')).toHaveClass('badge-pilot');
    expect(document.querySelector('.stamp')).not.toHaveClass('amber');
  });

  it('stamps a stale source stale, not live, and names an older day', () => {
    render(
      <PluginCardView
        card={{
          id: 'audit-overflow',
          title: 'Regional Pipeline',
          version: '0.1.0',
          pilot: true,
          state: 'enabled',
          freshness: 'fresh',
          cause: '',
          checkedAt: '2020-01-01T00:00:00',
          payload: {
            elements: [{ kind: 'metric', value: '123456789012345', label: 'Pipeline' }],
            source: { state: 'stale' },
          },
        }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    expect(screen.getByText('Stale since 1 Jan 2020, 00:00')).toBeInTheDocument();
    expect(screen.queryByText('live')).toBeNull();
    expect(document.querySelector('.stamp')).toHaveClass('amber');
    expect(screen.getByText('123456789012345')).toBeInTheDocument();

    cleanup();
    const now = new Date();
    const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}T09:05:00`;
    render(
      <PluginCardView
        card={{
          id: 'audit-overflow',
          title: 'Regional Pipeline',
          version: '0.1.0',
          pilot: true,
          state: 'enabled',
          freshness: 'fresh',
          cause: '',
          checkedAt: today,
          payload: { elements: [], source: { state: 'stale' } },
        }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    expect(screen.getByText('Stale since 09:05')).toBeInTheDocument();
  });

  it('draws lists, tables and statuses, not only metric and text', () => {
    render(
      <PluginCardView
        card={{
          id: 'outlook-digest',
          title: 'Outlook Brief',
          version: '0.3.0',
          pilot: true,
          state: 'enabled',
          freshness: 'fresh',
          cause: '',
          payload: {
            elements: [
              { kind: 'metric', value: '5', label: 'Active messages (24h)' },
              {
                kind: 'list',
                title: 'Active threads',
                rows: [
                  { primary: 'Q4 pipeline review', secondary: 'Priya Raman', meta: '3 msg · 2 h ago' },
                  { primary: 'Lunch on Friday?', secondary: 'Ana Souza', meta: '1 msg · 1 h ago' },
                ],
              },
              {
                kind: 'table',
                title: 'Reply starters',
                columns: ['Starter', 'Style'],
                rows: [['I am on it', 'Direct'], ['Could you confirm?', 'Clarify']],
              },
              { kind: 'status', text: 'Reading headers only', tone: 'ok' },
            ],
          },
        }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    expect(screen.getByText('Active threads')).toBeInTheDocument();
    expect(screen.getByText('Q4 pipeline review')).toBeInTheDocument();
    expect(screen.getByText('3 msg · 2 h ago')).toBeInTheDocument();
    expect(screen.getByRole('table')).toBeInTheDocument();
    expect(screen.getByText('Could you confirm?')).toBeInTheDocument();
    expect(screen.getByText('Reading headers only')).toBeInTheDocument();
  });

  it('states the cause honestly under the amber pair when attention', () => {
    render(
      <PluginCardView
        card={{ id: 'p1', title: 'Invoice tracker', version: '1.2.0', pilot: true, state: 'active', freshness: 'attention', cause: 'data source has not run' }}
        onRefetch={NOOP_REFETCH}
        onExpired={NOOP_EXPIRED}
      />,
    );
    expect(document.querySelector('.card')).toHaveClass('amber');
    expect(document.querySelector('.stamp')).toHaveClass('amber');
    expect(screen.getByText('data source has not run')).toBeInTheDocument();
    expect(screen.getByText(/Re-test runs the plugin's data source again/)).toBeInTheDocument();
  });

  it('re-tests from the overflow menu against the plugin endpoint, once', async () => {
    const fetchMock = vi.fn(
      async (_url: RequestInfo | URL, _init?: RequestInit) => Response.json({}),
    );
    vi.stubGlobal('fetch', fetchMock);
    const onRefetch = vi.fn(async () => {});
    const user = userEvent.setup();
    render(
      <PluginCardView
        card={{ id: 'p1', title: 'Invoice tracker', version: '1.2.0', pilot: false, state: 'active', freshness: 'attention', cause: 'data source has not run' }}
        onRefetch={onRefetch}
        onExpired={NOOP_EXPIRED}
      />,
    );
    await user.click(screen.getByRole('button', { name: /^Widget options/ }));
    await user.click(screen.getByRole('menuitem', { name: 'Re-test now' }));
    const retestCall = fetchMock.mock.calls.find(([u]) => String(u) === '/api/marketplace/retest');
    expect(retestCall?.[0]).toBe('/api/marketplace/retest');
    expect(retestCall?.[1]?.body).toBe(JSON.stringify({ id: 'p1' }));
    await vi.waitFor(() => expect(onRefetch).toHaveBeenCalled());
  });

  it('disables the re-test item while one is already running', async () => {
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async () => {
      await gate;
      return Response.json({});
    }));
    const user = userEvent.setup();
    render(
      <PluginCardView
        card={{ id: 'p1', title: 'Invoice tracker', version: '1.2.0', pilot: false, state: 'active', freshness: 'attention', cause: 'data source has not run' }}
        onRefetch={async () => {}}
        onExpired={NOOP_EXPIRED}
      />,
    );
    await user.click(screen.getByRole('button', { name: /^Widget options/ }));
    await user.click(screen.getByRole('menuitem', { name: 'Re-test now' }));
    // Open the menu again while the first re-test is still in flight.
    await user.click(screen.getByRole('button', { name: /^Widget options/ }));
    expect(screen.getByRole('menuitem', { name: 'Re-test now' })).toBeDisabled();
    release();
    // When the re-test settles, the item answers again.
    await vi.waitFor(() =>
      expect(screen.getByRole('menuitem', { name: 'Re-test now' })).toBeEnabled(),
    );
  });
});

describe('the cell text-fit markup', () => {
  it('gives a cell tag a title so a clipped tag stays reachable', () => {
    render(<CellHead tag="DESK HEALTH" meta={<span className="mono">2/3 live</span>} />);
    expect(screen.getByRole('heading', { name: 'DESK HEALTH' }))
      .toHaveAttribute('title', 'DESK HEALTH');
  });

  it('titles every source row and keeps the numbers in their numeric cells', () => {
    render(
      <HealthMatrix
        sources={[{ name: 'Workbook', live: true, status: 'live', lastRun: '15:05', items: '1,234,567' }]}
        plugins={[]}
      />,
    );
    expect(screen.getAllByRole('columnheader')).toHaveLength(4);
    expect(screen.getByRole('rowheader', { name: 'Workbook' }))
      .toHaveAttribute('title', 'Workbook');
    expect(document.querySelector('.matrix td.num.mono')).toHaveTextContent('15:05');
  });

  it('labels the plugin rows as their own group with their own count', () => {
    render(
      <HealthMatrix
        sources={[
          { name: 'Workbook', live: true, status: 'live', lastRun: '15:05', items: '101' },
          { name: 'Calendar', live: false, status: 'off', lastRun: '-', items: '-' },
        ]}
        plugins={[
          { name: 'Competitor Watch', live: false, status: 'attention', lastRun: 'never', items: '0' },
          { name: 'Workbook tracker', live: true, status: 'live', lastRun: '15:05', items: '-' },
        ]}
      />,
    );
    expect(screen.getByText('Plugins that feed a tile')).toBeInTheDocument();
    expect(screen.getByText('1 of 2 live')).toBeInTheDocument();
    // A plugin that never ran says so instead of borrowing the clock.
    expect(screen.getByText('never')).toBeInTheDocument();
  });

  it('uses singular grammar for one workbook row', () => {
    render(<TrackerFigure view={{
      name: 'Pipeline', value: '100', unit: '', delta: 'First reading', direction: 'flat',
      points: [], file: 'sales.xlsx', valueColumn: 'Amount', rowsSeen: 1,
    }} />);
    expect(screen.getByText(/sales\.xlsx · 1 row$/)).toBeInTheDocument();
    expect(screen.queryByText(/1 rows/)).toBeNull();
  });

  it('names the sheet beside the file and labels a sum as Total', () => {
    render(<TrackerFigure view={{
      name: 'Pipeline', value: '30', unit: '', delta: 'First reading', direction: 'flat',
      points: [], file: 'owner.xlsx', sheet: 'Archive first', aggregate: 'sum', rowsSeen: 2,
    } as TrackerView} />);
    expect(screen.getByText('Total')).toBeInTheDocument();
    expect(screen.getByText(/owner\.xlsx · Archive first · 2 rows/)).toBeInTheDocument();
  });

  it('labels a reading that is not a sum as Value', () => {
    render(<TrackerFigure view={{
      name: 'Pipeline', value: '30', unit: '', delta: 'First reading', direction: 'flat',
      points: [], file: 'owner.xlsx', sheet: 'Archive first', aggregate: 'latest', rowsSeen: 2,
    } as TrackerView} />);
    expect(screen.getByText('Value')).toBeInTheDocument();
    expect(screen.queryByText('Total')).toBeNull();
  });

  it('titles stage labels and their deal counts', () => {
    render(<StageChart stages={[{ stage: 'Prospect', deals: 3, net: 4 }]} />);
    const span = document.querySelector('.stage-axis span');
    expect(span).toHaveAttribute('title', 'Prospect');
    expect(span?.querySelector('small')).toHaveAttribute('title', '3 deals');
  });

  it('renders an untimed digest item instead of throwing on a bad date', () => {
    expect(() => render(
      <DigestList
        items={[{ at: new Date('not-a-date'), source: 'CAL', title: 'Broken meeting', detail: 'Room Beaufort' }]}
      />,
    )).not.toThrow();
    expect(screen.getByText('Broken meeting')).toBeInTheDocument();
    const time = document.querySelector('.digest-time');
    expect(time?.textContent).toBe('');
    expect(time?.getAttribute('datetime')).toBeNull();
  });
});
