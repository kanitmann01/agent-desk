// Ticket 035-6: the mapping sheet over the watch's bounded grid preview.
// The sheet picker lists the workbook's declared sheets (a switch probes
// that sheet's grid), a role chip picks which role the next header click
// assigns, save posts the mapping and re-tests through the parent's
// reload, and decline closes without any request: an unsaved change never
// re-tests. The configured Pipeline tile's Change data control opens it.
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Brief from '../dashboard/Brief';
import SalesMappingSheet from '../components/SalesMappingSheet';
import type { DashboardData, SalesStatus } from '../types';

const NOOP = () => {};

const GRID_STATUS: SalesStatus = {
  configured: true,
  state: 'healthy',
  path: 'C:\\books\\Q4-sales.xlsx',
  rowsSeen: 2,
  sheets: ['Sales rows', 'Archive notes'],
  grid: {
    sheet: 'Sales rows',
    columns: ['Stage', 'Deal', 'Amount', 'Region', 'Close date'],
    rows: [
      ['Negotiate', 'Acme', 41000, 'West', '2027-01-15'],
      ['Propose', 'Bolt', 9000, 'East', '2027-02-01'],
    ],
  },
  mapping: null,
};

const MAPPED_STATUS: SalesStatus = {
  ...GRID_STATUS,
  mapping: {
    sheet: 'Sales rows',
    columns: { deal: 'Deal', region: 'Region', stage: 'Stage', amount: 'Amount', close: 'Close date' },
  },
};

// Six columns, so a manual click can keep all five roles assigned: the
// confirmation must still be the owner's, not a side effect of a click.
const SIX_COLUMN_STATUS: SalesStatus = {
  ...GRID_STATUS,
  grid: {
    sheet: 'Sales rows',
    columns: ['Stage', 'Deal', 'Amount', 'Region', 'Close date', 'Notes'],
    rows: [['Negotiate', 'Acme', 41000, 'West', '2027-01-15', 'keep']],
  },
};

const BASE: DashboardData = {
  version: '0.0.0-test',
  flags: { excelEnabled: true, calendarEnabled: true, endpointEnabled: true },
  sources: {
    connected: 1,
    total: 3,
    items: [{ id: 'excel-watch', status: 'connected', detail: '' }],
  },
  sales: { enabled: true, mode: 'live', status: GRID_STATUS },
  commitments: { enabled: true, mode: 'unavailable', status: null },
  research: { enabled: true, lastAnsweredTs: null },
  inbox: { waiting: 0 },
  skills: [],
  layout: { cards: [{ key: 'sales', title: null }, { key: 'commitments', title: null }] },
  plugins: { cards: [] },
};

const NOOP_REFETCH = async () => {};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

/** Stub the two calls the sheet can make: the probe read and the save. */
function stubApi(probe?: { columns: string[]; sheet?: string }) {
  const calls: Array<{ url: string; body?: unknown }> = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (url.startsWith('/sources/excel-watch/mapping?sheet=')) {
      return Response.json({
        mapping: null,
        sheets: ['Sales rows', 'Archive notes'],
        grid: {
          sheet: probe?.sheet ?? 'Archive notes',
          columns: probe?.columns ?? ['Notes', 'kept here'],
          rows: [['not pipeline data', 1]],
        },
      });
    }
    return Response.json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return calls;
}

function chip(role: string): string {
  const node = document.querySelector(`[data-role-chip="${role}"]`);
  return node ? (node.textContent ?? '') : '';
}

function headerOf(name: string): HTMLElement {
  const button = screen.getByRole('button', { name });
  return button as HTMLElement;
}

