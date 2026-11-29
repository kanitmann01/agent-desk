// Background truth on every page (spec 030, ticket 030-6): the shell reads
// the loop status and the dashboard payload while the tab is visible. A
// running pass is working at the pass rank, an advanced run time with a
// good last step is one done, waiting Inbox items are waiting, and a fatal
// check or broken loop is blocked. An off or absent loop adds no mood and
// raises nothing. The Dashboard's own poll is the host, so the shell adds
// no request on that route.
import { act, cleanup, render, screen } from '@testing-library/react';
import type { ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AGENT_NAME } from '../face/name';
import { DONE_DURATION_MS } from '../face/moods';
import { removeActivity, resetFaceStore, setActivity } from '../face/store';
import Shell from '../shell/Shell';
import type { DashboardData } from '../types';

interface LoopBody {
  enabled: boolean;
  intervalMinutes: number;
  lastRunTs: number | null;
  nextRunTs: number | null;
  running: boolean;
  currentStep: string | null;
  lastOk: boolean | null;
  lastSteps: unknown[];
}

function loop(overrides: Partial<LoopBody> = {}): LoopBody {
  return {
    enabled: true,
    intervalMinutes: 60,
    lastRunTs: 100,
    nextRunTs: 3700,
    running: false,
    currentStep: null,
    lastOk: true,
    lastSteps: [],
    ...overrides,
  };
}

function dashboard(overrides: Record<string, unknown> = {}) {
  return {
    inbox: { waiting: 0 },
    deskCheck: { attention: 0, top: null },
    agentLoop: loop(),
    ...overrides,
  };
}

interface Reply {
  status?: number;
  body: unknown;
}

