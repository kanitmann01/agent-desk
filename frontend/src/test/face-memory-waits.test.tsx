// The Memory islands' waits reach the same face store (spec 030), each on
// its own timeline: the wait button from a tenth of a second, the wait line
// from one second. One press of one control, and the store holds it.
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { listFaceActivities, resetFaceStore } from '../face/store';
import MemoryLoop from '../memory/loop/MemoryLoop';
import type { LoopState } from '../memory/loop/types';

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

/** Serve the loop once and hold the approve write, so the wait stays on. */
function serveWithHeldApprove(initial: LoopState): void {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url === '/inbox/cards/c1/accept') {
      // The write never settles within the test, so the press's wait holds.
      return new Promise(() => {});
    }
    const payload = url === '/api/memory/loop' ? initial : { ok: true };
    return { ok: true, status: 200, json: async () => payload } as Response;
  }));
}

describe('Memory island waits on the shared face store', () => {
  it('holds the wait button activity from a tenth of a second after one press', async () => {
    vi.useFakeTimers();
    serveWithHeldApprove(state());
    render(<MemoryLoop pollMs={0} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5);
    });

    // One press.
    await act(async () => {
      screen.getByRole('button', { name: 'Approve' }).click();
    });
    expect(listFaceActivities()).toEqual([]);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });

    const holds = listFaceActivities()
      .filter((entry) => entry.source === 'request' && entry.mood === 'working')
      .map((entry) => entry.label);
    expect(holds).toContain('Saving...');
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
});
