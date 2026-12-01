// The Memory islands' waits reach the same face store (spec 030), each on
// its own timeline: the wait button from a tenth of a second, the wait line
// from one second. One press of one control, and the store holds it.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DONE_DURATION_MS } from '../face/moods';
import { getSnapshot, listFaceActivities, resetFaceStore } from '../face/store';
import MemoryGraph from '../memory/MemoryGraph';
import MemoryLoop from '../memory/loop/MemoryLoop';
import type { LoopState, RemovalPlan } from '../memory/loop/types';
import type { MemoryGraphData } from '../memory/types';

const NOW = Math.floor(Date.now() / 1000);

function state(overrides: Partial<LoopState> = {}): LoopState {
  return {
    status: 'ok',
    capture: {
      enabled: true,
      autoApprove: false,
      channels: [
        { id: 'assistant', label: 'Assistant', setting: 'memory_capture_assistant', on: true },
        { id: 'research', label: 'Research', setting: 'memory_capture_research', on: true },
      ],
    },
    extractor: { mode: 'rules', detail: 'No AI is saved, so facts are found by the built-in rules.' },
    lastCapture: null,
    undoWindowS: 30,
    forgetUndo: { canUndo: false, sentence: 'This cannot be undone.', windowS: null, expiresTs: null },
    counts: { waiting: 1, facts: 0, standing: 0, replaced: 0, entities: 1, observations: 0, flagged: 0, sources: 0 },
    candidates: [{
      cardId: 'c1', type: 'fact', text: 'Acme moved the renewal to March 3.', title: 'Memory fact',
      createdTs: NOW, channel: 'assistant', channelLabel: 'Assistant', method: 'rules',
      entities: [], excerpt: { id: 9, text: 'Acme moved the renewal to March 3.', speaker: 'You', createdTs: NOW },
    }],
    facts: [],
    entities: [],
    sources: [],
    observations: [],
    ...overrides,
  };
}

afterEach(() => {
  cleanup();
  resetFaceStore();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const graph: MemoryGraphData = {
  status: 'ok', semantic: false, truncated: false, pipeline: [], nodes: [], edges: [],
};

const plan: RemovalPlan = {
  target: { type: 'fact', id: 1, label: 'Acme renews in February.' },
  facts: [{ id: 1, text: 'Acme renews in February.' }],
  observationsRemoved: [], observationsUpdated: [], observationsFlagged: [],
  entitiesRemoved: [], entitiesUpdated: [], factsRestored: [], sourcesRemoved: [],
};

function richState(overrides: Partial<LoopState> = {}): LoopState {
  return state({
    counts: { waiting: 1, facts: 2, standing: 2, replaced: 0, entities: 1, observations: 1, flagged: 0, sources: 1 },
    facts: [
      {
        id: 1, text: 'Acme renews in February.', kind: 'world', createdTs: NOW, occurredTs: null,
        origin: { id: 'page', label: 'Typed on this page', how: '' }, sample: false, sourceId: null, excerpt: null,
        entities: [{ id: 5, name: 'Acme' }], replacedBy: null, replaces: [], observationIds: [3],
      },
      {
        id: 2, text: 'Acme has 40 seats.', kind: 'world', createdTs: NOW, occurredTs: null,
        origin: { id: 'review:assistant', label: 'Assistant', how: 'You approved' }, sample: false, sourceId: 9,
        excerpt: null, entities: [{ id: 5, name: 'Acme' }], replacedBy: null, replaces: [], observationIds: [3],
      },
    ],
    entities: [{ id: 5, name: 'Acme', type: 'org', aliases: [], factCount: 2 }],
    sources: [{ id: 9, text: 'Acme has 40 seats.', speaker: 'You', channel: 'assistant', channelLabel: 'Assistant', createdTs: NOW, factIds: [2] }],
    observations: [{
      id: 3, text: 'Acme renews in February and has 40 seats.', confidence: 0.7, factIds: [1, 2],
      createdTs: NOW, updatedTs: NOW, staleTs: null, entityId: 5, entityName: 'Acme', derived: 'consolidated', method: 'model',
    }],
    ...overrides,
  });
}

/** Hold one first read so its loading wait can be observed. */
function holdFirstGet(payload: unknown): () => void {
  let release = () => {};
  vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => {
    release = () => resolve({ ok: true, status: 200, json: async () => payload } as Response);
  })));
  return () => release();
}

