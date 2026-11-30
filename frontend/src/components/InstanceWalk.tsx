// The shared instance-setup walk: open a workbook (the server's picker,
// or an upload when the dialog cannot open), assign the columns and pick the rows on
// the preview grid, then confirm. The dashboard's tracker sheet and the
// marketplace's instance sheet are this walk with app-specific slots
// (the tracker's suggestion and chart controls, the marketplace's create
// phase), so the guarded requests, the picker-unavailable recovery and
// the outside-workspace acceptance exist once and cannot drift again.
// The app-specific requests arrive as an adapter: each call returns the
// walk's answer shape, so the walk never knows which transport (or
// which app) is behind it.
import { useEffect, useRef, useState, type ReactNode } from 'react';
import Button from './Button';
import ModalSheet from './ModalSheet';
import RowSelectGrid, { isNumericColumn, type GridPreview } from './RowSelectGrid';
import { announce } from './feedback';
import { useBusy } from './useBusy';
import { useFaceActivity } from '../face/useFaceActivity';

/** One of the two ways a workbook gets opened. */
export type OpenWay =
  | { kind: 'pick' }
  | { kind: 'upload'; file: File };

/** An open attempt's answer: the preview grid, or the sentence to show. */
export type WalkOpen =
  | { ok: true; preview: GridPreview }
  | { ok: false; message?: string; pickerDown?: boolean };

/** A save attempt's answer: done, the sentence to show, or the
 *  outside-workspace acceptance the confirm was refused for. */
export type WalkSave =
  | { ok: true }
  | { ok: false; message?: string; outside?: boolean };

/** The chosen columns and rows the confirm saves. */
export interface WalkChoice {
  labelColumn: string;
  valueColumn: string;
  picked: number[];
}

/** The requests the walk drives, one adapter per app. */
export interface InstanceWalkRequests {
  open: (way: OpenWay) => Promise<WalkOpen>;
  probeSheet?: (sheet: string) => Promise<WalkOpen>;
  confirm: (choice: WalkChoice) => Promise<WalkSave>;
  acceptOutside: () => Promise<WalkSave>;
}

/** A guarded request whose failure lands in the shared error slot. */
export type WalkAsk = (request: () => Promise<WalkSave>) => Promise<WalkSave | undefined>;

/** A guarded request whose failure is the caller's to handle: undefined
 *  when the request never completed. */
export type WalkTry = <T>(request: () => Promise<T>) => Promise<T | undefined>;

/** What the choose step's footer may drive. */
export interface ChooseCtx {
  busy: boolean;
  // The 100 ms gate: false before the wait has visibly lasted.
  busyShown: boolean;
  // The request that started the wait, so one control can say so on itself.
  action: WalkAction;
  // The walk's error line ('' when none), so a control names its failure.
  failed: string;
  /** Both columns are assigned and at least one row is picked. */
  ready: boolean;
  /** The preview grid the step is showing. */
  preview: GridPreview;
  /** The chosen columns and rows as they stand. */
  choice: WalkChoice;
  /** Read another declared sheet, replacing the preview only on success. */
  probeSheet?: (sheet: string) => Promise<boolean>;
  /** Move to the confirm step. */
  toConfirm: () => void;
  /** Adopt a proposed choice (a suggestion, a recommendation) as it stands. */
  adopt: (choice: WalkChoice) => void;
  ask: WalkAsk;
  try: WalkTry;
}

/** What the confirm step's body may drive. */
export interface ConfirmCtx {
  busy: boolean;
  busyShown: boolean;
  action: WalkAction;
  /** The walk's error line ('' when none), so the confirm names its failure. */
  failed: string;
  columns: WalkChoice;
  /** The outside-workspace acceptance block, placed where the caller wants it. */
  outside: ReactNode;
  /** Run the guarded confirm. */
  save: () => void;
}

/** What an optional first phase (the marketplace's create step) may drive. */
export interface LeadCtx {
  busy: boolean;
  busyShown: boolean;
  action: WalkAction;
  /** The walk's error line ('' when none), so a control names its failure. */
  failed: string;
  ask: WalkAsk;
  /** Leave the lead phase and start the walk's open step. */
  next: () => void;
}

