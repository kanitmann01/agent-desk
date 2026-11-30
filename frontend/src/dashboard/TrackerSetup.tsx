// The tracker setup sheet: the shared instance walk (open a workbook,
// choose columns and rows, confirm) with the tracker's own slots: the
// chart skeleton, the time/chart/aggregate controls, and the column
// readings the default model proposes as choices. The walk owns the
// guarded requests, the picker recovery and the outside-workspace
// acceptance; this file only adapts the dashboard's API envelope onto
// its answers.
import { useEffect, useRef, useState } from 'react';
import { getJson, postFile, postJson, type ApiResult } from '../api';
import Button from '../components/Button';
import InstanceWalk, {
  type ChooseCtx,
  type ConfirmCtx,
  type InstanceWalkRequests,
  type OpenWay,
  type WalkOpen,
  type WalkSave,
} from '../components/InstanceWalk';
import FaceSlot from '../face/FaceSlot';
import { useFaceActivity } from '../face/useFaceActivity';
import { useFaceWait } from '../face/useFaceWait';
import { ChartSketch } from './cells';

const STEPS = ['Open', 'Choose what to track', 'Confirm'] as const;

interface Preview {
  headers: string[];
  rows: string[][];
  sheet: string;
  sheets?: string[];
}

interface Proposal {
  labelColumn: string;
  valueColumn: string;
  aggregate: string;
  dateColumn?: string | null;
  chart?: string;
  rows?: number[];
  reason?: string;
  source?: string;
}

type ChartKind = 'line' | 'column' | 'area';

/** A chart name the sheet can store, or line when the value is anything else. */
function asChart(value: string | undefined): ChartKind {
  return value === 'column' || value === 'area' ? value : 'line';
}

/** The aggregate's word in a reading's label: "value by label, summed". */
const AGGREGATE_WORDS: Record<string, string> = {
  sum: 'summed',
  count: 'counted',
  latest: 'the latest',
  min: 'the lowest',
  max: 'the highest',
};

/** One proposal button's label: the pairing and the reading, in that order. */
function optionLabel(option: Proposal): string {
  const word = AGGREGATE_WORDS[option.aggregate || 'sum'] || 'summed';
  return `${option.valueColumn} by ${option.labelColumn}, ${word}`;
}

/** The skeleton's one line: the metric, the time column or each reading, and the chart. */
function sketchCaption(metric: string, time: string, chart: string): string {
  const shape = chart === 'column' ? 'columns' : chart === 'area' ? 'an area' : 'a line';
  const by = time ? `by ${time}` : 'each reading';
  return `${metric || 'The metric'}, ${by}, as ${shape}`;
}

/** One suggestion request per opened preview. */
function AskOnce({ run }: { run: () => void }) {
  const once = useRef(false);
  useEffect(() => {
    if (once.current) return;
    once.current = true;
    run();
  }, [run]);
  return null;
}

interface TrackerSetupProps {
  pluginId: string;
  instanceId: string;
  name: string;
  onDone: () => Promise<void>;
  onClose: () => void;
  onExpired: () => void;
}

/**
 * The three-step setup sheet: open a workbook, choose the columns and rows on a
 * preview grid, then name the instance.
 *
 * onDone runs once the server has saved the choice and before the sheet closes;
 * onClose dismisses it; onExpired hands a 401 back to the desk.
 */
