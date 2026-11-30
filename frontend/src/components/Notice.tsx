// The one persistent in-place notice (036-1): a result that stays where
// it happened, politely announced while it waits, alarmingly when it is
// a failure. Every inline outcome of the settings surface renders
// through this component, so role, outcome mark and length live once.
interface NoticeProps {
  text: string;
  /** 'status' waits politely; 'alert' interrupts as a failure. */
  kind?: 'status' | 'alert';
  id?: string;
  className?: string;
}

/** The persistent in-place notice: polite status by default, an alert on failures. */
export default function Notice({ text, kind = 'status', id, className }: NoticeProps) {
  if (!text) return null;
  const failure = kind === 'alert';
  return (
    <div
      id={id}
      role={failure ? 'alert' : 'status'}
      aria-live={failure ? 'assertive' : 'polite'}
      data-outcome={failure ? 'failure' : undefined}
      className={className ? `settings-notice ${className}` : 'settings-notice'}
    >
      <p className={failure ? 'settings-notice-alert' : undefined}>{text}</p>
    </div>
  );
}
