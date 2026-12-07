// The desk-health rows, shared by the Home count line and the Settings
// Diagnostics matrix. One builder means the count on Home and the table in
// Settings can never disagree about a source.
import type { ReactNode } from 'react';
import type { PluginCard } from '../types';
import { clock, type HealthRow } from './cells';

export interface HealthSourceItem {
  id: string;
  status: string;
  detail?: string;
}

/** The workbook fields the matrix reads; the dashboard and settings statuses both fit. */
export interface HealthSalesStatus {
  configured?: boolean;
  state?: string;
  last_ok_ts?: number | null;
  rowsSeen?: number | null;
}

/** The calendar fields the matrix reads; the dashboard and settings statuses both fit. */
export interface HealthCommitmentsStatus {
  generatedAt?: string | null;
  keyEvent?: unknown;
}

export interface HealthInput {
  sources: { items: HealthSourceItem[] };
  sales: { enabled: boolean; status: HealthSalesStatus | null };
  commitments: { status: HealthCommitmentsStatus | null };
  research: { enabled: boolean; lastAnsweredTs: number | null };
  plugins: PluginCard[];
}

export interface HealthView {
  sources: HealthRow[];
  plugins: HealthRow[];
  sourceMeta: string;
}

/** A clock time for a POSIX timestamp, or a hyphen when it is missing. */
export function healthClock(ts: number | null | undefined): string {
  if (ts == null || !Number.isFinite(ts)) return '-';
  return clock(new Date(ts * 1000));
}

/** A clock time for an ISO timestamp, or a hyphen when it is missing or unreadable. */
export function healthClockIso(value: string | null | undefined): string {
  if (!value) return '-';
  const at = new Date(value);
  return Number.isNaN(at.getTime()) ? '-' : clock(at);
}

/** One source's status word from the dashboard's source table. */
export function sourceWord(items: HealthSourceItem[], id: string): string {
  return items.find((item) => item.id === id)?.status ?? '';
}

/** The conjunction list the foot lines use, e.g. "A, B, and C". */
const LIST = new Intl.ListFormat('en-US', { style: 'long', type: 'conjunction' });

/**
 * The desk's health as source rows and plugin rows, plus the one-line count.
 *
 * Every cell is display text: the matrix formats nothing, so a value shows
 * exactly as given.
 */
export function buildHealth(input: HealthInput): HealthView {
  const items = input.sources.items;
  const status = input.sales.status;
  const configured = input.sales.enabled && Boolean(status?.configured);
  // A source wired to the sample set is showing something, and it is not live.
  const workbookSample = sourceWord(items, 'excel-watch') === 'sample';
  const calendarSource = sourceWord(items, 'calendar-bridge');
  const event = input.commitments.status?.keyEvent;

  const sources: HealthRow[] = [
    {
      id: 'excel-watch',
      name: 'Workbook',
      live: configured && !workbookSample && status?.state !== 'unreadable' && status?.state !== 'locked',
      status: workbookSample && configured ? 'sample'
        : !configured ? 'off' : status?.state === 'healthy' || status?.state === 'first' ? 'live' : (status?.state ?? 'off').replace('_', ' '),
      lastRun: healthClock(status?.last_ok_ts ?? null),
      items: configured ? (status?.rowsSeen ?? 0).toLocaleString('en-US') : '-',
    },
    {
      id: 'calendar-bridge',
      name: 'Calendar',
      live: calendarSource === 'connected',
      status: calendarSource === 'connected' ? 'live' : calendarSource === 'sample' ? 'sample' : 'off',
      lastRun: healthClockIso(input.commitments.status?.generatedAt ?? null),
      items: event ? '1' : '-',
    },
    {
      id: 'research-endpoint',
      name: 'AI',
      live: input.research.enabled && sourceWord(items, 'research-endpoint') === 'connected',
      status: input.research.enabled && sourceWord(items, 'research-endpoint') === 'connected' ? 'live' : 'off',
      lastRun: healthClock(input.research.lastAnsweredTs),
      items: '-',
    },
  ];
  const plugins: HealthRow[] = input.plugins.map((card) => {
    const stale = card.payload?.source?.state === 'stale';
    return {
      id: card.id,
      name: card.title,
      live: card.freshness === 'fresh' && !stale,
      status: stale ? 'stale' : card.freshness === 'fresh' ? 'live' : card.payload?.setup ? 'set up' : 'attention',
      // A card that never ran has no checkedAt: say never, not the clock.
      lastRun: card.checkedAt ? healthClockIso(card.checkedAt) : 'never',
      items: card.payload?.setup ? '-' : String(card.payload?.elements?.length ?? 0),
    };
  });
  const live = sources.filter((row) => row.live).length;
  const sample = sources.filter((row) => row.status === 'sample').length;
  // A sample source is showing something, and it is not live, so the header
  // says what it is instead of counting it as a missing live one.
  const sourceMeta = sample > 0
    ? `${sample} of ${sources.length} sources showing sample${live > 0 ? `, ${live} live` : ''}`
    : `${live} of ${sources.length} sources live`;
  return { sources, plugins, sourceMeta };
}

/** The quiet sentence under the matrix: what is not live, and what still reads. */
export function healthFoot(sources: HealthRow[], plugins: HealthRow[]): string {
  const off = sources.filter((row) => !row.live);
  const reading = plugins.filter((row) => row.live);
  if (off.length === 0) return 'Every source answered on its last run.';
  const base = `${LIST.format(off.map((row) => row.name))} ${off.length === 1 ? 'is' : 'are'} not live yet.`;
  return reading.length > 0
    ? `${base} ${LIST.format(reading.map((row) => row.name))} ${reading.length === 1 ? 'reads its own file' : 'read their own files'}.`
    : base;
}

/** Attach one small control to a row without changing the shared builder. */
export function withAction(rows: HealthRow[], id: string, action: ReactNode): HealthRow[] {
  return rows.map((row) => row.id === id ? { ...row, action } : row);
}
