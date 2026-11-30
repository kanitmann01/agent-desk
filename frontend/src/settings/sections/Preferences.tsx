// Preferences (036-1): the six stated preferences read back from the
// store, the quiet-hours switch, and the appearance card (the shared
// theme picker, the rail's own). A save posts the existing form route
// and shows the store's answer in place; a refusal leaves every stored
// value as it was.
import { useState, type FormEvent } from 'react';
import { postJson } from '../../api';
import Button from '../../components/Button';
import Notice from '../../components/Notice';
import SectionCard from '../../components/SectionCard';
import ThemePicker from '../../theme/ThemePicker';
import ToggleRow from '../../components/ToggleRow';
import { changedCount } from './preferenceChoices';
import type { SectionProps } from './YourAI';

const CHOICES: Array<[string, string, string, Array<[string, string]>]> = [
  ['chart', 'Chart shape',
    'Automatic lets each reading choose; the others ask for that shape.',
    [['auto', 'Automatic, from the data'], ['bar', 'Bar'], ['line', 'Line'], ['table', 'Table']]],
  ['replyTone', 'Reply tone', 'Used when you press a draft control, never on its own.',
    [['direct', 'Direct'], ['warm', 'Warm'], ['formal', 'Formal']]],
  ['replyLength', 'Reply length', '',
    [['one-line', 'One line'], ['short', 'Short'], ['paragraph', 'A paragraph']]],
  ['insightDensity', 'How much each card says',
    'Quiet keeps one line; chatty adds the suggested rows and topics.',
    [['quiet', 'Quiet'], ['normal', 'Normal'], ['chatty', 'Chatty']]],
];

/** The stated preferences card: the six fields read back from the store. */
function PreferencesCard({ doc, patch }: SectionProps) {
  const stored = doc.preferences;
  const [draft, setDraft] = useState({
    chart: stored.chart ?? 'auto',
    replyTone: stored.replyTone ?? 'direct',
    replyLength: stored.replyLength ?? 'one-line',
    insightDensity: stored.insightDensity ?? 'normal',
    focusTopics: (Array.isArray(stored.focusTopics) ? stored.focusTopics : []).join('\n'),
    prepMinutes: String(typeof stored.prepMinutes === 'number' ? stored.prepMinutes : 15),
  });
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

/** Save the six preferences through the form route and adopt the store's document. */
  async function save(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError('');
    try {
      const result = await postJson('/settings/preferences', {
        chart: draft.chart,
        replyTone: draft.replyTone,
        replyLength: draft.replyLength,
        insightDensity: draft.insightDensity,
        focusTopics: draft.focusTopics,
        prepMinutes: draft.prepMinutes,
      });
      if (!result.ok) {
        setError((result.data as { error?: string }).error
          || 'Nothing was saved: the stored preferences are untouched. Fix the field the sentence names and try again.');
        return;
      }
      patch({ preferences: result.data as typeof doc.preferences });
      setNotice('Saved. The card reads back what the store now holds.');
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPending(false);
    }
  }

  const topics = (Array.isArray(stored.focusTopics) ? stored.focusTopics : []).filter(Boolean);
  const stamp = `${changedCount(stored)} SET`;
  return (
    <SectionCard id="preferences" title="What the desk knows about you" stamp={stamp}>
      <p>These six are the only preferences the desk uses. You state them here,
        and it never infers them from what you open, select or reply to. A saved
        value applies from the next dashboard read.</p>
      <form className="cardform" id="preferences-form" onSubmit={save}>
        {CHOICES.map(([key, label, hint, options]) => (
          <span key={key} className="preference-field">
            <label className="field-label" htmlFor={`pref-${key}`}>{label}</label>
            <select
              id={`pref-${key}`}
              name={key}
              value={draft[key as keyof typeof draft]}
              onChange={(event) => setDraft((all) => ({ ...all, [key]: event.target.value }))}
            >
              {options.map(([value, name]) => (
                <option key={value} value={value}>{name}</option>
              ))}
            </select>
            {hint ? <p className="empty">{hint}</p> : null}
          </span>
        ))}
        <label className="field-label" htmlFor="pref-focusTopics">Focus topics</label>
        <textarea
          id="pref-focusTopics"
          name="focusTopics"
          rows={3}
          value={draft.focusTopics}
          onChange={(event) => setDraft((all) => ({ ...all, focusTopics: event.target.value }))}
        />
        <p className="empty">One topic per line, up to ten, each a short line.
          {topics.length ? ` ${topics.length} saved now.` : ''}</p>
        <label className="field-label" htmlFor="pref-prepMinutes">Meeting prep (minutes)</label>
        <input
          id="pref-prepMinutes"
          name="prepMinutes"
          type="number"
          min={0}
          max={120}
          step={1}
          value={draft.prepMinutes}
          onChange={(event) => setDraft((all) => ({ ...all, prepMinutes: event.target.value }))}
        />
        <p className="empty">How much reading you want before a meeting, 0 to 120.</p>
        <Notice kind="alert" text={error} />
        <Button type="submit" tone="secondary" pending={pending} failed={Boolean(error)} pendingLabel="Saving your preferences...">
          Save preferences
        </Button>
      </form>
      <Notice kind="status" text={notice || doc.preferenceNotice} />
      <p className="empty">A value the desk cannot accept leaves every stored
        preference as it was, and the reason appears above in the server&apos;s words.</p>
    </SectionCard>
  );
}

/** The quiet hours card with its one switch. */
function QuietHoursCard({ doc, toggle, pendingKey, toggleError }: SectionProps) {
  const on = Boolean(doc.settings.quiet_hours);
  return (
    <SectionCard id="quiet-hours" title="Quiet hours" stamp={on ? 'QUIET HOURS ON' : 'QUIET HOURS OFF'}>
      <p>Hold notifications between 18:00 and 08:00. The desk keeps
        working and records decisions; they wait until the quiet hours end.</p>
      <div className="settings-block">
        <ToggleRow
          settingKey="quiet_hours"
          value={on}
          pending={pendingKey === 'quiet_hours'}
          failed={Boolean(toggleError)}
          onToggle={() => toggle('quiet_hours', on)}
        />
      </div>
    </SectionCard>
  );
}

/** The appearance card: the shared theme picker, kept in this browser. */
function AppearanceCard() {
  return (
    <SectionCard id="appearance" title="Appearance" stamp="THIS BROWSER">
      <ThemePicker />
      <p className="empty">The theme is kept in this browser and applies to every page of the desk.</p>
    </SectionCard>
  );
}

/** The Preferences section: stated preferences, quiet hours and appearance. */
export default function Preferences(props: SectionProps) {
  return (
    <div className="settings-section" data-settings-section="preferences">
      <p className="settings-section-title">Preferences</p>
      <PreferencesCard {...props} />
      <QuietHoursCard {...props} />
      <AppearanceCard />
    </div>
  );
}
