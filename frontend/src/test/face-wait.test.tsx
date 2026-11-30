// The busy primitives put their waits on the face (spec 030): past the
// tenth of a second a wait holds one activity with the phase label; mood,
// failed and quiet decide how it looks and how it ends; unmounting
// withdraws it. Fake timers drive every delay.
import { act, cleanup, render, screen } from '@testing-library/react';
import { useState, type ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Button from '../components/Button';
import { PhaseLine, usePhase } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import PendingShape, { PendingBody } from '../dashboard/pending';
import FaceSlot from '../face/FaceSlot';
import { listFaceActivities, resetFaceStore } from '../face/store';
import { useFaceWait } from '../face/useFaceWait';
import { DONE_DURATION_MS } from '../face/moods';
import { AGENT_NAME } from '../face/name';
import { WaitButton, WaitLine } from '../memory/feedback';

afterEach(() => {
  cleanup();
  resetFaceStore();
  vi.useRealTimers();
});

/** The rail face of the mounted tree, or null. */
function face(): HTMLElement | null {
  return document.querySelector('[data-face-slot="rail"] .face-box');
}

function mood(): string | null {
  return face()?.getAttribute('data-mood') ?? null;
}

/** The wait activities the store holds right now. */
function waits(): string[] {
  return listFaceActivities()
    .filter((entry) => entry.mood === 'working' || entry.mood === 'thinking' || entry.mood === 'reading')
    .map((entry) => `${entry.mood}:${entry.label ?? ''}`);
}

/** The waits the reader's own work holds (quiet duplicates sit at pass rank). */
function requestWaits(): string[] {
  return waits().filter((entry) => entry !== 'working:');
}

/** A control that flips its own wait, so a test can end it in place. */
function WaitToggle(props: { children: (active: boolean, setActive: (next: boolean) => void) => ReactNode }) {
  const [active, setActive] = useState(false);
  return (
    <>
      <FaceSlot slot="rail" />
      <button type="button" onClick={() => setActive((current) => !current)}>
        toggle
      </button>
      {props.children(active, setActive)}
    </>
  );
}

describe('the tenth-of-a-second gate', () => {
  it('registers a wait after 100 ms and not before, with the phase line label', async () => {
    vi.useFakeTimers();
    render(
      <WaitToggle>
        {(active) => <PhaseLine active={active} text="Re-testing the calendar" mood="reading" quiet />}
      </WaitToggle>,
    );
    expect(waits()).toEqual([]);
    expect(mood()).toBe('idle');

    await act(async () => {
      fireEventToggle();
      await vi.advanceTimersByTimeAsync(50);
    });
    // Half the gate: nothing shows yet.
    expect(waits()).toEqual([]);
    expect(mood()).toBe('idle');

    await act(async () => {
      await vi.advanceTimersByTimeAsync(60);
    });
    expect(waits()).toEqual(['reading:Re-testing the calendar']);
    expect(mood()).toBe('reading');
    expect(face()).toHaveAttribute('title', `${AGENT_NAME}: Re-testing the calendar`);
  });

  it('registers from useBusy itself (no label) with the default working mood', async () => {
    vi.useFakeTimers();
    render(
      <WaitToggle>
        {(active) => {
          useBusy(active, 100, { failed: 'The refresh failed.' });
          return null;
        }}
      </WaitToggle>,
    );
    await act(async () => {
      fireEventToggle();
      await vi.advanceTimersByTimeAsync(99);
    });
    expect(waits()).toEqual([]);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2);
    });
    expect(waits()).toEqual(['working:']);
    expect(mood()).toBe('working');
  });

  it('registers from the shared button pending state with the pending verb', async () => {
    vi.useFakeTimers();
    function SavingForm() {
      const [busy, setBusy] = useState(false);
      return (
        <>
          <FaceSlot slot="rail" />
          <Button pending={busy} pendingLabel="Saving..." mood="working" quiet onClick={() => setBusy(true)}>
            Save
          </Button>
        </>
      );
    }
    render(<SavingForm />);
    fireEventClickSave();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(99);
    });
    expect(waits()).toEqual([]);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2);
    });
    expect(waits()).toEqual(['working:Saving...']);
  });

  it('registers from PendingShape past its own gate and from PendingBody while mounted', async () => {
    vi.useFakeTimers();
    render(
      <>
        <FaceSlot slot="rail" />
        <PendingShape active phase="Reading your layout" phaseKey="layout" mood="working" quiet />
        <PendingBody phase="Asking your AI for a sourced summary" slow={false} mood="thinking" quiet />
      </>,
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(99);
    });
    expect(waits()).toEqual(['thinking:Asking your AI for a sourced summary']);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2);
    });
    expect(waits()).toEqual([
      'thinking:Asking your AI for a sourced summary',
      'working:Reading your layout',
    ]);
  });

  it('registers the memory islands line from one second and the button from a tenth', async () => {
    vi.useFakeTimers();
    render(
      <WaitToggle>
        {(active) => (
          <>
            <WaitButton active={active} idle="Approve" working="Saving..." mood="working" quiet />
            <WaitLine active={active} working="Saving this fact…" slow="Still saving…" mood="working" quiet />
          </>
        )}
      </WaitToggle>,
    );
    await act(async () => {
      fireEventToggle();
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(requestWaits()).toEqual(['working:Saving...']);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(900);
    });
    expect(requestWaits()).toEqual(['working:Saving...', 'working:Saving this fact…']);
  });
});