describe('the sales mapping sheet', () => {
  it('lists the workbook sheets in the picker and renders the grid', () => {
    render(<SalesMappingSheet status={GRID_STATUS} onClose={NOOP} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    const picker = screen.getByLabelText('Sheet') as HTMLSelectElement;
    const options = Array.from(picker.options).map((option) => option.text);
    expect(options).toEqual(['Sales rows', 'Archive notes']);
    expect(picker.value).toBe('Sales rows');
    // The bounded preview is the mapping surface: headers as buttons,
    // the rows under them.
    expect(headerOf('Stage')).toBeInTheDocument();
    expect(screen.getByText('Acme')).toBeInTheDocument();
    expect(screen.getByText('2027-02-01')).toBeInTheDocument();
  });

  it('pre-fills from a saved mapping', () => {
    render(<SalesMappingSheet status={MAPPED_STATUS} onClose={NOOP} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    expect(chip('deal')).toContain('Deal');
    expect(chip('amount')).toContain('Amount');
    expect(chip('close')).toContain('Close date');
    // The headers carry their role's mark.
    expect(headerOf('Stage').querySelector('[data-role-mark]')?.textContent).toBe('STAGE');
  });

  it('assigns roles by header clicks and refuses nothing until saved', async () => {
    const user = userEvent.setup();
    const calls = stubApi();
    const onSaved = vi.fn(async () => {});
    const onClose = vi.fn();
    render(<SalesMappingSheet status={GRID_STATUS} onClose={onClose} onSaved={onSaved} onExpired={NOOP} />);
    // Deal is the active role first: one click on a header assigns it.
    await user.click(headerOf('Deal'));
    expect(chip('deal')).toContain('Deal');
    await user.click(screen.getByRole('radio', { name: 'Amount' }));
    await user.click(headerOf('Amount'));
    expect(chip('amount')).toContain('Amount');
    await user.click(screen.getByRole('radio', { name: 'Region' }));
    await user.click(headerOf('Region'));
    expect(chip('region')).toContain('Region');
    await user.click(screen.getByRole('radio', { name: 'Stage' }));
    await user.click(headerOf('Stage'));
    expect(chip('stage')).toContain('Stage');
    // Close date is already assigned by the positional default.
    expect(chip('close')).toContain('Close date');
    // One column serves one role: assigning Stage to a header Deal held
    // takes it away from Deal.
    await user.click(screen.getByRole('radio', { name: 'Deal' }));
    await user.click(headerOf('Stage'));
    expect(chip('deal')).toContain('Stage');
    expect(chip('stage')).not.toContain('Stage');
    // Stage takes the header Deal just freed.
    await user.click(screen.getByRole('radio', { name: 'Stage' }));
    await user.click(headerOf('Deal'));
    expect(chip('stage')).toContain('Deal');
    // The prefill was a suggestion: the owner confirms it before Save.
    expect(screen.getByRole('button', { name: 'Save and re-test' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Confirm these columns' }));
    // Nothing was posted yet: only a save talks to the server.
    expect(calls).toEqual([]);
    await user.click(screen.getByRole('button', { name: 'Save and re-test' }));
    expect(calls.map((call) => call.url)).toEqual(['/sources/excel-watch/mapping']);
    expect(calls[0].body).toEqual({
      mapping: {
        sheet: 'Sales rows',
        columns: { deal: 'Stage', region: 'Region', stage: 'Deal', amount: 'Amount', close: 'Close date' },
      },
    });
  });

  it('save re-tests through the parent reload and closes the sheet', async () => {
    const user = userEvent.setup();
    stubApi();
    const onSaved = vi.fn(async () => {});
    const onClose = vi.fn();
    render(<SalesMappingSheet status={MAPPED_STATUS} onClose={onClose} onSaved={onSaved} onExpired={NOOP} />);
    await user.click(screen.getByRole('button', { name: 'Save and re-test' }));
    await vi.waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(onClose).toHaveBeenCalled();
  });

  it('a refused save shows the server reason and stays open', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () => Response.json({ error: 'no column named "Colour" on sheet "Sales rows"' }, { status: 400 }));
    vi.stubGlobal('fetch', fetchMock);
    const onClose = vi.fn();
    render(<SalesMappingSheet status={MAPPED_STATUS} onClose={onClose} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    await user.click(screen.getByRole('button', { name: 'Save and re-test' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('no column named "Colour"');
    expect(onClose).not.toHaveBeenCalled();
  });

  it('decline closes without any request: an unsaved change never re-tests', async () => {
    const user = userEvent.setup();
    const calls = stubApi();
    const onClose = vi.fn();
    render(<SalesMappingSheet status={GRID_STATUS} onClose={onClose} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    await user.click(headerOf('Deal'));
    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onClose).toHaveBeenCalled();
    expect(calls).toEqual([]);
  });

  it('switching sheets probes that sheet and keeps only its real assignments', async () => {
    const user = userEvent.setup();
    stubApi({ columns: ['Notes', 'Deal'], sheet: 'Archive notes' });
    render(<SalesMappingSheet status={MAPPED_STATUS} onClose={NOOP} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    await user.selectOptions(screen.getByLabelText('Sheet'), 'Archive notes');
    const probe = screen.getByLabelText('Sheet');
    void probe;
    await screen.findByText('not pipeline data');
    // The probe named its sheet and the grid followed it.
    expect(document.querySelector('.sales-map-grid')?.getAttribute('data-sheet')).toBe('Archive notes');
    // Amount, Stage and Close date are not on the probed sheet: those
    // assignments drop; Deal survives by name.
    expect(chip('deal')).toContain('Deal');
    expect(chip('amount')).not.toContain('Amount');
  });

  it('shows the positional prefill as a suggestion that Save cannot skip', async () => {
    const user = userEvent.setup();
    const calls = stubApi();
    render(<SalesMappingSheet status={SIX_COLUMN_STATUS} onClose={NOOP} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    expect(screen.getByText(/suggestion from the first five columns/i)).toBeInTheDocument();
    expect(chip('amount')).toContain('suggested');
    const save = screen.getByRole('button', { name: 'Save and re-test' });
    expect(save).toBeDisabled();
    // Checking one column by hand does not confirm the four others.
    await user.click(headerOf('Notes'));
    expect(screen.getByRole('button', { name: 'Save and re-test' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Confirm these columns' }));
    expect(screen.getByRole('button', { name: 'Save and re-test' })).toBeEnabled();
    expect(calls).toEqual([]);
  });

  it('shows a refused amount reason next to the offending column', async () => {
    const user = userEvent.setup();
    const reason = 'no numeric value in the amount column "Stage" on sheet "Sales rows"; choose the column that holds deal amounts';
    const fetchMock = vi.fn(async () => Response.json({ error: reason, column: 'Stage' }, { status: 400 }));
    vi.stubGlobal('fetch', fetchMock);
    render(<SalesMappingSheet status={MAPPED_STATUS} onClose={NOOP} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    await user.click(screen.getByRole('button', { name: 'Save and re-test' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('no numeric value');
    await vi.waitFor(() => {
      expect(document.querySelector('[data-column-error="Stage"]')?.textContent).toBe(reason);
    });
    const header = screen.getByRole('columnheader', { name: /Stage/ });
    expect(header).toContainElement(document.querySelector('[data-column-error="Stage"]'));
  });

  it('shows why a saved mapping needs confirming before it is used', () => {
    const needsConfirming: SalesStatus = {
      ...MAPPED_STATUS,
      state: 'needs-confirming',
      cause: 'no column named "Region" on sheet "Sales rows"',
      mapping_state: 'needs-confirming',
      mapping_cause: 'no column named "Region" on sheet "Sales rows"',
    };
    render(<SalesMappingSheet status={needsConfirming} onClose={NOOP} onSaved={NOOP_REFETCH} onExpired={NOOP} />);
    expect(screen.getByText(/does not match this workbook/i)).toHaveTextContent('Region');
    // The saved mapping is not the positional guess: its Save stays available
    // so the owner can correct and confirm it.
    expect(screen.getByRole('button', { name: 'Save and re-test' })).toBeEnabled();
  });

  it('opens from the configured Pipeline tile as Change data', async () => {
    const user = userEvent.setup();
    render(<Brief data={BASE} onRefetch={NOOP_REFETCH} onExpired={NOOP} setupDismissed onDismissSetup={NOOP} />);
    const hero = document.querySelector('.cell-hero') as HTMLElement;
    expect(within(hero).getByRole('button', { name: 'Change data (mapping)' })).toBeInTheDocument();
    await user.click(within(hero).getByRole('button', { name: 'Change data (mapping)' }));
    expect(screen.getByRole('dialog', { name: 'Change sales data' })).toBeInTheDocument();
    // The workbook walk stays a separate control beside it.
    expect(within(hero).getByRole('button', { name: 'Change workbook (file)' })).toBeInTheDocument();
  });
});
