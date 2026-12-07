// The Inbox surface's component suite (037-8): the payload fixture renders,
// each action posts its existing endpoint with the documented body, the
// page re-reads and updates in place, the empty offer and dismissed shelf
// work, and a missing AI key is named with its recovery.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import InboxApp from '../inbox/InboxApp';
import type { InboxCard, InboxDocument } from '../inbox/types';

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function card(overrides: Partial<InboxCard> = {}): InboxCard {
  return {
    id: 'card-1',
    kind: 'suggestion',
    origin: 'You asked for this breakdown 5 times.',
    title: 'Save it as one click?',
    body: 'The same three steps every time.',
    actionLabel: 'Accept',
    status: 'waiting',
    createdTs: 1_763_650_000,
    createdIso: '2025-11-20T15:26:40',
    windowHours: null,
    expired: false,
    notified: false,
    dismissedDays: 0,
    draft: '',
    snoozedUntil: null,
    meta: {},
    ...overrides,
  };
}

function inboxDocument(overrides: Partial<InboxDocument> = {}): InboxDocument {
  return {
    waiting: [card()],
    dismissed: [],
    sampleData: false,
    counts: { waiting: 1, notified: 0, dismissed: 0 },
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

beforeEach(() => {
  window.history.replaceState({}, '', '/inbox');
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('the waiting stack', () => {
  it('renders the payload fixture, its count and the secondary disclosure', async () => {
    const mail = card({
      id: 'mail-1', kind: 'mail_follow_up', title: 'Reply to Dana',
      actionLabel: 'Handled', draft: 'Thanks Dana',
      meta: { messageId: 'message-1', latestFrom: 'dana@example.com' },
    });
    vi.stubGlobal('fetch', vi.fn(async () => response(inboxDocument({
      waiting: [card(), mail],
      counts: { waiting: 2, notified: 0, dismissed: 0 },
    }))));
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    expect(screen.getByRole('status')).toHaveTextContent('2 waiting cards');
    const first = document.getElementById('card-card-1') as HTMLElement;
    expect(within(first).getByRole('heading', { name: 'Save it as one click?' }))
      .toBeInTheDocument();
    expect(within(first).getByText('Suggestion')).toBeInTheDocument();
    expect(within(first).getByRole('button', { name: 'Dismiss' })).toBeInTheDocument();
    expect(within(first).getByRole('button', { name: 'Snooze' })).toBeInTheDocument();
    expect(within(first).getByRole('button', { name: 'Ask for more info' })).toBeInTheDocument();
    expect(within(first).queryByRole('button', { name: 'Draft a reply' })).toBeNull();
    expect(within(first).queryByRole('textbox', { name: 'Draft' })).toBeNull();

    const second = document.getElementById('card-mail-1') as HTMLElement;
    expect(within(second).getByRole('button', { name: 'Draft a reply' })).toBeInTheDocument();
    expect(within(second).getByRole('textbox', { name: 'Draft' })).toHaveValue('Thanks Dana');
    expect(within(second).getByRole('link', { name: 'Open source' }))
      .toHaveAttribute('href', '/mail/message-1');
  });

  it('renders a recommendation page as a link, not an accept button', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(inboxDocument({
      waiting: [card({
        actionLabel: 'Prep in Assistant',
        meta: { recommendation: { href: '/assistant', actionLabel: 'Prep in Assistant' } },
      })],
    }))));
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });
    expect(screen.getByRole('link', { name: 'Prep in Assistant' }))
      .toHaveAttribute('href', '/assistant');
    expect(screen.queryByRole('button', { name: 'Prep in Assistant' })).toBeNull();
  });
});

