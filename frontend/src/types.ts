// The GET /api/dashboard payload, typed end to end. Shapes follow the
// server exactly (see dashboard_payload in app.py and the status() dicts
// of the excel watch and calendar bridge); field names keep the server's
// spelling, including the snake_case the watchers have always used.

export interface DeltaPayload {
  added: unknown[][];
  removed: unknown[][];
  unchanged?: number;
}

/** One mapped role's column, by the sheet's own header name. */
export interface SalesMappingColumns {
  deal: string;
  region: string;
  stage: string;
  amount: string;
  close: string;
}

/**
 * The saved sheet/column mapping (035-6). Absent from the payload means
 * the desk reads the first sheet positionally, exactly as before.
 */
export interface SalesMapping {
  sheet: string;
  columns: SalesMappingColumns;
}

/** The bounded grid preview the watch already ships with its status. */
export interface SalesGrid {
  columns: (string | number)[];
  rows: (string | number)[][];
  /** The sheet the rows came from ("" while the first-sheet default holds). */
  sheet?: string;
}

export interface SalesStatus {
  configured: boolean;
  state: string; // not_configured | first | healthy | stale | locked | unreadable | needs-confirming
  cause?: string;
  path?: string;
  delta?: DeltaPayload | null;
  rowsSeen?: number;
  examples?: unknown[][];
  /** The saved mapping, absent or null on an unmapped desk. */
  mapping?: SalesMapping | null;
  /**
   * Ticket 02's load re-check: needs-validating after a load or a workbook
   * change, needs-confirming when the workbook no longer honours the saved
   * mapping, absent once it has passed.
   */
  mapping_state?: string | null;
  /** The plain cause when mapping_state is needs-confirming. */
  mapping_cause?: string;
  /** The workbook's declared sheet names, from the last good read. */
  sheets?: string[];
  grid?: SalesGrid;
  /** Current workbook stages and deal counts, with blank stages omitted. */
  stages?: { stage: string; deals: number }[];
  /** The mapped amount column's sum over every row (ticket 04). */
  total?: number | null;
  /** The mapped amount column's own name, when a total is reported. */
  total_column?: string;
  reference_ts?: number | null;
  last_ok_ts?: number | null;
}

export interface KeyEvent {
  id: string;
  subject: string;
  start: string;
  end: string;
  location: string;
  attendees: number;
}

export interface Breakdown {
  subtasks?: string[];
  followups?: { text: string; deadline?: string }[];
}

export interface CommitmentsStatus {
  state: string; // healthy | clear | empty | stale | unreadable
  cause?: string;
  path?: string | null;
  keyEvent?: KeyEvent | null;
  breakdown?: Breakdown | null;
  checks?: Record<string, boolean>;
  firstDetected?: string | null;
  generatedAt?: string | null;
}

// One bound ui-schema element the host computed for a plugin widget:
// metric (a value with a label) or text (a note line). Anything the
// host could not bind is dropped server-side, never invented here.
export interface PluginListRow {
  primary?: string;
  secondary?: string;
  meta?: string;
}

export interface PluginTimelineItem {
  time?: string;
  title?: string;
  meta?: string;
}

export interface PluginChecklistItem {
  text?: string;
  done?: boolean;
  due?: string;
}

export interface PluginElement {
  kind:
    | 'metric'
    | 'text'
    | 'delta'
    | 'progress'
    | 'list'
    | 'table'
    | 'sparkline'
    | 'status'
    | 'timeline'
    | 'checklist';
  label?: string;
  title?: string;
  value?: string | number | null;
  text?: string;
  direction?: string;
  points?: number[];
  rows?: PluginListRow[] | string[][];
  columns?: string[];
  items?: PluginTimelineItem[] | PluginChecklistItem[];
  target?: number | null;
  unit?: string;
  tone?: 'ok' | 'attention' | 'alarm';
  reason?: string;
}

