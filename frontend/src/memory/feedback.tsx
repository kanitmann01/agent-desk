// Feedback primitives shared by the two memory islands. The islands are
// separate bundles with their own sheets, so they mirror the SPA Button's
// busy language here (a dot, a continuous verb, one shared label cell)
// instead of importing index.css classes.
// Spec 030: the islands' wait line and wait button report to the same face
// store the SPA waits use, each on its own timeline: the button from a
// tenth of a second, the line from one second.
import { useEffect, useId, useState, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { useBusy, type FaceWaitOptions } from '../components/useBusy';
import { useFaceWait } from '../face/useFaceWait';

export { useBusy };
export type { FaceWaitOptions };

export type WaitPhase = 'idle' | 'working' | 'slow';

/**
 * Where a wait is on the feedback timeline.
 *
 * idle until the work starts, working after one second (the region starts
 * showing its placeholder), slow after thirty seconds without a change. It
 * resets the moment active turns false.
 */
export function useWaitPhase(active: boolean): WaitPhase {
  const [phase, setPhase] = useState<WaitPhase>('idle');
  useEffect(() => {
    if (!active) {
      setPhase('idle');
      return;
    }
    const working = setTimeout(() => setPhase('working'), 1000);
    const slow = setTimeout(() => setPhase('slow'), 30000);
    return () => {
      clearTimeout(working);
      clearTimeout(slow);
    };
  }, [active]);
  return active ? phase : 'idle';
}

/**
 * The phase line a region shows while it waits: plain, slow after 30s.
 * From one second its wait holds the face with the working words.
 */
export function WaitLine({ active, working, slow, className, mood, failed, quiet }: {
  active: boolean; working: string; slow: string; className?: string;
} & FaceWaitOptions) {
  const phase = useWaitPhase(active);
  const id = useId();
  useFaceWait(id, { active: phase !== 'idle', delayMs: 0, label: working, mood, failed, quiet });
  if (phase === 'idle') return null;
  return <p className={className} role="status">{phase === 'slow' ? slow : working}</p>;
}

type WaitButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> & {
  active: boolean;
  idle: ReactNode;
  working: ReactNode;
  className?: string;
} & FaceWaitOptions;

/**
 * A button that shows its own work from 100 ms, never changes size, and
 * cannot be pressed again while active.
 *
 * The idle and working labels share one grid cell so the hidden idle label
 * keeps the box the size it had before the work started. The dot is the only
 * addition; it pulses in place. From 100 ms its wait holds the face with
 * the working words.
 */
export function WaitButton({ active, idle, working, className = '', disabled, mood, failed, quiet, ...rest }: WaitButtonProps) {
  // The labeled claim below carries the face; this gate stays quiet.
  const pending = useBusy(active, 100, { quiet: true });
  const id = useId();
  useFaceWait(id, {
    active: pending,
    delayMs: 0,
    label: typeof working === 'string' ? working : undefined,
    mood,
    failed,
    quiet,
  });
  return (
    <button
      {...rest}
      type={rest.type ?? 'button'}
      className={`${className}${pending ? ' mem-pending' : ''}`}
      disabled={disabled || active}
      aria-busy={pending || undefined}
    >
      {pending && <span className="mem-busy-dot" aria-hidden="true" />}
      <span className="mem-btn-labels">
        <span className={`mem-btn-label${pending ? ' mem-btn-label-hidden' : ''}`} aria-hidden={pending || undefined}>{idle}</span>
        {pending && <span className="mem-btn-label">{working}</span>}
      </span>
    </button>
  );
}

/** A dotted wireframe line, the shape of incoming text at the same height. */
export function SkeletonLine({ className = '' }: { className?: string }) {
  return <span className={`mem-skeleton-line ${className}`.trim()} aria-hidden="true" />;
}
