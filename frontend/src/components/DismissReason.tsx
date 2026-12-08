// The reason a dismissal teaches with (038-11). The codes are the vocabulary
// the server records; a label is the plain words the reader sees. The first
// one is the old Not now button's meaning, mapped explicitly rather than kept
// as a parallel path.
import { useId } from 'react';

export const DISMISS_REASONS = [
  { code: 'not-now', label: 'Not now' },
  { code: 'not-relevant', label: 'Not relevant' },
  { code: 'wrong-detail', label: 'Wrong detail' },
  { code: 'already-done', label: 'Already done' },
] as const;

export type DismissReasonCode = (typeof DISMISS_REASONS)[number]['code'];

/** What a dismissal means before the reader chooses: the timing shrug. */
export const DEFAULT_DISMISS_REASON: DismissReasonCode = 'not-now';

/** One labelled reason picker, shared by the dashboard and the inbox. */
export default function DismissReasonSelect({
  value,
  onChange,
  disabled = false,
  label = 'Why not?',
}: {
  value: DismissReasonCode;
  onChange: (code: DismissReasonCode) => void;
  disabled?: boolean;
  label?: string;
}) {
  const id = useId();
  return (
    <>
      <label className="empty" htmlFor={id}>{label}</label>
      <select
        id={id}
        name="reason"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value as DismissReasonCode)}
      >
        {DISMISS_REASONS.map((reason) => (
          <option key={reason.code} value={reason.code}>{reason.label}</option>
        ))}
      </select>
    </>
  );
}