describe('each action posts its endpoint', () => {
  it('accepts a card and re-reads the page', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument();
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/inbox/cards/card-1/accept') {
        doc = inboxDocument({ waiting: [], counts: { waiting: 0, notified: 0, dismissed: 0 } });
        return response({});
      }
      expect(init?.headers).toMatchObject({ Accept: 'application/json' });
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    await user.click(within(article).getByRole('button', { name: 'Accept' }));

    expect(await screen.findByText('The card was accepted.')).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([['/inbox/cards/card-1/accept', { for_plugin: false }]]);
    expect(document.getElementById('card-card-1')).toBeNull();
    expect(screen.getByText('Nothing needs your attention')).toBeInTheDocument();
  });

  it('dismisses a card into the recovery shelf', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/inbox/cards/card-1/dismiss') {
        doc = inboxDocument({
          waiting: [],
          dismissed: [card({ status: 'dismissed' })],
          counts: { waiting: 0, notified: 0, dismissed: 1 },
        });
        return response({});
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    await user.click(within(article).getByRole('button', { name: 'Dismiss' }));

    expect(await screen.findByRole('heading', { name: 'Dismissed' })).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([['/inbox/cards/card-1/dismiss', {}]]);
    expect(screen.getByRole('button', { name: 'Restore' })).toBeInTheDocument();
  });

  it('dismisses a recommendation with the reason the reader chose', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument({
      waiting: [card({ meta: { recommendation: { href: '/assistant' } } })],
    });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/inbox/cards/card-1/dismiss') {
        doc = inboxDocument({
          waiting: [],
          dismissed: [card({ status: 'dismissed' })],
          counts: { waiting: 0, notified: 0, dismissed: 1 },
        });
        return response({});
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    await user.selectOptions(within(article).getByLabelText('Why not?'), 'not-relevant');
    await user.click(within(article).getByRole('button', { name: 'Dismiss' }));

    expect(posts(fetchMock)).toEqual([
      ['/inbox/cards/card-1/dismiss', { reason: 'not-relevant' }],
    ]);
  });

  it('saves an edited draft', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument({ waiting: [card({ kind: 'memory_draft', draft: 'first' })] });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) !== '/inbox') {
        doc = inboxDocument({ waiting: [card({ kind: 'memory_draft', draft: 'the edited draft' })] });
        return response({});
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    const box = within(article).getByRole('textbox', { name: 'Draft' });
    await user.clear(box);
    await user.type(box, 'the edited draft');
    await user.click(within(article).getByRole('button', { name: 'Save draft' }));

    expect(await screen.findByText('The draft is saved.')).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([
      ['/inbox/cards/card-1/edit', { draft: 'the edited draft' }],
    ]);
    expect(within(article).getByRole('textbox', { name: 'Draft' }))
      .toHaveValue('the edited draft');
  });

  it('snoozes with the chosen window', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () => response(inboxDocument()));
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    await user.selectOptions(within(article).getByRole('combobox', { name: 'Snooze' }), 'tomorrow');
    await user.click(within(article).getByRole('button', { name: 'Snooze' }));

    expect(await screen.findByText('The card is snoozed.')).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([
      ['/inbox/cards/card-1/snooze', { choice: 'tomorrow' }],
    ]);
  });

  it('sends a clarification for more info', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () => response(inboxDocument()));
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    await user.type(within(article).getByRole('textbox', { name: 'Clarify' }), 'Which numbers?');
    await user.click(within(article).getByRole('button', { name: 'Ask for more info' }));

    expect(await screen.findByText(/your instruction is on the card/)).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([
      ['/inbox/cards/card-1/more-info', { instruction: 'Which numbers?' }],
    ]);
  });

  it('drafts a reply through the existing endpoint', async () => {
    const user = userEvent.setup();
    const mail = card({ id: 'mail-1', kind: 'mail_follow_up', title: 'Reply to Dana' });
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/inbox/cards/mail-1/draft-reply') {
        expect(JSON.parse(String(init?.body))).toEqual({});
        return response({ text: 'Thanks Dana', source: 'composer', staged: true,
          card: { ...mail, draft: 'Thanks Dana' } });
      }
      return response(inboxDocument({ waiting: [mail] }));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-mail-1') as HTMLElement;
    await user.click(within(article).getByRole('button', { name: 'Draft a reply' }));

    expect(await screen.findByText(/Drafted by the composer/)).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([['/inbox/cards/mail-1/draft-reply', {}]]);
  });

  it('shows the drafted reply in the editor after the page re-reads', async () => {
    // The regression: the editor state was initialized once, so the reload
    // that follows draft-reply left the old (empty) draft on screen and
    // Save draft would post it over the generated reply.
    const user = userEvent.setup();
    const mail = (draft: string) => card({
      id: 'mail-1', kind: 'mail_follow_up', title: 'Reply to Dana', draft,
    });
    let doc = inboxDocument({ waiting: [mail('')] });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/inbox/cards/mail-1/draft-reply') {
        doc = inboxDocument({ waiting: [mail('Thanks Dana')] });
        return response({ text: 'Thanks Dana', source: 'composer', staged: true });
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-mail-1') as HTMLElement;
    expect(within(article).getByRole('textbox', { name: 'Draft' })).toHaveValue('');
    await user.click(within(article).getByRole('button', { name: 'Draft a reply' }));

    expect(await screen.findByText(/the reply is in the card's draft/)).toBeInTheDocument();
    await waitFor(() => expect(
      within(article).getByRole('textbox', { name: 'Draft' })).toHaveValue('Thanks Dana'));
  });

  it('keeps a draft the user typed while the page re-reads', async () => {
    const user = userEvent.setup();
    const mail = (draft: string) => card({
      id: 'mail-1', kind: 'mail_follow_up', title: 'Reply to Dana', draft,
    });
    let doc = inboxDocument({ waiting: [mail('first')] });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/inbox/cards/mail-1/draft-reply') {
        doc = inboxDocument({ waiting: [mail('the generated reply')] });
        return response({ text: 'the generated reply', source: 'composer', staged: true });
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-mail-1') as HTMLElement;
    const box = within(article).getByRole('textbox', { name: 'Draft' });
    await user.clear(box);
    await user.type(box, 'words in flight');
    await user.click(within(article).getByRole('button', { name: 'Draft a reply' }));

    expect(await screen.findByText(/the reply is in the card's draft/)).toBeInTheDocument();
    expect(within(article).getByRole('textbox', { name: 'Draft' }))
      .toHaveValue('words in flight');
  });

  it('names the AI key when a draft needs one, and offers Settings', async () => {
    const user = userEvent.setup();
    const mail = card({ id: 'mail-1', kind: 'mail_follow_up', title: 'Reply to Dana' });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => (
      String(input) === '/inbox/cards/mail-1/draft-reply'
        ? response({
          error: 'Nothing was drafted: your AI is turned off on this desk.',
          code: 'insight:model-off',
        }, 409)
        : response(inboxDocument({ waiting: [mail] }))
    ));
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-mail-1') as HTMLElement;
    await user.click(within(article).getByRole('button', { name: 'Draft a reply' }));

    const alert = await within(article).findByRole('alert');
    expect(alert).toHaveTextContent('Drafting a reply needs your AI key.');
    expect(within(alert).getByRole('link', { name: 'Add your AI key' }))
      .toHaveAttribute('href', '/settings#ai');
  });

  it('accepts an update consent with its plugin widening', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () => response(inboxDocument({
      waiting: [card({ kind: 'update_consent', actionLabel: 'Review update' })],
    })));
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    const article = document.getElementById('card-card-1') as HTMLElement;
    await user.click(within(article).getByRole('checkbox', {
      name: 'Also allow this exact widening for this plugin',
    }));
    await user.click(within(article).getByRole('button', { name: 'Allow and accept' }));

    expect(await screen.findByText('The card was accepted.')).toBeInTheDocument();
    expect(posts(fetchMock)).toContainEqual([
      '/inbox/cards/card-1/accept', { for_plugin: true },
    ]);
  });
});

