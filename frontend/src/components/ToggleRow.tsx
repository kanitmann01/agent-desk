// One settings row: its label and a switch showing the current value
// (036-1). The click asks the surface to run the toggle, which flips
// the value optimistically and rolls it back when the server refuses;
// while the post is in flight the button names its work and carries
// aria-busy. A binary row also carries aria-pressed and its full
// spoken name, so the value reads as a state rather than an
// instruction.
import Button from './Button';
import HintMark from './HintMark';
import { HINTS, TOGGLE_LABELS, valueWord } from '../settings/vocabulary';

interface ToggleRowProps {
  settingKey: string;
  value: boolean;
  /** Overrides the registry label; a caller may still name one. */
  label?: string;
  /** '' drops the hint; the registry sentence is the default. */
  hint?: string | null;
  /** This row's post is in flight. */
  pending?: boolean;
  /** The row's post failed; the value has been rolled back. */
  failed?: boolean;
  onToggle: () => void;
}

/** One binary settings row: the hinted label and the state switch that posts the key. */
export default function ToggleRow({ settingKey, value, label, hint, pending = false, failed = false, onToggle }: ToggleRowProps) {
  const name = label ?? TOGGLE_LABELS[settingKey] ?? settingKey;
  const sentence = hint === undefined ? (HINTS[settingKey] ?? '') : hint;
  const state = valueWord(settingKey, value);
  return (
    <div className="setting-row">
      {sentence ? (
        <span className="setting-label" title={sentence} aria-label={`${name}. ${sentence}`}>
          {name}
          <HintMark />
        </span>
      ) : (
        <span className="setting-label">{name}</span>
      )}
      <span className="setting-state" aria-hidden="true">State</span>
      <Button
        tone="secondary"
        pending={pending}
        failed={failed}
        pendingLabel={`Turning ${name} ${value ? 'on' : 'off'}`}
        aria-pressed={value ? 'true' : 'false'}
        aria-label={`${name}: ${state}`}
        data-setting={settingKey}
        onClick={onToggle}
      >
        {state}
      </Button>
    </div>
  );
}