export interface PluginSetup {
  pluginId: string;
  instanceId: string;
  name: string;
  step: string;
}

export interface TrackerView {
  name: string;
  value: string;
  unit: string;
  delta: string;
  direction: string;
  points: number[];
  chart?: 'line' | 'column' | 'area' | string;
  axis?: 'time' | 'reading' | string;
  labels?: string[];
  deltaLabel?: string;
  seriesNote?: string;
  file: string;
  /** The sheet the reading came from, named beside the file. */
  sheet?: string;
  rowsSeen?: number;
  /** Epoch seconds of the reading behind this card. */
  readAt?: number;
  /** True when the reading comes from the app's own sample folder. */
  sample?: boolean;
  paceNote?: string;
  goal?: { value: string; unit: string } | null;
  /** The workbook columns this tracker and its insight read. */
  labelColumn?: string;
  valueColumn?: string;
  table?: { headers: string[]; rows: string[][] };
}

// One bounded provenance entry a receipts block may carry: what the
// reading consulted, clipped by the server before it travelled. Cited
// facts name ids and sources only, never a fact's text; a desk entity
// names itself, its id and its fact count.
export interface InsightWhyItem {
  claim: string;
  columns?: string[];
  cells?: string[];
  rule?: string;
  facts?: ({ id: number; source: string } | { entityId: number; name: string; factCount: number })[];
}

// One line under a card's reading. The server resolved it from the names the
// family declared (the sitting's delta, receipts from what the reading used,
// a note when it has something to explain, the reading's own falsifier), so
// a surface prints the text as it came and never keeps a phrase table of its
// own. A delta line renders at the top of the tile; the rest render below
// the elements. The why provenance rides on a receipts block only.
export interface InsightBlock {
  kind: 'delta' | 'receipts' | 'note' | 'falsify';
  text: string;
  why?: InsightWhyItem[];
}

// The one model call a reading may offer. Nothing is spent until the
// person presses the button the label sits on, so the label says what the
// press does rather than what the card is. The payload is the request: it
// travels to the route verbatim, minus the label and the route themselves.
export interface InsightPress {
  label: string;
  route: string;
  kind: 'reply-draft' | 'explain-range' | 'check-counter';
  /** The thread a reply drafts from, nested as the digest family emits it. */
  thread?: { subject: string; sender?: string; last?: string };
  /** The one sentence an explanation explains, or the stored answer and criterion a check tests. */
  text?: string;
  /** Local interpretation used if a model only repeats the finding. */
  guidance?: string;
}

// payload.insight: the reading behind a card's extra elements, its resolved
// lines, and the press when the family offered one.
export interface InsightReading {
  status: 'ok' | 'empty' | 'unavailable';
  source: string;
  /** Keys of the person's own settings that changed this reading. */
  preferences?: string[];
  note?: string;
  /** The lines under the card, already resolved and in print order. */
  blocks?: InsightBlock[];
  press?: InsightPress | null;
}

// POST /api/insight/draft, answered. 'draft' covers both a drafted reply
// and an explanation: what the press asked for decides which. 'staged' is
// the follow-up answer to a reply draft, false when a card already existed.
export interface InsightAnswer {
  status: 'draft' | 'empty';
  text: string;
  source: 'model' | 'template' | 'local' | 'none';
  disclosure: string[];
  note: string;
  thread?: { id: string; to: string; subject: string };
  staged?: boolean;
  cardId?: string;
}

// A refused press. The sentence is written for the person and is shown as
// it came, never replaced by a status code.
export interface InsightRefusal {
  error: string;
  code: string;
}

