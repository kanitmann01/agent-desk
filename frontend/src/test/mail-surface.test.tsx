// The Mail surface's component suite (037-11): the document renders its
// digest, follow-ups, messages and handled marks; the off state explains
// itself; the retest and draft actions post their existing endpoints and
// the page re-reads in place.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import MailApp from '../mail/MailApp';
import type { MailDocument, MailMessage } from '../mail/types';

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function message(overrides: Partial<MailMessage> = {}): MailMessage {
  return {
    id: '<desk-3@example.com>',
    inReplyTo: null,
    from: 'b@example.com',
    to: 'employee@example.com',
    cc: '',
    subject: 'Desk request',
    dateTs: 1_763_650_000,
    thread: 'Desk request',
    importance: 'normal',
    ...overrides,
  };
}

function mailDocument(overrides: Partial<MailDocument> = {}): MailDocument {
  return {
    state: 'watching',
    cause: '',
    folder: 'C:/mail',
    messages: [message()],
    unparsedFiles: 0,
    digest: [{
      thread: 'Desk request', count: 1, lastFrom: 'b@example.com',
      lastTs: 1_763_650_000,
    }],
    followUps: [{
      thread: 'Budget notes', messageId: '<budget@example.com>',
      from: 'dana@example.com', dateTs: 1_763_600_000, days: 2,
    }],
    selfDetection: true,
    handled: ['Lunch'],
    followUpDays: 2,
    lastSuccessfulReadTs: 1_763_650_000,
    lastSuccessfulFolder: 'C:/mail',
    off: false,
    offReason: '',
    notice: '',
    noticeKind: 'status',
    ...overrides,
  };
}

/** Every POST the page made, as [url, parsed JSON body]. */
function posts(fetchMock: ReturnType<typeof vi.fn>): Array<[string, unknown]> {
  return fetchMock.mock.calls
    .filter(([, init]) => (init as RequestInit | undefined)?.method === 'POST')
    .map(([url, init]) => [
      String(url),
      JSON.parse(String((init as RequestInit).body ?? '{}')),
    ]);
}

/** The one document read, while the shell's background poll gets empty data. */
function serving(doc: () => MailDocument, extra?: (url: string) => Response | null) {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    const answer = extra?.(url);
    if (answer) return answer;
    if (url.startsWith('/mail')) return response(doc());
    return response({});
  });
}

beforeEach(() => {
  window.history.replaceState({}, '', '/mail');
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('the mail document', () => {
  it('renders the digest, the follow-ups, the messages and the handled marks', async () => {
    vi.stubGlobal('fetch', serving(() => mailDocument()));
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });

    expect(document.title).toBe('Mail, Nexuus Bot');
    expect(screen.getByRole('link', { name: 'Mail' }))
      .toHaveAttribute('aria-current', 'page');
    expect(screen.getByText(/Folder:/)).toHaveTextContent('1 messages read (headers only)');
    expect(screen.getAllByText('Desk request').length).toBeGreaterThan(0);
    expect(screen.getByText('Budget notes')).toBeInTheDocument();
    expect(screen.getByText('Lunch')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check the folder now' }))
      .toBeInTheDocument();

    const article = screen.getByRole('heading', { name: 'Desk request' })
      .closest('article') as HTMLElement;
    expect(within(article).getByText(/From b@example.com to employee@example.com/))
      .toBeInTheDocument();
    expect(within(article).getByRole('textbox', { name: /Draft reply/ }))
      .toBeInTheDocument();
    expect(within(article).getByRole('button', { name: 'Draft reply' }))
      .toBeInTheDocument();
  });

  it('names the self-detection off state instead of an empty follow-up list', async () => {
    vi.stubGlobal('fetch', serving(() => mailDocument({
      followUps: [], selfDetection: false,
    })));
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });
    expect(screen.getByText(/Mail self-detection is off/)).toBeInTheDocument();
    expect(screen.queryByText(/Nothing is waiting/)).toBeNull();
  });

  it('says the follow-up threshold is not set instead of printing null days', async () => {
    vi.stubGlobal('fetch', serving(() => mailDocument({ followUpDays: null })));
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });
    expect(screen.getByText(/Follow-up threshold: not set/)).toBeInTheDocument();
    expect(screen.queryByText(/null days/)).toBeNull();
  });
});

