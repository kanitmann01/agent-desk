import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import AssistantApp from '../assistant/AssistantApp';
import type { AssistantDocument } from '../assistant/types';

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

/** One NDJSON stream: the first chunks now, the rest after release(). */
function gatedStream(first: string[], rest: string[]) {
  let releaseRest: () => void = () => {};
  const gate = new Promise<void>((resolve) => { releaseRest = resolve; });
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    async start(controller) {
      for (const chunk of first) controller.enqueue(encoder.encode(chunk));
      await gate;
      for (const chunk of rest) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return {
    response: {
      ok: true,
      status: 200,
      headers: new Headers({ 'content-type': 'application/x-ndjson; charset=utf-8' }),
      body,
    } as unknown as Response,
    release: () => releaseRest(),
  };
}

/** One NDJSON stream that never ends on its own, so Stop owns the cancel. */
function hangingStream(chunks: string[], onCancel: () => void): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
    },
    cancel() { onCancel(); },
  });
  return {
    ok: true,
    status: 200,
    headers: new Headers({ 'content-type': 'application/x-ndjson; charset=utf-8' }),
    body,
  } as unknown as Response;
}

function event(payload: Record<string, unknown>): string {
  return JSON.stringify(payload) + '\n';
}

function documentFor(active = 1, empty = false): AssistantDocument {
  return {
    chats: [
      { id: 2, title: 'Weekly numbers', createdTs: 2, updatedTs: 20 },
      { id: 1, title: 'Berlin office', createdTs: 1, updatedTs: 10 },
    ],
    activeChat: active,
    active,
    turns: empty ? [] : [
      { ts: 1, role: 'user', text: 'How is Berlin doing?' },
      { ts: 2, role: 'assistant', text: 'Renewal is due soon.\nCheck the owner.' },
    ],
    aiConnected: true,
  };
}

function requestBody(init?: RequestInit): Record<string, unknown> {
  return JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>;
}

