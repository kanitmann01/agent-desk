// The face's background-pass activity (ticket 035-16): while a pass
// holds the run slot, the dashboard reports a working mood with the
// 'pass' source, and the report clears when the pass ends. The payload
// carries the flag (agentLoop.running); this is the report that was
// missing. Red first: nothing read the flag before this ticket.
import { cleanup, render } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../dashboard/Dashboard';
import { listFaceActivities, resetFaceStore } from '../face/store';
import type { DashboardData } from '../types';

const NOOP = async () => {};

function dataWith(running: boolean): DashboardData {
  return {
    version: '0.0.0-test',
    flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
    sources: { connected: 1, total: 3, items: [] },
    sales: { enabled: true, mode: 'unconfigured', status: null },
    commitments: { enabled: true, mode: 'unavailable', status: null },
    research: { enabled: true, lastAnsweredTs: null },
    inbox: { waiting: 0 },
    agentLoop: { lastRunTs: null, nextRunTs: null, enabled: true, running },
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
}

function renderDashboard(running: boolean) {
  render(
    <Dashboard
      data={dataWith(running)}
      onRefetch={NOOP}
      onExpired={() => {}}
    />,
  );
}

afterEach(() => {
  cleanup();
  resetFaceStore();
  vi.unstubAllGlobals();
});

describe('the face reports a running pass', () => {
  it('reports a working activity with the pass source while a pass runs', () => {
    renderDashboard(true);
    const passes = listFaceActivities().filter(
      (entry) => entry.source === 'pass' && entry.label === 'Desk check running',
    );
    expect(passes).toHaveLength(1);
    expect(passes[0].mood).toBe('working');
  });

  it('clears the pass activity when the pass ends', () => {
    renderDashboard(false);
    const passes = listFaceActivities().filter(
      (entry) => entry.source === 'pass' && entry.label === 'Desk check running',
    );
    expect(passes).toHaveLength(0);
  });
});