/** Serve the first loop read and hold the next one for a refresh wait. */
function serveWithHeldRefresh(initial: LoopState): { fail: () => void; succeed: () => void } {
  let reads = 0;
  let settle: (ok: boolean) => void = () => {};
  vi.stubGlobal('fetch', vi.fn(async () => {
    reads += 1;
    if (reads === 1) return { ok: true, status: 200, json: async () => initial } as Response;
    return new Promise<Response>((resolve) => {
      settle = (ok) => resolve({ ok, status: ok ? 200 : 500, json: async () => ok ? initial : { error: 'the store is busy' } } as Response);
    });
  }));
  return { fail: () => settle(false), succeed: () => settle(true) };
}

/** Serve the first graph read and hold the next one for a refresh wait. */
function serveGraphWithHeldRefresh(): { fail: () => void; succeed: () => void } {
  let reads = 0;
  let settle: (ok: boolean) => void = () => {};
  vi.stubGlobal('fetch', vi.fn(async () => {
    reads += 1;
    if (reads === 1) return { ok: true, status: 200, json: async () => graph } as Response;
    return new Promise<Response>((resolve) => {
      settle = (ok) => resolve({ ok, status: ok ? 200 : 500, json: async () => ok ? graph : { error: 'the graph store is busy' } } as Response);
    });
  }));
  return { fail: () => settle(false), succeed: () => settle(true) };
}

/** Serve the loop once and hold one write for a user wait. */
function serveWithHeldPost(initial: LoopState, heldUrl: string): (data?: unknown) => void {
  let settle: (data: unknown) => void = () => {};
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'POST' && url === heldUrl) {
      return new Promise<Response>((resolve) => {
        settle = (data = { ok: true }) => resolve({ ok: true, status: 200, json: async () => data } as Response);
      });
    }
    return { ok: true, status: 200, json: async () => url === '/api/memory/loop' ? initial : { ok: true } } as Response;
  }));
  return (data) => settle(data);
}

/** Serve the loop once and hold the approve write, so the wait stays on. */
function serveWithHeldApprove(initial: LoopState): () => void {
  let release = () => {};
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url === '/inbox/cards/c1/accept') {
      return new Promise<Response>((resolve) => {
        release = () => resolve({ ok: true, status: 200, json: async () => ({ ok: true }) } as Response);
      });
    }
    const payload = url === '/api/memory/loop' ? initial : { ok: true };
    return { ok: true, status: 200, json: async () => payload } as Response;
  }));
  return () => release();
}

/** A reply the test settles itself, so one press stays in flight while asserted. */
function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((settle) => { resolve = settle; });
  return { promise, resolve };
}

/** One JSON reply, with the status the island's error path reads. */
function reply(data: unknown, status = 200): Response {
  return { ok: status >= 200 && status < 300, status, json: async () => data } as Response;
}

/** Serve the loop read and let the test own the writes it holds. */
function serveLoop(initial: LoopState, held: (url: string) => Promise<Response> | undefined): void {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'POST') {
      const waiting = held(url);
      if (waiting) return waiting;
    }
    return reply(url === '/api/memory/loop' ? initial : { ok: true });
  }));
}

/** Move the fake clock inside act, so the island's timers and promises settle. */
async function advance(ms: number): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

/** The removal answer the confirm route lands with. */
const removal = {
  removed: {
    facts: [1], observationsRemoved: [], observationsFlagged: [], observationsUpdated: [],
    entitiesRemoved: [], sourcesRemoved: [], factsRestored: [],
  },
  undo: { token: 'u1', expiresTs: NOW + 30 },
};