export default function TrackerSetup({
  pluginId, instanceId, name, onDone, onClose, onExpired,
}: TrackerSetupProps) {
  const [instanceName, setInstanceName] = useState(name);
  const [unit, setUnit] = useState('');
  const [timeColumn, setTimeColumn] = useState('');
  const [chart, setChart] = useState<ChartKind>('line');
  const [aggregate, setAggregate] = useState('sum');
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const asked = useRef('');
  const [disclosure, setDisclosure] = useState('');
  const [suggested, setSuggested] = useState(false);
  const [suggesting, setSuggesting] = useState(true);
  // True only while the suggestion request itself runs: the initial
  // `suggesting` also covers the first choose render before AskOnce.
  const [suggestRunning, setSuggestRunning] = useState(false);
  const [suggestFailed, setSuggestFailed] = useState(false);
  const [noModel, setNoModel] = useState(false);

  // The dialog's own face (spec 029/030): thinking while the columns are
  // chosen, done when a proposal is ready. A failure and the no-model hint
  // are the walk's own (blocked with its cause; idle with the hint).
  useFaceWait('tracker-suggest', {
    active: suggestRunning,
    mood: 'thinking',
    label: 'Choosing the columns',
    scope: 'modal',
    quiet: true,
  });
  useFaceActivity({
    mood: 'done',
    scope: 'modal',
    label: 'A proposal is ready',
    active: proposals.length > 0,
  });

  const base = `/api/plugins/${encodeURIComponent(pluginId)}/instances/${encodeURIComponent(instanceId)}`;
  const pickUrl = `${base}/pick`;
  const suggestUrl = `${base}/suggest`;
  const confirmUrl = `${base}/confirm`;
  const outsideUrl = `${base}/outside`;
  const previewUrl = `${base}/preview`;
  // The file name is a path segment: the server drops the query string
  // before routing, so an encoded name is the only place it survives.
  const uploadUrl = `${base}/upload/`;

  /** The dashboard's envelope as the walk's open answer. */
  function openAnswer(res: ApiResult): WalkOpen {
    if (res.status === 200) {
      // A 200 without the preview envelope is a failure, not a crash:
      // the walk is told so and stays on the Open step with its retry.
      const next = (res.data as { preview?: Preview } | null)?.preview;
      if (!next || !Array.isArray(next.headers) || !Array.isArray(next.rows)) {
        return {
          ok: false,
          message: 'The file opened, but its preview did not arrive intact. Try opening it again.',
        };
      }
      return { ok: true, preview: next };
    }
    if (res.status === 401) { onExpired(); return { ok: false }; }
    if (res.status === 503 && (res.data as { error?: string }).error === 'config:picker-unavailable') {
      return {
        ok: false,
        message: (res.data as { message?: string }).message || 'The file dialog could not open on this computer.',
        pickerDown: true,
      };
    }
    return { ok: false, message: (res.data as { message?: string }).message || 'The file was not opened.' };
  }

  /** Read one declared sheet's grid from the already opened workbook. */
  async function probeSheet(sheet: string): Promise<WalkOpen> {
    try {
      const res = await getJson(previewUrl + `?sheet=${encodeURIComponent(sheet)}`);
      if (res.status === 401) { onExpired(); return { ok: false }; }
      const next = (res.data as { preview?: Preview } | null)?.preview;
      if (!res.ok || !next || !Array.isArray(next.headers) || !Array.isArray(next.rows)) {
        return {
          ok: false,
          message: (res.data as { message?: string } | null)?.message
            || (res.data as { error?: string } | null)?.error
            || 'The sheet could not be read. Try again.',
        };
      }
      return { ok: true, preview: next };
    } catch {
      return { ok: false, message: 'The dashboard could not reach its own server; the sheet was not read.' };
    }
  }

  /** One open request, caught like every call the desk makes. */
  async function open(way: OpenWay): Promise<WalkOpen> {
    try {
      if (way.kind === 'pick') return openAnswer(await postJson(pickUrl, { name }));
      return openAnswer(await postFile(uploadUrl + encodeURIComponent(way.file.name), way.file));
    } catch {
      return { ok: false, message: 'The dashboard could not reach its own server; the workbook was not opened.' };
    }
  }

  /** The confirm refusal as the walk's save answer. */
  function saveAnswer(res: ApiResult): WalkSave {
    if (res.status === 401) { onExpired(); return { ok: false }; }
    if ((res.data as { error?: string }).error === 'config:outside-workspace') {
      // The dead-end becomes a choice (T6 review): the walk offers the
      // acceptance the API supports, then retries this step.
      return { ok: false, outside: true };
    }
    return { ok: false, message: (res.data as { message?: string }).message || 'The choice was not saved.' };
  }

  const requests: InstanceWalkRequests = {
    open,
    probeSheet,
    confirm: async (choice) => {
      try {
        const res = await postJson(confirmUrl, {
          name: instanceName,
          suggested,
          headerRow: 1,
          tracking: {
            labelColumn: choice.labelColumn,
            valueColumn: choice.valueColumn,
            dateColumn: timeColumn || null,
            chart,
            aggregate,
            unit,
            rows: choice.picked.length ? choice.picked : null,
            good: 'up',
          },
        });
        if (res.ok) return { ok: true };
        return saveAnswer(res);
      } catch {
        return { ok: false, message: 'The dashboard could not reach its own server; the choice was not saved.' };
      }
    },
    acceptOutside: async () => {
      try {
        const res = await postJson(outsideUrl, {});
        if (res.ok) return { ok: true };
        return saveAnswer(res);
      } catch {
        return { ok: false, message: 'The dashboard could not reach its own server; the choice was not saved.' };
      }
    },
  };

  /**
   * Ask once for this preview. A refusal or a network failure is not
   * swallowed: the failure reaches the sheet's error slot and the failure
   * card, so the retry shows. No readings at all is the manual sheet, not
   * an error, and says the model is missing when the server says so.
   */
  async function suggest(ctx: ChooseCtx) {
    const token = ctx.preview.headers.join('\n');
    if (asked.current === token) {
      setSuggesting(false);
      return;
    }
    asked.current = token;
    setSuggesting(true);
    setSuggestRunning(true);
    setSuggestFailed(false);
    setNoModel(false);
    const answer = await ctx.ask(async () => {
      let res;
      try {
        res = await postJson(suggestUrl, {});
      } catch {
        return { ok: false, message: 'The dashboard could not reach its own server; nothing was suggested.' };
      }
      if (res.status === 401) { onExpired(); return { ok: false }; }
      const data = res.data as {
        proposals?: Proposal[] | null;
        proposal?: Proposal | null;
        disclosure?: string;
        available?: boolean;
        message?: string;
      } | null;
      if (!res.ok) {
        // The server's own refusal is the cause the face holds blocked
        // with; a body without a sentence still names an honest failure.
        return {
          ok: false,
          message: data?.message || 'The suggestion did not run.',
        };
      }
      // The list is the endpoint's shape; a single proposal (an older
      // server) is that same list of one.
      const readings = Array.isArray(data?.proposals)
        ? data.proposals.filter((entry): entry is Proposal => Boolean(entry))
        : (data?.proposal ? [data.proposal] : []);
      if (readings.length === 0) {
        if (data?.message) return { ok: false, message: data.message };
        if (data?.available !== true) setNoModel(true);
        return { ok: true };
      }
      setDisclosure(data?.disclosure || '');
      setProposals(readings.slice(0, 3));
      return { ok: true };
    });
    setSuggestFailed(answer === undefined || answer.ok === false);
    setSuggesting(false);
    setSuggestRunning(false);
  }

  /** Fill the controls from the chosen reading and move to the naming step. */
  function acceptSuggestion(ctx: ChooseCtx, next: Proposal) {
    setChart(asChart(next.chart));
    setTimeColumn(next.dateColumn || '');
    setAggregate(next.aggregate || 'sum');
    setProposals([]);
    setSuggested(true);
    ctx.adopt({
      labelColumn: next.labelColumn,
      valueColumn: next.valueColumn,
      picked: [],
    });
    ctx.toConfirm();
  }

  /** Drop the pending readings: a declined proposal or an edited control. */
  function clearSuggestion() {
    setProposals([]);
    setSuggested(false);
  }

  /** The naming step's body, from the choice the walk carries. */
  function confirmBody(ctx: ConfirmCtx) {
    return (
      <>
        <ChartSketch chart={chart} caption={sketchCaption(ctx.columns.valueColumn, timeColumn, chart)} />
        <p className="setup-summary mono">{ctx.columns.valueColumn} by {ctx.columns.labelColumn} · {ctx.columns.picked.length ? `${ctx.columns.picked.length} rows` : 'every row'}</p>
        <label className="setup-field">Name this tracker
          <input aria-label="Instance name" value={instanceName} onChange={(event) => setInstanceName(event.target.value)} />
        </label>
        <label className="setup-field">Unit
          <input aria-label="Unit" value={unit} onChange={(event) => setUnit(event.target.value)} placeholder="USD" />
        </label>
        {ctx.outside}
        <Button
          tone="primary"
          onClick={ctx.save}
          disabled={ctx.busy || !instanceName.trim()}
          pending={ctx.busyShown && ctx.action === 'confirm'}
          pendingLabel="Saving..."
          failed={ctx.failed}
        >
          Confirm
        </Button>
      </>
    );
  }

  return (
    <InstanceWalk
      title="Set up this tracker"
      onClose={onClose}
      requests={requests}
      onDone={() => { void (async () => { await onDone(); onClose(); })(); }}
      unreachable="The dashboard could not reach its own server; nothing was saved."
      steps={STEPS}
      stepNumber={{ open: 1, choose: 2, confirm: 3 }}
      outsideNoun="tracker"
      openLead={() => (
        <>
          <p>Open the workbook. Nothing is read until you confirm.</p>
          <dl className="setup-reads">
            <div><dt>Reads</dt><dd>A copy of the file, never the one you work in</dd></div>
            <div><dt>You pick</dt><dd>A metric, an optional time column, and a line, columns, or an area</dd></div>
            <div><dt>Shows</dt><dd>That chart, from the workbook when a time column is set</dd></div>
          </dl>
        </>
      )}
      openTrail={(
        <div className="setup-open-wire">
          <ChartSketch chart="line" caption="The metric, each reading, as a line" />
        </div>
      )}
      allowEmptyRows
      valueMustBeNumeric
      onChoiceChanged={() => {
        setProposals([]);
        setSuggested(false);
      }}
      chooseLead={(ctx) => (
        <>
          {ctx.probeSheet && (ctx.preview.sheets?.length ?? 0) > 1 ? (
            <label className="setup-field">Sheet
              <select
                aria-label="Sheet"
                value={ctx.preview.sheet || ''}
                disabled={ctx.busy}
                onChange={(event) => void ctx.probeSheet?.(event.target.value)}
              >
                {ctx.preview.sheets?.map((sheet) => <option key={sheet} value={sheet}>{sheet}</option>)}
              </select>
            </label>
          ) : null}
          {/* The working line leads the step, above the toolbar and the
            * grid, so it is visible while the headers are being scanned. */}
          {suggesting ? (
            <p className="setup-picking" role="status">
              <span className="setup-picking-dot" aria-hidden="true" />
              Choosing the columns
            </p>
          ) : null}
          <ChartSketch
            chart={proposals[0]?.chart || chart}
            caption={sketchCaption(
              proposals[0]?.valueColumn || ctx.choice.valueColumn,
              proposals[0] ? (proposals[0].dateColumn || '') : timeColumn,
              proposals[0]?.chart || chart,
            )}
          />
        </>
      )}
      chooseFooter={(ctx) => (
        <>
          <AskOnce run={() => void suggest(ctx)} />
          <div className="setup-suggest">
            <label className="setup-field">Time column
              <select aria-label="Time column" value={proposals[0] ? (proposals[0].dateColumn || '') : timeColumn} onChange={(event) => { setTimeColumn(event.target.value); clearSuggestion(); }}>
                <option value="">Each reading of the total</option>
                {ctx.preview.headers.map((header) => <option key={header} value={header}>{header}</option>)}
              </select>
            </label>
            <label className="setup-field">Chart
              <select aria-label="Chart" value={asChart(proposals[0]?.chart || chart)} onChange={(event) => { setChart(asChart(event.target.value)); clearSuggestion(); }}>
                <option value="line">Line</option>
                <option value="column">Columns</option>
                <option value="area">Area</option>
              </select>
            </label>
            <label className="setup-field">Aggregate
              <select aria-label="Aggregate" value={proposals[0]?.aggregate || aggregate} onChange={(event) => { setAggregate(event.target.value); clearSuggestion(); }}>
                <option value="sum">Sum</option>
                <option value="count">Count</option>
                <option value="latest">Latest</option>
                <option value="min">Min</option>
                <option value="max">Max</option>
              </select>
            </label>
          </div>
          {!suggesting ? (
            <>
          {suggestFailed ? (
            <div className="setup-proposal" role="alert">
              <p className="setup-reason">
                The suggestion did not run. Pick the columns yourself, or try it again.
              </p>
              <div className="setup-actions">
                <Button
                  tone="secondary"
                  onClick={() => {
                    asked.current = '';
                    void suggest(ctx);
                  }}
                >
                  Try the suggestion again
                </Button>
              </div>
            </div>
          ) : null}
          {noModel ? (
            <p className="setup-note">
              Add a model in <a href="/settings">Your AI</a> to fill this in next time.
            </p>
          ) : null}
          {proposals.length ? (
            <div className="setup-proposal" role="status">
              {disclosure ? <p className="setup-reason">{disclosure}</p> : null}
              {proposals[0]?.source === 'heuristic' ? (
                <p className="setup-note">Suggested on this machine.</p>
              ) : null}
              {/* Each reading is one choice: the pairing as the label,
                * its reason as the sub-line. Picking adopts it and
                * advances; declining puts them away right here. */}
              <div className="setup-choices">
                {proposals.map((option, index) => (
                  <button
                    type="button"
                    key={`${option.valueColumn}|${option.labelColumn}|${option.aggregate}|${index}`}
                    className="setup-choice"
                    onClick={() => acceptSuggestion(ctx, option)}
                  >
                    <span className="setup-choice-label">{optionLabel(option)}</span>
                    {option.reason ? <span className="setup-choice-reason">{option.reason}</span> : null}
                  </button>
                ))}
              </div>
              <div className="setup-actions">
                <Button tone="secondary" onClick={() => clearSuggestion()}>I'll choose the columns</Button>
              </div>
            </div>
          ) : null}
          {/* Continue stays reachable beside any proposal, so no reading
            * ever takes over the step's only way forward. */}
          {!ctx.ready ? (
            <p className="setup-note">
              {!ctx.choice.valueColumn && !ctx.choice.labelColumn
                ? 'Choose a column for Value and a column for Row label before continuing.'
                : !ctx.choice.valueColumn
                  ? 'Choose a column for Value before continuing.'
                  : 'Choose a column for Row label before continuing.'}
            </p>
          ) : null}
          <Button
            tone="primary"
            className="setup-continue"
            onClick={() => ctx.toConfirm()}
            disabled={ctx.busy || !ctx.ready}
          >
            Continue
          </Button>
            </>
          ) : null}
        </>
      )}
      confirmBody={confirmBody}
      face={<FaceSlot slot="modal" size="sm" />}
    />
  );
}