interface InstanceWalkProps {
  title: string;
  onClose: () => void;
  requests: InstanceWalkRequests;
  /** Runs after a successful confirm, with the choice that was saved. */
  onDone: (choice: WalkChoice) => void;
  /** The sentence for a request that never reached the server. */
  unreachable: string;
  /** The sheet's step labels, as the walk's own header renders them. */
  steps: readonly string[];
  /** The 1-based step number each walk phase shows (a lead phase offsets them). */
  stepNumber: { open: number; choose: number; confirm: number };
  /** The copy above the open buttons; pickerDown says the dialog could not open. */
  openLead?: (pickerDown: boolean) => ReactNode;
  /** The decoration beside the open copy, when the caller wants one. */
  openTrail?: ReactNode;
  /** An optional first phase before the walk starts (create mode). */
  lead?: (ctx: LeadCtx) => ReactNode;
  /** The choose step's tail: the caller's continue machinery. */
  chooseFooter: (ctx: ChooseCtx) => ReactNode;
  /** The confirm step's body: the caller's fields, the outside block, its confirm button. */
  confirmBody: (ctx: ConfirmCtx) => ReactNode;
  /** The noun the outside-acceptance copy names ("this tracker"). */
  outsideNoun: string;
  /** Called when a header is assigned or the picked rows change, so the caller drops its pending suggestion or review. */
  onChoiceChanged?: () => void;
  /** Drawn above the preview grid. The tracker uses it for the chart skeleton. */
  chooseLead?: (ctx: ChooseCtx) => ReactNode;
  /** An empty row selection is a finished choice and means every row. */
  allowEmptyRows?: boolean;
  /** Refuse a Value column that holds text rather than numbers. */
  valueMustBeNumeric?: boolean;
  /** The dialog face to sit beside the heading; only the tracker passes one. */
  face?: ReactNode;
}

type Phase = 'lead' | 'open' | 'choose' | 'confirm';

/** The one request in flight, so its own control carries the pending verb. */
export type WalkAction = 'pick' | 'upload' | 'confirm' | 'accept' | 'ask' | null;

/**
 * Render the workbook walk inside the desk's modal shell.
 *
 * Every request runs guarded: busy clears whatever happens, failures land
 * in the sheet's error slot, and the outside-workspace refusal becomes
 * the inline accept-once choice instead of a dead end.
 */
