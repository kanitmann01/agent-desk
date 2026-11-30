import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import TrackerCard from '../dashboard/TrackerCard';
import { resetFaceStore } from '../face/store';
import type { PluginCard } from '../types';

afterEach(() => {
  cleanup();
  resetFaceStore();
  vi.unstubAllGlobals();
});

/** The dialog's own face, beside its heading (spec 029/030). */
function dialogFace(): HTMLElement | null {
  return document.querySelector('[data-face-slot="modal"] .face-box');
}

function dialogMood(): string | null {
  return dialogFace()?.getAttribute('data-mood') ?? null;
}

function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve({
    ok: status < 400,
    status,
    json: async () => body,
  });
}

const setupCard: PluginCard = {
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

// The dialog's failure is its own answer (spec 009, decision 4): the
// sentence below is the server's, rendered verbatim.
const unavailableAnswer = {
  error: 'config:picker-unavailable',
  message: "The file dialog could not open on this computer. Upload the file instead.",
};

const openPreview = {
  sheet: 'Data',
  headers: ['Region', 'Booked'],
  rows: [['East', '10'], ['West', '5']],
};

describe('tracker setup sheet', () => {
  it('offers every sheet and reads Moves through the preview probe', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: { ...openPreview, sheets: ['Pipeline', 'Moves'] } });
      if (target.includes('/preview?sheet=Moves')) return jsonResponse({
        preview: { sheet: 'Moves', sheets: ['Pipeline', 'Moves'], headers: ['Deal', 'Value'], rows: [['Acme', '25']] },
      });
      if (target.endsWith('/suggest')) return jsonResponse({ available: true, proposals: [] });
      if (target.endsWith('/confirm')) return jsonResponse({ step: 'done' });
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    const sheet = await screen.findByLabelText('Sheet');
    expect(within(sheet).getAllByRole('option').map((option) => option.textContent)).toEqual(['Pipeline', 'Moves']);
    await user.selectOptions(sheet, 'Moves');
    expect(await screen.findByRole('columnheader', { name: 'Value' })).toBeInTheDocument();
    expect(screen.queryByRole('columnheader', { name: 'Booked' })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([target]) => String(target).endsWith('/preview?sheet=Moves'))).toBe(true);

    await user.click(screen.getByRole('button', { name: 'Value' }));
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Deal' }));
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    const confirm = fetchMock.mock.calls.find(([target]) => String(target).endsWith('/confirm'))?.[1];
    expect(JSON.parse(String(confirm?.body)).tracking.valueColumn).toBe('Value');
  });

  it('disables Continue while a sheet probe is running', async () => {
    let release = () => {};
    const probe = new Promise<void>((resolve) => { release = resolve; });
    const fetchMock = vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) {
        return jsonResponse({ preview: { ...openPreview, sheets: ['Pipeline', 'Moves'] } });
      }
      if (target.includes('/preview?sheet=Moves')) {
        await probe;
        return jsonResponse({
          preview: { sheet: 'Moves', sheets: ['Pipeline', 'Moves'], headers: ['Deal', 'Value'], rows: [['Acme', '25']] },
        });
      }
      if (target.endsWith('/suggest')) return jsonResponse({ available: true, proposals: [] });
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    await user.click(await screen.findByRole('button', { name: 'Booked' }));
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Region' }));
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled();

    await user.selectOptions(screen.getByLabelText('Sheet'), 'Moves');

    // The old columns still make a valid choice, but the grid under it is
    // being read: Continue must wait for the probe, never confirm a
    // mapping against a sheet it has not seen.
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled();
    release();
    // The new sheet's grid arrives with no columns chosen, so Continue
    // waits for a fresh choice; it enables once the choice is made.
    expect(await screen.findByRole('columnheader', { name: 'Value' })).toBeInTheDocument();
    await user.click(screen.getByRole('radio', { name: 'Value column' }));
    await user.click(screen.getByRole('button', { name: 'Value' }));
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Deal' }));
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled();
  });

  it('refuses a text column for Value twice and keeps the prior mapping', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({
        preview: { sheet: 'Data', headers: ['Region', 'Booked', 'Owner'], rows: [['East', '10', 'Ada'], ['West', '5', 'Bo']] },
      });
      if (target.endsWith('/suggest')) return jsonResponse({ available: true, proposals: [] });
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    await user.click(await screen.findByRole('button', { name: 'Booked' }));

    await user.click(screen.getByRole('button', { name: 'Owner' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      '"Owner" is not a number. Choose a column that holds numbers for Value.',
    );
    expect(screen.getByText('VALUE').parentElement).toHaveTextContent('Booked');

    await user.click(screen.getByRole('button', { name: 'Owner' }));
    expect(screen.getByRole('alert')).toHaveTextContent('"Owner" is not a number');
    expect(screen.getByText('VALUE').parentElement).toHaveTextContent('Booked');
  });

  it('continues only when ready and names the missing column', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) return jsonResponse({ available: true, proposals: [] });
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    const more = await screen.findByRole('button', { name: 'Continue' });
    expect(more).toBeDisabled();
    expect(screen.getByText('Choose a column for Value and a column for Row label before continuing.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Booked' }));
    expect(screen.getByText('Choose a column for Row label before continuing.')).toBeInTheDocument();
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Region' }));
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled();
    expect(screen.queryByText(/before continuing/)).not.toBeInTheDocument();
  });

  it('uses the house file control, not the native input', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (String(url).includes('/widgets/settings')) return jsonResponse({});
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Upload a file instead' }));
    const control = screen.getByLabelText('Workbook file');
    expect(control).toBeVisible();
    expect(control.closest('.setup-field')).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Upload this file' })).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Choose workbook file' })).not.toBeInTheDocument();
  });

  it('opens a workbook, highlights a suggestion, and names the instance', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      if (String(url).includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (String(url).endsWith('/pick')) {
        return jsonResponse({
          preview: {
            sheet: 'Data',
            headers: ['Region', 'Booked'],
            rows: [['East', '10'], ['West', '5']],
          },
        });
      }
      if (String(url).endsWith('/suggest')) {
        return jsonResponse({
          disclosure: 'This sends the column names and up to 5 rows to your AI. The file path stays on this machine.',
          proposal: {
            labelColumn: 'Region',
            valueColumn: 'Booked',
            aggregate: 'sum',
            rows: [0, 1],
            reason: 'Booked looks like the amount; Region groups rows.',
            source: 'heuristic',
          },
        });
      }
      if (String(url).endsWith('/confirm')) {
        return jsonResponse({ step: 'done' });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    const onDone = vi.fn(async () => {});
    render(<TrackerCard card={setupCard} onRefetch={onDone} onExpired={() => {}} />);
    expect(screen.queryByText('PILOT')).toBeNull();
    expect(screen.queryByText(/plugin v/)).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
    expect(await screen.findByText(/Suggested on this machine/)).toBeInTheDocument();
    expect(screen.getByText(/Booked looks like the amount/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Booked by Region, summed/ }));
    const name = screen.getByLabelText('Instance name');
    await user.clear(name);
    await user.type(name, 'Q4 bookings');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(onDone).toHaveBeenCalled();
  });

  it('an outside-workspace refusal offers the honest accept and retries the confirm', async () => {
    const user = userEvent.setup();
    const outsideCalls: string[] = [];
    let confirmCalls = 0;
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (target.endsWith('/pick')) {
        return jsonResponse({
          preview: {
            sheet: 'Data',
            headers: ['Region', 'Booked'],
            rows: [['East', '10'], ['West', '5']],
          },
        });
      }
      if (target.endsWith('/suggest')) {
        return jsonResponse({
          disclosure: 'This sends the column names and up to 5 rows to your AI. The file path stays on this machine.',
          proposal: {
            labelColumn: 'Region',
            valueColumn: 'Booked',
            aggregate: 'sum',
            rows: [0, 1],
            reason: 'Booked looks like the amount; Region groups rows.',
            source: 'heuristic',
          },
        });
      }
      if (target.endsWith('/outside')) {
        outsideCalls.push(target);
        return jsonResponse({ outsideAccepted: true });
      }
      if (target.endsWith('/confirm')) {
        confirmCalls += 1;
        if (confirmCalls === 1) {
          return jsonResponse({ error: 'config:outside-workspace',
                                message: 'That file is outside the workspace. Accept it before confirming.' }, 400);
        }
        return jsonResponse({ step: 'done' });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    const onDone = vi.fn(async () => {});
    render(<TrackerCard card={setupCard} onRefetch={onDone} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
    await user.click(await screen.findByRole('button', { name: /Booked by Region, summed/ }));
    const name = screen.getByLabelText('Instance name');
    await user.clear(name);
    await user.type(name, 'Q4 bookings');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));

    // The refusal becomes the honest inline choice, not a dead end.
    expect(await screen.findByText(/outside the workspace folder/)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Use it anyway' }));

    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(confirmCalls).toBe(2);
    expect(outsideCalls.length).toBe(1);
    expect(outsideCalls[0]).toContain('/instances/main/outside');
  });
  it('opens the sheet from an amber card whose workbook went missing (no setup step on the card)', async () => {
    const user = userEvent.setup();
    const pickCalls: string[] = [];
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      if (String(url).includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (String(url).endsWith('/pick')) {
        pickCalls.push(String(url));
        return jsonResponse({
          preview: { sheet: 'Data', headers: ['Region', 'Booked'], rows: [['East', '10']] },
        });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    // A confirmed tracker whose file moved: the server sends the cause
    // and no payload at all, so the card has no setup step to render.
    const card: PluginCard = {
      id: 'excel-report~main',
      title: 'Q4 bookings',
      version: '0.1.0',
      pilot: false,
      state: 'enabled',
      freshness: 'attention',
      cause: 'no workbook matches reports/*.xlsx',
      pluginId: 'excel-report',
      instanceId: 'main',
      payload: null,
    };
    render(<TrackerCard card={card} onRefetch={async () => {}} onExpired={() => {}} />);
    expect(screen.getByText('no workbook matches reports/*.xlsx')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Set up' }));

    expect(screen.getByRole('dialog', { name: 'Set up this tracker' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    await waitFor(() => expect(pickCalls.length).toBe(1));
    expect(pickCalls[0]).toContain('/api/plugins/excel-report/instances/main/pick');
  });

  it('a dialog that could not open shows the server sentence and opens the recovery block', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      if (String(url).includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (String(url).endsWith('/pick')) {
        return jsonResponse(unavailableAnswer, 503);
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    // A fresh Open step shows the disclosure collapsed.
    expect(screen.getByRole('button', { name: 'Upload a file instead' }))
      .toHaveAttribute('aria-expanded', 'false');
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByText(unavailableAnswer.message)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Upload a file instead' }))
      .toHaveAttribute('aria-expanded', 'true');
    expect(screen.queryByLabelText('Workbook path')).toBeNull();
    expect(screen.getByLabelText('Workbook file')).toBeVisible();
    // The dialog keeps its place and its wording.
    expect(screen.getByRole('button', { name: 'Open a workbook' })).toBeInTheDocument();
  });

  it('has the picker and no free-text path, and a picked workbook lands on the columns step', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (target.endsWith('/pick')) {
        return jsonResponse({ preview: openPreview });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    expect(screen.getByRole('button', { name: 'Open a workbook' })).toBeInTheDocument();
    expect(screen.queryByLabelText('Workbook path')).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Upload a file instead' }));
    expect(screen.queryByLabelText('Workbook path')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Use this path' })).toBeNull();
    expect(screen.getByLabelText('Workbook file')).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
    const pickInit = fetchMock.mock.calls
      .find(([target]) => String(target).endsWith('/pick'))?.[1];
    expect(pickInit?.method).toBe('POST');
    expect(JSON.parse(String(pickInit?.body))).toEqual({ name: 'Workbook tracker' });
  });

  it('a chosen file uploads as octet-stream and lands on the columns step', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (target.endsWith('/pick')) {
        return jsonResponse(unavailableAnswer, 503);
      }
      if (target.endsWith('/instances/main/upload/q4.xlsx')) {
        return jsonResponse({ preview: openPreview });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    const file = new File(['region,booked\nEast,10\n'], 'q4.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    await user.upload(await screen.findByLabelText('Workbook file'), file);
    expect(screen.getByRole('button', { name: 'Upload this file' })).toBeEnabled();
    await user.click(screen.getByRole('button', { name: 'Upload this file' }));

    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
    // A File body is not JSON, so the sent request is read off the mock.
    const uploadCall = fetchMock.mock.calls
      .find(([target]) => String(target).endsWith('/instances/main/upload/q4.xlsx'));
    expect(String(uploadCall?.[0])).toContain('/api/plugins/excel-report/instances/main/upload/q4.xlsx');
    const uploadInit = uploadCall?.[1];
    expect(uploadInit?.method).toBe('POST');
    const headers = uploadInit?.headers as Record<string, string>;
    expect(headers['Content-Type']).toBe('application/octet-stream');
    expect(uploadInit?.body).toBe(file);
  });

  it('a cancelled dialog keeps the block collapsed, and the disclosure still opens it', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      if (String(url).includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (String(url).endsWith('/pick')) {
        return jsonResponse({ error: 'config:cancelled', message: 'No file was opened.' }, 400);
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByText('No file was opened.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Upload a file instead' }))
      .toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByLabelText('Workbook path')).toBeNull();

    // A genuine Cancel is one click away from an upload, never a typed path.
    await user.click(screen.getByRole('button', { name: 'Upload a file instead' }));
    expect(screen.queryByLabelText('Workbook path')).toBeNull();
    expect(screen.getByLabelText('Workbook file')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Upload a file instead' }))
      .toHaveAttribute('aria-expanded', 'true');
  });

  it('says so and unblocks when the server goes unreachable mid-setup', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      if (String(url).includes('/widgets/settings')) {
        return jsonResponse({ suggest_headers_only: false });
      }
      if (String(url).endsWith('/pick')) {
        return jsonResponse({ preview: openPreview });
      }
      // The desk server restarts exactly when Suggest is pressed.
      if (String(url).endsWith('/suggest')) {
        throw new TypeError('network down');
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();

    // The sheet degrades visibly: the error slot names the failure, the
    // failure card beneath it offers the retry, busy clears, and the
    // sheet stays operable instead of wedging on a disabled screen.
    expect(await screen.findByText(
      'The dashboard could not reach its own server; nothing was suggested.',
    )).toBeInTheDocument();
    expect(screen.getByText('The suggestion did not run. Pick the columns yourself, or try it again.'))
      .toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Close dialog' })).toBeEnabled();
  });

  it('sketches the selected chart and posts a time column over every row', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({ suggest_headers_only: false });
      if (target.endsWith('/pick')) {
        return jsonResponse({
          preview: {
            sheet: 'Data',
            headers: ['Region', 'Week', 'Booked'],
            rows: [['East', '2026-01-06', '10']],
          },
        });
      }
      if (target.endsWith('/suggest')) return jsonResponse({ disclosure: '', proposal: null });
      if (target.endsWith('/confirm')) return jsonResponse({ step: 'done' });
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('img', { name: 'The metric, each reading, as a line' })).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: 'Your AI' })).toHaveAttribute('href', '/settings');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Chart'), 'column');
    expect(screen.getByRole('img', { name: 'The metric, each reading, as columns' })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Chart'), 'area');
    await user.click(screen.getByRole('button', { name: 'Booked' }));
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Region' }));
    await user.selectOptions(screen.getByLabelText('Time column'), 'Week');
    await user.click(screen.getByRole('button', { name: 'Clear' }));
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    expect(screen.getByRole('img', { name: 'Booked, by Week, as an area' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    const confirm = fetchMock.mock.calls.find(([target]) => String(target).endsWith('/confirm'))?.[1];
    expect(JSON.parse(String(confirm?.body)).tracking).toMatchObject({
      labelColumn: 'Region',
      valueColumn: 'Booked',
      dateColumn: 'Week',
      chart: 'area',
      rows: null,
    });
  });

  it('shows a loading line while the columns are being chosen', async () => {
    const user = userEvent.setup();
    let release: (value: unknown) => void = () => {};
    const pending = new Promise((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        await pending;
        return jsonResponse({
          proposal: {
            labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum',
            reason: 'Booked looks like the amount.', source: 'model',
          },
        });
      }
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('status')).toHaveTextContent('Choosing the columns');
    release(undefined);
    expect(await screen.findByRole('button', { name: /Booked by Region, summed/ })).toBeInTheDocument();
    expect(screen.queryByText('Choosing the columns')).not.toBeInTheDocument();
  });

  it('renders the choosing line above the grid while the suggestion runs', async () => {
    const user = userEvent.setup();
    let release: (value: unknown) => void = () => {};
    const pending = new Promise((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        await pending;
        return jsonResponse({ available: true, proposals: [] });
      }
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    // The working line leads the choose step: it is mounted before the
    // grid in document order, so a manager scanning headers sees it.
    const status = await screen.findByRole('status');
    expect(status).toHaveTextContent('Choosing the columns');
    const grid = screen.getByRole('columnheader', { name: 'Booked' });
    expect(status.compareDocumentPosition(grid) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    release(undefined);
    await waitFor(() => expect(screen.queryByText('Choosing the columns')).not.toBeInTheDocument());
  });

  it('an open answer without a preview fails honestly, and the retry still works', async () => {
    const user = userEvent.setup();
    let broken = true;
    const fetchMock = vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) {
        // A 200 whose body is not the preview envelope: an older server
        // behind a newer bundle, or a proxy rewrite.
        if (broken) return jsonResponse({ note: 'not the preview envelope' });
        return jsonResponse({ preview: openPreview });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    // The malformed answer is an honest failure, not a wedge: the sentence
    // shows, the sheet stays mounted on the Open step, and the retry lives.
    expect(await screen.findByText(
      'The file opened, but its preview did not arrive intact. Try opening it again.',
    )).toBeInTheDocument();
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    const retry = screen.getByRole('button', { name: 'Open a workbook' });
    expect(retry).toBeEnabled();

    broken = false;
    await user.click(retry);
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
  });

  it('a refused confirm can go back to the columns with the selection intact', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) return jsonResponse({ available: true, proposals: [] });
      if (target.endsWith('/confirm')) {
        return jsonResponse({
          error: 'config:not-granted',
          message: 'That selection names rows the file does not have. Open the file again.',
        }, 400);
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();

    // A deliberate choice: one row only, Booked as the value, Region as the label.
    await user.click(screen.getByRole('button', { name: 'Clear' }));
    await user.click(screen.getByLabelText('Track row 1'));
    await user.click(screen.getByRole('button', { name: 'Booked' }));
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Region' }));
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByRole('alert'))
      .toHaveTextContent('That selection names rows the file does not have.');

    // The refusal is not a dead end: back keeps the preview, the columns
    // and the rows exactly as they were.
    await user.click(screen.getByRole('button', { name: 'Back to the columns' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
    expect(screen.getByText('VALUE').parentElement).toHaveTextContent('Booked');
    expect(screen.getByText('LABEL').parentElement).toHaveTextContent('Region');
    expect(screen.getByLabelText('Track row 1')).toBeChecked();
    expect(screen.getByLabelText('Track row 2')).not.toBeChecked();

    // And the walk still moves forward from the restored choice.
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    expect(screen.getByLabelText('Instance name')).toBeInTheDocument();
  });

  it('two proposed readings render as buttons with reasons, and picking one adopts and advances', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        return jsonResponse({
          disclosure: 'This sends the column names and up to 5 rows to your AI. The file path stays on this machine.',
          proposals: [
            {
              labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum',
              reason: 'Booked looks like the amount; Region groups rows.', source: 'model',
            },
            {
              labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'max',
              reason: 'The largest single booking is the number a manager asks about.', source: 'model',
            },
          ],
        });
      }
      if (target.endsWith('/confirm')) return jsonResponse({ step: 'done' });
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    const onDone = vi.fn(async () => {});
    render(<TrackerCard card={setupCard} onRefetch={onDone} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();

    // Each reading is one button labelled with its pairing, its reason as
    // the sub-line, and the disclosure sentence above them.
    expect(await screen.findByRole('button', { name: /Booked by Region, summed/ }))
      .toHaveTextContent('Booked looks like the amount');
    expect(screen.getByRole('button', { name: /Booked by Region, the highest/ }))
      .toHaveTextContent('The largest single booking');
    expect(screen.getByText(/This sends the column names and up to 5 rows/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Booked by Region, the highest/ }));
    expect(screen.getByLabelText('Instance name')).toBeInTheDocument();
    // The reading's pairing names the summary; the rows are still the
    // user's to pick, and the naming step says every row for now.
    expect(screen.getByText(/Booked by Region · every row/)).toBeInTheDocument();
    const name = screen.getByLabelText('Instance name');
    await user.clear(name);
    await user.type(name, 'Q4 bookings');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
  });

  it('declining the proposals stays on the choose step with the grid and Continue', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        return jsonResponse({
          available: true,
          proposals: [
            { labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum', reason: 'Booked looks like the amount.', source: 'model' },
            { labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'latest', reason: 'The most recent reading of Booked.', source: 'model' },
          ],
        });
      }
      if (target.endsWith('/confirm')) return jsonResponse({ step: 'done' });
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    const onDone = vi.fn(async () => {});
    render(<TrackerCard card={setupCard} onRefetch={onDone} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();

    // Decline puts the proposals away without jumping.
    await user.click(await screen.findByRole('button', { name: "I'll choose the columns" }));
    expect(screen.queryByRole('button', { name: /Booked by Region, summed/ })).not.toBeInTheDocument();

    // The user assigns the columns themselves on the very same grid, and
    // the choose step's own Continue moves the walk when they are ready.
    await user.click(screen.getByRole('button', { name: 'Booked' }));
    await user.click(screen.getByRole('radio', { name: 'Row label' }));
    await user.click(screen.getByRole('button', { name: 'Region' }));
    expect(screen.getByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();
    expect(screen.getByText('VALUE').parentElement).toHaveTextContent('Booked');
    expect(screen.getByText('LABEL').parentElement).toHaveTextContent('Region');
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    expect(screen.getByLabelText('Instance name')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Instance name'), 'Q4 bookings');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
  });

  it('a failed suggestion shows its failure and the retry recovers', async () => {
    const user = userEvent.setup();
    let broken = true;
    const fetchMock = vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        if (broken) {
          return jsonResponse({ error: 'config:suggest-failed', message: 'The endpoint failed: the model never answered.' }, 500);
        }
        return jsonResponse({
          available: true,
          proposals: [
            { labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum', reason: 'Booked looks like the amount.', source: 'model' },
          ],
        });
      }
      return jsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));
    expect(await screen.findByRole('columnheader', { name: 'Booked' })).toBeInTheDocument();

    // A 500 on the suggestion is not swallowed: its sentence lands in the
    // error slot and the failure card offers the way forward.
    expect(await screen.findByText('The endpoint failed: the model never answered.')).toBeInTheDocument();
    expect(screen.getByText('The suggestion did not run. Pick the columns yourself, or try it again.')).toBeInTheDocument();

    broken = false;
    await user.click(screen.getByRole('button', { name: 'Try the suggestion again' }));
    expect(await screen.findByRole('button', { name: /Booked by Region, summed/ })).toBeInTheDocument();
    expect(screen.queryByText('The suggestion did not run. Pick the columns yourself, or try it again.'))
      .not.toBeInTheDocument();
  });

  // The dialog's own face (spec 029 user story 22, spec 030 "the two
  // working dialogs"). One test per state the ticket names.
  it('gives the dialog face thinking while the columns are chosen', async () => {
    const user = userEvent.setup();
    let release: (value: unknown) => void = () => {};
    const pending = new Promise((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        await pending;
        return jsonResponse({
          proposal: {
            labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum',
            reason: 'Booked looks like the amount.', source: 'model',
          },
        });
      }
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    await waitFor(() => expect(dialogMood()).toBe('thinking'));
    expect(document.querySelector('[data-face-slot="rail"]')).toBeNull();

    release(undefined);
    expect(await screen.findByRole('button', { name: /Booked by Region, summed/ })).toBeInTheDocument();
  });

  it('gives the dialog face done when a proposal is ready', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        return jsonResponse({
          proposal: {
            labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum',
            reason: 'Booked looks like the amount.', source: 'model',
          },
        });
      }
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByRole('button', { name: /Booked by Region, summed/ })).toBeInTheDocument();
    await waitFor(() => expect(dialogMood()).toBe('done'));
  });

  it('gives the dialog face blocked, with the cause, when the suggestion fails', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) throw new TypeError('network down');
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByText(
      'The dashboard could not reach its own server; nothing was suggested.',
    )).toBeInTheDocument();
    await waitFor(() => expect(dialogMood()).toBe('blocked'));
    expect(dialogFace()).toHaveAttribute('title', expect.stringContaining('nothing was suggested'));
  });

  it('holds blocked with the server cause when the suggestion answers 500', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        return jsonResponse({
          error: 'config:workbook-unreadable',
          message: 'The workbook could not be read. Check that the file still opens.',
        }, 500);
      }
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByText(
      'The workbook could not be read. Check that the file still opens.',
    )).toBeInTheDocument();
    await waitFor(() => expect(dialogMood()).toBe('blocked'));
    expect(dialogFace()).toHaveAttribute(
      'title', expect.stringContaining('The workbook could not be read'));
  });

  it('holds blocked with an honest sentence when a 400 names no message', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) {
        return jsonResponse({ error: 'config:missing-file' }, 400);
      }
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByText('The suggestion did not run.')).toBeInTheDocument();
    await waitFor(() => expect(dialogMood()).toBe('blocked'));
    expect(dialogFace()).toHaveAttribute(
      'title', expect.stringContaining('The suggestion did not run.'));
  });

  it('leaves the dialog face idle with the hint when no model is configured', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview: openPreview });
      if (target.endsWith('/suggest')) return jsonResponse({ proposal: null, available: false });
      return jsonResponse({}, 404);
    }));
    render(<TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />);
    await user.click(screen.getByRole('button', { name: 'Set up' }));
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    expect(await screen.findByRole('link', { name: 'Your AI' })).toHaveAttribute('href', '/settings');
    await waitFor(() => expect(dialogMood()).toBe('idle'));
  });
});
