// The desk as a bento. Two columns that always close: on the left the
// pipeline hero and the moves table, on the right the decisions and the
// digest, each column's last cell taking the leftover height. Under
// them one row of plugin cells, three across; a remainder of one runs
// the full width, a remainder of two splits the row. On a phone the
// columns dissolve and every cell stacks in priority order.
//
// While the Sample data switch is on, a cell with no real source shows
// the sample world (sampleDesk.ts) and says so once, in its header.
import { useEffect, useRef, useState, type ReactNode } from 'react';
import type { DashboardData, PluginCard, SalesStatus } from '../types';
import Button from '../components/Button';
import ModalSheet from '../components/ModalSheet';
import SalesMappingSheet from '../components/SalesMappingSheet';
import { getJson, postJson } from '../api';
import { PhaseLine } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import TrackerCard from './TrackerCard';
import PluginCardView from './PluginCardView';
import SkillsCard from './SkillsCard';
import SetupStrip from './SetupStrip';
import OutlookConnect from './OutlookConnect';
import WorkbookFallback from '../components/WorkbookFallback';
import { pluginKind, kindTag } from './pluginKind';
import { useWorkbookConnect } from './useWorkbookConnect';
import { workbookPhase } from './useWorkbookConnect';
import {
  MOVER_CAP,
  agentCheckedLine,
  decisionsEmptyText,
  deskActionLine,
  deskCheckAlert,
  formatAmount,
  formatSigned,
  moversFromDelta,
  netByStage,
  netPipeline,
  pipelineChangeSentence,
  recommendationRows,
  type Mover,
  type MoverKind,
} from './briefModel';
import {
  CellHead,
  DigestList,
  HealthMatrix,
  StageChart,
  TrackerFigure,
  WatchDiff,
  WireChart,
  WireState,
  clock,
  type HealthRow,
} from './cells';
import { SAMPLE_TRACKER, sampleDigest, sampleWatch } from './sampleDesk';

const WALKTHROUGH = '/walkthrough/calendar';
const SAMPLE_FILE = /(^|[\\/])sample[\\/]sample-[^\\/]+$/;
// The one sentence the Page watch placeholder uses when this desk cannot
// read the web: the bare line above it no longer invites a page.
const NO_WEB_WATCH_NOTE = 'This desk cannot read web pages yet, so no page can be watched.';

interface BriefProps {
  data: DashboardData;
  onRefetch: () => Promise<void>;
  onExpired: () => void;
  /** True when the Get started strip was hidden for this sitting. */
  setupDismissed?: boolean;
  /** Hide the Get started strip for this sitting. */
  onDismissSetup?: () => void;
  /** The saved ask whose run is in flight, so its row shows the wait. */
  skillBusyId?: number | null;
  /** Run a saved ask into the shared answer area. */
  onRunSkill?: (id: number) => void;
}

/** True when this plugin card is the workbook tracker, including its ~variant. */
function isTracker(card: PluginCard): boolean {
  return card.id === 'excel-report' || card.id.startsWith('excel-report~');
}

/**
 * The structural reason a plugin card's source gave for producing no reading.
 *
 * The runner's code (for example "no-transport") is a machine value, so the
 * client never matches the English sentence beside it.
 */
function sourceReason(card: PluginCard): string {
  const payload = card.payload as { source?: { reason?: unknown } } | null | undefined;
  return typeof payload?.source?.reason === 'string' ? payload.source.reason : '';
}

/**
 * True when this card cannot run on this desk, so it gets no home-screen tile.
 *
 * Only the source's own "no-transport" code says so. The server drops such a
 * card before it is sent (dashboard_plugin_cards); this is the safety net
 * behind that filter, so it fails open: a card with no payload for any other
 * reason (a tracker whose workbook moved) still gets its tile and its Set up.
 * A tracker reads a workbook, never the web, and is never hidden here.
 */
function cannotRunHere(card: PluginCard): boolean {
  if (isTracker(card)) return false;
  return card.freshness === 'attention' && sourceReason(card) === 'no-transport';
}

/** A clock time for an epoch-seconds stamp, or a hyphen when it is absent. */
function fromEpoch(ts: number | null | undefined): string {
  if (ts == null || !Number.isFinite(ts)) return '-';
  return clock(new Date(ts * 1000));
}

/**
 * A clock time for an ISO timestamp, or a hyphen when it is missing or unreadable.
 */
function fromIso(value: string | null | undefined): string {
  if (!value) return '-';
  const at = new Date(value);
  return Number.isNaN(at.getTime()) ? '-' : clock(at);
}

// The sentence a non-live state falls back to when the payload names the state
// but carries no cause. The payload's own cause wins; this only keeps a state
// from ever rendering as a bare figure (ticket 03).
const NON_LIVE_CAUSE: Record<string, string> = {
  stale: 'No newer reading has arrived, so this is the last good one.',
  locked: "Can't refresh: the workbook is open in Excel right now.",
  unreadable: 'The workbook could not be read.',
  'needs-confirming': 'The saved column mapping no longer matches this workbook.',
  coarse: 'A declared fallback supplied this figure, not the workbook.',
  attention: 'The workbook read did not finish.',
  not_configured: 'No sales workbook is connected yet.',
};

/**
 * The plain why and the last good read for the pipeline tile.
 *
 * A live read says when it was read; every other state says what is wrong and
 * when the figure was last true, so the tile never shows a number it cannot
 * stand behind without saying so (ticket 03).
 */