export default function InstanceWalk({
  title, onClose, requests, onDone, unreachable, steps, stepNumber,
  openLead, openTrail, lead, chooseFooter, confirmBody, outsideNoun, onChoiceChanged,
  chooseLead, allowEmptyRows = false, valueMustBeNumeric = false, face,
}: InstanceWalkProps) {
  const [phase, setPhase] = useState<Phase>(lead ? 'lead' : 'open');
  const [preview, setPreview] = useState<GridPreview | null>(null);
  const [role, setRole] = useState<'value' | 'label'>('value');
  const [labelColumn, setLabelColumn] = useState('');
  const [valueColumn, setValueColumn] = useState('');
  const [picked, setPicked] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [action, setAction] = useState<WalkAction>(null);
  // The shared 100 ms gate, so a fast request never flashes a busy label.
  // The pressed control carries the face (its failure holds blocked), so
  // the gate stays quiet and each wait holds one activity (spec 030).
  const busyShown = useBusy(busy, 100, { quiet: true });
  const [error, setError] = useState('');
  // The dialog face (spec 030): a failure the walk keeps holds blocked with
  // its cause until the failure clears. Only a dialog that mounts the face
  // registers it, so the marketplace's instance sheet stays face-free.
  useFaceActivity({
    mood: 'blocked',
    scope: 'modal',
    label: error,
    active: Boolean(face) && error !== '',
  });
  // A request that answers after the reader closed the sheet reports its
  // outcome on the page they returned to (spec 027, F5).
  const mounted = useRef(true);
  useEffect(() => {
    // StrictMode runs the cleanup once on mount and keeps the same ref,
    // so the body must re-arm it; otherwise a development failure is
    // announced away instead of shown inline.
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  // The opened file is outside the workspace folder: the confirm was
  // refused, and the honest inline choice (accept once, retry) is up.
  const [outside, setOutside] = useState(false);
  // The Open step's second way in: a disclosure the user can open, and
  // the picker's own fallback when the dialog could not open.
  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const [pickerDown, setPickerDown] = useState(false);
  const [fileToUpload, setFileToUpload] = useState<File | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);

  /** The current choice, as the confirm payload and onDone receive it. */
  const choice: WalkChoice = { labelColumn, valueColumn, picked };

  /**
   * Run one request under the walk's guard; a rejection becomes the
   * caller's unreachable sentence instead of an escaped promise.
   */
  async function tryRun<T>(name: WalkAction, request: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setAction(name);
    setError('');
    try {
      return await request();
    } catch {
      return undefined;
    } finally {
      setBusy(false);
      setAction(null);
    }
  }

  /** A guarded request whose failure lands in the shared error slot. */
  async function ask(request: () => Promise<WalkSave>): Promise<WalkSave | undefined> {
    const answer = await tryRun('ask', request);
    if (answer !== undefined && !answer.ok && answer.message) setError(answer.message);
    return answer;
  }

  /** Replace the preview and clear choices that belonged to the old sheet. */
  function showPreview(grid: GridPreview) {
    setPreview(grid);
    setPicked(grid.rows.map((_row, index) => index));
    setValueColumn('');
    setLabelColumn('');
  }

  /** Probe another sheet without losing the standing grid on a refusal. */
  async function runProbeSheet(sheet: string): Promise<boolean> {
    if (!requests.probeSheet) return false;
    const answer = await tryRun('ask', () => requests.probeSheet!(sheet));
    if (!answer?.ok) {
      setError(answer?.message || 'The sheet could not be read. Try again.');
      return false;
    }
    const grid = answer.preview;
    if (!grid || !Array.isArray(grid.headers) || !Array.isArray(grid.rows)) {
      setError('The sheet opened, but its preview did not arrive intact. Try again.');
      return false;
    }
    showPreview(grid);
    onChoiceChanged?.();
    return true;
  }

  /**
   * One tail for every way in: the dialog's pick and an uploaded file
   * land on the same preview grid.
   */
  async function runOpen(way: OpenWay) {
    setBusy(true);
    setAction(way.kind);
    setError('');
    let answer: WalkOpen;
    try {
      answer = await requests.open(way);
    } catch {
      answer = { ok: false, message: unreachable };
    }
    setBusy(false);
    setAction(null);
    if (answer.ok) {
      // A 200 that is not the preview envelope (an older server behind a
      // newer bundle, a proxy or auth rewrite) must not crash the walk
      // reading rows that are not there: it fails honestly, and the Open
      // step, with its retry, stays up.
      const grid = answer.preview;
      if (!grid || !Array.isArray(grid.headers) || !Array.isArray(grid.rows)) {
        setError('The file opened, but its preview did not arrive intact. Try opening it again.');
        return;
      }
      showPreview(grid);
      // The chosen file was consumed by this open; a later open must
      // not start with a stale selection.
      setFileToUpload(null);
      setPhase('choose');
      return;
    }
    if (answer.pickerDown) {
      setPickerDown(true);
      setRecoveryOpen(true);
    }
    if (answer.message) setError(answer.message);
  }

  /**
   * Save the choice and hand a success to onDone; a file outside the
   * workspace folder turns the refusal into the acceptance choice.
   */
  async function runConfirm() {
    setBusy(true);
    setAction('confirm');
    setError('');
    let answer: WalkSave;
    try {
      answer = await requests.confirm(choice);
    } catch {
      answer = { ok: false, message: unreachable };
    }
    setBusy(false);
    setAction(null);
    if (answer.ok) {
      // The card (or the marketplace list) is the result; this line says
      // it worked even if the reader left the sheet before it landed.
      announce('The tracker was saved. It is on the desk now.');
      onDone(choice);
      return;
    }
    if (!mounted.current) {
      announce(answer.message
        ? `The tracker was not saved: ${answer.message}`
        : 'The tracker was not saved. Open the sheet again and try again.');
      return;
    }
    if (answer.outside) {
      setOutside(true);
      return;
    }
    if (answer.message) setError(answer.message);
  }

  /**
   * Accept a file outside the workspace folder once, then retry the
   * confirm that was blocked.
   */
  async function runAcceptOutside() {
    setBusy(true);
    setAction('accept');
    setError('');
    let answer: WalkSave;
    try {
      answer = await requests.acceptOutside();
    } catch {
      answer = { ok: false, message: unreachable };
    }
    if (answer.ok) {
      setOutside(false);
      await runConfirm();
      return;
    }
    setBusy(false);
    setAction(null);
    if (!mounted.current) {
      announce(answer.message
        ? `The tracker was not saved: ${answer.message}`
        : 'The tracker was not saved. Open the sheet again and try again.');
      return;
    }
    if (answer.message) setError(answer.message);
  }

  /**
   * Give a clicked header the role the toggle names; the choice then
   * counts as the user's own.
   */
  function assign(header: string) {
    if (role === 'value' && valueMustBeNumeric && preview && !isNumericColumn(preview, header)) {
      setError(`"${header}" is not a number. Choose a column that holds numbers for Value.`);
      return;
    }
    setError('');
    if (role === 'value') setValueColumn(header);
    else setLabelColumn(header);
    onChoiceChanged?.();
  }

  /** Replace the picked rows; the choice then counts as the user's own. */
  function chooseRows(rows: number[]) {
    setPicked(rows);
    onChoiceChanged?.();
  }

  /**
   * Adopt a proposed choice wholesale: a suggestion's columns and rows
   * become the standing choice, without counting as a user edit (the
   * proposal itself stays on screen until accepted).
   */
  function adopt(next: WalkChoice) {
    setLabelColumn(next.labelColumn);
    setValueColumn(next.valueColumn);
    setPicked(next.picked);
  }

  const stepOfPhase: Record<Phase, number> = {
    lead: 1,
    open: stepNumber.open,
    choose: stepNumber.choose,
    confirm: stepNumber.confirm,
  };
  const ready = Boolean(labelColumn) && Boolean(valueColumn) && (allowEmptyRows || picked.length > 0);
  // The generic guarded request: the suggestion is its one caller today.
  const tryRequest: WalkTry = <T,>(request: () => Promise<T>) => tryRun('ask', request);

  return (
    <ModalSheet open title={title} onClose={onClose} busy={busy} error={error} face={face}>
      <ol className="setup-steps">
        {steps.map((label, index) => {
          const n = index + 1;
          const state = n === stepOfPhase[phase] ? 'is-current' : n < stepOfPhase[phase] ? 'is-done' : '';
          return (
            <li key={label} className={state} aria-current={n === stepOfPhase[phase] ? 'step' : undefined}>
              <span className="setup-step-n">{n}</span><span className="setup-step-label">{label}</span>
            </li>
          );
        })}
      </ol>

      {phase === 'lead' && lead ? lead({
        busy,
        busyShown,
        action,
        failed: error,
        ask,
        next: () => setPhase('open'),
      }) : null}

      {phase === 'open' ? (
        <section className="setup-open">
          <div className="setup-open-copy">
            {openLead?.(pickerDown)}
            <Button
              tone="primary"
              onClick={() => void runOpen({ kind: 'pick' })}
              disabled={busy}
              pending={busyShown && action === 'pick'}
                  failed={error}
              pendingLabel="Opening..."
            >
              Open a workbook
            </Button>
            <Button
              aria-expanded={recoveryOpen}
              onClick={() => setRecoveryOpen((open) => !open)}
              disabled={busy}
            >
              Upload a file instead
            </Button>
            {recoveryOpen && (
              <div className="setup-choose">
                <div className="setup-actions setup-file">
                  <div className="setup-field">
                    <span>Workbook file</span>
                    <input
                      ref={fileInput}
                      className="sr-only"
                      type="file"
                      aria-label="Workbook file"
                      accept=".xlsx,.xlsm,.csv,.json"
                      onChange={(event) => setFileToUpload(event.target.files?.[0] ?? null)}
                      disabled={busy}
                    />
                    <span className="setup-file-pick">
                      <Button onClick={() => fileInput.current?.click()} disabled={busy}>Choose workbook file</Button>
                      <span className="setup-file-name">{fileToUpload?.name || 'No file chosen'}</span>
                    </span>
                  </div>
                  <Button
                    onClick={() => {
                      const file = fileToUpload;
                      if (file) void runOpen({ kind: 'upload', file });
                    }}
                    disabled={busy || fileToUpload === null}
                    pending={busyShown && action === 'upload'}
                  failed={error}
                    pendingLabel="Uploading..."
                  >
                    Upload this file
                  </Button>
                </div>
              </div>
            )}
          </div>
          {openTrail}
        </section>
      ) : null}

      {phase === 'choose' && preview ? (
        <section className="setup-choose">
          {chooseLead?.({
            busy, busyShown, action, failed: error, ready, preview, choice,
            probeSheet: requests.probeSheet ? runProbeSheet : undefined,
            toConfirm: () => setPhase('confirm'), adopt, ask, try: tryRequest,
          })}
          <div className="setup-toolbar">
            <div className="seg" role="radiogroup" aria-label="A click on a column header assigns">
              <span className="seg-label">Header click sets</span>
              <button type="button" role="radio" aria-checked={role === 'value'} className="seg-btn" onClick={() => setRole('value')}>Value column</button>
              <button type="button" role="radio" aria-checked={role === 'label'} className="seg-btn" onClick={() => setRole('label')}>Row label</button>
            </div>
            <p className="setup-assignment">
              <span className="pick-chip is-value"><span className="pick-k">VALUE</span>{valueColumn || 'not chosen'}</span>
              <span className="pick-chip is-label"><span className="pick-k">LABEL</span>{labelColumn || 'not chosen'}</span>
            </p>
          </div>
          <RowSelectGrid
            preview={preview}
            selected={picked}
            onSelectedChange={chooseRows}
            onAssignHeader={assign}
            valueColumn={valueColumn}
            labelColumn={labelColumn}
          />
          {chooseFooter({
            busy,
            busyShown,
            action,
            failed: error,
            ready,
            preview,
            choice,
            toConfirm: () => setPhase('confirm'),
            adopt,
            ask,
            try: tryRequest,
          })}
        </section>
      ) : null}

      {phase === 'confirm' ? (
        <section className="setup-name">
          {confirmBody({
            busy,
            busyShown,
            action,
            failed: error,
            columns: choice,
            outside: outside ? (
              <div className="setup-proposal" role="status">
                <p className="setup-reason">
                  That file lives outside the workspace folder. Accept it
                  once and this {outsideNoun} can read it.
                </p>
                <div className="setup-actions">
                  <Button
                    tone="primary"
                    onClick={() => void runAcceptOutside()}
                    disabled={busy}
                    pending={busyShown && action === 'accept'}
                  failed={error}
                    pendingLabel="Accepting..."
                  >
                    Use it anyway
                  </Button>
                </div>
              </div>
            ) : null,
            save: () => void runConfirm(),
          })}
          {/* A refused confirm (stale rows, bad tracking) is not a dead
            * end: the whole selection lives in the walk, so back returns
            * to the choose step with the preview, columns and picks
            * intact (spec 014: every failure has a way forward). */}
          <Button
            tone="secondary"
            className="setup-back"
            onClick={() => setPhase('choose')}
            disabled={busy}
          >
            Back to the columns
          </Button>
        </section>
      ) : null}
    </ModalSheet>
  );
}
