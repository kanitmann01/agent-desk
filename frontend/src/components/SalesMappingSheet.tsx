// The sales mapping sheet (035-6): which sheet of the sales workbook and
// which columns feed the pipeline figure and the moves table. It sits over
// the bounded grid preview the watch already ships in its status, so the
// workbook never crosses to the browser. A sheet is picked from the
// workbook's declared tabs (a switch probes that sheet's grid), each of
// the five roles is assigned by clicking a column header, and save posts
// the mapping: the save route validates the names against the sheet's
// headers, re-tests the watch, and the parent reloads so the tiles re-read.
// Decline is just closing: an unsaved change never re-tests anything.
import { useState } from 'react';
import type { SalesGrid, SalesMapping, SalesStatus } from '../types';
import Button from './Button';
import ModalSheet from './ModalSheet';
import { announce } from './feedback';
import { useBusy } from './useBusy';
import { getJson, postJson } from '../api';

// The five roles in reading order; `key` is the mapping's own key.
const ROLES = [
  { key: 'deal', label: 'Deal', mark: 'DEAL' },
  { key: 'region', label: 'Region', mark: 'REGION' },
  { key: 'stage', label: 'Stage', mark: 'STAGE' },
  { key: 'amount', label: 'Amount', mark: 'AMOUNT' },
  { key: 'close', label: 'Close date', mark: 'CLOSE' },
] as const;

type RoleKey = (typeof ROLES)[number]['key'];

/** The header name a role points at, by the sheet's own spelling. */
type Assignments = Partial<Record<RoleKey, string>>;

export interface SalesMappingSheetProps {
  status: SalesStatus;
  onClose: () => void;
  /** Runs after a saved mapping: the parent reloads so the tiles re-read. */
  onSaved: () => Promise<void> | void;
  onExpired: () => void;
}

/** One grid cell as display text; numbers show as the sheet has them. */
function cellText(value: string | number | undefined): string {
  return value == null ? '' : String(value);
}

/** The unmapped watch reads the first five columns positionally. */
function positionalAssignments(grid: SalesGrid): Assignments {
  const assignments: Assignments = {};
  const used = new Set<string>();
  ROLES.forEach((role, index) => {
    const name = cellText(grid.columns[index]);
    if (name && !used.has(name)) {
      assignments[role.key] = name;
      used.add(name);
    }
  });
  return assignments;
}

/**
 * The mapping sheet over the bounded grid: pick the sheet, click a
 * header to assign each role, save. The save route validates against
 * the sheet's headers and re-tests, so a mapping the workbook cannot
 * honor never lands; an expired session closes through onExpired.
 */