beforeEach(() => {
  window.history.replaceState({}, '', '/assistant?chat=1');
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

describe('assistant chat sidebar', () => {
  it('lists chats by recency, marks the active row, and switches without a document navigation', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/select')) return response({ id: 2 });
      if (url.includes('chat=2')) return response(documentFor(2));
      return response(documentFor(1));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);

    const sidebar = await screen.findByRole('complementary', { name: 'Chats' });
    const rows = within(sidebar).getAllByRole('listitem');
    expect(rows[0]).toHaveTextContent('Weekly numbers');
    expect(rows[1]).toHaveTextContent('Berlin office');
    expect(within(rows[1]).getByRole('button', { name: 'Berlin office' }))
      .toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('heading', { level: 1, name: 'Berlin office' })).toBeInTheDocument();

    await user.click(within(rows[0]).getByRole('button', { name: 'Weekly numbers' }));
    expect(window.location.search).toBe('?chat=2');
    expect(await screen.findByRole('heading', { level: 1, name: 'Weekly numbers' })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url, init]) =>
      String(url).endsWith('/select') && init?.method === 'POST')).toBe(true);
  });

  it('creates, renames, and deletes chats through the existing JSON endpoints', async () => {
    let chats = documentFor(1).chats;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/assistant/new') {
        const created = { id: 3, title: '', createdTs: 3, updatedTs: 30 };
        chats = [created, ...chats];
        return response(created, 201);
      }
      if (url.endsWith('/rename')) {
        const id = Number(url.split('/')[3]);
        const title = String(requestBody(init).title);
        chats = chats.map((chat) => chat.id === id ? { ...chat, title } : chat);
        return response(chats.find((chat) => chat.id === id));
      }
      if (url.endsWith('/delete')) {
        const id = Number(url.split('/')[3]);
        chats = chats.filter((chat) => chat.id !== id);
        return response({ deleted: id });
      }
      return response({ ...documentFor(1), chats });
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'Berlin office' });

    await user.click(screen.getByRole('button', { name: 'New chat' }));
    expect(await screen.findByRole('heading', { level: 1, name: 'New chat' })).toBeInTheDocument();
    expect(window.location.search).toBe('?chat=3');
    expect(screen.getByText('What would you like to understand?')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Rename New chat' }));
    await user.clear(screen.getByRole('textbox', { name: 'New title for New chat' }));
    await user.type(screen.getByRole('textbox', { name: 'New title for New chat' }), 'Quarterly review');
    await user.click(screen.getByRole('button', { name: 'Save title' }));
    expect(await screen.findByRole('heading', { level: 1, name: 'Quarterly review' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Delete Quarterly review' }));
    await user.click(screen.getByRole('button', { name: 'Confirm delete Quarterly review' }));
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Quarterly review' })).toBeNull());
    expect(screen.getByRole('heading', { level: 1, name: 'Berlin office' })).toBeInTheDocument();
  });

  it('reuses the one empty chat instead of creating another', async () => {
    const empty = { id: 3, title: '', createdTs: 3, updatedTs: 30 };
    const withEmpty = { ...documentFor(1), chats: [empty, ...documentFor(1).chats] };
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/select')) return response({ id: 3 });
      if (url.includes('chat=3')) return response({ ...withEmpty, activeChat: 3, active: 3, turns: [] });
      return response(withEmpty);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'Berlin office' });

    const sidebar = screen.getByRole('complementary', { name: 'Chats' });
    await user.click(within(sidebar).getAllByRole('button', { name: 'New chat' })[0]);
    expect(await screen.findByRole('heading', { level: 1, name: 'New chat' })).toBeInTheDocument();
    expect(window.location.search).toBe('?chat=3');
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/assistant/new')).toBe(false);
  });

  it('does not make a second empty chat when New chat is pressed on the empty one', async () => {
    const empty = { id: 3, title: '', createdTs: 3, updatedTs: 30 };
    const doc = { ...documentFor(3), chats: [empty, ...documentFor(1).chats], turns: [] };
    const fetchMock = vi.fn(async (_input: RequestInfo | URL) => response(doc));
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'New chat' });

    const sidebar = screen.getByRole('complementary', { name: 'Chats' });
    await user.click(within(sidebar).getAllByRole('button', { name: 'New chat' })[0]);
    expect(within(sidebar).getAllByRole('listitem')).toHaveLength(3);
    expect(within(sidebar).getAllByRole('button', { name: 'New chat' })).toHaveLength(2);
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/assistant/new')).toBe(false);
  });

  it('follows browser back and forward between chat deep links', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) =>
      response(String(input).includes('chat=2') ? documentFor(2) : documentFor(1)));
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    await screen.findByRole('heading', { name: 'Berlin office' });
    await user.click(screen.getByRole('button', { name: 'Weekly numbers' }));
    await screen.findByRole('heading', { name: 'Weekly numbers' });

    act(() => window.history.back());
    expect(await screen.findByRole('heading', { name: 'Berlin office' })).toBeInTheDocument();
    act(() => window.history.forward());
    expect(await screen.findByRole('heading', { name: 'Weekly numbers' })).toBeInTheDocument();
  });
});

describe('assistant route in the SPA shell', () => {
  it('mounts AssistantApp beside the shared rail for an /assistant deep link', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(documentFor(1))));
    const { default: App } = await import('../App');
    render(<App />);
    expect(await screen.findByRole('heading', { level: 1, name: 'Berlin office' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Assistant' })).toHaveAttribute('aria-current', 'page');
  });
});

