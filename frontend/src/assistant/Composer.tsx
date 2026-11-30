import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { AGENT_NAME } from '../face/name';

interface ComposerProps {
  value: string;
  busy: boolean;
  disabled: boolean;
  focusToken: number;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
}

/** The pinned, growing composer. Enter sends; Shift+Enter keeps a newline.
 * While an answer streams, Stop takes Send's place and ends the request. */
export default function Composer({ value, busy, disabled, focusToken, onChange, onSend, onStop }: ComposerProps) {
  const field = useRef<HTMLTextAreaElement>(null);
  const [height, setHeight] = useState(44);

  useEffect(() => {
    if (focusToken > 0) field.current?.focus();
  }, [focusToken]);

  useEffect(() => {
    const node = field.current;
    if (!node) return;
    node.style.height = 'auto';
    const line = 21;
    const next = Math.min(Math.max(node.scrollHeight, 44), line * 6 + 22);
    node.style.height = `${next}px`;
    setHeight(next);
  }, [value]);

  /** Submit only a non-blank draft while the surface is idle. */
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy && !disabled && value.trim()) onSend();
  }

  /** Enter sends, while Shift+Enter and IME composition keep text entry intact. */
  function keyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (!busy && !disabled && value.trim()) onSend();
    }
  }

  return (
    <form className="assistant-composer" onSubmit={submit}>
      <div className="assistant-composer-meta">
        <span className="assistant-scope-chip">Using Dashboard + Memory</span>
      </div>
      <div className="assistant-composer-well">
        <textarea
          ref={field}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={keyDown}
          rows={1}
          aria-label={`Message ${AGENT_NAME}`}
          placeholder={`Message ${AGENT_NAME}`}
          disabled={disabled || busy}
          style={{ height: `${height}px` }}
        />
        {busy ? (
          <button type="button" className="btn btn-secondary assistant-send" onClick={onStop} aria-label="Stop">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="6" y="6" width="12" height="12" rx="1" />
            </svg>
            <span>Stop</span>
          </button>
        ) : (
          <button type="submit" className="btn btn-primary assistant-send" disabled={disabled || !value.trim()} aria-label="Send">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M12 19V5M6 11l6-6 6 6" />
            </svg>
            <span>Send</span>
          </button>
        )}
      </div>
      <p>Enter to send. Shift+Enter for a new line.</p>
    </form>
  );
}