export interface PluginCard {
  id: string;
  title: string;
  version: string;
  pilot: boolean;
  state: string;
  freshness: string; // fresh | attention
  cause: string;
  checkedAt?: string;
  pluginId?: string;
  instanceId?: string;
  payload?: {
    elements: PluginElement[];
    setup?: PluginSetup;
    tracker?: TrackerView;
    insight?: InsightReading;
    // "ui-schema" means the tile asked for its own face (a big number, a
    // bar, a table), so the elements are drawn instead of TrackerCard.
    face?: 'ui-schema';
    asOf?: string;
    // The runner's source read when it produced no elements: reason is a
    // structural code such as "no-transport", never display copy; state is
    // the reader's own state, stale included.
    source?: { reason?: string; state?: string };
  } | null;
  // Set on a hand-kept number tile, whose value only the manager can supply.
  manualMetric?: string;
}

// One card in the dashboard's layout as the payload lists it: visible
// cards only, in render order, a custom title riding along when one was
// saved (null means the card's default display name).
export interface LayoutCard {
  key: string; // "sales" | "commitments" | "research" | "skills" | plugin id
  title: string | null;
}

// What one desk check found, as GET /api/desk-check lists it. The
// dashboard only needs the summary, but the settings section renders
// every field the API sends.
export interface DeskCheckFinding {
  id: string;
  title: string;
  cause: string;
  severity: 'info' | 'attention' | 'fatal';
  confident: boolean;
  fix: 'auto' | 'ask' | 'link' | 'none';
  fixLabel: string;
  href: string;
  detail: Record<string, unknown>;
}

// The dashboard's read-only summary: how many findings want attention,
// and the one the health cell names (the first fatal, else the first).
export interface DeskCheckSummary {
  attention: number;
  top: DeskCheckFinding | null;
}

// A deadline the desk found in a saved fact, shaped by the screens #195
// added to /api/dashboard. cites holds fact ids only, never the fact text.
// whySource 'engine' is a suggestion the desk's engine proposed; screens
// that only distinguish a model-ranked why treat it as the rule text.
export interface Recommendation {
  cardId: string;
  title: string;
  why: string;
  whySource: 'rule' | 'model' | 'engine';
  score: number | null;
  due: string | null;
  href: string;
  actionLabel: string;
  sample: boolean;
  cites: number[];
}

// The agent loop's dashboard summary (spec 016 #194): when the supervised
// loop last ran a pass and when the next one is due. enabled false means
// the interval is Off in settings; the last-run time still shows, because
// when the desk last checked does not depend on the cadence.
export interface AgentLoopSummary {
  lastRunTs: number | null;
  nextRunTs: number | null;
  enabled: boolean;
  /** True while a pass holds the run slot (spec 029's background truth). */
  running?: boolean;
  /** The step running now, null between steps and while idle. */
  currentStep?: string | null;
  /** Whether the last completed step went well; null before the first. */
  lastOk?: boolean | null;
}

// One action-ledger row as GET /api/ledger serves it (035-16): what the
// desk changed, when, why, and whether Undo can still reverse it. A row
// with undoneBy set has already been undone by the row undoes names.
export interface LedgerEntry {
  id: string;
  ts: number;
  actor: string;
  action: string;
  subject: string;
  why: string;
  undoable: boolean;
  undoneBy: string | null;
  undoes: string | null;
}

// The digest's freshness (035-16, additive): when the pass last wrote
// its daily summary, and for which day. Both null on a desk that has
// not digested yet.
export interface DigestFreshness {
  ts: number | null;
  day: string | null;
}

// The action ledger's summary (035-16, additive): how many recorded
// desk changes the ledger holds (capped read) and the newest entry's
// time, so a surface can say what changed since a last look.
export interface LedgerSummary {
  count: number;
  latestTs: number | null;
}

// The week line (ticket 05, additive): the last seven days counted by
// kind, with the plain sentence the What changed card shows and copies.
export interface WeekSummary {
  days: number;
  since: number;
  until: number;
  counts: {
    accepted: number;
    dismissed: number;
    decks: number;
    reads: number;
    asks: number;
    undos: number;
  };
  /** True when no counted activity landed in the window. */
  empty: boolean;
  /** The paste-ready line, written the way the owner would send it. */
  text: string;
}

