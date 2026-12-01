// The wizard walk as a modal on the current marketplace surface (spec
// 035 tickets 12-14). The walk used to be a family of server-rendered
// pages the manager left the site for; it now runs in the desk's modal
// shell, one question at a time, then the preview, then the added
// screen. The sheet drives the existing wizard routes as a JSON client:
// POST /wizard/<id>/answer reads the session document straight back,
// POST /wizard/<id>/approve keeps its install document, and the
// server-rendered pages stay untouched as the no-JS path. The requests
// arrive as an adapter, so the walk never knows the transport (the
// InstanceWalk pattern).
import { useEffect, useRef, useState } from 'react';
import Button from '../components/Button';
import ModalSheet from '../components/ModalSheet';
import { announce } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import { postJson } from '../api';
import type { UndoAnswer } from '../undo';
import { ConsentSheet } from './ConsentSheet';
import { permissionScopes } from './permissions';

/** One multiple-choice step of the walk, as the session document carries it. */
export interface WizardQuestion {
  id?: string;
  question?: string;
  options?: string[];
  default?: string;
  custom_refusal?: string;
  custom_typed?: string;
}

/** The session document: the whole walk state in one object. */
export interface WizardSessionDoc {
  id?: string;
  state?: string;
  description?: string;
  questions?: WizardQuestion[];
  answers?: Record<string, string>;
  reasons?: Record<string, string>;
  autofilled?: boolean;
  draft?: Record<string, unknown> | null;
  ui_schema?: WizardUiSchema | null;
  sample_rows?: Array<Record<string, unknown>>;
  installed?: { id?: string; version?: string; pilot?: boolean } | null;
  approval?: WizardSummary | null;
  featureRequest?: { reason?: string } | null;
  // The ledger's answer for the install the approve step confirms.
  undo?: { install: UndoAnswer };
}

export interface WizardUiSchema {
  title?: string;
  elements?: Array<Record<string, unknown>>;
  columns?: string[];
  fields?: string[];
}

export interface WizardSummary {
  does?: string;
  reads?: string[];
  never?: string[];
  remove?: string;
}

/** The approve endpoint's install document. */
export interface WizardApproveDoc {
  status?: string;
  pilot?: boolean;
  summary?: WizardSummary;
  install?: { id?: string; version?: string; pilot?: boolean };
  undo?: { install: UndoAnswer };
}

/** The requests the walk drives, one adapter per transport. */
export interface WizardWalkRequests {
  answer: (body: Record<string, unknown>) => Promise<WizardSessionDoc>;
  approve: () => Promise<WizardApproveDoc>;
}

const STEPS = ['Questions', 'Preview', 'Added'] as const;

const FIELD_PROMPTS: Record<string, string> = {
  source: 'What it watches',
  detail: 'What it reads',
  show: 'What it shows',
  look: 'How it looks',
  update: 'When it updates',
};

const FIELD_ORDER = ['source', 'detail', 'show', 'look', 'update'];

// The questions whose composer can legally honor a typed answer; the
// same closed set the server pages use.
const CUSTOM_FIELDS = new Set(['detail', 'update']);

const WEB_URL_HINT = 'https://example.com/data.json';

const REACHABLE = 'The walk could not reach the desk. Close the sheet and try again.';

/**
 * The first question the session has not answered, with its index.
 *
 * The walk asks one question at a time; a question with no id cannot be
 * recorded, so it counts as open. A document whose questions are all
 * answered has nothing to ask.
 */
export function openQuestion(doc: WizardSessionDoc): { index: number; question: WizardQuestion } | null {
  const questions = Array.isArray(doc.questions) ? doc.questions : [];
  const answers = (doc.answers && typeof doc.answers === 'object') ? doc.answers : {};
  for (let index = 0; index < questions.length; index += 1) {
    const question = questions[index];
    if (!question || typeof question !== 'object') continue;
    const field = typeof question.id === 'string' ? question.id : '';
    if (!field || !(field in answers)) return { index, question };
  }
  return null;
}

/**
 * The preview lines of a declarative schema, mirroring the server's
 * preview_lines so the modal renders exactly what the no-JS page does:
 * the title, then text and metric elements, then one line per sample row
 * (column shape) or one line per field of the first row (field shape).
 */
