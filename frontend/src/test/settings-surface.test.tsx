import { act, cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import SettingsApp from '../settings/SettingsApp';
import type { ActivityDocument, SettingsDocument } from '../settings/types';

// The settings surface's component suite (036-1): every section renders
// from the real document shape, and every action posts the existing
// endpoint, answers in place, and rolls back honestly on a refusal.

interface Deferred<T> {
  promise: Promise<T>;
  release: (value: T) => void;
}

function deferred<T>(): Deferred<T> {
  let release: (value: T) => void = () => {};
  const promise = new Promise<T>((resolve) => { release = resolve; });
  return { promise, release };
}

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function requestBody(init?: RequestInit): Record<string, unknown> {
  return JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>;
}

const connection = {
  id: 'conn-1',
  label: 'Desk AI',
  provider: 'openai',
  baseUrl: 'https://api.openai.example/v1',
  model: 'gpt-4o-mini',
  maskedKey: 'sk-abcd…6789',
  headers: {},
  isDefault: true,
  enabled: true,
  status: 'unknown',
  lastError: '',
  lastCheckedAt: 1_700_000_000,
  lastUsedAt: null,
  models: ['gpt-4o-mini', 'gpt-4.1-mini'],
  modelsFetchedAt: 1_700_000_000,
  createdAt: 1_700_000_000,
  updatedAt: 1_700_000_000,
  lastCall: { last: 'never' },
};

export function settingsDocument(overrides: Partial<SettingsDocument> = {}): SettingsDocument {
  return {
    version: 'test',
    sections: ['ai', 'tools', 'memory', 'preferences', 'activity', 'advanced', 'diagnostics'],
    notice: '',
    noticeKind: 'status',
    ai: { connected: true, label: 'Desk AI', model: 'gpt-4o-mini', lastCallFailed: false },
    presets: [
      { id: 'openai', name: 'OpenAI', baseUrl: 'https://api.openai.example/v1', consoleUrl: 'https://keys.example', keyOptional: false, defaultModel: 'gpt-4o-mini', local: false },
      { id: 'ollama', name: 'Ollama', baseUrl: 'http://127.0.0.1:11434/v1', consoleUrl: '', keyOptional: true, defaultModel: '', local: true },
      { id: 'custom', name: 'Custom', baseUrl: '', consoleUrl: '', keyOptional: false, defaultModel: '', local: false },
    ],
    jobLabels: { default: 'Everything else', assistant: 'Assistant', 'research-web': 'Web research' },
    connections: [connection],
    connectionsNotice: '',
    keychainAvailable: true,
    editingConnection: null,
    bindings: [{ job: 'research-web', connectionId: 'conn-1', model: '', updatedAt: 1 }],
    mailFolder: 'C:/mail-exports',
    mailSelfAddress: '',
    mailFetch: { lastResult: 'ok', lastRunTs: 1_700_000_000, collector: 'windows', written: 2 },
    calendarFetch: null,
    excelStatus: { path: 'D:/sales.xlsx', rowsSeen: 41, configured: true, state: 'healthy', last_ok_ts: 1_700_000_000, sheets: ['Sales'], mapping: { sheet: 'Sales', columns: { deal: 'A' } }, grid: { columns: ['A', 'B'] } },
    calendarStatus: { state: 'ok', path: 'D:/calendar.json', generatedAt: '2026-11-24T15:05:00', keyEvent: { id: 'evt-1', subject: 'Pipeline review', start: '2026-11-24T16:00:00', end: '2026-11-24T17:00:00', location: 'Room A', attendees: 3 } },
    sources: {
      connected: 2,
      total: 3,
      items: [
        { id: 'excel-watch', status: 'connected', detail: '' },
        { id: 'calendar-bridge', status: 'connected', detail: '' },
        { id: 'research-endpoint', status: 'not_connected', detail: '' },
      ],
    },
    research: { enabled: true, lastAnsweredTs: 1_700_000_500 },
    plugins: {
      cards: [
        { id: 'p1', title: 'Invoice tracker', version: '1.2.0', pilot: false, state: 'active', freshness: 'attention', cause: 'data source has not run', payload: { elements: [] } },
        { id: 'p2', title: 'Competitor Watch', version: '1.0.0', pilot: false, state: 'active', freshness: 'fresh', cause: '', checkedAt: '2026-11-24T15:05:00', payload: { elements: [{ kind: 'text', text: 'one' }], source: { state: 'stale' } } },
      ],
    },
    settings: {
      excel_enabled: true, calendar_enabled: true, endpoint_enabled: true,
      quiet_hours: false, daily_cap: 3, mail_enabled: false, mail_feeder: false,
      calendar_feeder: false, sample_data: false, semantic_memory: true,
      suggest_headers_only: true, plugin_instance_cap: 6, recommendations: true,
      recommend_deadlines: true, recommend_meetings: true, recommend_horizon_days: 30,
      recommend_model_rank: true, recommend_threshold: 7, autonomy: true,
      agent_loop_minutes: 60, auto_update: false, auto_update_plugins: false,
      learn_topics: true, learn_profile: true, memory_capture: true,
      memory_auto_approve: true, memory_capture_assistant: true,
      memory_capture_research: true, memory_capture_workbook: true,
      memory_capture_agents: true, skills_auto_create: true, skills_auto_refine: true,
      skills_curator: true, plugins_auto_create: true, update_channel: '',
      registry_path: '', extra_allowed_hosts: '', assistant_timeout_s: '60',
      presentation_timeout_s: '120',
    },
    endpointStatus: { configured: true, last: 'ok', presentationTimeout: '120', assistantTimeout: '60' },
    preferences: { chart: 'auto', replyTone: 'direct', replyLength: 'one-line', insightDensity: 'normal', focusTopics: ['renewals'], prepMinutes: 15 },
    preferenceNotice: '',
    learned: { focusTopics: [{ topic: 'renewals', learnedFrom: { asks: 6 } }], entries: [{ id: 'e1', text: 'Works with Harborlight', ts: 1_700_000_000 }] },
    deskCheck: { ranTs: 1_700_000_000, findings: [{ id: 'folder', title: 'No mail folder', cause: 'Pick the folder.', fix: 'auto', fixLabel: 'Fix it' }] },
    agentLoop: { running: false, lastRunTs: 1_700_000_000, nextRunTs: 1_700_003_600, lastSteps: [{ name: 'desk-check', ok: true, ms: 12, note: 'done' }] },
    update: { current: '1.2.3', available: '', lastResult: 'none', lastCause: '', lastCheckTs: null },
    registryStatus: { ok: true, path: 'D:/registry', origin: 'checkout', message: '', saved_path: '' },
    extraHosts: '',
    serverPort: 8765,
    auditEntries: [
      { ts: 1_700_000_100, action: 'settings.toggle', target: 'quiet_hours', status: 'ok', detail: 'on' },
      { ts: 1_700_000_090, action: 'inbox.approved', target: 'card-9', status: 'ok', detail: 'approved' },
      { ts: 1_700_000_080, action: 'llm.ask', target: 'assistant', status: 'error', detail: 'timeout' },
    ],
    auditTotal: 3,
    asks: [
      { ts: 1_700_000_000, kind: 'research', text: 'What changed?' },
      { ts: 1_700_000_010, kind: 'assistant', text: 'And the pipelines?' },
      { ts: 1_700_000_020, kind: 'research', text: 'Renewal dates?' },
    ],
    skills: [{
      id: 7, name: 'weekly-numbers', description: 'The weekly numbers', prompt: 'Summarize the week',
      active: true, pinned: false, created_by: 'agent', state: 'active', use_count: 3,
      history: [{ version: 1, active: true }],
    }],
    curatorLastRun: null,
    ...overrides,
  };
}

export function activityDocument(overrides: Partial<ActivityDocument> = {}): ActivityDocument {
  return {
    version: 'test',
    notice: '',
    noticeKind: 'alert',
    entries: [
      { ts: 1_700_000_100, action: 'settings.toggle', target: 'quiet_hours', status: 'ok', detail: 'on' },
      { ts: 1_700_000_090, action: 'inbox.approved', target: 'card-9', status: 'ok', detail: 'approved' },
      { ts: 1_700_000_080, action: 'llm.ask', target: 'assistant', status: 'error', detail: 'timeout' },
    ],
    entryCount: 3,
    kind: null,
    kindChips: [
      { label: 'Decision', count: 1 },
      { label: 'Model call', count: 1 },
      { label: 'Settings', count: 1 },
    ],
    ledger: [{
      id: 'lg-1', ts: 1_700_000_100, actor: 'agent', action: 'settings.set',
      subject: 'daily_cap', why: 'Quiet hours started, so the cap went down.',
      undoable: true, undoneBy: null, undoneWhen: null,
    }],
    asks: [
      { ts: 1_700_000_000, kind: 'research', text: 'What changed?' },
      { ts: 1_700_000_010, kind: 'assistant', text: 'And the pipelines?' },
      { ts: 1_700_000_020, kind: 'research', text: 'Renewal dates?' },
    ],
    ...overrides,
  };
}

beforeEach(() => {
  window.history.replaceState({}, '', '/settings');
  Object.defineProperty(Element.prototype, 'scrollIntoView', {
    configurable: true,
    value: vi.fn(),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('settings sections', () => {
  it('renders every section and card from one document', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/settings/activity')) return response(activityDocument());
      return response(settingsDocument());
    }));
    render(<SettingsApp />);

    // The loaded document, not the loading card, is what must render.
    expect(await screen.findByText('What uses your AI')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument();
    expect(document.getElementById('ai-status')?.textContent).toContain('answers everything');
    // Your AI: the connections table with its masked key and the jobs card.
    expect(screen.getByText('sk-abcd…6789')).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Test' }).length).toBeGreaterThan(0);
    expect(screen.getByText('What uses your AI')).toBeInTheDocument();
    expect(screen.getByText((_, element) =>
      element?.classList.contains('empty') === true
      && element.textContent === 'Answers through Desk AI, model gpt-4o-mini.')).toBeInTheDocument();
    // Your tools.
    expect(screen.getByText('FOLDER SET')).toBeInTheDocument();
    expect(screen.getByText((_, element) =>
      element?.classList.contains('empty') === true
      && element.textContent === 'Watching sales.xlsx, 41 rows')).toBeInTheDocument();
    expect(screen.getByText('Reading your calendar.')).toBeInTheDocument();
    expect(screen.getByText('Outlook alerts')).toBeInTheDocument();
    // Memory.
    expect(screen.getByText('ON THIS COMPUTER')).toBeInTheDocument();
    expect(screen.getByText((_, element) =>
      element?.classList.contains('setting-row') === true
      && element.textContent.includes('renewals')
      && element.textContent.includes('Learned from 6 asks'))).toBeInTheDocument();
    // Preferences.
    expect(screen.getByText('What the desk knows about you')).toBeInTheDocument();
    expect(screen.getByText('QUIET HOURS OFF')).toBeInTheDocument();
    expect(screen.getByText('THIS BROWSER')).toBeInTheDocument();
    // Advanced.
    expect(screen.getByText('AUTONOMY ON')).toBeInTheDocument();
    expect(screen.getByText('1 TO CHECK')).toBeInTheDocument();
    expect(screen.getByText('NONE')).toBeInTheDocument();
    expect(screen.getByText('LOOPBACK :8765')).toBeInTheDocument();
    expect(screen.getByText('3 ACTIONS')).toBeInTheDocument();
    expect(screen.getByText('1 ACTIVE')).toBeInTheDocument();
    expect(screen.getByText('LOCAL ONLY')).toBeInTheDocument();
    // The kit's hint marks are SVGs, never letters: every hinted label
    // carries one, hidden from readers.
    const hinted = screen.getAllByTitle('Caps the notifications of one day: three, one, or inbox only.');
    expect(hinted.length).toBeGreaterThan(0);
    const marks = document.querySelectorAll('svg.setting-hint');
    expect(marks.length).toBeGreaterThan(0);
    for (const mark of marks) {
      expect(mark.getAttribute('aria-hidden')).toBe('true');
    }
  });

  it('draws the desk-health matrix in Diagnostics and re-tests from there', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/sources/excel-watch/retest' && init?.method === 'POST') return response({});
      if (url === '/api/marketplace/retest' && init?.method === 'POST') return response({ ok: true });
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);

    expect(await screen.findByText('2 of 3 sources live')).toBeInTheDocument();
    const section = document.getElementById('diagnostics') as HTMLElement;
    const box = within(section);
    expect(box.getByRole('heading', { name: 'Desk health' })).toBeInTheDocument();
    expect(box.getByRole('rowheader', { name: 'Workbook' })).toBeInTheDocument();
    expect(box.getByText('Plugins that feed a tile')).toBeInTheDocument();
    expect(box.getByText('0 of 2 live')).toBeInTheDocument();
    expect(box.getByText('Desk check: No mail folder · Open')).toBeInTheDocument();

    await user.click(box.getByRole('button', { name: 'Re-test workbook' }));
    expect(await box.findByText('Re-tested the workbook just now.')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/sources/excel-watch/retest')).toBe(true);

    await user.click(box.getByRole('button', { name: 'Re-test Invoice tracker' }));
    expect(await box.findByText('Re-tested the plugin just now.')).toBeInTheDocument();
    const retest = fetchMock.mock.calls.find(([url]) => String(url) === '/api/marketplace/retest');
    expect(retest?.[1]?.body).toBe(JSON.stringify({ id: 'p1' }));
  });

  it('posts a toggle, flips optimistically, names the work, and rolls back on a refusal', async () => {
    const toggleCall = deferred<Response>();
    let refused = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/settings/toggle' && init?.method === 'POST') {
        if (refused) return response({}, 500);
        return toggleCall.promise;
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    const row = await screen.findByRole('button', { name: 'Sales workbook watching: On' });
    expect(row).toHaveAttribute('aria-pressed', 'true');

    await user.click(row);
    // Optimistic: the value flips before the answer, and the busy state
    // names the work (the aria-label keeps the state; the label names
    // the verb).
    expect(screen.getByRole('button', { name: 'Sales workbook watching: Off' })).toBeInTheDocument();
    const busy = screen.getByRole('button', { name: 'Sales workbook watching: Off' });
    expect(busy).toHaveAttribute('aria-busy', 'true');
    expect(busy).toBeDisabled();
    expect(within(busy).getByText('Turning Sales workbook watching off')).toBeInTheDocument();

    await act(async () => toggleCall.release(response({ key: 'excel_enabled', value: false })));
    expect(await screen.findByRole('button', { name: 'Sales workbook watching: Off' }))
      .toHaveAttribute('aria-pressed', 'false');
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/settings/toggle')).toBe(true);

    // A refusal rolls the value back to the last saved one and says so.
    refused = true;
    await user.click(screen.getByRole('button', { name: 'Sales workbook watching: Off' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('did not change');
    expect(screen.getByRole('button', { name: 'Sales workbook watching: Off' })).toBeInTheDocument();
  });

  it('cycles choice rows through the named values and posts each step', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/settings/toggle' && init?.method === 'POST') {
        const body = requestBody(init);
        return response({ key: body.key, value: body.value });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    const cap = await screen.findByRole('button', { name: 'Notifications per day: 3 (normal)' });
    await user.click(cap);
    expect(await screen.findByRole('button', { name: 'Notifications per day: 1 (quiet)' })).toBeInTheDocument();

    const interval = screen.getByRole('button', { name: 'Check every: 1 hour' });
    await user.click(interval);
    expect(await screen.findByRole('button', { name: 'Check every: 30 min' })).toBeInTheDocument();
  });

  it('saves the mail folder in place and keeps the typed value on a refusal', async () => {
    let refuse = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/settings/mail/folder' && init?.method === 'POST') {
        if (refuse) return response({ error: 'That folder does not exist.' }, 400);
        return response({ key: 'mail_folder', value: requestBody(init).folder });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    await screen.findByLabelText('Mail folder');
    const card = within(document.getElementById('mail-folder-card') as HTMLElement);
    const folder = card.getByLabelText('Mail folder');
    await user.clear(folder);
    await user.type(folder, 'C:/new-mail');
    await user.click(card.getByRole('button', { name: 'Save folder' }));
    await screen.findByText('The mail folder is saved.');
    expect(screen.getByText('FOLDER SET')).toBeInTheDocument();

    refuse = true;
    await user.clear(folder);
    await user.type(folder, 'C:/bad-path');
    await user.click(card.getByRole('button', { name: 'Save folder' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('That folder does not exist.');
    expect(folder).toHaveValue('C:/bad-path');
  });

  it('chooses a mail folder via the native picker and renders live mail status', async () => {
    let mode: 'picked' | 'cancelled' | 'unavailable' = 'picked';
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/settings/mail/pick' && init?.method === 'POST') {
        if (mode === 'cancelled') return response({ cancelled: true });
        if (mode === 'unavailable') {
          return response({ error: 'The folder dialog could not open on this computer. Paste the folder path instead.' }, 400);
        }
        return response({
          key: 'mail_folder',
          value: '/Users/kanit/Mail',
          mailStatus: {
            state: 'watching',
            cause: '',
            folder: '/Users/kanit/Mail',
            messageCount: 4,
            unparsedFiles: 1,
            enabled: true,
            overriddenByMicrosoft: false,
          },
        });
      }
      return response(settingsDocument({
        mailStatus: {
          state: 'off',
          cause: '',
          folder: 'C:/mail',
          messageCount: 0,
          unparsedFiles: 0,
          enabled: false,
          overriddenByMicrosoft: false,
        },
      }));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    await screen.findByLabelText('Mail folder');
    const card = within(document.getElementById('mail-folder-card') as HTMLElement);
    expect(card.getByText(/Mail is off/)).toBeInTheDocument();

    await user.click(card.getByRole('button', { name: 'Choose folder' }));
    expect(await card.findByText('The mail folder is saved. 4 messages read, 1 skipped as unreadable.')).toBeInTheDocument();
    expect(card.getByLabelText('Mail folder')).toHaveValue('/Users/kanit/Mail');
    expect(card.getByText(/^4 messages read, 1 skipped as unreadable\./)).toBeInTheDocument();
    expect(card.getByRole('link', { name: 'Open the mail page' })).toHaveAttribute('href', '/mail');

    mode = 'cancelled';
    await user.click(card.getByRole('button', { name: 'Choose folder' }));
    expect(card.queryByRole('alert')).toBeNull();

    mode = 'unavailable';
    await user.click(card.getByRole('button', { name: 'Choose folder' }));
    expect(await card.findByRole('alert')).toHaveTextContent(/folder dialog could not open/i);
  });

  it('saves the connection key form without echoing the secret', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/api/connections' && init?.method === 'POST') {
        const body = requestBody(init);
        expect(body.apiKey).toBe('sk-typed-secret');
        return response({ ...connection, id: 'conn-2', label: 'Second AI', maskedKey: 'sk-typed…cret' }, 201);
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    const key = await screen.findByLabelText('API key');
    expect(key).toHaveAttribute('type', 'password');
    await user.type(key, 'sk-typed-secret');
    const form = document.getElementById('connection-form') as HTMLElement;
    await user.click(within(form).getByRole('button', { name: 'Save' }));
    await screen.findByText('Saved. The connection is live.');
    // The secret itself never renders anywhere.
    expect(document.body.textContent).not.toContain('sk-typed-secret');
  });

  it('saves preferences and shows the store refusal without losing the typed topics', async () => {
    let refuse = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/settings/preferences' && init?.method === 'POST') {
        if (refuse) return response({ error: 'Focus topics are capped at ten.' }, 422);
        // The store's answer: the converted document, topics as a list.
        const body = requestBody(init);
        return response({
          ...body,
          focusTopics: String(body.focusTopics ?? '').split('\n').filter(Boolean),
          prepMinutes: Number(body.prepMinutes ?? 0),
        });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    const topics = await screen.findByLabelText('Focus topics');
    await user.clear(topics);
    await user.type(topics, 'renewals\npipelines');
    await user.click(screen.getByRole('button', { name: 'Save preferences' }));
    await screen.findByText('Saved. The card reads back what the store now holds.');

    refuse = true;
    await user.type(topics, '\nmore');
    await user.click(screen.getByRole('button', { name: 'Save preferences' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('capped at ten');
    expect(topics).toHaveValue('renewals\npipelines\nmore');
  });

  it('saves the registry path and shows the refusal sentence in place', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/settings/registry/path' && init?.method === 'POST') {
        const path = String(requestBody(init).path);
        if (path && !path.endsWith('registry')) {
          return response({ error: 'That folder has no registry index (index.json). Nothing was saved.' }, 400);
        }
        return response({ ok: true, saved: path });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    const path = await screen.findByLabelText('Registry checkout folder');
    await user.type(path, 'D:/no-index');
    await user.click(screen.getByRole('button', { name: 'Save path' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('index.json');
    expect(path).toHaveValue('D:/no-index');

    await user.clear(path);
    await user.type(path, 'D:/registry');
    await user.click(screen.getByRole('button', { name: 'Save path' }));
    await screen.findByText('The registry path is saved.');
  });

  it('saves the extra hosts and the timeouts in place', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/settings/hosts/save' && init?.method === 'POST') {
        return response({ key: 'extra_allowed_hosts', value: requestBody(init).hosts });
      }
      if (url === '/settings/endpoint/save' && init?.method === 'POST') {
        const body = requestBody(init);
        if (Number(body.assistantTimeout) < 5) {
          return response({ error: 'Assistant and Research timeout must be a number of seconds from 5 to 300' }, 400);
        }
        return response({ ok: true, assistantTimeout: body.assistantTimeout, presentationTimeout: body.presentationTimeout });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);

    const hosts = await screen.findByLabelText('Also allow these addresses');
    await user.type(hosts, 'deskpc:8765');
    await user.click(screen.getByRole('button', { name: 'Save addresses' }));
    await screen.findByText(/extra addresses are saved/);

    const assistant = screen.getByLabelText('Assistant and Research timeout (seconds)');
    await user.clear(assistant);
    await user.type(assistant, '2');
    await user.click(screen.getByRole('button', { name: 'Save timeouts' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('from 5 to 300');
    expect(assistant).toHaveValue('2');
  });

  it('runs the desk-check fix in place and runs the agent loop now', async () => {
    let fixCalls = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/api/desk-check/fix' && init?.method === 'POST') {
        fixCalls += 1;
        return response({ fixed: true, entry: 'lg-9', cause: '' });
      }
      if (url === '/api/agent-loop/run' && init?.method === 'POST') {
        return response({ started: true });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);

    await user.click(await screen.findByRole('button', { name: 'Fix it' }));
    expect(await screen.findByText('The finding was fixed.')).toBeInTheDocument();
    expect(fixCalls).toBe(1);

    await user.click(screen.getByRole('button', { name: 'Run now' }));
    expect(await screen.findByText('One pass started; its steps appear under Agent shortly.')).toBeInTheDocument();
  });

  it('answers the skills pin and queue-feedback in place', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/skills/7/pin' && init?.method === 'POST') {
        return response({ pinned: true });
      }
      if (url === '/skills/7/feedback' && init?.method === 'POST') {
        return response({ queued: true });
      }
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);

    // Feedback goes first: a pinned skill is never refined, so the
    // improve form leaves while the pin is on.
    await user.click(await screen.findByRole('button', { name: 'Improve this skill' }));
    await user.type(screen.getByLabelText('Improve this skill'), 'be shorter');
    await user.click(screen.getByRole('button', { name: 'Queue feedback' }));
    expect(await screen.findByText(/feedback is queued/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Pin' }));
    expect(await screen.findByRole('button', { name: 'Unpin' })).toBeInTheDocument();
    // A pinned desk-made skill offers no improve form any more.
    expect(screen.queryByRole('button', { name: 'Improve this skill' })).toBeNull();
  });
});

describe('the activity sub-tab', () => {
  it('renders the changes card, the trail with counts, and the questions', async () => {
    window.history.replaceState({}, '', '/settings/activity');
    vi.stubGlobal('fetch', vi.fn(async () => response(activityDocument())));
    render(<SettingsApp />);

    expect(await screen.findByText('1 UNDOABLE')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Activity' })).toBeInTheDocument();
    expect(screen.getByText('Quiet hours started, so the cap went down.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'All 3' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Decision 1' })).toBeInTheDocument();
    expect(screen.getByText((_, element) =>
      element?.classList.contains('empty') === true
      && element.textContent
        === '3 entries: 1 decision, 1 model call, 1 settings · 1 with a failure status')).toBeInTheDocument();
    expect(screen.getByText('3 ASKED')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'CSV export' })).toHaveAttribute('href', '/audit/export.csv');
  });

  it('undoes a change in place, and a refusal is a notice with the rows kept', async () => {
    window.history.replaceState({}, '', '/settings/activity');
    const user = userEvent.setup();
    let undone = false;
    const busy = deferred<Response>();
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/api/ledger/undo' && init?.method === 'POST') {
        return busy.promise.then(() => {
          undone = true;
          return response({ undone: 'lg-1', entry: 'lg-2' });
        });
      }
      const ledger = undone
        ? [{ ...activityDocument().ledger[0], undoable: false, undoneBy: 'lg-2', undoneWhen: 1_700_000_200 }]
        : activityDocument().ledger;
      return response(activityDocument({ ledger }));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<SettingsApp />);
    const undo = await screen.findByRole('button', { name: 'Undo' });

    await user.click(undo);
    expect(screen.getByRole('button', { name: 'Undoing...' })).toHaveAttribute('aria-busy', 'true');
    await act(async () => busy.release(response({ undone: 'lg-1', entry: 'lg-2' })));
    await screen.findByText((_, element) =>
      element?.classList.contains('empty') !== true && /^Undone /.test(element?.textContent ?? ''));
    expect(screen.getByText('1 CHANGES')).toBeInTheDocument();
  });

  it('answers a refused undo with a failure notice and keeps the rows', async () => {
    window.history.replaceState({}, '', '/settings/activity');
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/api/ledger/undo' && init?.method === 'POST') {
        return response({ error: 'That change was already undone.' }, 409);
      }
      return response(activityDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<SettingsApp />);
    await screen.findByRole('button', { name: 'Undo' });
    await user.click(screen.getByRole('button', { name: 'Undo' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('already undone');
    // The row is still undoable: nothing moved.
    expect(screen.getByText('1 UNDOABLE')).toBeInTheDocument();
  });

  it('filters the trail by kind from the deep link and the chips', async () => {
    window.history.replaceState({}, '', '/settings/activity?kind=Decision');
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const kind = String(input).includes('kind=')
        ? new URLSearchParams(String(input).split('?')[1] ?? '').get('kind')
        : null;
      return response(activityDocument({ kind }));
    }));
    const user = userEvent.setup();
    render(<SettingsApp />);

    expect(await screen.findByText((_, element) =>
      element?.classList.contains('empty') === true
      && element.textContent === '1 decision entries: 1 decision')).toBeInTheDocument();
    expect(screen.queryByText('3 ASKED')).toBeNull();
    expect(screen.queryByText('1 UNDOABLE')).toBeNull();

    await user.click(screen.getByRole('link', { name: 'All 3' }));
    expect(window.location.pathname + window.location.search).toBe('/settings/activity');
    expect(await screen.findByText('3 ASKED')).toBeInTheDocument();
  });
});

describe('settings deep links and the shell', () => {
  it('preloads the edit form for a ?connection= deep link', async () => {
    window.history.replaceState({}, '', '/settings?connection=conn-1');
    vi.stubGlobal('fetch', vi.fn(async () => response(settingsDocument({
      editingConnection: connection,
    }))));
    render(<SettingsApp />);
    expect(await screen.findByText('Edit this AI')).toBeInTheDocument();
    const key = screen.getByLabelText('API key');
    expect(key).toHaveAttribute('placeholder', 'sk-abcd…6789');
    expect(key).toHaveValue('');
    expect(await screen.findByLabelText('Name (optional: the provider\'s own name when left empty)')).toHaveValue('Desk AI');
  });

  it('lands a legacy anchor deep link on the right card', async () => {
    window.history.replaceState({}, '', '/settings#connections');
    vi.stubGlobal('fetch', vi.fn(async () => response(settingsDocument())));
    render(<SettingsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Settings' });
    // The legacy id is the connections card itself.
    expect(document.getElementById('connections')).not.toBeNull();
    expect(document.getElementById('sources')).not.toBeNull();
    expect(document.getElementById('skills')).not.toBeNull();
    expect(document.getElementById('learned')).not.toBeNull();
  });

  it('moves to the activity sub-tab through history and back', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/settings/activity')) return response(activityDocument());
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Settings' });
    const bar = document.querySelector('[data-settings-bar]') as HTMLElement;
    await user.click(within(bar).getByRole('link', { name: 'Activity' }));
    expect(window.location.pathname).toBe('/settings/activity');
    expect(await screen.findByRole('heading', { level: 1, name: 'Activity' })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/settings/activity'))).toBe(true);

    await act(async () => window.history.back());
    expect(await screen.findByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument();
    expect(window.location.pathname).toBe('/settings');
  });

  it('mounts beside the shared rail and marks Settings current', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(settingsDocument())));
    const { default: App } = await import('../App');
    render(<App />);
    expect(await screen.findByText('What uses your AI')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Settings' })).toHaveAttribute('aria-current', 'page');
  });

  it('renders the failure card when the document cannot be read', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response({ error: 'no' }, 500)));
    render(<SettingsApp />);
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be read');
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });

  it('says forgetting cannot be undone when it asks and when it is done', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/memory/forget-all') {
        return requestBody(init).confirm === 'yes'
          ? response({ status: 'ok', forgot: 3 })
          : response({ confirm: true });
      }
      if (url.startsWith('/settings/activity')) return response(activityDocument());
      return response(settingsDocument());
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<SettingsApp />);

    await screen.findByRole('heading', { level: 1, name: 'Settings' });
    await user.click(screen.getByRole('button', { name: 'Forget everything' }));
    expect(await screen.findByText(
      /Forget everything on this computer\? This cannot be undone/)).toBeInTheDocument();

    await user.click(within(screen.getByRole('alert'))
      .getByRole('button', { name: 'Forget everything' }));
    expect(await screen.findByText('Forgot 3 facts. This cannot be undone.')).toBeInTheDocument();
  });
});