describe('the thirty-second slow-state boundary', () => {
  it('keeps the phase line honest just below 30 seconds and adds the slow sentence at 30 seconds', async () => {
    vi.useFakeTimers();
    render(<PhaseLine active text="Reading the dashboard" quiet />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(29999);
    });
    expect(screen.getByRole('status')).not.toHaveTextContent('taking longer than usual');

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(screen.getByRole('status')).toHaveTextContent('taking longer than usual');
    expect(screen.getByRole('status')).toHaveTextContent('You may leave this page');
  });
});

describe('mood, failed and quiet', () => {
  it('honours thinking and reading moods', async () => {
    vi.useFakeTimers();
    render(
      <>
        <FaceSlot slot="rail" />
        <AskProbe />
        <ReadProbe />
      </>,
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(120);
    });
    expect(waits()).toEqual(['thinking:Drafting the reply', 'reading:Re-testing the workbook']);
    // Of two waits of one rank the face shows the one started most recently.
    expect(mood()).toBe('reading');
  });

  it('holds blocked with the failure text until the component clears it', async () => {
    vi.useFakeTimers();
    render(
      <WaitToggle>
        {(active, setActive) => <FailingAsk active={active} onClear={() => setActive(false)} />}
      </WaitToggle>,
    );
    await act(async () => {
      fireEventToggle();
      await vi.advanceTimersByTimeAsync(120);
    });
    expect(mood()).toBe('working');

    // The failure shows while the wait is still running; the user's own
    // wait outranks blocked, so the face keeps working until it ends.
    await act(async () => {
      screen.getByRole('button', { name: 'fail' }).click();
    });
    expect(mood()).toBe('working');

    // The wait ends under the failure: blocked holds, no done.
    await act(async () => {
      screen.getByRole('button', { name: 'toggle' }).click();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10);
    });
    expect(mood()).toBe('blocked');
    expect(face()).toHaveAttribute('title', `${AGENT_NAME}: The re-test did not run.`);

    // Clearing the failure returns the face to idle.
    await act(async () => {
      screen.getByRole('button', { name: 'clear' }).click();
    });
    expect(mood()).toBe('idle');
  });

  it('gives done for the 1.6 s hold at a real end, and nothing for a quiet wait', async () => {
    vi.useFakeTimers();
    render(
      <>
        <FaceSlot slot="rail" />
        <WaitToggle>
          {(active) => <PhaseLine active={active} text="Saving the value" mood="working" />}
        </WaitToggle>
      </>,
    );
    await act(async () => {
      fireEventToggle();
      await vi.advanceTimersByTimeAsync(120);
    });
    expect(mood()).toBe('working');

    // The end gives done, with the phase label.
    await act(async () => {
      fireEventToggle();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(mood()).toBe('done');
    expect(face()).toHaveAttribute('title', `${AGENT_NAME}: Saving the value`);

    // The hold lasts 1.6 s, then the face is idle again.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(DONE_DURATION_MS - 40);
    });
    expect(mood()).toBe('done');
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60);
    });
    expect(mood()).toBe('idle');
  });

  it('gives nothing at the end of a quiet wait', async () => {
    vi.useFakeTimers();
    render(
      <>
        <FaceSlot slot="rail" />
        <WaitToggle>
          {(active) => <PhaseLine active={active} text="Refreshing the desk" mood="working" quiet />}
        </WaitToggle>
      </>,
    );
    await act(async () => {
      fireEventToggle();
      await vi.advanceTimersByTimeAsync(120);
    });
    // While it runs the wait still lights the face.
    expect(mood()).toBe('working');

    await act(async () => {
      fireEventToggle();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(mood()).toBe('idle');
    expect(listFaceActivities()).toEqual([]);
  });

  it('withdraws the activity when the component unmounts', async () => {
    vi.useFakeTimers();
    render(<FaceSlot slot="rail" />);
    const { unmount } = render(
      <PhaseLine active text="Re-testing the calendar" mood="reading" quiet />,
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(120);
    });
    expect(waits()).toEqual(['reading:Re-testing the calendar']);

    unmount();
    expect(waits()).toEqual([]);
    expect(mood()).toBe('idle');
  });
});