describe('the dismissed shelf and the empty offer', () => {
  it('restores a dismissed card', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument({
      waiting: [],
      dismissed: [card({ status: 'dismissed' })],
      counts: { waiting: 0, notified: 0, dismissed: 1 },
    });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/inbox/dismissed/card-1/restore') {
        doc = inboxDocument();
        return response({});
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { name: 'Dismissed' });

    await user.click(screen.getByRole('button', { name: 'Restore' }));

    expect(await screen.findByText('The card is back in the waiting list.')).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([['/inbox/dismissed/card-1/restore', {}]]);
    expect(document.getElementById('card-card-1')).not.toBeNull();
  });

  it('clears the dismissed pile through the reserved id', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument({
      waiting: [],
      dismissed: [card({ id: 'gone-1', status: 'dismissed' })],
      counts: { waiting: 0, notified: 0, dismissed: 1 },
    });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/inbox/dismissed/__clear_all__/restore') {
        doc = inboxDocument({ waiting: [], counts: { waiting: 0, notified: 0, dismissed: 0 } });
        return response({ cleared: 1 });
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByRole('heading', { name: 'Dismissed' });

    await user.click(screen.getByRole('button', { name: 'Clear all dismissed' }));

    expect(await screen.findByText('Dismissed cards cleared.')).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([
      ['/inbox/dismissed/__clear_all__/restore', {}],
    ]);
    expect(screen.queryByRole('heading', { name: 'Dismissed' })).toBeNull();
    expect(screen.getByText(/Dismissed cards stay recoverable/)).toBeInTheDocument();
  });

  it('offers sample data when the inbox is empty', async () => {
    const user = userEvent.setup();
    let doc = inboxDocument({
      waiting: [], sampleData: false,
      counts: { waiting: 0, notified: 0, dismissed: 0 },
    });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/settings/toggle') {
        doc = inboxDocument({ sampleData: true });
        return response({ key: 'sample_data', value: true });
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<InboxApp />);
    await screen.findByText('Nothing needs your attention');

    await user.click(screen.getByRole('button', {
      name: 'Show me what this looks like with sample data',
    }));

    expect(await screen.findByText(/Sample data is on/)).toBeInTheDocument();
    expect(posts(fetchMock)).toEqual([['/settings/toggle', { key: 'sample_data' }]]);
    expect(document.getElementById('card-card-1')).not.toBeNull();
  });
});

