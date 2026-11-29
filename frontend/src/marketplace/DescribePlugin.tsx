// The describe door on the catalog routes. The button is a plain form
// submit, which is the whole path without JavaScript: the server's walk
// asks for the words. With JavaScript the click first asks whether an AI
// connection can fill the choices in. When it can, a dialog collects the
// description, shows the fill happening, and hands the manager the walk
// with the fields preselected. With no AI connection saved the dialog is
// an honest invitation (add a connection, or take the walk as it is); any
// other no-fill, such as a failed probe, submits the form as it always did.
import { useEffect, useRef, useState, type FocusEvent, type FormEvent } from 'react';
import Button from '../components/Button';
import ModalSheet from '../components/ModalSheet';
import { useBusy } from '../components/useBusy';
import FaceSlot from '../face/FaceSlot';
import { useFaceActions } from '../face/FaceProvider';
import { useFaceActivity } from '../face/useFaceActivity';
import { useFaceWait } from '../face/useFaceWait';
import { getJson, postJson } from '../api';
import WizardWalkSheet, { type WizardSessionDoc } from './WizardWalkSheet';

/** One row of the fill: the field, its chosen label, and the why. */
interface FilledField {
  key: string;
  prompt: string;
  label: string;
  reason: string;
}

const FIELD_PROMPTS: Record<string, string> = {
  source: 'What it watches',
  detail: 'What it reads',
  show: 'What it shows',
  look: 'How it looks',
  update: 'When it updates',
};

const FIELD_ORDER = ['source', 'detail', 'show', 'look', 'update'];

/** The filled answers as display rows, in the order the walk asks them. */
function filledFields(answers: Record<string, string>, reasons: Record<string, string>): FilledField[] {
  return FIELD_ORDER.filter((key) => typeof answers[key] === 'string' && answers[key].trim())
    .map((key) => ({
      key,
      prompt: FIELD_PROMPTS[key] ?? key,
      label: answers[key],
      reason: typeof reasons[key] === 'string' ? reasons[key] : '',
    }));
}

type Phase =
  | { kind: 'closed' }
  | { kind: 'writing' }
  | { kind: 'asking' }
  // No AI connection is saved: the invitation, not a silent downgrade.
  | { kind: 'invite' }
  // A successful start whose fill preselected nothing: the questions are
  // ready, never a failure (spec 035-11).
  | { kind: 'ready'; session: WizardSessionDoc }
  | { kind: 'filled'; fields: FilledField[]; session: WizardSessionDoc }
  | { kind: 'failed'; message: string };

/**
 * The describe control: a plain form post that offers a fill when it can.
 *
 * The availability probe runs on the click, not on render, so opening the
 * Plugins page makes no request it did not make before and the offline
 * behaviour of the page is unchanged.
 */