describe('one wait, one activity', () => {
  it('merges the claims of every primitive carrying the same wait and fires done once', async () => {
    vi.useFakeTimers();
    render(
      <>
        <FaceSlot slot="rail" />
        <PressProbe />
      </>,
    );
    await act(async () => {
      screen.getByRole('button', { name: 'Draft the reply' }).click();
      await vi.advanceTimersByTimeAsync(200);
    });
    // The phase hook, the pending button and the placeholder carry one wait.
    expect(waits()).toEqual(['thinking:Drafting the reply']);
    expect(mood()).toBe('thinking');

    await act(async () => {
      screen.getByRole('button', { name: 'answer' }).click();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(mood()).toBe('done');
  });
});

// -- probes ---------------------------------------------------------------

/** Two long waits, one a model call, one a read. */
function AskProbe() {
  useFaceWait('ask-probe', { active: true, label: 'Drafting the reply', mood: 'thinking' });
  return null;
}

function ReadProbe() {
  useFaceWait('read-probe', { active: true, label: 'Re-testing the workbook', mood: 'reading' });
  return null;
}

/** A wait whose failure the test flips in place. */
function FailingAsk({ active, onClear }: { active: boolean; onClear: () => void }) {
  const [failed, setFailed] = useState(false);
  usePhase(active, 'Re-testing the data source', 100, 30000, {
    mood: 'working',
    failed: failed ? 'The re-test did not run.' : false,
  });
  return (
    <>
      <button type="button" onClick={() => setFailed(true)}>fail</button>
      <button type="button" onClick={() => { setFailed(false); onClear(); }}>clear</button>
    </>
  );
}

/** The press: a phase hook, a pending button and a placeholder, one wait. */
function PressProbe() {
  const [busy, setBusy] = useState(false);
  usePhase(busy, 'Drafting the reply', 100, 30000, { mood: 'thinking' });
  return (
    <>
      <Button pending={busy} pendingLabel="Drafting the reply..." mood="thinking" onClick={() => setBusy(true)}>
        Draft the reply
      </Button>
      {busy ? <PendingBody phase="Drafting the reply" slow={false} mood="thinking" /> : null}
      <button type="button" onClick={() => setBusy(false)}>answer</button>
    </>
  );
}

// The toggle lives inside WaitToggle; these helpers click by role.
function fireEventToggle(): void {
  screen.getByRole('button', { name: 'toggle' }).click();
}

function fireEventClickSave(): void {
  screen.getByRole('button', { name: 'Save' }).click();
}
