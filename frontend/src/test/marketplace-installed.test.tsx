// Installed rows are server state: a toggle, an update or a purge posts
// once and the list is re-read. No row flips before the server answers.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import MarketplaceApp from '../marketplace/MarketplaceApp';
import { installed, installedResponse, noUndo } from './marketplace-fixtures';

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

const TRACKER_INSTANCES = {
  pluginId: 'ar-aging',
  configBacked: true,
  aliasOf: null,
  setupPluginId: 'ar-aging',
  setupPluginName: 'AR Aging',
  instances: [
    {
      schemaVersion: 1,
      instanceId: 'pipeline',
      name: 'Pipeline',
      source: { kind: 'workbook', path: '/workspace/reports/q4.xlsx', sheet: null, headerRow: 1, range: null },
      tracking: { labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum' },
      confirmedAt: '2026-11-17T10:00:00',
      suggested: false,
    },
    {
      schemaVersion: 1,
      instanceId: 'board-pack',
      name: 'Board pack',
      source: null,
      tracking: { good: 'up' },
      confirmedAt: null,
      suggested: false,
    },
  ],
};

describe('installed plugins', () => {
  beforeEach(() => {
    window.history.replaceState({}, '', '/marketplace/installed');
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    window.history.replaceState({}, '', '/');
  });

  it('renders pinned version, digest, pilot and shared flags, then disables from the response', async () => {
    let record = installed({ shared: true });
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST') {
        expect(url).toBe('/api/marketplace/disable');
        expect(JSON.parse(String(init.body))).toEqual({ id: 'ar-aging' });
        record = installed({ enabled: false, status: { status: 'disabled', cause: '', checked_at: '2026-11-02T10:00:00Z' } });
        return jsonResponse({ id: 'ar-aging', state: 'disabled' });
      }
      return jsonResponse(installedResponse([record]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    expect(await screen.findByRole('heading', { level: 1, name: 'Installed plugins' })).toBeInTheDocument();
    expect(screen.getByText('v1.2.0')).toBeInTheDocument();
    expect(screen.getByText('sha256:aaaaaaaaaaaa')).toBeInTheDocument();
    expect(screen.getByText('Pilot: 2 of 3 views left')).toBeInTheDocument();
    expect(screen.getByText('Pilot: 2 of 3 views left'))
      .toHaveAttribute('title', expect.stringContaining('A view is one dashboard opening'));
    expect(screen.getByText('Pilot: 2 of 3 views left'))
      .toHaveAttribute('title', expect.stringContaining('At zero, the Pilot badge ends'));
    expect(screen.getByText('Shared')).toBeInTheDocument();
    expect(screen.getByText(/2\.0 KB/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Disable' }));
    expect(await screen.findByText('AR Aging is now disabled.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Enable' })).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter((call) => (call[1] as RequestInit | undefined)?.method === 'POST')).toHaveLength(1);
  });

  it('explains the zero pilot state without hiding the existing budget field', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(installedResponse([
      installed({ pilot: { views: 5, remaining: 0 } }),
    ]))));
    render(<MarketplaceApp />);

    const budget = await screen.findByText('Pilot: 0 of 5 views left');
    expect(budget).toHaveAttribute('title', expect.stringContaining('keeps running'));
    expect(budget).toHaveAttribute('title', expect.stringContaining('At zero, the Pilot badge ends'));
  });

  it('offers Roll back only when a prior version exists', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(
      installedResponse([installed({ rollbackAvailable: false })]))));
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    expect(screen.queryByRole('button', { name: 'Roll back' })).not.toBeInTheDocument();
  });

  it('never says Up to date while the plugin is disabled', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(
      installedResponse([installed({ enabled: false })]))));
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    expect(screen.queryByText('Up to date. No update is waiting.')).not.toBeInTheDocument();
    expect(screen.getByText('Updates pause while this plugin is disabled.'))
      .toBeInTheDocument();
  });

  it('explains an attention state that names no cause', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(installedResponse([
      installed({ status: { status: 'attention', cause: '', checked_at: '' } }),
    ]))));
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    expect(screen.getByText("The plugin's last check did not pass. Re-test shows what it finds."))
      .toBeInTheDocument();
  });

  it('offers Configure only where the plugin has settings', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(
      installedResponse([installed({ configBacked: true })]))));
    const first = render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    const configure = screen.getByRole('link', { name: 'Configure' });
    expect(configure).toHaveAttribute('href', '/marketplace/plugin/ar-aging/manage');
    first.unmount();

    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(installedResponse())));
    render(<MarketplaceApp />);
    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    expect(screen.queryByRole('link', { name: 'Configure' })).not.toBeInTheDocument();
  });

  it('marks Purge and Uninstall as destructive without changing their confirmations', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(installedResponse())));
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    expect(screen.getByRole('button', { name: 'Purge data' })).toHaveClass('btn-danger');
    expect(screen.getByRole('button', { name: 'Uninstall' })).toHaveClass('btn-danger');

    await user.click(screen.getByRole('button', { name: 'Purge data' }));
    const purge = screen.getByRole('dialog', { name: 'Purge data for AR Aging' });
    expect(within(purge).getByRole('button', { name: 'Purge data' })).toHaveClass('btn-danger');
    expect(within(purge).getByRole('button', { name: 'Purge data' })).toBeDisabled();
    await user.click(within(purge).getByRole('button', { name: 'Cancel' }));

    await user.click(screen.getByRole('button', { name: 'Uninstall' }));
    const uninstall = screen.getByRole('dialog', { name: 'Uninstall AR Aging' });
    expect(within(uninstall).getByRole('button', { name: 'Uninstall' })).toHaveClass('btn-danger');
  });

  it('states the ledger no-undo answer on the purge confirm and in its result', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST') {
        expect(url).toBe('/api/marketplace/purge-data');
        return jsonResponse({ ok: true, purged: 'ar-aging', undo: noUndo() });
      }
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    await user.click(screen.getByRole('button', { name: 'Purge data' }));
    const dialog = screen.getByRole('dialog', { name: 'Purge data for AR Aging' });
    expect(within(dialog).getByText(/This cannot be undone\./)).toBeInTheDocument();
    await user.type(
      within(dialog).getByLabelText(/Type delete-data:ar-aging to confirm/),
      'delete-data:ar-aging',
    );
    await user.click(within(dialog).getByRole('button', { name: 'Purge data' }));
    expect(await screen.findByText('AR Aging data purged. This cannot be undone.')).toBeInTheDocument();
  });

  it('states the ledger no-undo answer on the uninstall confirm and in its result', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST') {
        expect(url).toBe('/api/marketplace/uninstall');
        return jsonResponse({ ok: true, id: 'ar-aging', undo: noUndo() });
      }
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    await user.click(screen.getByRole('button', { name: 'Uninstall' }));
    const dialog = screen.getByRole('dialog', { name: 'Uninstall AR Aging' });
    expect(within(dialog).getByText(/This cannot be undone\./)).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Uninstall' }));
    expect(await screen.findByText(
      'AR Aging uninstalled. Its data folder was kept. This cannot be undone.')).toBeInTheDocument();
  });

  it('opens an installed tracker instance setup sheet in one click, preloaded with that instance', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === '/api/plugins/ar-aging/instances') return jsonResponse(TRACKER_INSTANCES);
      if (url === '/api/marketplace/decks') return jsonResponse({ decks: [] });
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    const pipeline = await screen.findByRole('rowheader', { name: 'Pipeline' });
    const board = screen.getByRole('rowheader', { name: 'Board pack' });
    expect(within(pipeline.closest('tr') as HTMLElement).getByRole('button', { name: 'Edit Pipeline' })).toBeInTheDocument();
    expect(within(board.closest('tr') as HTMLElement).getByRole('button', { name: 'Edit Board pack' })).toBeInTheDocument();

    await user.click(within(board.closest('tr') as HTMLElement).getByRole('button', { name: 'Edit Board pack' }));
    const dialog = screen.getByRole('dialog', { name: 'Edit Board pack' });
    expect(within(dialog).getByText(/Board pack currently reads Not set up · Needs setup/)).toBeInTheDocument();
    expect(window.location.pathname).toBe('/marketplace/installed');
    expect(fetchMock.mock.calls.some(([input]) => String(input) === '/api/plugins/ar-aging/instances')).toBe(true);
  });

  it('renders no instance Edit row when the installed plugin has no instances', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === '/api/plugins/ar-aging/instances') {
        return jsonResponse({ ...TRACKER_INSTANCES, instances: [] });
      }
      if (url === '/api/marketplace/decks') return jsonResponse({ decks: [] });
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<MarketplaceApp />);

    expect(await screen.findByRole('heading', { level: 2, name: 'AR Aging' })).toBeInTheDocument();
    await waitFor(() => expect(fetchMock.mock.calls.some(
      ([input]) => String(input) === '/api/plugins/ar-aging/instances')).toBe(true));
    expect(screen.queryByRole('button', { name: /^Edit / })).not.toBeInTheDocument();
    expect(screen.queryByRole('rowheader', { name: 'Pipeline' })).not.toBeInTheDocument();
  });

  it('names the desk only on a plugin the desk made', async () => {
    const fetchMock = vi.fn(async () =>
      jsonResponse(installedResponse([installed({ madeBy: 'desk' }), installed()])));
    vi.stubGlobal('fetch', fetchMock);
    render(<MarketplaceApp />);

    expect(await screen.findByRole('heading', { level: 1, name: 'Installed plugins' })).toBeInTheDocument();
    const made = screen.getByText('Made by your desk');
    expect(made).toHaveAttribute('title', expect.stringContaining('spec 034'));
    // A manager-made record carries no line: exactly one made-by chip.
    expect(screen.getAllByText('Made by your desk')).toHaveLength(1);
  });

  it('reviews an update, shows the added scope, then accepts the staged consent', async () => {
    let record = installed({
      update: {
        version: '1.3.0', digest: 'sha256:abc',
        widening: ['filesystem.write: ${workspace}/finance/**'],
        dropping: [],
        scopes: ['filesystem.read: ${workspace}/finance/**', 'filesystem.write: ${workspace}/finance/**'],
      },
    });
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST' && url.endsWith('/update')) {
        record = installed({
          pendingConsent: true,
          update: {
            version: '1.3.0', digest: 'sha256:abc',
            widening: ['filesystem.write: ${workspace}/finance/**'],
            dropping: [],
            scopes: ['filesystem.read: ${workspace}/finance/**', 'filesystem.write: ${workspace}/finance/**'],
          },
        });
        return jsonResponse({ id: 'ar-aging', from: '1.2.0', to: '1.3.0', pendingConsent: true });
      }
      if (init?.method === 'POST' && url.endsWith('/consent')) {
        expect(JSON.parse(String(init.body))).toEqual({ id: 'ar-aging', decision: 'accept' });
        record = installed({ version: '1.3.0', pinned: { version: '1.3.0', sha256: 'b'.repeat(64) } });
        return jsonResponse({ id: 'ar-aging', version: '1.3.0', status: 'installed' });
      }
      return jsonResponse(installedResponse([record]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    await screen.findByText('Update available: v1.3.0.');
    await user.click(screen.getByRole('button', { name: 'Review and update' }));

    const dialog = await screen.findByRole('dialog', { name: 'Review update for AR Aging' });
    expect(within(dialog).getByText('New in this version')).toBeInTheDocument();
    expect(within(dialog).getByText('Writes files matching ${workspace}/finance/**.')).toBeInTheDocument();
    expect(within(dialog).getByText(/This update widens access: 1 new scope marked above./)).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Accept update' }));
    expect(await screen.findByText('AR Aging updated to 1.3.0.')).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('reads a held permission drop as a drop, not a widening', async () => {
    const record = installed({
      pendingConsent: true,
      update: {
        version: '1.3.0', digest: 'sha256:abc',
        widening: [],
        dropping: ['llm.allow: True'],
        scopes: ['llm.allow: False'],
      },
    });
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(installedResponse([record]))));
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    expect(await screen.findByText('The staged version drops 1 scope.')).toBeInTheDocument();
    expect(screen.queryByText(/adds 1 scope/)).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Review update' }));
    const dialog = await screen.findByRole('dialog', { name: 'Review update for AR Aging' });
    expect(within(dialog).getByText('It asks for no new data access.')).toBeInTheDocument();
    expect(within(dialog).getByText('The new version drops 1 scope.')).toBeInTheDocument();
    expect(within(dialog).queryByText(/This update widens access/)).not.toBeInTheDocument();
    expect(within(dialog).queryByText('It asks for no data access.')).not.toBeInTheDocument();
  });

  it('requires the typed delete-data confirmation before purging', async () => {
    let purged = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST') {
        expect(url).toBe('/api/marketplace/purge-data');
        expect(JSON.parse(String(init.body))).toEqual({ id: 'ar-aging', confirm: 'delete-data:ar-aging' });
        purged = true;
        return jsonResponse({ ok: true, purged: 'ar-aging' });
      }
      return jsonResponse(installedResponse(purged ? [] : [installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'AR Aging' });
    await user.click(screen.getByRole('button', { name: 'Purge data' }));

    const dialog = screen.getByRole('dialog', { name: 'Purge data for AR Aging' });
    // A purge is procedural: it mounts no face and the rail face stays.
    expect(dialog.querySelector('[data-face-slot], .face-box')).toBeNull();
    expect(document.querySelector('[data-face-slot="rail"]')).not.toBeNull();
    expect(document.querySelector('[data-face-slot="modal"]')).toBeNull();
    const confirm = within(dialog).getByRole('button', { name: 'Purge data' });
    const field = within(dialog).getByLabelText(/Type delete-data:ar-aging to confirm/);
    const phrase = within(dialog).getByText('delete-data:ar-aging');
    expect(phrase.tagName).toBe('CODE');
    expect(phrase).toHaveAttribute('tabindex', '0');
    expect(phrase).toHaveAttribute('title', 'delete-data:ar-aging');
    expect(confirm).toBeDisabled();

    await user.type(field, 'delete-data:ar-agin');
    expect(confirm).toBeDisabled();
    await user.type(field, 'g');
    expect(confirm).toBeEnabled();
    await user.click(confirm);

    expect(await screen.findByText('AR Aging data purged. This cannot be undone.')).toBeInTheDocument();
    expect(await screen.findByText('Nothing is installed yet.')).toBeInTheDocument();
  });

  it('lists the decks section beside the installed pack, from the decks endpoint', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === '/api/marketplace/decks') {
        return jsonResponse({
          decks: [{
            id: 7, title: 'The Q3 Review', template: 'starter', variant: 'dark',
            status: 'ok', file: 'abc123/deck.pptx', createdAt: 1_766_000_000,
          }],
        });
      }
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<MarketplaceApp />);

    expect(await screen.findByRole('heading', { level: 1, name: 'Installed plugins' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: 'Decks' })).toBeInTheDocument();
    const row = screen.getByRole('link', { name: /Open The Q3 Review/ });
    expect(row).toHaveAttribute('href', '/agents/runs/7/download');
    expect(screen.getByText('starter · dark')).toBeInTheDocument();
  });

  it('says so when the decks read fails, and Retry reads again', async () => {
    let calls = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === '/api/marketplace/decks') {
        calls += 1;
        if (calls === 1) {
          return jsonResponse({ error: 'decks:failed', message: 'the deck list was refused' }, 500);
        }
        return jsonResponse({ decks: [] });
      }
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<MarketplaceApp />);

    const note = await screen.findByRole('alert');
    expect(note).toHaveTextContent('Your decks could not be read');
    expect(note).toHaveTextContent('the deck list was refused');
    await user.click(within(note).getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('No decks yet.')).toBeInTheDocument();
  });

  it('says so plainly when no deck has been written', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === '/api/marketplace/decks') return jsonResponse({ decks: [] });
      return jsonResponse(installedResponse([installed()]));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<MarketplaceApp />);

    expect(await screen.findByRole('heading', { level: 2, name: 'Decks' })).toBeInTheDocument();
    expect(screen.getByText('No decks yet.')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /^Open (?!Agents)/ })).toBeNull();
  });
});
