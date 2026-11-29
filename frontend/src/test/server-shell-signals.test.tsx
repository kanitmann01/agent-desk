import { act, cleanup, fireEvent, render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AGENT_NAME } from '../face/name';
import { DONE_DURATION_MS } from '../face/moods';
import { getSnapshot, resetFaceStore } from '../face/store';
import Shell from '../shell/Shell';

function renderServerPage(content = '') {
  document.body.insertAdjacentHTML(
    'beforeend',
    `<div id="server-shell-root"></div><main id="main">${content}</main>`,
  );
  render(<Shell serverPage inboxWaiting={0} />);
  return document.querySelector<HTMLElement>('.face-slot-rail .face-box')!;
}

function signal(name: string, detail: object) {
  act(() => {
    document.dispatchEvent(new CustomEvent(name, { detail }));
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  // The server page also reads the quiet background truth; these cases
  // are about the page's own signals, so the desk answers idle.
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL) =>
    String(url) === '/api/agent-loop'
      ? Response.json({
        enabled: true, intervalMinutes: 60, lastRunTs: null, nextRunTs: null,
        running: false, currentStep: null, lastOk: null, lastSteps: [],
      })
      : Response.json({ inbox: { waiting: 0 }, deskCheck: { attention: 0, top: null } }),
  ));
});

afterEach(() => {
  cleanup();
  resetFaceStore();
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe('the server shell maps page signals', () => {
  it('shows working with the declared label and looks at the placeholder centre', () => {
    const face = renderServerPage();
    signal('nexuusbot:wait-start', {
      label: 'Building your deck. This takes about a minute.',
      point: { x: 420, y: 260 },
    });

    expect(face).toHaveAttribute('data-mood', 'working');
    expect(face).toHaveAttribute(
      'title',
      `${AGENT_NAME}: Building your deck. This takes about a minute.`,
    );
    expect(getSnapshot().lookTarget).toEqual({ x: 420, y: 260 });
  });

  it('shows done for 1.6 seconds on a successful landing outcome, then idle', () => {
    const face = renderServerPage(
      '<p class="page-status" role="status" data-outcome="success">Your deck is ready.</p>',
    );
    expect(face).toHaveAttribute('data-mood', 'done');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Your deck is ready.`);

    act(() => vi.advanceTimersByTime(DONE_DURATION_MS - 1));
    expect(face).toHaveAttribute('data-mood', 'done');
    act(() => vi.advanceTimersByTime(1));
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('holds blocked with the failure words until the outcome line leaves the document', async () => {
    const face = renderServerPage(
      '<p class="page-status" role="alert" data-outcome="failure">The run was refused.</p>',
    );
    expect(face).toHaveAttribute('data-mood', 'blocked');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: The run was refused.`);

    act(() => vi.advanceTimersByTime(DONE_DURATION_MS * 2));
    expect(face).toHaveAttribute('data-mood', 'blocked');
    await act(async () => {
      document.querySelector('.page-status')?.remove();
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('turns a stuck wait into blocked with the watchdog note words until the note goes', async () => {
    const face = renderServerPage('<p id="page-note" hidden></p>');
    signal('nexuusbot:wait-start', { label: 'Running...', point: { x: 300, y: 200 } });
    const note = document.getElementById('page-note')!;
    const words = 'This is taking too long. Check that the desk is still running, then try again.';
    note.textContent = words;
    note.dataset.outcome = 'failure';
    note.hidden = false;
    signal('nexuusbot:wait-end', { label: words });

    expect(face).toHaveAttribute('data-mood', 'blocked');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: ${words}`);
    await act(async () => {
      note.hidden = true;
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it.each(['input', 'textarea'])('listens to a focused %s in main and ends on blur', (tag) => {
    const fieldMarkup = tag === 'input'
      ? '<input id="brief" type="text">'
      : '<textarea id="brief"></textarea>';
    const face = renderServerPage(fieldMarkup);
    const field = document.getElementById('brief')!;
    vi.spyOn(field, 'getBoundingClientRect').mockReturnValue({
      x: 100,
      y: 80,
      left: 100,
      top: 80,
      right: 300,
      bottom: 140,
      width: 200,
      height: 60,
      toJSON: () => ({}),
    });

    fireEvent.focusIn(field);
    expect(face).toHaveAttribute('data-mood', 'listening');
    expect(getSnapshot().lookTarget).toEqual({ x: 200, y: 110 });

    fireEvent.focusOut(field);
    expect(face).toHaveAttribute('data-mood', 'idle');
    expect(getSnapshot().lookTarget).toBeNull();
  });

  it('shows working for any busy control on a server page, declared or not', async () => {
    const face = renderServerPage(
      '<button class="btn btn-secondary btn-stack is-busy" aria-busy="true" '
      + 'aria-disabled="true"><span class="btn-label btn-label-idle">On</span>'
      + '<span class="btn-label btn-label-busy">Working...</span></button>',
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'working');
    expect(face).toHaveAttribute('title', `${AGENT_NAME}: Working...`);
  });

  it('prefers the phase line words over the busy button on a declared wait', async () => {
    const face = renderServerPage(
      '<div id="result" aria-busy="true"><div data-wait-ph="1">'
      + '<p class="wait-line">Building your deck. This takes about a minute.</p>'
      + '</div></div>'
      + '<button aria-busy="true"><span class="btn-label-busy">Saving...</span></button>',
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(face).toHaveAttribute(
      'title',
      `${AGENT_NAME}: Building your deck. This takes about a minute.`,
    );
  });

  it('takes a generic busy control down quietly when its aria-busy clears', async () => {
    const face = renderServerPage(
      '<button id="toggle" aria-busy="true">'
      + '<span class="btn-label-busy">Working...</span></button>',
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'working');
    await act(async () => {
      document.getElementById('toggle')!.removeAttribute('aria-busy');
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('does not take over an island region that draws its own mood', async () => {
    const face = renderServerPage(
      '<section class="mg" aria-busy="true" aria-label="Memory graph">'
      + '<p class="mg-feedback-phase" role="status">Reading the graph...</p>'
      + '</section>',
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('does not take over an island button that draws its own mood', async () => {
    const face = renderServerPage(
      '<button class="ml-btn" aria-busy="true">'
      + '<span class="ml-btn-busy">Asking your AI...</span></button>',
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('takes a quiet wait end down without a failure hold', () => {
    const face = renderServerPage();
    signal('nexuusbot:wait-start', {
      label: 'Saving...',
      point: { x: 120, y: 80 },
    });
    expect(face).toHaveAttribute('data-mood', 'working');
    signal('nexuusbot:wait-end', { label: 'Saving...', outcome: 'quiet' });
    expect(face).toHaveAttribute('data-mood', 'idle');
  });

  it('leaves no listener behind: an event after cleanup never reaches the face', () => {
    const face = renderServerPage();
    signal('nexuusbot:wait-start', { label: 'Working before unmount.' });
    expect(face).toHaveAttribute('data-mood', 'working');

    cleanup();
    resetFaceStore();

    signal('nexuusbot:wait-start', { label: 'Working after unmount.' });
    expect(getSnapshot().mood).toBe('idle');
    expect(getSnapshot().label).toBeUndefined();
  });
});
