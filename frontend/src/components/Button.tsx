// Buttons on the system: one solid-green primary per surface, the
// quiet white secondary. The element is the control itself (no
// wrapper), so form semantics, the hit area and focus stay with it.
// Spec 030: a wait the button shows past the 100 ms gate holds one claim
// on the face store, labelled with the pending verb.
import { useId, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { useFaceWait, type FaceWaitOptions } from '../face/useFaceWait';

type Tone = 'primary' | 'secondary' | 'danger';

type ButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'className'> & {
  children: ReactNode;
  tone?: Tone;
  // Renders a link styled as the button instead of a button.
  href?: string;
  className?: string;
  // Shows the control working: a busy dot, the pending verb and no second
  // press. The idle label stays in the layout, hidden, so the box holds.
  pending?: boolean;
  // The continuous verb while pending; defaults to the normal label.
  pendingLabel?: string;
  // How the wait looks on the face and how it ends (spec 030): mood,
  // failed and quiet, as on the other busy primitives.
  mood?: FaceWaitOptions['mood'];
  failed?: FaceWaitOptions['failed'];
  quiet?: FaceWaitOptions['quiet'];
};

/**
 * Button for the desk's surfaces: primary is the one solid-green action,
 * secondary the quiet one, and danger marks destructive triggers and
 * confirmations. All three keep the same focus, disabled and pending behavior.
 *
 * `href` renders an anchor styled as the button; every other prop goes to
 * the button element, so form and ARIA semantics stay with the caller.
 * `pending` applies to the button element: a link navigates, it does not
 * work, so it has no pending state. A pending wait drives the face with the
 * pending verb as its label, unless `quiet` hands the story to another
 * primitive of the same wait.
 */
export default function Button({
  children,
  tone = 'secondary',
  href,
  className,
  disabled,
  pending = false,
  pendingLabel,
  mood,
  failed,
  quiet,
  ...rest
}: ButtonProps) {
  const cls = `btn btn-${tone}${className ? ` ${className}` : ''}`;
  const id = useId();
  const waitLabel = pendingLabel ?? (typeof children === 'string' ? children : undefined);
  useFaceWait(id, { active: pending, label: waitLabel, mood, failed, quiet });
  if (href !== undefined) {
    return <a className={cls} href={href}>{children}</a>;
  }
  if (pending) {
    return (
      <button
        type="button"
        className={`${cls} btn-pending`}
        disabled={disabled || pending}
        {...rest}
        aria-busy="true"
      >
        <span className="btn-busy-dot" aria-hidden="true" />
        <span className="btn-labels">
          <span className="btn-label btn-label-hidden" aria-hidden="true">{children}</span>
          <span className="btn-label">{pendingLabel ?? children}</span>
        </span>
      </button>
    );
  }
  return (
    <button type="button" className={cls} disabled={disabled} {...rest}>
      {children}
    </button>
  );
}