export default function SalesMappingSheet({ status, onClose, onSaved, onExpired }: SalesMappingSheetProps) {
  // The sheet the grid belongs to: the saved mapping's choice, else the
  // first declared sheet, else the unnamed first-sheet default.
  const [sheetName, setSheetName] = useState(
    status.mapping?.sheet ?? (status.sheets && status.sheets.length > 0 ? status.sheets[0] : ''));
  const [grid, setGrid] = useState<SalesGrid>(status.grid ?? { columns: [], rows: [] });
  const [assignments, setAssignments] = useState<Assignments>(
    status.mapping ? { ...status.mapping.columns } : positionalAssignments(status.grid ?? { columns: [], rows: [] }));
  // A positional prefill is a guess, never a confirmed mapping: ticket 02
  // keeps Save closed until the owner explicitly confirms it.
  const [suggestion, setSuggestion] = useState(
    !status.mapping && Object.keys(positionalAssignments(status.grid ?? { columns: [], rows: [] })).length > 0);
  // The role the next header click assigns (Deal first, in reading order).
  const [activeRole, setActiveRole] = useState<RoleKey>('deal');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  // The column the refused save named, so its header carries the reason.
  const [columnError, setColumnError] = useState<{ column: string; reason: string } | null>(null);
  // The shared 100 ms gate, so a fast request never flashes a busy label.
  const busyShown = useBusy(busy, 100, { quiet: true });

  const headers = grid.columns.map(cellText);
  const chosen = ROLES.map((role) => assignments[role.key]).filter(Boolean) as string[];
  const complete = sheetName !== '' && chosen.length === ROLES.length && new Set(chosen).size === ROLES.length;

  /** Drop assignments the probed sheet's headers cannot honor. */
  function keepKnown(next: Assignments, knownHeaders: string[]): Assignments {
    const kept: Assignments = {};
    for (const role of ROLES) {
      const name = next[role.key];
      if (name && knownHeaders.includes(name)) kept[role.key] = name;
    }
    return kept;
  }

  /**
   * Probe the chosen sheet and read its own grid; the assignments that
   * survive are the ones the new sheet really has, by header name.
   */
  async function chooseSheet(name: string) {
    if (name === sheetName) return;
    setError('');
    setColumnError(null);
    setBusy(true);
    try {
      const res = await getJson(`/sources/excel-watch/mapping?sheet=${encodeURIComponent(name)}`);
      if (res.status === 401) { onExpired(); return; }
      if (!res.ok) {
        setError((res.data as { error?: string }).error || 'The sheet could not be read. Try again.');
        return;
      }
      const payload = res.data as { grid?: SalesGrid };
      const nextGrid = payload.grid ?? { columns: [], rows: [] };
      const knownHeaders = nextGrid.columns.map(cellText);
      const currentEmpty = Object.keys(assignments).length === 0;
      if (currentEmpty) setSuggestion(true);
      setSheetName(name);
      setGrid(nextGrid);
      setAssignments(keepKnown(
        currentEmpty ? positionalAssignments(nextGrid) : assignments,
        knownHeaders,
      ));
    } catch {
      setError('The dashboard could not reach its own server; the sheet was not read. Try again.');
    } finally {
      setBusy(false);
    }
  }

  /**
   * Give the clicked header the active role; clicking a header that
   * already holds the active role clears it, and a header another role
   * held moves to the active role (one column, one role).
   */
  function assign(header: string) {
    setColumnError(null);
    setAssignments((current) => {
      const next: Assignments = {};
      for (const role of ROLES) {
        const held = current[role.key];
        if (held && held !== header) next[role.key] = held;
      }
      if (current[activeRole] !== header) next[activeRole] = header;
      return next;
    });
  }

  /** Save the mapping; the route validates, re-tests and answers the status. */
  async function save() {
    if (!complete || suggestion) return;
    setBusy(true);
    setError('');
    setColumnError(null);
    try {
      const mapping: SalesMapping = {
        sheet: sheetName,
        columns: {
          deal: assignments.deal ?? '',
          region: assignments.region ?? '',
          stage: assignments.stage ?? '',
          amount: assignments.amount ?? '',
          close: assignments.close ?? '',
        },
      };
      const res = await postJson('/sources/excel-watch/mapping', { mapping });
      if (res.status === 401) { onExpired(); return; }
      if (!res.ok) {
        const refusal = res.data as { error?: string; column?: string };
        const reason = refusal.error || 'The mapping was not saved. Try again.';
        setError(reason);
        // The route names the column it refused: show the same sentence
        // beside that header, where the wrong choice was made.
        setColumnError(refusal.column ? { column: refusal.column, reason } : null);
        return;
      }
      announce('The sales mapping was saved and the workbook was re-tested.');
      await onSaved();
      onClose();
    } catch {
      setError('The dashboard could not reach its own server; the mapping was not saved. Try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <ModalSheet open title="Change sales data" onClose={onClose} busy={busy} error={error}>
      <div className="sales-mapping">
        <p className="sales-mapping-lead">
          Pick the sheet and the columns that feed the pipeline figure and the moves.
          Without a saved mapping the first sheet and the first columns are read as always.
        </p>
        {status.mapping_state === 'needs-confirming' && status.mapping_cause ? (
          <p className="cell-foot" role="status" data-mapping-cause>
            The saved mapping does not match this workbook: {status.mapping_cause}.
            Choose the columns again and save to confirm them.
          </p>
        ) : null}
        {suggestion ? (
          <p className="cell-foot" role="status" data-suggested>
            The columns below are a suggestion from the first five columns of the sheet.
            Check each one, then confirm them before saving.
          </p>
        ) : null}
        <div className="sales-mapping-fields">
          <label className="sales-mapping-sheet-label">
            Sheet
            <select
              aria-label="Sheet"
              value={sheetName}
              disabled={busy}
              onChange={(event) => void chooseSheet(event.target.value)}
            >
              {sheetName === '' && (status.sheets ?? []).length === 0 ? (
                <option value="">First sheet</option>
              ) : null}
              {(status.sheets ?? []).map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
          </label>
          <div className="seg" role="radiogroup" aria-label="A click on a column header assigns">
            <span className="seg-label">Header click assigns</span>
            {ROLES.map((role) => (
              <button
                key={role.key}
                type="button"
                role="radio"
                aria-checked={activeRole === role.key}
                className="seg-btn"
                onClick={() => setActiveRole(role.key)}
              >
                {role.label}
              </button>
            ))}
          </div>
        </div>
        <p className="setup-assignment">
          {ROLES.map((role) => (
            <span className="pick-chip" key={role.key} data-role-chip={role.key}>
              <span className="pick-k">{role.mark}</span>
              {assignments[role.key] || 'not chosen'}
              {suggestion && assignments[role.key] ? ' (suggested)' : null}
            </span>
          ))}
        </p>
        {headers.length > 0 ? (
          <div className="sales-mapping-grid-wrap" tabIndex={0} aria-label={`${grid.sheet || 'First sheet'}, first ${grid.rows.length} rows`}>
            <table className="preview-grid sales-map-grid" data-sheet={grid.sheet || ''}>
              <caption className="sr-only">{grid.sheet || 'First sheet'}, first {grid.rows.length} rows</caption>
              <thead>
                <tr>
                  {headers.map((header, index) => {
                    const marks = ROLES.filter((role) => assignments[role.key] === header);
                    return (
                      <th key={`${header}-${index}`} scope="col" className={marks.length > 0 ? 'is-mapped' : ''}>
                        <button type="button" onClick={() => assign(header)} disabled={busy}>
                          {header}
                          {marks.map((role) => (
                            <span className="sales-map-mark" key={role.key} data-role-mark={role.key} aria-hidden="true">{role.mark}</span>
                          ))}
                        </button>
                        {columnError?.column === header ? (
                          <span className="cell-foot" data-column-error={header}>{columnError.reason}</span>
                        ) : null}
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {grid.rows.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex}>{cellText(cell)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="cell-foot">The workbook has not been read yet, so there is no grid to map.</p>
        )}
        <div className="sales-mapping-foot">
          <Button tone="secondary" onClick={onClose} disabled={busy}>Cancel</Button>
          {suggestion ? (
            <Button tone="secondary" onClick={() => setSuggestion(false)} disabled={busy}>
              Confirm these columns
            </Button>
          ) : null}
          <Button
            tone="primary"
            onClick={() => void save()}
            disabled={busy || !complete || suggestion}
            pending={busyShown && busy}
            pendingLabel="Testing..." quiet
          >
            Save and re-test
          </Button>
        </div>
      </div>
    </ModalSheet>
  );
}