describe('the form post notice', () => {
  it('links a same-desk notice href', async () => {
    window.history.replaceState(
      {}, '', '/inbox?notice=The+card+was+accepted.&notice_href=%2Fsettings&notice_label=Open+settings');
    vi.stubGlobal('fetch', vi.fn(async () => response(inboxDocument())));
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    expect(screen.getByText('The card was accepted.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open settings' }))
      .toHaveAttribute('href', '/settings');
  });

  it.each([
    'javascript:alert(1)',
    'https://evil.example/inbox',
    '//evil.example/inbox',
    '/\\evil.example',
  ])('does not link the notice href %s', async (href) => {
    const query = new URLSearchParams({
      notice: 'Saved', notice_href: href, notice_label: 'Open',
    });
    window.history.replaceState({}, '', `/inbox?${query}`);
    vi.stubGlobal('fetch', vi.fn(async () => response(inboxDocument())));
    render(<InboxApp />);
    await screen.findByRole('heading', { level: 1, name: 'Inbox' });

    expect(screen.getByText('Saved')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Open' })).toBeNull();
  });
});

describe('the route', () => {
  it('mounts at /inbox beside the shared rail', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => (
      String(input) === '/inbox' ? response(inboxDocument()) : response({})
    )));
    const { default: App } = await import('../App');
    render(<App />);

    // Wait for the read page (the loading branch's heading is replaced),
    // then assert on the mounted surface.
    expect(await screen.findByText('1 waiting card')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Inbox' }))
      .toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Inbox, 1 waiting' }))
      .toHaveAttribute('aria-current', 'page');
  });
});