function salesNote(status: SalesStatus | null | undefined, sampleRead: boolean): {
  cause: string;
  at: number | null;
  live: boolean;
} | null {
  if (!status) return null;
  const at = status.last_ok_ts ?? null;
  const live = status.state === 'healthy' || status.state === 'first';
  const cause = (status.cause || '').trim();
  if (sampleRead) {
    return { cause: 'This is the sample workbook, not your own.', at, live };
  }
  if (live) return { cause: '', at, live };
  return {
    cause: cause || NON_LIVE_CAUSE[status.state] || 'The workbook read did not finish.',
    at,
    live,
  };
}

/** One deal's projected workbook row before and after the compared snapshots. */
function MoveDetail({ mover, status, onClose }: {
  mover: Mover;
  status: SalesStatus;
  onClose: () => void;
}) {
  const fields = ['Deal', 'Region', 'Stage', 'Amount', 'Close date'];
  /** One projected field as display text, with amounts grouped. */
  const value = (row: unknown[] | null, index: number) => {
    if (!row) return 'Not present';
    const cell = row[index] ?? '';
    return index === 3 && typeof cell === 'number' ? formatAmount(cell) : String(cell);
  };
  /** One snapshot timestamp, or the honest reason it is absent. */
  const stamp = (at: number | null | undefined, label: string, missing: string) => at == null ? (
    <p>{label}: {missing}.</p>
  ) : (
    <p>{label}: <time dateTime={new Date(at * 1000).toISOString()}>{clock(new Date(at * 1000))}</time></p>
  );
  return (
    <ModalSheet open title={mover.deal} onClose={onClose}>
      <div className="move-detail">
        <p className="sales-mapping-lead">This deal's workbook values on each side of the comparison.</p>
        {stamp(status.reference_ts, 'Previous snapshot', 'no previous snapshot')}
        {stamp(status.last_ok_ts, 'Workbook snapshot', 'not read yet')}
        <table className="matrix">
          <thead><tr><th scope="col">Field</th><th scope="col">Before</th><th scope="col">After</th></tr></thead>
          <tbody>
            {fields.map((field, index) => (
              <tr key={field}>
                <th scope="row">{field}</th>
                <td>{value(mover.before, index)}</td>
                <td>{value(mover.after, index)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </ModalSheet>
  );
}

interface Lower {
  key: string;
  kind: string;
  node: ReactNode;
  // A cell whose content needs the whole row (the health matrix, a tracker
  // figure) takes 12 columns; the rest pair up.
  wide?: boolean;
}

/** Grid spans for the paired cells: pairs of 6, an odd last card full width. */
function lowerSpans(count: number): number[] {
  return Array.from({ length: count }, (_, index) =>
    (count % 2 === 1 && index === count - 1 ? 12 : 6));
}

/**
 * The dashboard's bento brief: the Get started strip while a step is open,
 * then the pipeline hero, the moves table, decisions, the digest and the
 * plugin cells.
 *
  * A cell with no real source shows the sample world while the Sample data switch is
  * on. onRefetch reloads the dashboard once a source answers; onExpired hands a 401
  * back to the caller.
 */
interface LearnedLine {
  id: string;
  text: string;
  ts?: number;
}

/**
 * The three newest learned lines, each with Forget and a See all link to the
 * Settings memory card. Fetch and remove follow that card's own routes; with
 * nothing learned this renders nothing.
 */
function LearnedStrip() {
  const [lines, setLines] = useState<LearnedLine[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let live = true;
    getJson('/api/profile/learned').then((result) => {
      if (!live || !result.ok) return;
      const entries = (result.data as { entries?: LearnedLine[] }).entries ?? [];
      setLines([...entries].sort((a, b) => (b.ts ?? 0) - (a.ts ?? 0)).slice(0, 3));
    }).catch(() => {});
    return () => { live = false; };
  }, []);

  /** Remove one learned line through the existing route and drop it in place. */
  async function forget(id: string) {
    setError('');
    try {
      const result = await postJson('/api/profile/learned/remove', { id });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The line is still here. Try again.');
        return;
      }
      setLines((current) => current.filter((line) => line.id !== id));
    } catch {
      setError('The desk could not be reached just now. The line is still here; try again.');
    }
  }

  if (lines.length === 0) return null;
  return (
    <div className="learned-strip">
      <ul>
        {lines.map((line) => (
          <li key={line.id}>
            <span>{line.text}</span>{' '}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => void forget(line.id)}>Forget</button>
          </li>
        ))}
      </ul>
      {error ? <p className="empty">{error}</p> : null}
      <a href="/settings#memory-settings">See all</a>
    </div>
  );
}

/**
 * The composed morning Brief: the pipeline hero and moves table, the
 * decisions and digest cells, the plugin cells and the desk-health foot, from
 * the payload's saved card layout.
 */
export default function Brief({
  data, onRefetch, onExpired, setupDismissed = false, onDismissSetup,
  skillBusyId = null, onRunSkill = () => {},
}: BriefProps) {
  const [movesOpen, setMovesOpen] = useState(false);
  const [selectedStage, setSelectedStage] = useState<string | null>(null);
  const [moveKind, setMoveKind] = useState<MoverKind | 'all'>('all');
  const [selectedMover, setSelectedMover] = useState<Mover | null>(null);
  const [retestBusy, setRetestBusy] = useState(false);
  const [retestNote, setRetestNote] = useState('');
  const [now] = useState(() => new Date());
  // The workbook connect walk lives here because the strip's workbook step
  // and the sales tiles' Connect and Change controls share it: one walk for
  // the surface, never a second one per tile.
  const workbook = useWorkbookConnect(onExpired, onRefetch);
  // Nothing shows under 100 ms; the control that started the walk says so
  // on itself, and a phase line names the step (the strip's pattern).
  const pickShown = useBusy(workbook.busy && workbook.busyKind === 'pick', 100, { quiet: true });
  // The tile whose control started the walk hosts its feedback (the phase
  // line and the note) while it runs.
  const [connectFrom, setConnectFrom] = useState<'pipeline' | 'moves' | null>(null);
  // The mapping sheet (035-6): the configured Pipeline head's Change data
  // control opens it, over the watch's bounded grid preview.
  const [mappingOpen, setMappingOpen] = useState(false);
  // The hero retest owns the face itself: there is no phase line beside
  // this control, so its reading claim must not be quiet (unlike the
  // cards' gates, whose phase lines carry the face).
  const retestShown = useBusy(retestBusy, 100, {
    mood: 'reading',
    label: 'Refreshing from the workbook',
    failed: retestNote,
  });

  const sample = Boolean(data.sample);
  const sales = data.sales;
  const status = sales.status;
  const configured = sales.mode === 'live' && Boolean(status?.configured);
  const salesIsSample = configured && SAMPLE_FILE.test(status?.path ?? '');
  const note = salesNote(status, salesIsSample);
  // A stale read keeps its last good delta on the wire; showing it as the
  // current pipeline move presents old numbers as today's. The card
  // already says it is stale, so drop the delta until the next good read.
  const delta = status?.state === 'stale' ? null : (status?.delta ?? null);
  const firstBaseline = status?.state === 'first' && Boolean(delta);
  const movers = firstBaseline || !delta ? [] : moversFromDelta(delta);
  const net = firstBaseline ? 0 : delta ? netPipeline(delta) : 0;
  const stages = firstBaseline
    ? (status?.stages ?? []).map((entry) => ({ ...entry, net: 0 }))
    : netByStage(movers);
  const changedCount = movers.filter((mover) => mover.kind === 'changed').length;
  const addedCount = firstBaseline
    ? delta?.added.length ?? 0
    : movers.filter((mover) => mover.kind === 'added').length;
  const removedCount = firstBaseline
    ? delta?.removed.length ?? 0
    : movers.filter((mover) => mover.kind === 'removed').length;
  useEffect(() => {
    if (workbook.mappingRequested && configured) {
      setMappingOpen(true);
      workbook.acknowledgeMapping();
    }
  }, [workbook.mappingRequested, workbook.acknowledgeMapping, configured]);
  useEffect(() => {
    setSelectedStage(null);
    setMoveKind('all');
    setSelectedMover(null);
  }, [status?.path]);
  // The stored layout is the truth: a plugin card the layout does not
  // list is hidden, and the layout's order is the order the plugin cells
  // render in. The server resolves every installed plugin into the
  // layout, so a card is missing from this list only because it was
  // hidden earlier.
  const layoutOrder = new Map(data.layout.cards.map((card, index) => [card.key, index]));
  // The payload lists visible cards only; a builtin absent from it is one
  // the reader hid, so its cells do not render.

  /** The layout's custom title for a card key, or null for its default name. */
  const layoutTitleFor = (key: string): string | null =>
    data.layout.cards.find((card) => card.key === key)?.title ?? null;

  /** True when the payload's visible layout lists this card key. */
  const shows = (key: string) => layoutOrder.has(key);
  const salesShown = shows('sales');
  const commitmentsShown = shows('commitments');
  const skillsShown = shows('skills') && data.skills.length > 0;
  const columnCount = (salesShown ? 1 : 0) + (commitmentsShown ? 1 : 0);
  const pluginCards = data.plugins.cards
    .filter((card) => layoutOrder.has(card.id) && !cannotRunHere(card))
    .sort((a, b) => (layoutOrder.get(a.id) ?? 0) - (layoutOrder.get(b.id) ?? 0));
  // A structural no-transport reason from any card is the same desk fact
  // the deskNetwork flag names, so an older payload still gets the honest
  // Page watch placeholder instead of an Add link that cannot work.
  const noWebTransport = data.deskNetwork === false
    || data.plugins.cards.some((card) => sourceReason(card) === 'no-transport');
  const trackers = pluginCards.filter(isTracker);
  /** The status word of one dashboard source, or an empty string. */
  const sourceStatus = (id: string) => data.sources.items.find((item) => item.id === id)?.status ?? '';
  // research.enabled is the same payload decision the server-rendered
  // card follows; a disabled source is asked to be turned on, not asked.
  const researchEnabled = data.research.enabled;
  const researchNeedsAsk = researchEnabled && data.research.lastAnsweredTs == null;
  // The AI is the one thing every model call needs, so the first question
  // waits for it. The step itself lives in the Get started strip.
  const aiConnected = sourceStatus('research-endpoint') === 'connected';
  // The desk's own action, named when it is new to this sitting (spec
  // 023): the poll watch sees the payload's agent-activity stamp move,
  // and this line says what the desk did, in the desk's own voice. The
  // sitting ref folds every stamp it has seen, so the line stands from
  // the first new pass until a newer one, and the pass the page opened
  // with is never announced.
  const sitting = useRef<{ baseline: number | null; newest: number | null } | null>(null);
  const rawStamp = data.agentLoop?.lastRunTs;
  const stamp = typeof rawStamp === 'number' && Number.isFinite(rawStamp) ? rawStamp : null;
  if (sitting.current === null) {
    sitting.current = { baseline: stamp, newest: stamp };
  } else if (stamp !== null && (sitting.current.newest === null || stamp > sitting.current.newest)) {
    sitting.current = { baseline: sitting.current.baseline, newest: stamp };
  }
  const deskAction = sitting.current === null
    ? null
    : deskActionLine(sitting.current.baseline, sitting.current.newest);
  // The Get started strip leads with the setup steps the server reports;
  // it goes away once every step is done, or for this sitting.
  const setupSteps = data.setup?.steps ?? [];
  const setupOpen = setupSteps.some((step) => !step.done);
  const showSetup = setupOpen && !setupDismissed;

  /** Focus the command bar so the user can ask a first research question. */
  function askFirst() {
    document.querySelector<HTMLTextAreaElement>('.cmd-field')?.focus();
  }

  // ---- the sales tiles' workbook controls (spec 035-5) -----------------
  // The tiles keep their own way in only while the strip is out of the way
  // (the digest cell's rule): an unconfigured tile offers Connect a
  // workbook, the configured Pipeline head offers Change workbook. Both go
  // through the one walk above; the picker returns a path, registering it
  // re-points the watch, so change needs no new endpoint, and the
  // register's poll plus the reload after a success is the re-test.
  const workbookPhaseText = workbookPhase(workbook.busyKind);

  /** The tile's connect control: the server's picker first. */
  function workbookButton(origin: 'pipeline' | 'moves', label: string) {
    return (
      <Button
        tone="secondary"
        className="btn-sm"
        disabled={workbook.busy}
        pending={pickShown}
        pendingLabel="Opening..." quiet
        onClick={() => {
          setConnectFrom(origin);
          void workbook.pick(configured && origin === 'pipeline');
        }}
      >
        {label}
      </Button>
    );
  }

  /**
   * The shared walk's live feedback, rendered inside the tile whose control
   * started it: the phase line and the note.
   */
  function workbookWalk(origin: 'pipeline' | 'moves') {
    if (showSetup || connectFrom !== origin) return null;
    if (!workbook.busy && !workbook.note && !workbook.fallback) return null;
    return (
      <>
        {workbook.busy ? (
          <PhaseLine active text={workbookPhaseText} phaseKey={workbook.busyKind ?? ''} mood="reading" failed={workbook.note} />
        ) : null}
        {workbook.note ? <p className="alert" role="status">{workbook.note}</p> : null}
        {workbook.fallback ? (
          <WorkbookFallback
            busy={workbook.busy}
            uploading={workbook.busyKind === 'upload'}
            connecting={workbook.busyKind === 'connect'}
            onUpload={(file) => void workbook.upload(file)}
            onPath={(path) => void workbook.connectPath(path)}
          />
        ) : null}
      </>
    );
  }

  /** Re-read the connected workbook and refresh the pipeline once. */
  async function retestWorkbook() {
    setRetestBusy(true);
    setRetestNote('');
    try {
      const res = await postJson('/sources/excel-watch/retest');
      if (res.status === 401) { onExpired(); return; }
      if (!res.ok) {
        setRetestNote('The workbook refresh did not run; try again in a moment.');
        return;
      }
      await onRefetch();
    } catch {
      setRetestNote('The dashboard could not reach its own server; the workbook refresh did not run. Try again.');
    } finally {
      setRetestBusy(false);
    }
  }

  // ---- decisions ------------------------------------------------------
  // The Get started strip owns the setup steps; this cell holds what needs
  // a yes or no, and a waiting recommendation takes it over once the desk
  // has one.
  const setupDecisions: Array<{ key: string; title: string; why: string; sample?: boolean; action: ReactNode }> = [];
  if (researchNeedsAsk && aiConnected) {
    setupDecisions.push({
      key: 'question',
      title: 'Ask your first question',
      why: 'Answers come from your AI and are logged.',
      action: <Button tone="secondary" className="btn-sm" onClick={askFirst}>Ask</Button>,
    });
  }
  if (!researchEnabled) {
    setupDecisions.push({
      key: 'research-off',
      title: 'Turn research back on',
      why: 'Answers come from your AI, and it is turned off in settings.',
      action: <Button tone="secondary" className="btn-sm" href="/settings">Open settings</Button>,
    });
  }
  const recommendations = recommendationRows(data);
  const [dismissing, setDismissing] = useState<string | null>(null);
  const [dismissError, setDismissError] = useState<{ cardId: string; text: string } | null>(null);
  // The row that started the dismiss shows it after 100 ms; every other
  // row refuses a second press until it settles. The button itself carries
  // the face (its failure holds blocked), so the gate stays quiet (spec 030).
  const dismissShown = useBusy(dismissing !== null, 100, { quiet: true });
  /** Dismiss one recommendation, then refresh the dashboard it was on. */
  async function dismissRecommendation(cardId: string) {
    setDismissing(cardId);
    setDismissError(null);
    try {
      const res = await postJson(`/inbox/cards/${cardId}/dismiss`);
      if (!res.ok) {
        setDismissError({ cardId, text: 'Could not dismiss that decision. Try again.' });
        return;
      }
      await onRefetch();
    } catch {
      setDismissError({
        cardId,
        text: 'Could not reach the desk. Check the connection and try again.',
      });
    } finally {
      setDismissing(null);
    }
  }
  const recommendationDecisions: typeof setupDecisions = recommendations.rows.map((row) => ({
    key: `rec-${row.key}`,
    title: row.title,
    why: row.why,
    sample: row.sample,
    action: (
      <>
        <Button tone="secondary" className="btn-sm" href={row.href}>{row.actionLabel}</Button>
        <Button
          tone="secondary"
          className="btn-sm"
          disabled={dismissing !== null}
          failed={dismissError && dismissError.cardId === row.cardId ? dismissError.text : false}
          pending={dismissShown && dismissing === row.cardId}
          pendingLabel="Dismissing..."
          onClick={() => void dismissRecommendation(row.cardId)}
        >
          Not now
        </Button>
        {dismissError?.cardId === row.cardId ? (
          <span className="alert decision-error" role="alert">{dismissError.text}</span>
        ) : null}
      </>
    ),
  }));
  const decisions = recommendationDecisions.length > 0 ? recommendationDecisions : setupDecisions;
  const decisionsEmpty = decisions.length === 0 ? decisionsEmptyText(data.agentLoop) : null;
  const decisionsMeta = recommendationDecisions.length > 0
    ? (recommendations.more > 0 ? <a className="mono" href="/inbox">{recommendations.more} more in inbox</a> : undefined)
    : (decisions.length > 0 ? <span className="mono">{decisions.length} open</span> : undefined);
  const connected = data.sources.connected;
  const total = data.sources.total;

  // ---- digest ---------------------------------------------------------
  const event = data.commitments.status?.keyEvent;
  const digestItems = event
    ? [{ at: new Date(event.start), source: 'CAL' as const, title: event.subject, detail: [event.location, event.attendees ? `${event.attendees} people` : ''].filter(Boolean).join(', ') }]
    : sample ? sampleDigest(now) : [];
  // The digest is sample content whether the sample world fills it or a
  // seeded sample calendar event does: the tag follows the source, not
  // the empty case.
  const calendarIsSample = sourceStatus('calendar-bridge') === 'sample'
    || SAMPLE_FILE.test(data.commitments.status?.path ?? '');
  const digestIsSample = sample && (!event || calendarIsSample);

  // ---- desk health ----------------------------------------------------
  const commitments = data.commitments.status;
  // A source wired to the sample set is reported as "sample" by the
  // server: it is showing something, and it is not live.
  const workbookSample = sourceStatus('excel-watch') === 'sample';
  const calendarSource = sourceStatus('calendar-bridge');
  /**
   * Desk health: the three desk sources, then the plugin rows as their own
   * group. The source counter counts exactly the rows above it.
   */
  const sourceRows: HealthRow[] = [
    {
      name: 'Workbook',
      live: configured && !workbookSample && status?.state !== 'unreadable' && status?.state !== 'locked',
      status: workbookSample && configured ? 'sample'
        : !configured ? 'off' : status?.state === 'healthy' || status?.state === 'first' ? 'live' : (status?.state ?? 'off').replace('_', ' '),
      lastRun: fromEpoch(status?.last_ok_ts ?? null),
      items: configured ? (status?.rowsSeen ?? 0).toLocaleString('en-US') : '-',
    },
    {
      name: 'Calendar',
      live: calendarSource === 'connected',
      status: calendarSource === 'connected' ? 'live' : calendarSource === 'sample' ? 'sample' : 'off',
      lastRun: fromIso(commitments?.generatedAt ?? null),
      items: event ? '1' : '-',
    },
    {
      name: 'AI',
      live: researchEnabled && sourceStatus('research-endpoint') === 'connected',
      status: researchEnabled && sourceStatus('research-endpoint') === 'connected' ? 'live' : 'off',
      lastRun: fromEpoch(data.research.lastAnsweredTs),
      items: '-',
    },
  ];
  const pluginRows: HealthRow[] = pluginCards.map((card) => {
    const stale = card.payload?.source?.state === 'stale';
    return {
      name: card.title,
      live: card.freshness === 'fresh' && !stale,
      status: stale ? 'stale' : card.freshness === 'fresh' ? 'live' : card.payload?.setup ? 'set up' : 'attention',
      // A card that never ran has no checkedAt: say never, not the clock.
      lastRun: card.checkedAt ? fromIso(card.checkedAt) : 'never',
      items: card.payload?.setup ? '-' : String(card.payload?.elements?.length ?? 0),
    };
  });
  const sourceLive = sourceRows.filter((row) => row.live).length;
  const sourceSample = sourceRows.filter((row) => row.status === 'sample').length;
  // A sample source is showing something, and it is not live, so the
  // header says what it is instead of counting it as a missing live one.
  const sourceMeta = sourceSample > 0
    ? `${sourceSample} of ${sourceRows.length} sources showing sample${sourceLive > 0 ? `, ${sourceLive} live` : ''}`
    : `${sourceLive} of ${sourceRows.length} sources live`;

  const LIST = new Intl.ListFormat('en-US', { style: 'long', type: 'conjunction' });
  /** The names as an English conjunction list, e.g. "A, B, and C". */
  const listJoin = (names: string[]) => LIST.format(names);

  // ---- the lower row ----------------------------------------------------
  const lower: Lower[] = [];
  lower.push({
    key: 'health',
    kind: 'health',
    wide: true,
    node: (
      <>
        <CellHead tag="DESK HEALTH" meta={<span className="mono">{sourceMeta}</span>} />
        <HealthMatrix sources={sourceRows} plugins={pluginRows} />
        <p className="cell-foot health-foot">
          {(() => {
            const off = sourceRows.filter((row) => !row.live);
            const reading = pluginRows.filter((row) => row.live);
            if (off.length === 0) return 'Every source answered on its last run.';
            const base = `${listJoin(off.map((row) => row.name))} ${off.length === 1 ? 'is' : 'are'} not live yet.`;
            return reading.length > 0
              ? `${base} ${listJoin(reading.map((row) => row.name))} ${reading.length === 1 ? 'reads its own file' : 'read their own files'}.`
              : base;
          })()}
        </p>
        {(() => {
          const alert = deskCheckAlert(data.deskCheck);
          return alert ? (
            <p className="alert">
              <a href={alert.href}>{alert.label}</a>
            </p>
          ) : null;
        })()}
        {(() => {
          // The loop's quiet line (cell-foot is the muted tone): when the
          // supervised loop last checked the desk, shown once a pass has
          // run whatever the interval is set to now.
          const checked = agentCheckedLine(data.agentLoop);
          return checked ? <p className="cell-foot health-foot">{checked}</p> : null;
        })()}
        {deskAction ? (
          // Announced politely: the line arrives on its own, while the
          // user reads, so it is a status and not a surprise.
          <p className="cell-foot health-foot" role="status">{deskAction}</p>
        ) : null}
      </>
    ),
  });
  if (trackers.length > 0) {
    for (const card of trackers) {
      lower.push({
        key: card.id,
        kind: 'tracker',
        wide: true,
        node: (
          <>
            <CellHead tag="TRACKER" sample={Boolean(card.payload?.tracker?.sample)} />
            <TrackerCard card={card} onRefetch={onRefetch} onExpired={onExpired} />
          </>
        ),
      });
    }
  } else if (!data.plugins.cards.some(isTracker)) {
    // The placeholder asks for a first tracker, so it shows only when no
    // tracker exists at all: a hidden tracker card must not bring back
    // the setup nudge the user just put away.
    lower.push({
      key: 'tracker',
      kind: 'tracker',
      node: sample ? (
        <>
          <CellHead tag="TRACKER" sample />
          <TrackerFigure view={SAMPLE_TRACKER} />
        </>
      ) : (
        <>
          <CellHead tag="TRACKER" />
          <h3 className="cell-title">Workbook tracker</h3>
          <WireState
            line="Follow one number from any workbook: a total, a column, the rows you pick."
            action={<Button tone="secondary" className="btn-sm" href="/marketplace/plugin/excel-report">Add tracker</Button>}
          />
        </>
      ),
    });
  }
  // A watch card that cannot run here is not on the home screen, so its
  // absence must explain itself where the tile would have been.
  const anyWatch = pluginCards.some((card) => !isTracker(card) && pluginKind(card.id) === 'watch');
  if (!anyWatch) {
    lower.push({
      key: 'watch',
      kind: 'watch',
      // A sample diff is only shown where the desk could really read a
      // page: a watch the desk says it cannot read must not carry one.
      node: sample && !noWebTransport ? (
        <>
          <CellHead tag="PAGE WATCH" sample />
          <WatchDiff view={sampleWatch(now)} />
        </>
      ) : (
        <>
          <CellHead tag="PAGE WATCH" />
          <h3 className="cell-title">Page watch</h3>
          <WireState
            shape="lines"
            line={noWebTransport
              ? 'No page is being watched.'
              : 'No page is being watched. Name one page and see what changed on it.'}
            action={noWebTransport
              ? <p className="w-note">{NO_WEB_WATCH_NOTE}</p>
              : <Button tone="secondary" className="btn-sm" href="/marketplace/plugin/competitor-watch">Add a page</Button>}
          />
        </>
      ),
    });
  }
  // The saved asks ride in the lower row as a builtin cell, ordered with
  // the plugin cells by the stored layout.
  const lowerCards: Array<{ key: string; kind: string; order: number; node: ReactNode }> = [];
  if (skillsShown) {
    lowerCards.push({
      key: 'skills',
      kind: 'skills',
      order: layoutOrder.get('skills') ?? 0,
      node: (
        <>
          <CellHead
            tag="SKILLS"
            meta={<span className="mono">{data.skills.length} saved</span>}
          />
          <SkillsCard
            skills={data.skills}
            title={layoutTitleFor('skills') ?? undefined}
            busy={skillBusyId !== null}
            busyId={skillBusyId}
            onRun={onRunSkill}
          />
        </>
      ),
    });
  }
  for (const card of pluginCards.filter((c) => !isTracker(c))) {
    const kind = pluginKind(card.id);
    lowerCards.push({
      key: card.id,
      kind,
      order: layoutOrder.get(card.id) ?? 0,
      node: (
        <>
          <CellHead tag={kindTag(kind)} />
          <PluginCardView card={card} onRefetch={onRefetch} onExpired={onExpired} />
        </>
      ),
    });
  }
  lowerCards.sort((a, b) => a.order - b.order);
  for (const cell of lowerCards) {
    lower.push({ key: cell.key, kind: cell.kind, node: cell.node });
  }
  // The health row and every tracker take the full width; the rest pair up.
  const narrow = lower.filter((cell) => !cell.wide);
  const narrowSpans = lowerSpans(narrow.length);
  let narrowIndex = 0;
  const spans = lower.map((cell) => (cell.wide ? 12 : narrowSpans[narrowIndex++]));

  const visibleMovers = movers.filter((mover) =>
    (!selectedStage || mover.stage === selectedStage) && (moveKind === 'all' || mover.kind === moveKind));
  const shown = movesOpen ? visibleMovers : visibleMovers.slice(0, MOVER_CAP);
  const moveFilters: Array<{ kind: MoverKind | 'all'; label: string }> = [
    { kind: 'all', label: 'All' },
    { kind: 'added', label: 'Added' },
    { kind: 'removed', label: 'Removed' },
    { kind: 'changed', label: 'Changed' },
  ];
  const maxMove = Math.max(1, ...visibleMovers.map((m) => Math.abs(m.delta)));

  // Sales owns the pipeline and moves cells; commitments owns the
  // decisions and digest cells. A hidden card drops its column; the
  // column whose card comes first in the saved layout comes first in
  // the flow, so moving a card changes where its cells sit. A column
  // left alone takes the full row.
  /** A card column's class, full-width when its hidden partner left it alone. */
  const columnClass = (name: string) =>
    `brief-col ${name}${columnCount === 1 ? ' brief-solo' : ''}`;
  const mainColumn = salesShown ? (
    <div className={columnClass('brief-main')} key="sales">
        <article className="cell cell-hero" aria-labelledby="cell-brief">
          <CellHead
            id="cell-brief"
            tag="PIPELINE"
            label={layoutTitleFor('sales')}
            sample={salesIsSample}
            meta={configured && status?.path ? <span className="mono">{status.path.split(/[\\/]/).pop()}</span> : undefined}
            action={configured && !showSetup ? (
              <>
                {workbookButton('pipeline', 'Change workbook (file)')}
                {/* 035-6: the sheet and columns feeding the tiles. */}
                <Button tone="secondary" className="btn-sm" onClick={() => setMappingOpen(true)}>
                  Change data (mapping)
                </Button>
              </>
            ) : undefined}
          />
          {configured ? (
            <>
              <div className="hero-grid">
                <div className="hero-figure">
                  <div className="kpi">
                    <div className={delta ? `value${net < 0 ? ' down' : ''}${net === 0 ? ' flat' : ''}` : 'value flat ghost'}>
                      {delta ? formatSigned(net) : '-'}
                    </div>
                  </div>
                  <p className="brief-label">{firstBaseline ? 'Net change in pipeline, new workbook baseline' : delta ? 'Net change in pipeline, since the last read' : 'Net change in pipeline'}</p>
                  {delta ? (
                    <p className="pipeline-sentence">
                      {pipelineChangeSentence(net, changedCount, addedCount, removedCount)}
                    </p>
                  ) : status?.state === 'first' ? (
                    <p className="brief-quiet">First snapshot taken. The 24-hour change starts at the next read.</p>
                  ) : (
                    <p className="brief-quiet">The workbook has no current reading, so there is no pipeline figure yet.</p>
                  )}
                  {firstBaseline ? (
                    <p className="brief-quiet">First snapshot taken. No change. This new baseline added {addedCount} {addedCount === 1 ? 'deal' : 'deals'}.</p>
                  ) : null}
                  {note && (note.cause || note.at != null) ? (
                    <p className="brief-quiet pipeline-note">
                      {note.cause ? `${note.cause} ` : ''}
                      {note.at != null ? (
                        <>
                          {note.live ? 'Last read ' : 'Last good read '}
                          <time dateTime={new Date(note.at * 1000).toISOString()}>
                            {fromEpoch(note.at)}
                          </time>.
                        </>
                      ) : null}
                    </p>
                  ) : null}
                </div>
                {stages.length > 0 ? (
                  <StageChart
                    stages={stages}
                    selectedStage={selectedStage}
                    onSelect={(stage) => setSelectedStage((current) => current === stage ? null : stage)}
                  />
                ) : (
                  <div className="stage-chart">
                    <p className="chart-cap">Net change by stage</p>
                    <WireChart bars={5} label="No change yet; the chart fills after the next read" />
                  </div>
                )}
                <Button
                  tone="secondary"
                  className="btn-start"
                  onClick={() => void retestWorkbook()}
                  disabled={retestBusy}
                  pending={retestShown}
                  pendingLabel="Refreshing..." quiet
                >
                  Refresh from workbook
                </Button>
              </div>
              {workbookWalk('pipeline')}
            </>
          ) : (
            <>
              <div className="hero-grid">
                <div className="hero-figure">
                  <div className="kpi"><div className="value flat ghost">-</div></div>
                  <p className="brief-label">Net change in pipeline, last 24 hours</p>
                  <p className="brief-quiet">No sales workbook is connected, so there is no pipeline figure yet.</p>
                  {!showSetup ? workbookButton('pipeline', 'Connect a workbook') : null}
                </div>
                <div className="stage-chart">
                  <p className="chart-cap">Net change by stage</p>
                  <WireChart bars={5} />
                </div>
              </div>
              {workbookWalk('pipeline')}
            </>
          )}
          {retestNote ? <p className="alert" role="status">{retestNote}</p> : null}
        </article>
        <article className="cell cell-moves" aria-labelledby="cell-moves">
          <CellHead
            id="cell-moves"
            tag="MOVES"
            label={layoutTitleFor('sales')}
            sample={salesIsSample && movers.length > 0}
            meta={movers.length > 0 ? (
              <span className="mono">{selectedStage ? `${selectedStage}: ` : ''}{shown.length} of {visibleMovers.length}</span>
            ) : undefined}
          />
          {movers.length > 0 ? (
            <>
              <div className="move-filters" role="group" aria-label="Filter deal moves">
                {moveFilters.map((filter) => (
                  <button
                    type="button"
                    key={filter.kind}
                    aria-pressed={moveKind === filter.kind}
                    onClick={() => {
                      setMoveKind(filter.kind);
                      setMovesOpen(false);
                    }}
                  >
                    {filter.label}
                  </button>
                ))}
              </div>
              <div className="table-scroll">
                <table className="moves" aria-label="Deal moves">
                  <thead>
                    <tr>
                      <th scope="col">Deal</th>
                      <th scope="col">Stage</th>
                      <th scope="col">Account</th>
                      <th scope="col" className="num">Close</th>
                      <th scope="col" className="num">Before and after</th>
                      <th scope="col" className="num">Change</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((mover, index) => (
                      <tr key={`${mover.name}-${index}`}>
                        <th scope="row">
                          <button type="button" className="text-btn deal" onClick={() => setSelectedMover(mover)}>
                            {mover.deal}
                          </button>
                          {mover.previousName ? <span className="deal-was">was {mover.previousName}</span> : null}
                        </th>
                        <td className="stage-cell">{mover.stage || '-'}</td>
                        <td className="account-cell">{mover.region || '-'}</td>
                        <td className="num mono">{mover.close || '-'}</td>
                        <td className="num mono was-now">
                          {mover.kind === 'changed' ? (
                            <>{formatAmount(mover.oldAmount)} <span aria-label="to">→</span> {formatAmount(mover.newAmount)}</>
                          ) : mover.kind === 'added' ? <span className="kind">new · {formatAmount(mover.newAmount)}</span>
                            : <span className="kind">left · {formatAmount(mover.oldAmount)}</span>}
                        </td>
                        <td className={mover.delta < 0 ? 'num mono change down' : 'num mono change up'}>
                          <span className="change-bar" aria-hidden="true">
                            <span style={{ width: `${(Math.abs(mover.delta) / maxMove) * 100}%` }} />
                          </span>
                          {formatSigned(mover.delta)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {visibleMovers.length === 0 ? <p className="empty">No moves match this filter.</p> : null}
              {visibleMovers.length > MOVER_CAP ? (
                <button type="button" className="text-btn" onClick={() => setMovesOpen((open) => !open)}>
                  {movesOpen ? `Show top ${MOVER_CAP}` : `See all ${visibleMovers.length}`}
                </button>
              ) : null}
            </>
          ) : configured ? (
            <p className="empty">
              {firstBaseline
                ? `No change. This new workbook baseline added ${addedCount} ${addedCount === 1 ? 'deal' : 'deals'}.`
                : 'No change in the last 24 hours.'}
            </p>
          ) : (
            <>
              <div className="moves-wire" aria-hidden="true">
                <div className="mw-row mw-head"><span>Deal</span><span>Stage</span><span>Account</span><span>Close</span><span>Before and after</span><span>Change</span></div>
                {[58, 72, 44, 66, 50].map((w, i) => (
                  <div className="mw-row" key={i}>
                    <i style={{ width: `${w}%` }} /><i style={{ width: '60%' }} /><i style={{ width: '50%' }} /><i style={{ width: '40%' }} /><i style={{ width: '70%' }} /><i style={{ width: '45%' }} />
                  </div>
                ))}
              </div>
              <p className="cell-foot">Deals that move show here once a sales workbook is connected.</p>
              {!showSetup ? (
                <>
                  {workbookButton('moves', 'Connect a workbook')}
                  {workbookWalk('moves')}
                </>
              ) : null}
            </>
          )}
        </article>
      </div>
  ) : null;
  const sideColumn = commitmentsShown ? (
    <div className={columnClass('brief-side')} key="commitments">
        {decisions.length > 0 || decisionsEmpty ? (
          <section className="cell cell-decisions" aria-label="Needs a decision">
            <CellHead tag="DECISIONS" label={layoutTitleFor('commitments')} meta={decisionsMeta} />
            <div className="setup-meter" role="img" aria-label={`${connected} of ${total} sources connected`}>
              {Array.from({ length: total }, (_, i) => <span key={i} className={i < connected ? 'on' : ''} />)}
              <span className="setup-meter-label mono">{connected}/{total} sources</span>
            </div>
            {decisions.length > 0 ? (
              <ul className="decisions">
                {decisions.map((d) => (
                  <li key={d.key}>
                    <div className="decision-text">
                      <span className="decision-title">{d.title}{d.sample ? <span className="sample-tag">SAMPLE DATA</span> : null}</span>
                      <span className="decision-why">{d.why}</span>
                    </div>
                    <span className="decision-actions">{d.action}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="empty">{decisionsEmpty}</p>
            )}
            <p className="cell-foot">
              Learned from {data.learned?.interactions ?? 0} interactions.
            </p>
            <LearnedStrip />
          </section>
        ) : null}
        <article className={digestItems.length > 0 ? 'cell cell-digest' : 'cell cell-digest is-empty'} aria-labelledby="cell-digest">
          <CellHead id="cell-digest" tag="DIGEST" label={layoutTitleFor('commitments')} sample={digestIsSample} meta={digestItems.length > 0 ? <span className="mono">{digestItems.length} {digestItems.length === 1 ? 'item' : 'items'}</span> : undefined} />
          {digestItems.length > 0 ? <DigestList items={digestItems} /> : (
            <div className="digest-empty">
              <p>Nothing on the calendar yet.</p>
              {/* The Get started strip asks for the calendar one row above;
                  the cell keeps its own way in only while the strip is out
                  of the way. */}
              {!showSetup ? (
                data.setup?.outlook
                  ? <OutlookConnect status={data.setup.outlook} />
                  : <Button tone="secondary" className="btn-sm" href={WALKTHROUGH}>Set up</Button>
              ) : null}
            </div>
          )}
        </article>
      </div>
  ) : null;
  const columns = [
    { key: 'sales', index: layoutOrder.get('sales') ?? 0, node: mainColumn },
    { key: 'commitments', index: layoutOrder.get('commitments') ?? 0, node: sideColumn },
  ].filter((column) => column.node !== null).sort((a, b) => a.index - b.index);

  // ---- render -----------------------------------------------------------

  return (
    <div className="brief">
      {selectedMover && status ? (
        <MoveDetail mover={selectedMover} status={status} onClose={() => setSelectedMover(null)} />
      ) : null}
      {mappingOpen && configured && status ? (
        <SalesMappingSheet
          status={status}
          onClose={() => setMappingOpen(false)}
          onSaved={onRefetch}
          onExpired={onExpired}
        />
      ) : null}
      {data.update?.banner ? (
        <div className="alert" role="status">{data.update.banner}</div>
      ) : null}
      {showSetup && data.setup ? (
        <SetupStrip
          setup={data.setup}
          onDismiss={() => onDismissSetup?.()}
          onRefetch={onRefetch}
          onExpired={onExpired}
          workbook={workbook}
        />
      ) : null}
      {columns.map((column) => column.node)}
      {lower.map((cell, index) => (
        <article
          key={cell.key}
          className={`cell cell-${cell.kind} span-${spans[index]}${spans[index] === 12 ? ' is-wide' : ''}`}
        >
          {cell.node}
        </article>
      ))}
    </div>
  );
}