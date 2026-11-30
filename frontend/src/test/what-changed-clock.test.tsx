// The What changed card reads the ledger's epoch-seconds stamps and must
// show the same clock time the Brief shows, never a 1970 time. Red first:
// the row was passed straight to a Date, which reads seconds as millis.
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import WhatChanged from '../dashboard/WhatChanged';
import { hhmm, hhmmFromTs } from '../fmt';
import type { LedgerEntry } from '../types';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const TS = 1_796_083_200;

const ENTRY: LedgerEntry = {
  id: 'clock1',
  ts: TS,
  actor: 'agent-desk',
  action: 'card.added',
  subject: 'Clock check',
  why: 'The desk noticed a deadline.',
  undoable: false,
  undoneBy: null,
  undoes: null,
};

describe('What changed clock', () => {
  it('renders the epoch-seconds stamp as the same clock time the Brief shows', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ entries: [ENTRY] }),
    } as Response)));
    render(<WhatChanged onRefetch={vi.fn(async () => {})} onExpired={vi.fn()} />);
    await act(async () => {});
    const when = document.querySelector('.wc-when');
    expect(when?.textContent).toBe(hhmmFromTs(TS));
    expect(when?.textContent).not.toBe(hhmm(new Date(TS)));
    expect(screen.getByText('card.added')).toBeTruthy();
  });
});
