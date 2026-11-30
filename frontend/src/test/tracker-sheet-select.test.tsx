// The tracker setup's sheet select: shown only for a workbook with two or
// more sheets, and choosing one re-requests the preview for that sheet and
// replaces the grid. Driven through the real TrackerSetup, as the dialog is.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import TrackerCard from '../dashboard/TrackerCard';
import type { PluginCard } from '../types';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: async () => body });
}

const DATA_PREVIEW = {
  sheet: 'Data',
  sheets: ['Data', 'Second'],
  headers: ['Region', 'Booked'],
  rows: [['East', '10'], ['West', '5']],
};

const SECOND_PREVIEW = {
  sheet: 'Second',
  sheets: ['Data', 'Second'],
  headers: ['Team', 'Hours'],
  rows: [['Ops', '7'], ['Dev', '3']],
};

function setupCard(): PluginCard {
  return {
    id: 'excel-report',
    title: 'Workbook tracker',
    version: '0.1.0',
    pilot: false,
    state: 'enabled',
    freshness: 'setup',
    cause: '',
    payload: {
      elements: [],
      setup: { pluginId: 'excel-report', instanceId: 'main', name: 'Workbook tracker', step: 'source' },
    },
  };
}

function stubServer(sheets: string[]) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/widgets/settings')) return jsonResponse({ suggest_headers_only: false });
    if (url.endsWith('/pick')) {
      return jsonResponse({ preview: { ...DATA_PREVIEW, sheets } });
    }
    if (url.includes('/preview?sheet=Second')) return jsonResponse({ preview: SECOND_PREVIEW, step: 'columns' });
    if (url.endsWith('/suggest')) return jsonResponse({ available: true, proposals: [] });
    return jsonResponse({}, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

async function openColumnsStep(user: ReturnType<typeof userEvent.setup>) {
  render(<TrackerCard card={setupCard()} onRefetch={async () => {}} onExpired={() => {}} />);
  await user.click(screen.getByRole('button', { name: 'Set up' }));
  const dialog = screen.getByRole('dialog', { name: 'Set up this tracker' });
  await user.click(within(dialog).getByRole('button', { name: 'Open a workbook' }));
  await screen.findByRole('columnheader', { name: 'Booked' });
  return dialog;
}

describe('the tracker sheet select', () => {
  it('is not shown for a workbook with one sheet', async () => {
    const user = userEvent.setup();
    stubServer(['Data']);
    await openColumnsStep(user);
    expect(screen.queryByLabelText('Sheet')).not.toBeInTheDocument();
  });

  it('lists every sheet for a workbook with two or more', async () => {
    const user = userEvent.setup();
    stubServer(['Data', 'Second']);
    await openColumnsStep(user);
    const select = screen.getByLabelText('Sheet') as HTMLSelectElement;
    expect(select.value).toBe('Data');
    expect([...select.options].map((option) => option.value)).toEqual(['Data', 'Second']);
  });

  it('choosing a sheet requests that sheet and replaces the grid', async () => {
    const user = userEvent.setup();
    const fetchMock = stubServer(['Data', 'Second']);
    await openColumnsStep(user);
    await user.selectOptions(screen.getByLabelText('Sheet'), 'Second');
    expect(await screen.findByRole('columnheader', { name: 'Hours' })).toBeInTheDocument();
    expect(screen.queryByRole('columnheader', { name: 'Booked' })).not.toBeInTheDocument();
    const requested = fetchMock.mock.calls.map(([url]) => String(url));
    expect(requested.some((url) => url.endsWith('/preview?sheet=Second'))).toBe(true);
    await waitFor(() => expect(screen.getByLabelText('Sheet')).toHaveValue('Second'));
  });
});