describe('Memory island waits on the shared face store', () => {
  it('holds the Memory first read as reading, then returns to idle when it lands', async () => {
    vi.useFakeTimers();
    const release = holdFirstGet(state());
    render(<MemoryLoop pollMs={0} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(999);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Reading your memory…' });
    await act(async () => release());
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds the graph first read as reading, then returns to idle when it lands', async () => {
    vi.useFakeTimers();
    const release = holdFirstGet(graph);
    render(<MemoryGraph initialWidth={1000} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(999);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Reading the graph…' });
    await act(async () => release());
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a quiet graph refresh as reading and keeps a refusal blocked until retry succeeds', async () => {
    vi.useFakeTimers();
    const server = serveGraphWithHeldRefresh();
    const { rerender } = render(<MemoryGraph initialWidth={1000} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });
    rerender(<MemoryGraph initialWidth={1000} reloadKey={1} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Refreshing the graph…' });
    await act(async () => server.fail());
    expect(getSnapshot()).toMatchObject({
      mood: 'blocked',
      label: 'The graph could not be read: the graph store is busy You are looking at the previous picture.',
    });
    await act(async () => {
      screen.getByRole('button', { name: 'Try again' }).click();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Refreshing the graph…' });
    await act(async () => server.succeed());
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a quiet Memory refresh as reading and keeps a refusal blocked until retry succeeds', async () => {
    vi.useFakeTimers();
    const server = serveWithHeldRefresh(state());
    render(<MemoryLoop pollMs={8000} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Refreshing memory…' });
    await act(async () => server.fail());
    expect(getSnapshot()).toMatchObject({
      mood: 'blocked',
      label: 'Memory could not be read. the store is busy You are looking at the previous content.',
    });
    await act(async () => {
      screen.getByRole('button', { name: 'Try again' }).click();
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Refreshing memory…' });
    await act(async () => server.succeed());
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a model-backed reflection as thinking on both timelines, then done and idle', async () => {
    vi.useFakeTimers();
    const release = serveWithHeldPost(state({ extractor: { mode: 'model', detail: 'Your AI is connected.' } }), '/memory/reflect');
    render(<MemoryLoop pollMs={0} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });
    await act(async () => {
      screen.getByRole('tab', { name: /Observations/ }).click();
    });
    await act(async () => {
      screen.getByRole('button', { name: 'Ask your AI for observations' }).click();
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'thinking', label: 'Asking your AI...' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(900);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'thinking', label: 'Asking your AI for observations…' });
    await act(async () => release({ ok: true, status: 'ok' }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'done', label: 'Asking your AI for observations…' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(DONE_DURATION_MS);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a capture setting as working from the gate, then names it from one second', async () => {
    vi.useFakeTimers();
    const release = serveWithHeldPost(state(), '/settings/toggle');
    render(<MemoryLoop pollMs={0} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });
    await act(async () => {
      screen.getByRole('switch', { name: /^Learn facts as you work/ }).click();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(99);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: undefined });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(900);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving Learn facts as you work…' });
    await act(async () => release());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(DONE_DURATION_MS);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds an approval as working on both timelines, then done and idle', async () => {
    vi.useFakeTimers();
    const release = serveWithHeldApprove(state());
    render(<MemoryLoop pollMs={0} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });

    await act(async () => {
      screen.getByRole('button', { name: 'Approve' }).click();
    });
    expect(listFaceActivities()).toEqual([]);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving...' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(900);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving this fact…' });
    await act(async () => release());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(DONE_DURATION_MS);
    });
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds the wait line activity from one second after the same single press', async () => {
    vi.useFakeTimers();
    serveWithHeldApprove(state());
    render(<MemoryLoop pollMs={0} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });

    // One press: both the button and the line ride it.
    await act(async () => {
      screen.getByRole('button', { name: 'Approve' }).click();
      await vi.advanceTimersByTimeAsync(1000);
    });

    const labels = listFaceActivities()
      .filter((entry) => entry.source === 'request' && entry.mood === 'working')
      .map((entry) => entry.label);
    expect(labels).toContain('Saving...');
    expect(labels).toContain('Saving this fact…');
  });

  it('holds a rejection as working on both timelines, then done and idle', async () => {
    vi.useFakeTimers();
    const dismiss = deferred<Response>();
    serveLoop(state(), (url) => (url === '/inbox/cards/c1/dismiss' ? dismiss.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getByRole('button', { name: 'Reject' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Rejecting...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Rejecting this candidate…' });

    await act(async () => dismiss.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds approve-all as working through both candidates, then done and idle', async () => {
    vi.useFakeTimers();
    const first = deferred<Response>();
    const second = deferred<Response>();
    const two = state({
      candidates: [
        state().candidates[0],
        { ...state().candidates[0], cardId: 'c2', text: 'Acme has 40 seats.' },
      ],
    });
    serveLoop(two, (url) => {
      if (url === '/inbox/cards/c1/accept') return first.promise;
      if (url === '/inbox/cards/c2/accept') return second.promise;
      return undefined;
    });
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getByRole('button', { name: 'Approve all' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Approving 0 of 2...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Approving 0 of 2 candidates…' });

    await act(async () => first.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Approving 1 of 2 candidates…' });

    await act(async () => second.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('clears an approve-all partial failure when a later decision succeeds', async () => {
    vi.useFakeTimers();
    const first = deferred<Response>();
    const second = deferred<Response>();
    const single = deferred<Response>();
    let c1Calls = 0;
    const two = state({
      candidates: [
        state().candidates[0],
        { ...state().candidates[0], cardId: 'c2', text: 'Acme has 40 seats.' },
      ],
    });
    serveLoop(two, (url) => {
      if (url === '/inbox/cards/c1/accept') {
        c1Calls += 1;
        return c1Calls === 1 ? first.promise : single.promise;
      }
      if (url === '/inbox/cards/c2/accept') return second.promise;
      return undefined;
    });
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    // Approve all: the first lands, the second is refused.
    await act(async () => {
      screen.getByRole('button', { name: 'Approve all' }).click();
    });
    await advance(100);
    await act(async () => first.resolve(reply({ ok: true })));
    await advance(0);
    await act(async () => second.resolve(reply({ error: 'the card is locked' }, 500)));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'blocked', label: '1 could not be saved.' });

    // One later decision of the reader's own: its start clears the stale
    // partial-failure count, so the face is working, never still blocked.
    await act(async () => {
      screen.getAllByRole('button', { name: 'Approve' })[0].click();
    });
    await advance(100);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving...' });
    await act(async () => single.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a channel switch as working, then names it from one second', async () => {
    vi.useFakeTimers();
    const toggle = deferred<Response>();
    serveLoop(state(), (url) => (url === '/settings/toggle' ? toggle.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getByRole('switch', { name: /^Assistant/ }).click();
    });
    await advance(100);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: undefined });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving Assistant…' });

    await act(async () => toggle.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds the automatic-capture choice as working, then names it from one second', async () => {
    vi.useFakeTimers();
    const toggle = deferred<Response>();
    serveLoop(state(), (url) => (url === '/settings/toggle' ? toggle.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getByRole('radio', { name: 'Save automatically' }).click();
    });
    await advance(100);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: undefined });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving facts as they are found…' });

    await act(async () => toggle.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('keeps a refused capture setting blocked until the retry succeeds', async () => {
    vi.useFakeTimers();
    const first = deferred<Response>();
    const second = deferred<Response>();
    let calls = 0;
    serveLoop(state(), (url) => {
      if (url !== '/settings/toggle') return undefined;
      calls += 1;
      return calls === 1 ? first.promise : second.promise;
    });
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getByRole('switch', { name: /^Learn facts as you work/ }).click();
    });
    await advance(100);
    expect(getSnapshot()).toMatchObject({ mood: 'working' });
    await act(async () => first.resolve(reply({ error: 'the store is busy' }, 500)));
    await advance(0);
    expect(getSnapshot()).toMatchObject({
      mood: 'blocked', label: 'The setting was not changed. the store is busy',
    });

    await act(async () => {
      screen.getByRole('button', { name: 'Try again' }).click();
    });
    await advance(100);
    expect(getSnapshot()).toMatchObject({ mood: 'working' });
    await act(async () => second.resolve(reply({ ok: true })));
    await advance(0);
    // The retry ends before the line's second, so nothing was shown and no
    // done is invented; the refusal is gone and the face is idle.
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a typed fact as working on both timelines, then done and idle', async () => {
    vi.useFakeTimers();
    const save = deferred<Response>();
    serveLoop(state(), (url) => (url === '/memory/add' ? save.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      fireEvent.change(screen.getByLabelText('Fact'), { target: { value: 'Acme renews in February.' } });
      screen.getByRole('button', { name: 'Save fact' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving your fact…' });

    await act(async () => save.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a removal check as reading on both timelines, then done and idle', async () => {
    vi.useFakeTimers();
    const preview = deferred<Response>();
    serveLoop(richState(), (url) => (url === '/api/memory/remove/preview' ? preview.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getAllByRole('button', { name: 'Forget…' })[0].click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Checking...' });
    // The dialog appears at one second; its own line names the wait from its
    // second second, the same inner timeline the island had before this ticket.
    await advance(900);
    expect(screen.getByRole('dialog')).toBeTruthy();
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Checking...' });
    await advance(1000);
    expect(getSnapshot()).toMatchObject({ mood: 'reading', label: 'Checking what else changes…' });

    await act(async () => preview.resolve(reply({ plan })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    expect(screen.getByRole('dialog')).toBeTruthy();
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a confirmed removal and its undo as working, each on both timelines', async () => {
    vi.useFakeTimers();
    const preview = deferred<Response>();
    const confirm = deferred<Response>();
    const undo = deferred<Response>();
    serveLoop(richState(), (url) => {
      if (url === '/api/memory/remove/preview') return preview.promise;
      if (url === '/api/memory/remove') return confirm.promise;
      if (url === '/api/memory/undo') return undo.promise;
      return undefined;
    });
    render(<MemoryLoop pollMs={0} />);
    await advance(5);
    await act(async () => {
      screen.getAllByRole('button', { name: 'Forget…' })[0].click();
    });
    await act(async () => preview.resolve(reply({ plan })));
    await advance(0);

    // The confirmation's own wait.
    await act(async () => {
      screen.getByRole('button', { name: 'Remove 1 fact' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Removing...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Removing fact…' });
    await act(async () => confirm.resolve(reply(removal)));
    await advance(0);
    // The dialog closes with the success, so its button is withdrawn without
    // a done pulse; the undo bar is the result on screen.
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    expect(screen.getByRole('button', { name: 'Undo' })).toBeTruthy();

    // The undo bar's wait.
    await act(async () => {
      screen.getByRole('button', { name: 'Undo' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Undoing...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Undoing the removal…' });
    await act(async () => undo.resolve(reply({ ok: true })));
    await advance(0);
    // The undo bar closes with the success, so its button is withdrawn
    // without a done pulse and the notice is the result on screen.
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    expect(screen.getByText('Removal undone. Everything it touched is back.')).toBeTruthy();
  });

  it('holds Keep both as working, then done and idle', async () => {
    vi.useFakeTimers();
    const keep = deferred<Response>();
    const base = richState();
    const replaced = richState({
      facts: [{ ...base.facts[0], replacedBy: 2 }, base.facts[1]],
    });
    serveLoop(replaced, (url) => (url === '/api/memory/facts/1/keep' ? keep.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getByRole('button', { name: 'Keep both' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Keeping both...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Keeping both...' });

    await act(async () => keep.resolve(reply({ ok: true })));
    await advance(0);
    expect(getSnapshot()).toMatchObject({ mood: 'done' });
    await advance(DONE_DURATION_MS);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
  });

  it('holds a saved edit as working on both timelines, then idle without a done pulse', async () => {
    vi.useFakeTimers();
    const save = deferred<Response>();
    serveLoop(richState({ candidates: [] }), (url) => (url === '/memory/1/edit' ? save.promise : undefined));
    render(<MemoryLoop pollMs={0} />);
    await advance(5);

    await act(async () => {
      screen.getAllByRole('button', { name: 'Edit' })[0].click();
    });
    await act(async () => {
      fireEvent.change(screen.getByLabelText('Edit fact'), { target: { value: 'Acme renews in March.' } });
      screen.getByRole('button', { name: 'Save' }).click();
    });
    await advance(99);
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    await advance(1);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving...' });
    await advance(900);
    expect(getSnapshot()).toMatchObject({ mood: 'working', label: 'Saving your edit…' });

    await act(async () => save.resolve(reply({ ok: true })));
    await advance(0);
    // Saving closes the editor, so its button is withdrawn without a done
    // pulse; the saved line in the row is the result on screen.
    expect(getSnapshot()).toMatchObject({ mood: 'idle' });
    expect(screen.getByText('Saved. The stored fact now reads this way.')).toBeTruthy();
  });
});
