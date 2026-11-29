// The 100 ms gate: nothing shows under 100 ms (a flash reads as a glitch),
// so a control starts showing busy only once the work has lasted.
// Spec 030: a wait that outlasts the gate also holds one claim on the face
// store, so every wait lights the face with no wiring of its own.
import { useEffect, useId, useState } from 'react';
import { useFaceWait, type FaceWaitOptions } from '../face/useFaceWait';

export type { FaceWaitOptions };

/** The wait options, plus the phase label the phase hook plumbs through. */
export type UseBusyOptions = FaceWaitOptions & { label?: string };

/**
 * True once `active` has stayed true for `delayMs` continuously (100 ms by
 * default), and false again the moment `active` turns false. A flap shorter
 * than the delay never shows busy, and the pending timer is cleared on
 * unmount.
 *
 * `opts` puts the wait on the face: mood, failed, quiet (see useFaceWait).
 * Pass `quiet` when another primitive of the same wait already carries the
 * face story, so the wait holds one activity, not two.
 */
export function useBusy(active: boolean, delayMs = 100, opts?: UseBusyOptions): boolean {
  const [shown, setShown] = useState(false);
  const id = useId();

  useEffect(() => {
    if (!active) {
      setShown(false);
      return;
    }
    const timer = setTimeout(() => setShown(true), delayMs);
    return () => clearTimeout(timer);
  }, [active, delayMs]);

  const shownBusy = active && shown;
  useFaceWait(id, { active: shownBusy, delayMs: 0, ...opts });
  return shownBusy;
}