export default function DescribePlugin() {
  const [phase, setPhase] = useState<Phase>({ kind: 'closed' });
  const [description, setDescription] = useState('');
  const [probing, setProbing] = useState(false);
  const [busy, setBusy] = useState(false);
  // The walk lives in this document: the sheet opens over the surface,
  // and closing it returns to the dialog that opened it.
  const [walking, setWalking] = useState(false);
  const empty = description.trim() === '';
  const formRef = useRef<HTMLFormElement>(null);
  // The dialog's own face (spec 029/030): listening at the words field,
  // working down the rows while the fill runs, done when filled, and
  // blocked with the refusal when it does not run.
  const [wordsFocused, setWordsFocused] = useState(false);
  const [fillStep, setFillStep] = useState(0);
  const actions = useFaceActions();
  // The probe is the first wait: the door disables at once and says it is
  // checking only after 100 ms, so a fast answer never flashes. The dialog
  // takeover owns the face while it is open, so the probe stays quiet (spec 030).
  const probeBusy = useBusy(probing, 100, { quiet: true });

  // The eyes step down the five rows as a simulated waiting animation
  // while the model fills every row at once; the wait itself keeps the
  // tenth-of-a-second gate.
  useEffect(() => {
    if (phase.kind !== 'asking') {
      setFillStep(0);
      return undefined;
    }
    setFillStep(0);
    const timer = window.setInterval(() => {
      setFillStep((step) => Math.min(FIELD_ORDER.length - 1, step + 1));
    }, 400);
    return () => window.clearInterval(timer);
  }, [phase.kind]);

  // The words field leaves with the fill; no gaze may outlive it.
  useEffect(() => {
    if (phase.kind === 'writing') return;
    setWordsFocused(false);
    actions.setLookTarget(null);
  }, [phase.kind, actions]);

  useFaceActivity({
    mood: 'listening',
    scope: 'modal',
    label: 'Listening to your description',
    active: phase.kind === 'writing' && wordsFocused,
  });
  useFaceWait('describe-fill', {
    active: phase.kind === 'asking',
    mood: 'working',
    label: 'Filling your choices in',
    stepIndex: fillStep,
    scope: 'modal',
    // The dialog holds its own done while the filled choices are on
    // screen; a pulse from this wait would outlive the close and wear
    // the wrong ("filling") label on the done face.
    quiet: true,
    failed: phase.kind === 'failed' ? phase.message : false,
  });
  useFaceActivity({
    mood: 'done',
    scope: 'modal',
    label: 'The choices are filled in',
    active: phase.kind === 'filled',
  });

  /** The face looks at the field the manager is writing in. */
  function onWordsFocus(event: FocusEvent<HTMLInputElement>) {
    setWordsFocused(true);
    const rect = event.currentTarget.getBoundingClientRect();
    actions.setLookTarget({
      x: rect.left + rect.width / 2,
      y: rect.top + rect.height / 2,
    });
  }

  /**
   * Ask whether a fill is possible, then open the dialog or submit the form.
   *
   * A "no-connection" answer gets the honest invitation instead of a silent
   * downgrade; any other no-fill (a failed probe, an unknown reason) submits
   * the plain walk, which never depends on the AI being reachable.
   */
  async function onClick(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (probing) return;
    setProbing(true);
    let autofill = false;
    let reason = '';
    try {
      const probe = await getJson('/api/wizard/availability');
      const data = (probe.ok ? probe.data : null) as { autofill?: boolean; reason?: string } | null;
      autofill = Boolean(data?.autofill);
      reason = typeof data?.reason === 'string' ? data.reason : '';
    } catch {
      autofill = false;
    }
    if (!autofill) {
      if (reason === 'no-connection') {
        setProbing(false);
        setPhase({ kind: 'invite' });
        return;
      }
      // The navigation replaces the page; the busy door goes with it.
      formRef.current?.submit();
      return;
    }
    setProbing(false);
    setPhase({ kind: 'writing' });
  }

  /** Fill the choices from the description and show what it chose. */
  async function onFill() {
    const words = description.trim();
    if (!words) return;
    setPhase({ kind: 'asking' });
    setBusy(true);
    try {
      const res = await postJson('/wizard/start', { description: words });
      const body = res.ok
        ? res.data as WizardSessionDoc | null
        : null;
      if (!res.ok || !body?.id) {
        // The start itself failed: a transport refusal, the only honest
        // failure the dialog shows.
        setPhase({ kind: 'failed',
          message: 'The fill did not run. The walk still works without it.' });
        setBusy(false);
        return;
      }
      const fields = filledFields(body.answers ?? {}, body.reasons ?? {});
      if (fields.length === 0) {
        // A successful start with nothing preselected is the questions
        // being ready, not a failure: the walk asks all of them.
        setPhase({ kind: 'ready', session: body });
        setBusy(false);
        return;
      }
      setPhase({ kind: 'filled', fields, session: body });
    } catch {
      setPhase({ kind: 'failed',
        message: 'The dashboard could not reach its own server; the fill did not run.' });
    }
    setBusy(false);
  }

  /** Open the walk sheet over this surface; nothing navigates away. */
  function openWalk() {
    if (phase.kind === 'filled' || phase.kind === 'ready') setWalking(true);
  }

  /** The walk ended on the added screen: close the whole flow. */
  function finishWalk() {
    setWalking(false);
    setPhase({ kind: 'closed' });
  }

  return (
    <>
      <form ref={formRef} method="post" action="/wizard/start" className="mkt-describe"
            onSubmit={onClick}>
        <Button tone="secondary" type="submit" disabled={probing}
                pending={probeBusy} pendingLabel="Checking the AI connection…" quiet>
          Describe a plugin in plain English
        </Button>
      </form>

      <ModalSheet
        open={phase.kind !== 'closed' && !walking}
        title={phase.kind === 'filled' ? 'Choices filled in'
          : phase.kind === 'ready' ? 'Your questions are ready'
          : phase.kind === 'invite' ? 'The fill needs an AI connection'
          : 'Reading your description'}
        busy={phase.kind === 'asking'}
        face={<FaceSlot slot="modal" size="sm" />}
        onClose={() => { if (!busy) setPhase({ kind: 'closed' }); }}
      >
        {phase.kind === 'invite' ? (
          <>
            <p className="mkt-fill-note" role="status">
              No AI connection is saved, so nothing can be filled in yet.
              Add an AI connection to fill these in; the walk works either way.
            </p>
            <div className="mkt-fill-actions">
              <Button tone="primary" href="/settings#connections">Add an AI connection</Button>
              {/* /wizard, not /wizard/start: only a POST lives at start, so a
                  plain link must use the GET describing screen. */}
              <Button tone="secondary" href="/wizard">Continue without the fill</Button>
            </div>
          </>
        ) : null}

        {phase.kind === 'writing' ? (
          <div className="mkt-fill">
            <label className="mkt-fill-prompt" htmlFor="mkt-describe-words">
              Describe the plugin you want
            </label>
            <input id="mkt-describe-words" type="text" className="mkt-describe-input"
                   value={description} autoComplete="off"
                   placeholder="A morning list of my mail, or last week's sales by region"
                   onFocus={onWordsFocus}
                   onBlur={() => setWordsFocused(false)}
                   onChange={(event) => setDescription(event.target.value)} />
            <div className="mkt-fill-actions">
              <Button tone="primary" onClick={() => { void onFill(); }}
                      disabled={empty}>Fill it in for me</Button>
            </div>
          </div>
        ) : null}

        {phase.kind === 'asking' || phase.kind === 'filled' ? (
          <div className="mkt-fill" aria-live="polite">
            {phase.kind === 'asking'
              ? FIELD_ORDER.map((key) => (
                  <div className="mkt-fill-row" key={key}>
                    <span className="mkt-fill-prompt">{FIELD_PROMPTS[key]}</span>
                    <span className="mkt-skel mkt-fill-skel" aria-hidden="true" />
                  </div>
                ))
              : phase.fields.map((field) => (
                  <div className="mkt-fill-row mkt-fill-done" key={field.key}>
                    <span className="mkt-fill-prompt">{field.prompt}</span>
                    <span className="mkt-fill-label">{field.label}</span>
                    {field.reason ? <p className="mkt-fill-why">{field.reason}</p> : null}
                  </div>
                ))}
          </div>
        ) : null}

        {phase.kind === 'filled' ? (
          <>
            <p className="mkt-fill-note" role="status">
              Filled in from your description. Change anything that is off.
            </p>
            <div className="mkt-fill-actions">
              <Button tone="primary" onClick={openWalk}>Change or continue</Button>
            </div>
          </>
        ) : null}

        {phase.kind === 'ready' ? (
          <>
            <p className="mkt-fill-note" role="status">
              Your questions are ready: nothing in your description named a
              choice, so nothing was preselected. The walk asks them one at a
              time, right here.
            </p>
            <div className="mkt-fill-actions">
              <Button tone="primary" onClick={openWalk}>Open the walk</Button>
            </div>
          </>
        ) : null}

        {phase.kind === 'failed' ? (
          <>
            <p className="mkt-fill-note" role="alert">{phase.message}</p>
            <div className="mkt-fill-actions">
              <Button tone="primary" href="/wizard">Continue without the fill</Button>
            </div>
          </>
        ) : null}
      </ModalSheet>

      {/* The walk: a sheet over this surface, entered only with a session
          in hand, so the site around the manager never moves. */}
      {walking && (phase.kind === 'filled' || phase.kind === 'ready') ? (
        <WizardWalkSheet sessionId={phase.session.id ?? ''} session={phase.session}
                         onClose={() => setWalking(false)} onAdded={finishWalk} />
      ) : null}
    </>
  );
}
