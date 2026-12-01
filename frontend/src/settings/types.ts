// The settings surface's one read document (036-1). The shapes mirror
// the server's JSON: connection rows carry masked hints only, settings
// values arrive with the key rows already masked, and every block is
// optional exactly as the stores behind it are.
import type { KeyEvent, PluginCard } from '../types';

export interface ConnectionRow {
  id: string;
  label: string;
  provider: string;
  baseUrl: string;
  model: string;
  maskedKey: string;
  headers: Record<string, string> | null;
  isDefault: boolean;
  enabled: boolean;
  status: string;
  lastError: string;
  lastCheckedAt: number | null;
  lastUsedAt: number | null;
  models: string[] | null;
  modelsFetchedAt: number | null;
  createdAt: number | null;
  updatedAt: number | null;
  lastCall?: { last?: string; lastCause?: string; lastTs?: number | null };
}

export interface PresetRow {
  id: string;
  name: string;
  baseUrl: string;
  consoleUrl: string;
  keyOptional: boolean;
  defaultModel: string;
  local: boolean;
}

export interface BindingRow {
  job: string;
  connectionId: string;
  model: string;
  updatedAt: number | null;
}

export interface FetchStatus {
  lastResult?: string;
  lastRunTs?: number | null;
  lastError?: string;
  collector?: string;
  platform?: string;
  written?: number | null;
  skipped?: number | null;
  coverageFromTs?: number | null;
  coverageToTs?: number | null;
}

export interface PreferenceDocument {
  chart?: string;
  replyTone?: string;
  replyLength?: string;
  insightDensity?: string;
  focusTopics?: string[];
  prepMinutes?: number;
}

export interface LearnedTopic {
  topic: string;
  learnedFrom?: { asks?: number };
}

export interface LearnedEntry {
  id: string;
  text: string;
  ts?: number;
}

export interface LearnedDocument {
  focusTopics?: LearnedTopic[];
  entries?: LearnedEntry[];
}

export interface DeskCheckFinding {
  id?: string;
  title: string;
  cause: string;
  fix?: string;
  fixLabel?: string;
  href?: string;
}

export interface DeskCheckDocument {
  ranTs?: number | null;
  findings: DeskCheckFinding[];
  failed?: Record<string, boolean>;
}

export interface AgentStep {
  name: string;
  ok: boolean;
  ms: number;
  note: string;
}

export interface AgentLoopDocument {
  running?: boolean;
  lastRunTs?: number | null;
  nextRunTs?: number | null;
  lastSteps?: AgentStep[] | null;
}

export interface UpdateDocument {
  current?: string;
  available?: string;
  lastResult?: string;
  lastCause?: string;
  lastCheckTs?: number | null;
  banner?: string;
}

export interface RegistryStatus {
  ok?: boolean;
  path?: string;
  origin?: string;
  message?: string;
  saved_path: string;
}

export interface SkillVersion {
  version: number;
  active: boolean;
}

export interface SkillRow {
  id: number;
  name: string;
  description: string;
  prompt: string;
  active: boolean;
  pinned?: boolean;
  created_by?: string;
  state?: string;
  use_count?: number;
  history?: SkillVersion[];
}

export interface AskRow {
  ts: number;
  kind: string;
  text: string;
}

export interface AuditEntry {
  ts: number;
  action: string;
  target: string;
  status: string;
  detail: string;
  model?: string;
  /** The text this model call sent, for the trail's reveal (038-11). */
  sent?: string;
}

export interface EndpointStatus {
  configured: boolean;
  last: string;
  lastCause?: string;
  lastTs?: number | null;
  presentationTimeout: string;
  assistantTimeout: string;
}

export interface ExcelStatus {
  path?: string;
  rowsSeen?: number | null;
  configured?: boolean;
  state?: string;
  last_ok_ts?: number | null;
  sheets?: string[] | null;
  mapping?: { sheet?: string; columns?: Record<string, string> } | null;
  grid?: { columns?: Array<string | null> } | null;
  [key: string]: unknown;
}

export interface CalendarStatus {
  path?: string;
  state?: string;
  generatedAt?: string | null;
  keyEvent?: KeyEvent | null;
  [key: string]: unknown;
}

export interface MailStatus {
  state: string;
  cause: string;
  folder: string | null;
  messageCount: number;
  unparsedFiles: number;
  enabled: boolean;
  overriddenByMicrosoft: boolean;
}

/** Everything /settings renders, read as one document. */
export interface SettingsDocument {
  version: string;
  sections: string[];
  notice: string;
  noticeKind: 'status' | 'alert';
  ai: { connected: boolean; label: string; model: string; lastCallFailed?: boolean };
  presets: PresetRow[];
  jobLabels: Record<string, string>;
  connections: ConnectionRow[] | null;
  connectionsNotice: string;
  keychainAvailable: boolean;
  editingConnection: ConnectionRow | null;
  bindings: BindingRow[] | null;
  mailFolder: string;
  mailStatus?: MailStatus | null;
  mailSelfAddress: string;
  mailFetch: FetchStatus | null;
  calendarFetch: FetchStatus | null;
  excelStatus: ExcelStatus | null;
  calendarStatus: CalendarStatus | null;
  /** The same source table Home reads, for the Diagnostics matrix. */
  sources: {
    connected: number;
    total: number;
    items: { id: string; status: string; detail: string }[];
  };
  research: { enabled: boolean; lastAnsweredTs: number | null };
  plugins: { cards: PluginCard[] };
  settings: Record<string, boolean | number | string>;
  endpointStatus: EndpointStatus;
  preferences: PreferenceDocument;
  preferenceNotice: string;
  learned: LearnedDocument | null;
  deskCheck: DeskCheckDocument;
  agentLoop: AgentLoopDocument | null;
  update: UpdateDocument;
  registryStatus: RegistryStatus;
  extraHosts: string;
  serverPort: number;
  auditEntries: AuditEntry[];
  auditTotal: number;
  asks: AskRow[];
  skills: SkillRow[];
  curatorLastRun: string | null;
}

export interface LedgerRow {
  id: string;
  ts: number;
  actor: string;
  action: string;
  subject: string;
  why: string;
  undoable: boolean;
  undoneBy: string | null;
  undoneWhen: number | null;
}

export interface KindChip {
  label: string;
  count: number;
}

/** Everything /settings/activity renders, read as one document. */
export interface ActivityDocument {
  version: string;
  notice: string;
  noticeKind: 'status' | 'alert';
  entries: AuditEntry[];
  entryCount: number;
  /** The rows the kind chips count, before the kind narrows them. */
  trailCount?: number;
  kind: string | null;
  kindChips: KindChip[];
  /** The search the trail is narrowed by (038-11). */
  query?: string;
  /** Quiet rows the default view left out, and their plain-word count. */
  quietCount?: number;
  quietNote?: string;
  showAll?: boolean;
  ledger: LedgerRow[];
  asks: AskRow[];
}