// The update summary (spec 016 #201): the staged-version banner, whether a
// share is set, and whether installs are on. banner is null unless a version
// is waiting for a restart or the last one rolled back.
export interface UpdateSummary {
  banner: string | null;
  available: string | null;
  autoUpdate: boolean;
  channelSet: boolean;
  lastResult: string;
}

/** One step of the Get started strip: what to connect, and whether it is. */
export interface SetupStep {
  id: 'ai' | 'workbook' | 'calendar';
  title: string;
  reason: string;
  /** The page a link opens. */
  href: string;
  /** The form a one-click button posts to, or null when the step is only a link. */
  action: string | null;
  /** True only when something real is connected; the sample set never counts. */
  done: boolean;
}

/** The connected Microsoft account behind Connect Outlook; never a token. */
export interface OutlookStatus {
  /** False until the desk has the app's client ID. */
  configured: boolean;
  connected: boolean;
  /** The signed-in address, for display. */
  account: string;
  /** A safe sentence from the last failed sign-in, or ''. */
  error: string;
  /** The admin consent link when the organisation must approve the app once. */
  adminConsentUrl: string;
  /** Epoch seconds of the last good calendar sync, or null. */
  syncedTs: number | null;
}

/** The three steps between a fresh desk and the morning loop. */
export interface SetupData {
  steps: SetupStep[];
  /** True while the desk is showing the labelled sample set. */
  sample: boolean;
  /** True while the strip should offer sample data: until a real
   *  workbook or calendar is connected. The AI key is not a source and
   *  does not withdraw the offer. */
  sampleOffer: boolean;
  /** The Connect Outlook control's status; absent on older servers. */
  outlook?: OutlookStatus | null;
  /** The ledger gate's ask-first classes in plain words; absent on
   *  older servers. */
  askFirst?: string[];
}

// One recent presentation run that wrote a deck file, or is still running
// (no file yet): what the Home decks cell and the Installed page's decks
// section list. id is the run id, and a finished row opens its file through
// the existing run download route (/agents/runs/<id>/download). createdAt is
// epoch seconds, the unit the dashboard payload uses for its stamps.
export interface DeckRun {
  id: number;
  title: string;
  template: string;
  variant: string;
  status: string;
  file: string;
  createdAt: number | null;
}

export interface DashboardData {
  sample?: boolean;
  /** False when this desk's plugin runner cannot fetch web pages. Absent
   *  on servers older than the network flag. */
  deskNetwork?: boolean;
  /** Absent only on a server older than spec 022. */
  setup?: SetupData;
  version: string;
  flags: {
    excelEnabled: boolean;
    calendarEnabled: boolean;
    endpointEnabled: boolean;
  };
  sources: {
    connected: number;
    total: number;
    items: { id: string; status: string; detail: string }[];
  };
  sales: {
    enabled: boolean;
    mode: 'disabled' | 'unconfigured' | 'live';
    status: SalesStatus | null;
  };
  commitments: {
    enabled: boolean;
    mode: 'disabled' | 'unavailable' | 'live';
    status: CommitmentsStatus | null;
  };
  research: {
    enabled: boolean;
    lastAnsweredTs: number | null;
  };
  inbox: { waiting: number };
  learned?: { interactions: number };
  deskCheck?: DeskCheckSummary;
  /** The recent presentation runs that wrote a file. Absent only on a
   *  server older than this payload key. */
  decks?: DeckRun[];
  recommendations?: Recommendation[];
  agentLoop?: AgentLoopSummary;
  /** The pass digest's freshness. Absent on servers older than the key. */
  digest?: DigestFreshness;
  /** The action ledger's change count. Absent on servers older than the key. */
  ledger?: LedgerSummary;
  /** The paste-ready week line. Absent on servers older than the key. */
  week?: WeekSummary;
  update?: UpdateSummary;
  skills: { id: number; name: string; description: string }[];
  layout: { cards: LayoutCard[] };
  plugins: { cards: PluginCard[] };
}