describe('assistant composer and conversation', () => {
  it('sends on Enter, keeps Shift+Enter as a newline, and reconciles the optimistic turn', async () => {
    const answer = deferred<Response>();
    const scroll = vi.mocked(Element.prototype.scrollIntoView);
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/assistant/ask') return answer.promise;
      if (init?.method === 'POST') return response({ id: 1 });
      return response(documentFor(1));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });

    await user.type(composer, 'First line');
    await user.keyboard('{Shift>}{Enter}{/Shift}Second line');
    expect(composer).toHaveValue('First line\nSecond line');
    expect(fetchMock.mock.calls.filter(([url]) => String(url) === '/assistant/ask')).toHaveLength(0);
    await user.keyboard('{Enter}');

    expect(await screen.findByText((_content, element) =>
      element?.classList.contains('assistant-message-text') === true
      && element.textContent === 'First line\nSecond line')).toBeInTheDocument();
    expect(screen.getByRole('status', { name: 'Nexuus Bot is working' })).toBeInTheDocument();
    expect(composer).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Stop' })).toBeEnabled();
    expect(scroll).toHaveBeenCalled();

    await act(async () => answer.release(response({
      status: 'ok',
      summary: '',
      sources: [],
      reply: 'The server answer.',
      cause: '',
      chat: 1,
      turns: [
        { ts: 1, role: 'user', text: 'How is Berlin doing?' },
        { ts: 2, role: 'assistant', text: 'Renewal is due soon.\nCheck the owner.' },
        { ts: 3, role: 'user', text: 'First line\nSecond line' },
        { ts: 4, role: 'assistant', text: 'The server answer.' },
      ],
    })));
    expect(await screen.findByText('The server answer.')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Nexuus Bot is working' })).toBeNull();
    expect(composer).toBeEnabled();
  });

  it('shows the read steps before the answer and the sources under it, live', async () => {
    const stream = gatedStream(
      [
        event({ type: 'step', text: 'Reading the Moves sheet' }),
        event({ type: 'step', text: "Checking today's calendar" }),
        event({ type: 'step', text: 'Remembering your preferences' }),
        event({ type: 'delta', text: 'The board ' }),
      ],
      [
        event({ type: 'delta', text: 'meets at nine.' }),
        event({
          type: 'sources',
          sources: ['Moves sheet, row 3', 'Calendar: Board meeting at 9:00 AM'],
        }),
        event({
          type: 'done', chat: 1, title: 'what is today?', status: 'ok', cause: '',
          turns: [
            { ts: 1, role: 'user', text: 'what is today?' },
            {
              ts: 2, role: 'assistant', text: 'The board meets at nine.',
              sources: ['Moves sheet, row 3', 'Calendar: Board meeting at 9:00 AM'],
            },
          ],
        }),
      ],
    );
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/assistant/ask') return stream.response;
      return response(documentFor(1));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });
    await user.type(composer, 'what is today?');
    await user.keyboard('{Enter}');

    const firstDelta = await screen.findByText('The board');
    const article = firstDelta.closest('article') as HTMLElement;
    const step = await screen.findByText('Reading the Moves sheet');
    expect(article.contains(step)).toBe(true);
    expect(article.textContent!.indexOf('Reading the Moves sheet'))
      .toBeLessThan(article.textContent!.indexOf('The board'));
    expect(screen.getByText("Checking today's calendar")).toBeInTheDocument();
    expect(screen.getByText('Remembering your preferences')).toBeInTheDocument();
    expect(screen.queryByText('meets at nine.')).toBeNull();

    await act(async () => stream.release());
    expect(await screen.findByText('The board meets at nine.')).toBeInTheDocument();
    expect(screen.getByText(/Moves sheet, row 3/)).toBeInTheDocument();
    expect(screen.getByText(/Calendar: Board meeting at 9:00 AM/)).toBeInTheDocument();
  });

  it('names the fact it used and offers Correct and Forget through the memory routes', async () => {
    const factText = 'I prefer short bullet answers.';
    const doc: AssistantDocument = {
      ...documentFor(1),
      turns: [
        { ts: 1, role: 'user', text: 'How should I answer?' },
        {
          ts: 2,
          role: 'assistant',
          text: 'In short bullets.',
          sources: [`Remembered: ${factText}`],
          sourceFacts: [{ id: 7, text: factText }],
        },
      ],
    };
    const calls: Array<{ url: string; body: Record<string, unknown> }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/memory/7/edit') {
        calls.push({ url, body: requestBody(init) });
        return response({ id: 7, text: requestBody(init).text, mergedIntoExisting: false });
      }
      if (url === '/memory/7/delete') {
        calls.push({ url, body: requestBody(init) });
        return response({ deleted: 7 });
      }
      return response(doc);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);

    expect(await screen.findByText(`Remembered: ${factText}`)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: `Correct fact: ${factText}` }));
    const field = screen.getByRole('textbox', { name: 'Correct fact' });
    await user.clear(field);
    await user.type(field, 'I prefer one-line answers.');
    await user.click(screen.getByRole('button', { name: 'Save fact' }));

    expect(await screen.findByText('Fact corrected.')).toBeInTheDocument();
    expect(screen.getByText('Remembered: I prefer one-line answers.')).toBeInTheDocument();
    expect(calls).toEqual([
      { url: '/memory/7/edit', body: { text: 'I prefer one-line answers.' } },
    ]);

    await user.click(screen.getByRole('button', { name: 'Forget fact: I prefer one-line answers.' }));
    expect(await screen.findByText('Fact forgotten.')).toBeInTheDocument();
    expect(screen.queryByText('Remembered: I prefer one-line answers.')).toBeNull();
    expect(calls[1]).toEqual({ url: '/memory/7/delete', body: {} });
  });

  it('stops a streamed answer and keeps the words that had arrived', async () => {
    let cancelled = false;
    let signal: AbortSignal | undefined;
    let asked: Record<string, unknown> = {};
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/assistant/ask') {
        signal = init?.signal ?? undefined;
        asked = requestBody(init);
        return hangingStream(
          [
            event({ type: 'step', text: 'Reading the Moves sheet' }),
            event({ type: 'delta', text: 'First words.' }),
          ],
          () => { cancelled = true; },
        );
      }
      return response(documentFor(1));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });
    await user.type(composer, 'stop this');
    await user.keyboard('{Enter}');
    await screen.findByText('First words.');
    expect(asked).toMatchObject({ chat: 1, question: 'stop this', stream: true });

    await user.click(screen.getByRole('button', { name: 'Stop' }));
    await waitFor(() => expect(cancelled).toBe(true));
    expect(signal?.aborted).toBe(true);
    expect(await screen.findByText('Stopped.')).toBeInTheDocument();
    expect(screen.getByText('First words.')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
    await waitFor(() => expect(composer).toBeEnabled());
  });

  it('keeps a failed question visible and offers an honest retry', async () => {
    let attempts = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/assistant/ask') {
        attempts += 1;
        if (attempts === 1) throw new Error('offline');
        return response({ status: 'ok', reply: 'Recovered answer', turns: [] });
      }
      return response(init?.method === 'POST' ? { id: 1 } : documentFor(1));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });
    await user.type(composer, 'Do not lose this question');
    await user.keyboard('{Enter}');

    const error = await screen.findByRole('alert');
    expect(error).toHaveTextContent('Do not lose this question');
    expect(error).toHaveTextContent('Retry');
    await user.click(within(error).getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('Recovered answer')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('fills the composer from starter prompts in an empty chat', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(documentFor(1, true))));
    const user = userEvent.setup();
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });
    expect(screen.getByText('What would you like to understand?')).toBeInTheDocument();
    const starters = screen.getAllByRole('button', { name: /Use prompt:/ });
    expect(starters).toHaveLength(3);
    await user.click(starters[0]);
    expect(composer).toHaveValue('What changed in my numbers, and what should I do about it?');
    expect(composer).toHaveFocus();
  });

  it('disables the starter prompts with the composer and they cannot fill it', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response({ ...documentFor(1, true), aiConnected: false })));
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });
    expect(composer).toBeDisabled();
    const starters = screen.getAllByRole('button', { name: /Use prompt:/ });
    expect(starters).toHaveLength(3);
    for (const starter of starters) expect(starter).toBeDisabled();
    fireEvent.click(starters[0]);
    expect(composer).toHaveValue('');
  });

  it('copies each assistant message from the conversation', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(documentFor(1))));
    const user = userEvent.setup();
    render(<AssistantApp />);
    const copy = await screen.findByRole('button', { name: 'Copy Nexuus Bot message 1' });
    await user.click(copy);
    expect(await screen.findByRole('button', { name: 'Copy Nexuus Bot message 1' })).toHaveTextContent('Copied');
    expect(await navigator.clipboard.readText()).toBe('Renewal is due soon.\nCheck the owner.');
  });

  it('opens the chat list as a drawer at phone width', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(documentFor(1))));
    const user = userEvent.setup();
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'Berlin office' });
    const toggle = screen.getByRole('button', { name: 'Chats' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('dialog', { name: 'Chats' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Close chats' }));
    expect(screen.queryByRole('dialog', { name: 'Chats' })).toBeNull();
  });

  it('names the Dashboard and Memory scope beside the pinned composer', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(documentFor(1))));
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'Berlin office' });
    expect(screen.getByText('Using Dashboard + Memory')).toBeInTheDocument();
    expect(document.querySelector('.assistant-composer')).not.toBeNull();
  });

  it('offers connection and Settings actions when no AI is connected', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response({ ...documentFor(1), aiConnected: false })));
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'Berlin office' });
    expect(screen.getByText(/No AI connection/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Choose a connection' })).toHaveAttribute('href', '/settings#ai');
    expect(screen.getByRole('link', { name: 'Open Settings' })).toHaveAttribute('href', '/settings');
    expect(screen.getByRole('textbox', { name: 'Message Nexuus Bot' })).toBeDisabled();
  });

  it('names the agent and the product the way the glossary does', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response({ ...documentFor(1, true), aiConnected: false })));
    render(<AssistantApp />);
    await screen.findByRole('heading', { level: 1, name: 'Berlin office' });
    const copy = document.body.textContent ?? '';
    expect(copy).toContain('Nexuus Bot');
    expect(copy).not.toMatch(/\bdegraded\b/i);
    expect(copy).not.toMatch(/\bthe assistant\b/i);
    expect(copy).not.toMatch(/\bmodel on\b/i);
    expect(copy).not.toMatch(/AgentDesk/);
    expect(copy).not.toMatch(/Contacts example\.com/);
  });

  it('renders a timeout as a recovery card instead of a bare degraded message', async () => {
    const cause = 'the AI provider did not answer within 60 seconds (timeout)';
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/assistant/ask') {
        return response({
          status: 'degraded', summary: '', sources: [], reply: '', cause, chat: 1,
          turns: [
            { ts: 3, role: 'user', text: 'What is open?' },
            { ts: 4, role: 'assistant', text: `[not answered] ${cause}` },
            { ts: 5, role: 'assistant', text: `[degraded] ${cause}` },
          ],
        });
      }
      return response(init?.method === 'POST' ? { id: 1 } : documentFor(1));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<AssistantApp />);
    const composer = await screen.findByRole('textbox', { name: 'Message Nexuus Bot' });
    await user.type(composer, 'What is open?');
    await user.keyboard('{Enter}');
    const recovery = await screen.findByRole('alert');
    expect(recovery).toHaveTextContent(cause);
    expect(within(recovery).getByRole('link', { name: 'Choose a connection' })).toHaveAttribute('href', '/settings#ai');
    expect(within(recovery).getByRole('link', { name: 'Open Settings' })).toHaveAttribute('href', '/settings');
    expect(screen.queryByText(/\[not answered\]/)).toBeNull();
    expect(screen.queryByText(/\[degraded\]/)).toBeNull();
  });

  it('prefills the composer from a prepared question deep link', async () => {
    const prepared = 'Help me prepare for Harborlight Freight renewal call.\nGive me a short brief.';
    window.history.replaceState({}, '', `/assistant?chat=1&question=${encodeURIComponent(prepared)}`);
    vi.stubGlobal('fetch', vi.fn(async () => response(documentFor(1, true))));
    render(<AssistantApp />);
    expect(await screen.findByRole('textbox', { name: 'Message Nexuus Bot' })).toHaveValue(prepared);
  });
});
