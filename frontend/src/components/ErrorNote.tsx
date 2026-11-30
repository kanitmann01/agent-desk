// The one error note (spec 037): what failed, why, what next, with Retry
// and Copy details. Every surface that reports a failed call uses it, so a
// person reads the same three answers and the same two actions everywhere.
import { useEffect, useRef, useState, type ReactNode } from 'react';
import Button from './Button';

export interface ErrorNoteProps {
  /** What failed, in the reader's words. */
  what: string;
  /** Why it failed: the server's or the transport's own sentence. */
  why: string;
  /** What to do next; may carry the links the failure needs. */
  next: ReactNode;
  /** The raw text Copy details copies; defaults to what plus why. */
  details?: string;
  /** Retry the failed call; omitted when there is nothing to send again. */
  onRetry?: () => void;
}

/**
 * One failed call, said once: the failure, its cause, the next step, Retry
 * and Copy details.
 *
 * The copy confirms itself for two seconds in place, like every other copy
 * control on the desk. The note is one alert region, so a screen reader
 * hears the whole story at once.
 */
export default function ErrorNote({
  what, why, next, details, onRetry,
}: ErrorNoteProps) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | null>(null);

  useEffect(() => () => {
    if (timer.current !== null) window.clearTimeout(timer.current);
  }, []);

  /** Copy the raw detail and confirm it for two seconds. */
  async function copy() {
    try {
      await navigator.clipboard.writeText(details || `${what}: ${why}`);
      setCopied(true);
      if (timer.current !== null) window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => {
        setCopied(false);
        timer.current = null;
      }, 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="error-note" role="alert">
      <p className="error-note-what">{what}</p>
      <p className="error-note-why">{why}</p>
      <p className="error-note-next">{next}</p>
      <div className="error-note-actions">
        {onRetry ? <Button onClick={onRetry}>Retry</Button> : null}
        <Button onClick={() => void copy()}>{copied ? 'Copied' : 'Copy details'}</Button>
      </div>
    </div>
  );
}