describe('the folder states', () => {
  it('names the folder error with its cause, the last read and the retry', async () => {
    vi.stubGlobal('fetch', serving(() => mailDocument({
      state: 'error',
      cause: 'The folder C:/mail is gone.',
      messages: [], digest: [], followUps: [], handled: [],
      lastSuccessfulReadTs: null, lastSuccessfulFolder: null,
    })));
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });

    expect(screen.getByRole('heading', { name: 'Mail folder needs attention' }))
      .toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('The folder C:/mail is gone.');
    expect(screen.getByText('never')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Choose folder' }))
      .toHaveAttribute('href', '/settings#mail-folder');
  });

  it('names the unconfigured folder and points at settings', async () => {
    vi.stubGlobal('fetch', serving(() => mailDocument({
      state: 'unconfigured',
      folder: null,
      messages: [], digest: [], followUps: [], handled: [],
    })));
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });

    expect(screen.getByRole('heading', { name: 'No mail folder is chosen' }))
      .toBeInTheDocument();
    expect(screen.getByText(/export messages from your mail app/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check the folder now' }))
      .toBeInTheDocument();
  });

  it('asks for a session when the document read is refused with 401', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response({ error: 'no session' }, 401)));
    render(<MailApp />);

    expect(await screen.findByRole('heading', { name: 'Session required' }))
      .toBeInTheDocument();
    expect(screen.getByText(/Open Nexuus Bot from its shortcut/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull();
  });
});

describe('the off state', () => {
  it('explains itself with its reason and the settings pointer, and lists nothing', async () => {
    vi.stubGlobal('fetch', serving(() => mailDocument({
      state: 'off',
      off: true,
      offReason: 'Mail digest is off. It stays off until you turn it on in settings; nothing has been read.',
      folder: null,
      messages: [],
      digest: [],
      followUps: [],
      handled: [],
    })));
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });

    expect(screen.getByRole('heading', { name: 'Mail digest is off' }))
      .toBeInTheDocument();
    expect(screen.getByText(/It stays off until you turn it on/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Turn it on in settings' }))
      .toHaveAttribute('href', '/settings');
    expect(screen.queryByRole('heading', { name: 'Active in the last 24 hours' }))
      .toBeNull();
    expect(screen.queryByRole('heading', { name: 'Messages' })).toBeNull();
  });
});

describe('the actions', () => {
  it('re-tests the folder and re-reads the document', async () => {
    const user = userEvent.setup();
    let reads = 0;
    const fetchMock = serving(() => {
      reads += 1;
      return mailDocument();
    }, (url) => (url === '/mail/retest' ? response({ state: 'watching' }) : null));
    vi.stubGlobal('fetch', fetchMock);
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });
    const before = reads;

    await user.click(screen.getByRole('button', { name: 'Check the folder now' }));

    expect(await screen.findByText('The folder was read again.')).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([['/mail/retest', {}]]);
    await waitFor(() => expect(reads).toBeGreaterThan(before));
  });

  it('drafts a reply through its endpoint with the typed words', async () => {
    const user = userEvent.setup();
    const fetchMock = serving(() => mailDocument(), (url) => (
      url.endsWith('/draft') ? response({ id: 'card-1' }, 201) : null));
    vi.stubGlobal('fetch', fetchMock);
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });

    const article = screen.getByRole('heading', { name: 'Desk request' })
      .closest('article') as HTMLElement;
    await user.type(
      within(article).getByRole('textbox', { name: /Draft reply/ }), 'Sounds good.');
    await user.click(within(article).getByRole('button', { name: 'Draft reply' }));

    expect(await screen.findByText(/The reply draft is in your inbox for review/))
      .toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([[
      '/mail/%3Cdesk-3%40example.com%3E/draft', { body: 'Sounds good.' },
    ]]);
    expect(within(article).getByRole('textbox', { name: /Draft reply/ })).toHaveValue('');
  });

  it('keeps the typed words when the draft is refused', async () => {
    const user = userEvent.setup();
    const fetchMock = serving(() => mailDocument(), (url) => (
      url.endsWith('/draft')
        ? response({ error: 'no message in the mail folder' }, 404)
        : null));
    vi.stubGlobal('fetch', fetchMock);
    render(<MailApp />);
    await screen.findByRole('heading', { level: 1, name: 'Mail' });

    const article = screen.getByRole('heading', { name: 'Desk request' })
      .closest('article') as HTMLElement;
    const box = within(article).getByRole('textbox', { name: /Draft reply/ });
    await user.type(box, 'My words.');
    await user.click(within(article).getByRole('button', { name: 'Draft reply' }));

    expect(await screen.findByText('no message in the mail folder')).toBeInTheDocument();
    expect(box).toHaveValue('My words.');
  });
});