export function previewLines(uiSchema: WizardUiSchema | null | undefined,
                             sampleRows: Array<Record<string, unknown>> | null | undefined): string[] {
  const lines: string[] = [];
  const schema = (uiSchema && typeof uiSchema === 'object') ? uiSchema : {};
  const rows = (Array.isArray(sampleRows) ? sampleRows : [])
    .filter((row) => row !== null && typeof row === 'object') as Array<Record<string, unknown>>;
  const title = typeof schema.title === 'string' ? schema.title.trim() : '';
  if (title) lines.push(title);
  const firstRow = rows.length > 0 ? rows[0] : undefined;
  if (Array.isArray(schema.elements)) {
    for (const element of schema.elements) {
      if (!element || typeof element !== 'object') continue;
      if (element.type === 'text' && typeof element.text === 'string' && element.text.trim()) {
        lines.push(element.text.trim());
      } else if (element.type === 'metric') {
        const binding = typeof element.binding === 'string' && element.binding
          ? element.binding : 'value';
        lines.push(`${binding}: ${firstValue(rows) || 'sample value'}`);
      }
    }
  }
  const columns = strings(schema.columns);
  const fields = strings(schema.fields);
  if (columns.length > 0) {
    for (const row of rows) {
      lines.push(columns.map((name) => String(row[name] ?? '')).join(' | '));
    }
    return lines;
  }
  if (fields.length > 0 && firstRow) {
    for (const name of fields) lines.push(`${name}: ${firstRow[name] ?? ''}`);
  }
  return lines;
}