/** Stub both payloads; each call answers whatever the test set last. */
function stubFetch(
  loopReply: () => Reply,
  dashReply: () => Reply = () => ({ body: dashboard() }),
) {
  const mock = vi.fn(async (url: RequestInfo | URL) => {
    const name = String(url);
    const reply = name === '/api/agent-loop'
      ? loopReply()
      : name === '/api/dashboard'
        ? dashReply()
        : { body: {} };
    return Response.json(reply.body, { status: reply.status ?? 200 });
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

function fetches(mock: ReturnType<typeof vi.fn>, path: string): number {
  return mock.mock.calls.filter(([url]) => String(url) === path).length;
}

/** Render the shell and let its first background read land. */
async function mount(ui: ReactElement = <Shell serverPage inboxWaiting={0} />) {
  render(ui);
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
  return document.querySelector<HTMLElement>('.face-slot-rail .face-box')!;
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  cleanup();
  resetFaceStore();
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe('the shell reads the background truth', () => {
  it('shows working at the pass rank while a pass runs', async () => {
    stubFetch(() => ({
      body: loop({ running: true, currentStep: 'deskcheck', lastOk: null }),
    }));
    const face = await mount();

    expect(face).toHaveAttribute('data-mood', 'working');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Working on deskcheck`);
  });

  it('lets a wait the user started outrank the pass, and the pass returns when it ends', async () => {
    stubFetch(() => ({
      body: loop({ running: true, currentStep: 'deskcheck', lastOk: null }),
    }));
    const face = await mount();
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Working on deskcheck`);

    act(() => {
      setActivity({
        id: 'the-user-wait',
        mood: 'working',
        label: 'Explaining this range',
        source: 'request',
        scope: 'global',
      });
    });
    expect(face).toHaveAttribute('data-mood', 'working');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Explaining this range`);

    act(() => removeActivity('the-user-wait'));
    expect(face).toHaveAttribute('data-mood', 'working');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Working on deskcheck`);
  });

  it('gives one done when the last run time moves forward and the last step ended well', async () => {
    let runTs = 100;
    stubFetch(() => ({ body: loop({ lastRunTs: runTs, lastOk: true }) }));
    const face = await mount();
    expect(face).toHaveAttribute('data-mood', 'idle');

    runTs = 101;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000);
    });
    expect(face).toHaveAttribute('data-mood', 'done');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Done`);

    act(() => vi.advanceTimersByTime(DONE_DURATION_MS - 1));
    expect(face).toHaveAttribute('data-mood', 'done');
    act(() => vi.advanceTimersByTime(1));
    expect(face).toHaveAttribute('data-mood', 'idle');

    // The same run time on the next visible poll is not a second done.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000);
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('gives one done when the first pass the page witnesses completes', async () => {
    // A fresh desk has no run time while its first pass runs (the
    // endpoint's fallback is null), so the page's first visible reading
    // is null and the completion is the first number it ever sees.
    let first = true;
    stubFetch(() => {
      if (first) {
        first = false;
        return {
          body: loop({
            lastRunTs: null, running: true, currentStep: 'deskcheck', lastOk: null,
          }),
        };
      }
      return { body: loop({ lastRunTs: 101, running: false, lastOk: true }) };
    });
    const face = await mount();
    expect(face).toHaveAttribute('data-mood', 'working');

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(face).toHaveAttribute('data-mood', 'done');

    act(() => vi.advanceTimersByTime(DONE_DURATION_MS));
    expect(face).toHaveAttribute('data-mood', 'idle');
    // The same run time on the next visible poll is not a second done.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000);
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('shows waiting for items waiting in Inbox', async () => {
    stubFetch(
      () => ({ body: loop() }),
      () => ({ body: dashboard({ inbox: { waiting: 2 } }) }),
    );
    const face = await mount();

    expect(face).toHaveAttribute('data-mood', 'waiting');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: 2 waiting in Inbox`);
  });

  it('shows blocked for a fatal desk check', async () => {
    stubFetch(
      () => ({ body: loop() }),
      () => ({
        body: dashboard({
          deskCheck: {
            attention: 1,
            top: {
              id: 'keychain',
              title: 'The keychain cannot open',
              cause: 'The stored key is unreadable.',
              severity: 'fatal',
              confident: true,
              fix: 'none',
              fixLabel: '',
              href: '',
              detail: {},
            },
          },
        }),
      }),
    );
    const face = await mount();

    expect(face).toHaveAttribute('data-mood', 'blocked');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: The keychain cannot open`);
  });

  it('shows blocked when the loop says its last step did not end well', async () => {
    stubFetch(() => ({ body: loop({ lastRunTs: 100, lastOk: false }) }));
    const face = await mount();

    expect(face).toHaveAttribute('data-mood', 'blocked');
  });

  it('shows blocked when the loop status cannot answer', async () => {
    stubFetch(() => ({ status: 500, body: { error: 'the loop broke' } }));
    const face = await mount();

    expect(face).toHaveAttribute('data-mood', 'blocked');
  });

  it.each([
    ['off', () => ({ body: loop({ enabled: false, lastRunTs: null, lastOk: null }) })],
    ['absent', () => ({ status: 503, body: { error: 'the agent loop is not available' } })],
  ])('adds no mood and logs no error when the loop is %s', async (_name, reply) => {
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {});
    const mock = stubFetch(reply);
    const face = await mount();
    expect(face).toHaveAttribute('data-mood', 'idle');

    await act(async () => {
      await vi.advanceTimersByTimeAsync(32000);
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
    expect(consoleError).not.toHaveBeenCalled();
    // An absent loop is not asked again; an off loop is a valid answer
    // that still polls quietly on the normal cadence.
    expect(fetches(mock, '/api/agent-loop')).toBe(_name === 'absent' ? 1 : 5);
  });
});

describe('the shell polling cadence', () => {
  it('reads every eight seconds with no pass and every two while one runs', async () => {
    let running = false;
    const mock = stubFetch(() => ({
      body: loop({ running, currentStep: running ? 'deskcheck' : null }),
    }));
    await mount();
    expect(fetches(mock, '/api/agent-loop')).toBe(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(7999);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(2);

    running = true;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(3);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1999);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(3);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(4);

    running = false;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(5);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(7999);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(5);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(6);
  });

  it('makes no request while the document is hidden', async () => {
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    const mock = stubFetch(() => ({ body: loop() }));
    await mount();
    expect(fetches(mock, '/api/agent-loop')).toBe(0);
    expect(fetches(mock, '/api/dashboard')).toBe(0);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(32000);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(0);
    expect(fetches(mock, '/api/dashboard')).toBe(0);

    visibility.mockReturnValue('visible');
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000);
    });
    expect(fetches(mock, '/api/agent-loop')).toBe(1);
    expect(fetches(mock, '/api/dashboard')).toBe(1);
  });
});

describe('the Dashboard host', () => {
  const DATA: DashboardData = {
    version: '0.0.0-test',
    flags: { excelEnabled: false, calendarEnabled: false, endpointEnabled: false },
    sources: { connected: 0, total: 3, items: [] },
    sales: { enabled: true, mode: 'unconfigured', status: null },
    commitments: { enabled: true, mode: 'unavailable', status: null },
    research: { enabled: true, lastAnsweredTs: null },
    inbox: { waiting: 0 },
    agentLoop: {
      lastRunTs: 100,
      nextRunTs: null,
      enabled: true,
      running: true,
      currentStep: 'deskcheck',
      lastOk: null,
    },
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

  it('adds no request: it reads the payload it is passed', async () => {
    const seen: string[] = [];
    const fetchMock = vi.fn(async (url: RequestInfo | URL) => {
      seen.push(String(url));
      return Response.json(String(url) === '/api/dashboard' ? DATA : {});
    });
    vi.stubGlobal('fetch', fetchMock);
    const { default: App } = await import('../App');
    render(<App />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });

    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Inbox' })).toBeInTheDocument();
    const face = document.querySelector<HTMLElement>('.face-slot-rail .face-box')!;
    expect(face).toHaveAttribute('data-mood', 'working');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Working on deskcheck`);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(24000);
    });
    expect(seen.filter((url) => url === '/api/agent-loop')).toEqual([]);
  });
});
