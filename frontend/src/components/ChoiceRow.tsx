// One named-value settings row (036-1): the choice keys (notifications
// per day, check interval, look-ahead, rank threshold, instance cap)
// shown with the same value words the server kit uses. A click cycles
// to the next named value in the store's own order, optimistically;
// the surface rolls it back when the server refuses.
import Button from './Button';
import HintMark from './HintMark';
import { HINTS, TOGGLE_LABELS, valueWord } from '../settings/vocabulary';

interface ChoiceRowProps {
  settingKey: string;
  value: number;
  label?: string;
  hint?: string | null;
  pending?: boolean;
  /** The row's post failed; the value has been rolled back. */
  failed?: boolean;
  onToggle: () => void;
}

/** One named-value settings row: the label, its hint mark and the cycling state button. */
export default function ChoiceRow({ settingKey, value, label, hint, pending = false, failed = false, onToggle }: ChoiceRowProps) {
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
      <Button
        tone="secondary"
        pending={pending}
        failed={failed}
        pendingLabel={`Setting ${name} to ${valueWord(settingKey, value)}`}
        aria-label={`${name}: ${state}`}
        data-setting={settingKey}
        onClick={onToggle}
      >
        {state}
      </Button>
    </div>
  );
}