/** The string items of an unknown value, or nothing. */
function strings(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

/** The first non-empty cell value in the sample rows, as display text. */
function firstValue(rows: Array<Record<string, unknown>>): string {
  for (const row of rows) {
    for (const value of Object.values(row)) {
      if (value !== '' && value !== null && value !== undefined) return String(value);
    }
  }
  return '';
}

/** The real adapter: the wizard routes over the session cookie. */
function realRequests(sessionId: string): WizardWalkRequests {
  return {
    async answer(body) {
      const res = await postJson(`/wizard/${sessionId}/answer`, body);
      if (!res.ok) throw new Error('the answer did not land');
      return res.data as WizardSessionDoc;
    },
    async approve() {
      const res = await postJson(`/wizard/${sessionId}/approve`);
      if (!res.ok) throw new Error('the widget was not added');
      return res.data as WizardApproveDoc;
    },
  };
}

export interface WizardWalkSheetProps {
  sessionId: string;
  /** The document the caller holds (the start answer); a fresh one is
   *  fetched once on open, because a held snapshot can be stale. */
  session?: WizardSessionDoc | null;
  onClose: () => void;
  /** Runs when the walk ends on the added screen and the sheet closes. */
  onAdded?: () => void;
  requests?: WizardWalkRequests;
}

/**
 * The wizard walk inside the desk's modal shell.
 *
 * Steps questions, preview, added, driven by the session document. The
 * walk is a sequence, not a wall: one question at a time, the answers so
 * far above it with their reasons, and a refusal rendered beside the
 * typed input it corrects. Nothing here navigates the document.
 */
export default function WizardWalkSheet({
  sessionId, session, onClose, onAdded, requests,
}: WizardWalkSheetProps) {
  const [doc, setDoc] = useState<WizardSessionDoc | null>(session ?? null);
  const [installed, setInstalled] = useState<WizardApproveDoc | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [reviewing, setReviewing] = useState(false);
  // The shared 100 ms gate, so a fast request never flashes a busy label.
  const busyShown = useBusy(busy, 100, { quiet: true });
  const adapted = useRef(requests ?? realRequests(sessionId));
  const bootstrapped = useRef(false);

  // One fresh document on open: the held snapshot can be stale (the
  // walk may have moved on since start). A question-state session is
  // safe to nudge; later states are trusted as they stand. The open
  // question and the typed text re-derive from every new document, so a
  // refused answer echoes back exactly what the server kept.
  useEffect(() => {
    if (bootstrapped.current) return;
    bootstrapped.current = true;
    const standing = session ?? null;
    if (standing && standing.state !== 'questions' && standing.state !== 'describing') return;
    setBusy(true);
    adapted.current.answer({})
      .then((fresh) => {
        if (fresh && typeof fresh === 'object') setDoc(fresh);
        else setError(REACHABLE);
      })
      .catch(() => setError(REACHABLE))
      .finally(() => setBusy(false));
  }, [session]);

  const open = doc ? openQuestion(doc) : null;
  const openIndex = open?.index ?? -1;
  const currentQuestion = open?.question ?? null;
  const [choice, setChoice] = useState('');
  const [typed, setTyped] = useState('');
  useEffect(() => {
    if (!doc || openIndex < 0) {
      setChoice('');
      setTyped('');
      return;
    }
    const question = doc.questions?.[openIndex];
    setChoice(typeof question?.default === 'string' ? question.default : '');
    setTyped(typeof question?.custom_typed === 'string' ? question.custom_typed : '');
  }, [doc, openIndex]);

  /** Post one answer and take the returned document as the walk's state. */
  async function runAnswer(body: Record<string, unknown>) {
    setBusy(true);
    setError('');
    try {
      const fresh = await adapted.current.answer(body);
      setDoc(fresh);
    } catch {
      setError(REACHABLE);
    }
    setBusy(false);
  }

  /** Next: the one open question's answer, typed custom field first. */
  function onNext(event: React.FormEvent) {
    event.preventDefault();
    if (!open || busy) return;
    const body: Record<string, unknown> = { question: open.index };
    const typedValue = typed.trim();
    if (currentQuestion && CUSTOM_FIELDS.has(currentQuestion.id ?? '') && typedValue) {
      body.answer_custom = typedValue;
    } else {
      body.answer = choice;
    }
    void runAnswer(body);
  }

  /** The one consolidated approval: install, then show the added screen. */
  async function runApprove() {
    setBusy(true);
    setError('');
    try {
      const result = await adapted.current.approve();
      setInstalled(result);
      setReviewing(false);
      const answer = (result.undo ?? doc?.undo)?.install.sentence;
      announce(answer
        ? `The widget was added and is on your dashboard now. ${answer}`
        : 'The widget was added and is on your dashboard now.');
    } catch {
      setError('The widget was not added. Close the sheet and try again.');
    }
    setBusy(false);
  }

  const state = doc?.state ?? 'questions';
  const added = installed !== null || state === 'approved';
  const step = added ? 3 : state === 'preview' ? 2 : 1;
  const questions = doc?.questions ?? [];
  const answers = doc?.answers ?? {};
  const reasons = doc?.reasons ?? {};
  const refusal = typeof currentQuestion?.custom_refusal === 'string'
    ? currentQuestion.custom_refusal.trim() : '';
  const options = Array.isArray(currentQuestion?.options) ? currentQuestion.options : [];
  const custom = Boolean(currentQuestion && CUSTOM_FIELDS.has(currentQuestion.id ?? ''));
  const summary = (added ? (installed?.summary ?? doc?.approval) : doc?.approval) ?? {};
  const install = added
    ? (installed?.install ?? (doc?.installed as WizardApproveDoc['install'] | null | undefined)) ?? null
    : null;

  /** Closing on the added screen ends the whole describe flow. */
  function close() {
    if (added) onAdded?.();
    else onClose();
  }

  const draft = doc?.draft && typeof doc.draft === 'object' ? doc.draft : {};
  const config = draft.config && typeof draft.config === 'object'
    ? draft.config as Record<string, unknown> : null;
  const workbookSetup = Array.isArray(config?.kinds) && config.kinds.includes('workbook');
  const displayName = typeof draft.name === 'string' && draft.name.trim()
    ? draft.name.trim()
    : typeof doc?.ui_schema?.title === 'string' && doc.ui_schema.title.trim()
      ? doc.ui_schema.title.trim() : 'this plugin';

  if (reviewing) {
    return (
      <ConsentSheet
        open
        title={`Review permissions and add ${displayName}`}
        intro={`Adding ${displayName} lets it use the scopes below. Nothing is installed until you approve it here.`}
        scopes={permissionScopes(draft)}
        canNever={Array.isArray(summary.never) ? summary.never : []}
        undo={doc?.undo?.install ?? null}
        confirmLabel="Add widget"
        pendingLabel="Adding..."
        busy={busy}
        error={error}
        onCancel={() => { if (!busy) setReviewing(false); }}
        onConfirm={() => void runApprove()}
      />
    );
  }

  return (
    <ModalSheet open title="The walk" onClose={close} busy={busy} error={error}>
      <ol className="setup-steps">
        {STEPS.map((label, index) => {
          const n = index + 1;
          const current = n === step;
          const stateClass = current ? 'is-current' : n < step ? 'is-done' : '';
          return (
            <li key={label} className={stateClass} aria-current={current ? 'step' : undefined}>
              <span className="setup-step-n">{n}</span><span className="setup-step-label">{label}</span>
            </li>
          );
        })}
      </ol>

      {state === 'escalated' ? (
        <section className="mkt-walk">
          <p className="mkt-walk-ask">Not buildable yet</p>
          <p className="mkt-walk-refusal" role="alert">
            {doc?.featureRequest?.reason || 'The wizard cannot build this safely.'}
          </p>
          <p className="mkt-fill-note">
            Your words went to the technical owner as a feature request, unchanged.
          </p>
          <div className="mkt-fill-actions">
            <Button tone="primary" onClick={onClose}>Close</Button>
          </div>
        </section>
      ) : state === 'preview' && !added ? (
        <section className="mkt-walk">
          <p className="mkt-fill-note" role="status">
            This is what you would see every morning. Nothing is added until you
            approve it.
          </p>
          <div className="mkt-walk-widget" aria-label="Dry-run preview">
            {previewLines(doc?.ui_schema, doc?.sample_rows).map((line, index) => (
              <div className="mkt-walk-line" key={index}>{line}</div>
            ))}
          </div>
          {workbookSetup && (
            <p className="mkt-fill-note">
              Workbook setup is still required: choose the file, the value column, and the label column there.
              To group by region, choose Region as the label column. Movement compares the current reading with the previous one.
            </p>
          )}
          <SummaryBlock summary={summary} />
          <div className="mkt-fill-actions">
            <Button tone="primary" onClick={() => setReviewing(true)} disabled={busy}>
              Review and add widget
            </Button>
          </div>
        </section>
      ) : added ? (
        <section className="mkt-walk">
          <p className="mkt-fill-note" role="status">
            The widget is added and on your dashboard now.
          </p>
          {install?.id ? (
            <p className="mkt-walk-install">
              <span className="mkt-walk-mono">{install.id}</span>
              {install.version ? <span className="mkt-walk-mono">{install.version}</span> : null}
              <span className="mkt-walk-pilot">Pilot</span>
            </p>
          ) : null}
          <p className="mkt-fill-note">
            It runs in pilot mode. Remove it from the Plugins surface whenever you want.
          </p>
          <SummaryBlock summary={summary} />
          <div className="mkt-fill-actions">
            <Button tone="primary" onClick={() => (onAdded ? onAdded() : onClose())}>Close</Button>
          </div>
        </section>
      ) : (
        <section className="mkt-walk">
          {FIELD_ORDER.filter((key) => answers[key]).map((key) => (
            <div className="mkt-fill-row mkt-fill-done" key={key}>
              <span className="mkt-fill-prompt">{FIELD_PROMPTS[key]}</span>
              <span className="mkt-fill-label">{answers[key]}</span>
              {reasons[key] ? <p className="mkt-fill-why">{reasons[key]}</p> : null}
            </div>
          ))}
          {open && currentQuestion ? (
            <form className="mkt-walk-question" onSubmit={onNext}>
              <p className="mkt-walk-step">Question {open.index + 1} of {questions.length}</p>
              <p className="mkt-walk-ask">{currentQuestion.question}</p>
              {options.length > 0 ? (
                <div className="mkt-walk-choices" role="radiogroup"
                     aria-label={currentQuestion.question}>
                  {options.map((option) => (
                    <label className="mkt-walk-choice" key={option}>
                      <input type="radio" name="answer" value={option}
                             checked={choice === option}
                             onChange={() => setChoice(option)} />
                      {option}
                    </label>
                  ))}
                </div>
              ) : null}
              {custom && options.length > 0 ? (
                <label className="mkt-walk-choice">
                  <input type="text" className="mkt-walk-input"
                         aria-label={`Something else: ${currentQuestion.question}`}
                         placeholder="Something else" value={typed}
                         aria-invalid={refusal ? true : undefined}
                         onChange={(event) => setTyped(event.target.value)} />
                  Something else
                </label>
              ) : null}
              {custom && options.length === 0 ? (
                <input type="text" className="mkt-walk-input"
                       aria-label={currentQuestion.question}
                       placeholder={WEB_URL_HINT} value={typed}
                       aria-invalid={refusal ? true : undefined}
                       onChange={(event) => setTyped(event.target.value)} />
              ) : null}
              {!custom && options.length === 0 ? (
                <input type="text" className="mkt-walk-input"
                       aria-label={currentQuestion.question} value={typed}
                       onChange={(event) => setTyped(event.target.value)} />
              ) : null}
              {refusal ? (
                <p className="mkt-walk-refusal" role="alert">{refusal}</p>
              ) : null}
              <div className="mkt-fill-actions">
                <Button tone="primary" type="submit" disabled={busy}
                        pending={busyShown} failed={error} pendingLabel="Working...">
                  Next
                </Button>
              </div>
            </form>
          ) : (
            <p className="mkt-fill-note" role="status">
              {busy ? 'Reading your answers…' : 'Nothing is left to ask.'}
            </p>
          )}
        </section>
      )}
    </ModalSheet>
  );
}

/** The consolidated approval block: does, reads, never, remove. */
function SummaryBlock({ summary }: { summary: WizardSummary }) {
  const reads = Array.isArray(summary.reads) ? summary.reads : [];
  const never = Array.isArray(summary.never) ? summary.never : [];
  return (
    <div className="mkt-walk-summary">
      <h3>What it does</h3>
      <p>{summary.does}</p>
      <h3>What it reads</h3>
      {reads.length > 0
        ? <p>{reads.join(', ')}</p>
        : <p>No files.</p>}
      <h3>What it can never do</h3>
      {never.map((line) => <p key={line}>{line}</p>)}
      <h3>How to remove it</h3>
      <p>{summary.remove}</p>
    </div>
  );
}
